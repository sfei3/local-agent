"""Explicit workspace tools; no arbitrary command execution."""
import difflib
import io
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from xml.sax.saxutils import escape
from docx import Document

TEXT = {'.txt', '.md', '.py', '.js', '.ts', '.tsx', '.jsx', '.json', '.html', '.css', '.csv', '.yaml', '.yml', '.toml'}
WRITES = {'write_workspace_file', 'create_pdf', 'modify_word'}
NAMES = WRITES | {'list_workspace', 'read_workspace_file'}


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ValueError('Workspace folder does not exist')

    def path(self, name):
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or ':' in str(name):
            raise ValueError('Use a relative path inside the selected workspace')
        if any(p.startswith('.') or p.endswith((' ', '.')) for p in relative.parts):
            raise ValueError('Hidden and special paths are excluded')
        path = self.root / relative
        for parent in [path, *path.parents]:
            if parent == self.root:
                break
            if parent.is_symlink() or (parent.exists() and parent.is_junction()):
                raise ValueError('Linked paths are excluded')
        if not path.resolve().is_relative_to(self.root):
            raise ValueError('Path escapes workspace')
        if path.exists() and path.is_file() and path.stat().st_nlink > 1:
            raise ValueError('Hard-linked files are excluded')
        return path

    def read(self, path):
        if path.stat().st_size > 5_000_000:
            raise ValueError('Reading is limited to files under 5 MB')
        if path.suffix.lower() == '.docx':
            return '\n'.join(p.text for p in paragraphs(Document(path)))
        if path.suffix.lower() not in TEXT:
            raise ValueError('Use a supported text/code file or .docx')
        return path.read_text(encoding='utf-8-sig')

    def execute(self, name, args):
        path = self.path(args.get('path', ''))
        if name == 'list_workspace':
            return [p.name + ('/' if p.is_dir() else '') for p in sorted(path.iterdir())
                    if not p.name.startswith('.') and not p.is_symlink() and not p.is_junction()][:200]
        if name == 'read_workspace_file':
            text = self.read(path)
            offset = max(0, int(args.get('offset', 0)))
            return {'path': str(path), 'text': text[offset:offset+6000], 'next_offset': offset+6000 if len(text) > offset+6000 else None}
        raise ValueError('Writes must be prepared and approved')

    def prepare(self, name, args):
        path = self.path(args['path'])
        if not path.parent.is_dir():
            raise ValueError('Choose an existing subfolder')
        old = path.read_bytes() if path.exists() and path.stat().st_size <= 5_000_000 else None
        if path.exists() and old is None:
            raise ValueError('Editing is limited to files under 5 MB')
        if name == 'write_workspace_file':
            if path.suffix.lower() not in TEXT:
                raise ValueError('Unsupported text file extension')
            content = args['content']
            if not isinstance(content, str) or len(content) > 100000:
                raise ValueError('Content must be text under 100,000 characters')
            data = content.encode('utf-8')
            preview = ''.join(difflib.unified_diff((old or b'').decode('utf-8-sig').splitlines(True), content.splitlines(True), fromfile='Before', tofile='After'))
        elif name == 'create_pdf':
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet

            if path.suffix.lower() != '.pdf':
                raise ValueError('Output must end in .pdf')
            content, title = args['content'], args.get('title', '')
            if len(content) > 100000:
                raise ValueError('PDF text is too long')
            # Built-in fonts support Western text. Fail explicitly rather than emit missing glyphs.
            (title + content).encode('cp1252')
            stream = io.BytesIO()
            styles = getSampleStyleSheet()
            story = [Paragraph(escape(title), styles['Title']), Spacer(1, 12)] if title else []
            for line in content.splitlines():
                story.append(Paragraph(escape(line) or ' ', styles['BodyText']))
                story.append(Spacer(1, 6))
            if not story:
                raise ValueError('PDF content is empty')
            SimpleDocTemplate(stream).build(story)
            data = stream.getvalue()
            preview = title + '\n\n' + content
        elif name == 'modify_word':
            if path.suffix.lower() != '.docx' or old is None:
                raise ValueError('Choose an existing .docx file')
            find, replacement = args['find'], args['replacement']
            if not find or len(replacement) > 100000:
                raise ValueError('Provide nonempty search text and a bounded replacement')
            doc = Document(io.BytesIO(old))
            count = 0
            for paragraph in paragraphs(doc):
                # Replace only within runs; cross-run edits could damage formatting.
                for run in paragraph.runs:
                    count += run.text.count(find)
                    if find in run.text:
                        run.text = run.text.replace(find, replacement)
            if not count:
                raise ValueError('No match within a single text run. Text spanning formatting boundaries is not supported')
            stream = io.BytesIO()
            doc.save(stream)
            data = stream.getvalue()
            preview = f'Replace {count} occurrence(s) in paragraphs/table cells:\n\n{find}\n\nWITH:\n\n{replacement}'
        else:
            raise ValueError('Unknown write tool')
        return {'path': str(path), 'preview': preview, 'overwrite': old is not None}, (path, old, data)

    def commit(self, prepared):
        path, old, data = prepared
        self.path(str(path.relative_to(self.root)))
        current = path.read_bytes() if path.exists() else None
        if current != old:
            raise ValueError('File changed since preview. Please request the edit again')
        backup = None
        if old is not None:
            # Backups beside the file, with an unpredictable unique suffix.
            backup = path.with_name(path.name + '.' + uuid.uuid4().hex + '.bak')
            with backup.open('xb') as out:
                out.write(old)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.assistant-')
        try:
            with os.fdopen(fd, 'wb') as out:
                out.write(data)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return {'saved': str(path), 'backup': str(backup) if backup else None}


def paragraphs(doc):
    yield from doc.paragraphs
    def cells(tables):
        seen = set()
        for table in tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell._tc in seen:
                        continue
                    seen.add(cell._tc)
                    yield from cell.paragraphs
                    yield from cells(cell.tables)
    yield from cells(doc.tables)
