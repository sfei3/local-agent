import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from assistant import Store, run_turn
from workspace import Workspace
from docx import Document
from pypdf import PdfReader


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.root = Path(self.tmp.name)
        self.ws = Workspace(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_paths(self):
        for path in ['../outside.txt', 'C:/outside.txt', '.git/config', 'file.txt:secret']:
            with self.assertRaises(ValueError):
                self.ws.path(path)

    def test_preview_backup_and_stale(self):
        p = self.root / 'note.txt'
        p.write_text('before')
        preview, plan = self.ws.prepare('write_workspace_file', {'path': 'note.txt', 'content': 'after'})
        self.assertEqual(p.read_text(), 'before')
        self.assertIn('before', preview['preview'])
        result = self.ws.commit(plan)
        self.assertEqual(Path(result['backup']).read_text(), 'before')
        self.assertEqual(p.read_text(), 'after')
        with self.assertRaises(ValueError):
            self.ws.commit(plan)

    def test_pdf(self):
        _, plan = self.ws.prepare('create_pdf', {'path': 'report.pdf', 'title': 'Project Report', 'content': 'Budget is 735 dollars.\n' * 120})
        self.ws.commit(plan)
        reader = PdfReader(self.root / 'report.pdf')
        self.assertGreater(len(reader.pages), 1)
        self.assertIn('735', reader.pages[0].extract_text())

    def test_word_formatting(self):
        p = self.root / 'report.docx'
        doc = Document()
        doc.add_paragraph().add_run('Old budget').bold = True
        doc.add_table(rows=1, cols=1).cell(0, 0).text = 'Old budget'
        doc.save(p)
        _, plan = self.ws.prepare('modify_word', {'path': 'report.docx', 'find': 'Old', 'replacement': 'New'})
        self.ws.commit(plan)
        changed = Document(p)
        self.assertEqual(changed.paragraphs[0].text, 'New budget')
        self.assertTrue(changed.paragraphs[0].runs[0].bold)
        self.assertEqual(changed.tables[0].cell(0, 0).text, 'New budget')

    def test_denial(self):
        store = Store(self.root)
        store.workspace = self.ws
        answers = [{'role': 'assistant', 'tool_calls': [{'function': {'name': 'write_workspace_file', 'arguments': {'path': 'no.txt', 'content': 'hello'}}}]}, {'role': 'assistant', 'content': 'Cancelled'}]
        with patch('assistant.chat', side_effect=answers):
            run_turn(store, [], 'Write a file', lambda *a: False)
        self.assertFalse((self.root / 'no.txt').exists())


if __name__ == '__main__':
    unittest.main()
