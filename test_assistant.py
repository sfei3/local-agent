import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from assistant import Store, run_turn
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject


def pdf_fixture(path, texts):
    writer = PdfWriter()
    for text in texts:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET'.encode())
        page[NameObject('/Contents')] = writer._add_object(stream)
    writer.write(path)


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.store = Store(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_persistence_and_complete(self):
        self.store.execute('save_note', {'title': '你好', 'content': 'Local memory'})
        result = self.store.execute('add_task', {'title': 'Review', 'due': 'tomorrow'})
        self.store.execute('complete_task', {'id': result['created_task_id']})
        reopened = Store(self.temp.name)
        self.assertEqual(reopened.execute('list_notes', {})[0]['title'], '你好')
        self.assertEqual(reopened.execute('list_tasks', {})[0]['done'], 1)

    def test_search_sources(self):
        (self.store.docs / 'project.md').write_text('Project\nThe launch code is ORCHID.', encoding='utf-8')
        hits = self.store.search('ORCHID')
        self.assertEqual(hits[0]['file'], 'project.md')
        self.assertIn('ORCHID', hits[0]['text'])
        self.assertEqual(self.store.search('nonexistent'), [])

    def test_denied_write(self):
        responses = [{'role': 'assistant', 'content': '', 'tool_calls': [{'function': {
            'name': 'add_task', 'arguments': {'title': 'Do not save'}}}]},
            {'role': 'assistant', 'content': 'Cancelled.'}]
        with patch('assistant.chat', side_effect=responses):
            text, history = run_turn(self.store, [], 'Add a task', lambda *a: False)
        self.assertEqual(self.store.execute('list_tasks', {}), [])
        self.assertEqual(text, 'Cancelled.')

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.store.execute('save_note', {'title': '', 'content': 'test'})
        with self.assertRaises(ValueError):
            self.store.execute('run_shell', {'command': 'anything'})

    def test_pdf_import_and_page_citation(self):
        source = Path(self.temp.name) / 'report.pdf'
        pdf_fixture(source, ['Introduction', 'The project budget is 735 dollars.'])
        self.store.import_document(source)
        hits = self.store.search('735')
        self.assertEqual(hits[0]['page'], 2)
        self.assertEqual(hits[0]['file'], 'report.pdf')
        self.assertIn('735', self.store.execute('read_document', {'filename': 'report.pdf', 'page': 2})['text'])
        with self.assertRaises(ValueError):
            self.store.import_document(source)
        with self.assertRaises(ValueError):
            self.store.execute('read_document', {'filename': '../report.pdf'})

    def test_blank_and_invalid_pdf(self):
        source = Path(self.temp.name) / 'blank.pdf'
        pdf_fixture(source, [''])
        with self.assertRaisesRegex(ValueError, 'OCR'):
            self.store.import_document(source)
        source.write_bytes(b'not a PDF')
        with self.assertRaisesRegex(ValueError, 'Cannot read PDF'):
            self.store.import_document(source)


if __name__ == '__main__':
    unittest.main()
