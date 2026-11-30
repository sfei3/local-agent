import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from assistant import Store, saved_turn
import memory


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.store = Store(self.temp.name)
        memory.initialize(self.store)
        self.cid = memory.create(self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_restart_and_isolation(self):
        memory.append(self.store, self.cid, 'user', 'Remember my project')
        other = memory.create(self.store)
        reopened = Store(self.temp.name)
        memory.initialize(reopened)
        self.assertEqual(memory.load(reopened, self.cid)[1][0]['content'], 'Remember my project')
        self.assertEqual(memory.load(reopened, other)[1], [])

    def test_summary_retains_transcript_and_watermark(self):
        for _ in range(8):
            memory.append(self.store, self.cid, 'user', 'Budget 735. ' * 120)
        context = memory.prepare(self.store, self.cid, 'What is my budget?', lambda old, text: 'Budget is 735.', lambda s: None)
        conv, rows = memory.load(self.store, self.cid)
        self.assertEqual(len(rows), 8)
        self.assertGreater(conv['through_id'], 0)
        self.assertIn('735', context[0]['content'])
        self.assertLessEqual(memory.estimate(context), 2600)
        with patch('assistant.summarize', side_effect=AssertionError('unnecessary summary')):
            again = memory.prepare(self.store, self.cid, 'What is my budget?', lambda *a: self.fail(), lambda s: None)
        self.assertEqual(context, again)

    def test_summary_failure_preserves_data(self):
        memory.append(self.store, self.cid, 'user', 'detail ' * 2000)
        with self.assertRaises(ValueError):
            memory.prepare(self.store, self.cid, 'continue', lambda *a: '', lambda s: None)
        conv, rows = memory.load(self.store, self.cid)
        self.assertEqual(conv['through_id'], 0)
        self.assertEqual(len(rows), 1)

    def test_saved_turn_and_failure(self):
        with patch('assistant.chat', return_value={'role': 'assistant', 'content': 'Hello'}):
            self.assertEqual(saved_turn(self.store, self.cid, 'Hi', lambda *a: False), 'Hello')
        with patch('assistant.chat', side_effect=RuntimeError('offline')):
            with self.assertRaises(RuntimeError):
                saved_turn(self.store, self.cid, 'Again', lambda *a: False)
        rows = memory.load(self.store, self.cid)[1]
        self.assertEqual([(row['role'], row['content']) for row in rows],
                         [('user', 'Hi'), ('assistant', 'Hello')])


if __name__ == '__main__':
    unittest.main()
