import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _percorsi  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))

import emoji_squadre as es
import log
import sent_store


class LogPageTest(unittest.TestCase):
    def setUp(self):
        self.saved = []
        self.patches = [
            mock.patch.object(sent_store, 'load_log', return_value=[{'t': 'x', 'level': 'INFO', 'area': 'A', 'text': 'vecchia'}]),
            mock.patch.object(sent_store, 'save_log', side_effect=lambda rows: self.saved.append(list(rows))),
            mock.patch.object(log, '_recent', None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_recent_newest_first_with_past_sessions(self):
        log.info('SESSIONE', 'Sessione aperta')
        rows = log.recent()
        self.assertEqual([r['text'] for r in rows], ['Sessione aperta', 'vecchia'])
        self.assertEqual(rows[0]['area'], 'SESSIONE')
        self.assertEqual(self.saved, [])          # INFO: si salva a fine sessione

    def test_warning_saved_at_once(self):
        log.warn('INVIO', 'Telegram non risponde')
        self.assertEqual(self.saved[-1][-1]['level'], 'WARN')

    def test_keeps_last_rows(self):
        for i in range(log.KEEP + 5):
            log.info('X', f'riga {i}')
        self.assertEqual(len(log.recent()), log.KEEP)
        self.assertEqual(log.recent()[0]['text'], f'riga {log.KEEP + 4}')


class EmojiLogTest(unittest.TestCase):
    def test_add_log_appends_and_marks_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            es.add_log(tmp, ['Emoji squadre: controllo dei pack', '❌ Pack sparito', ''])
            rows = json.loads((Path(tmp) / 'imagegen' / 'log.json').read_text(encoding='utf-8'))
        self.assertEqual([r['level'] for r in rows], ['INFO', 'WARN'])
        self.assertEqual(rows[0]['area'], 'EMOJI')


if __name__ == '__main__':
    unittest.main()
