import io
import json
from contextlib import redirect_stdout
from datetime import datetime, timedelta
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
            mock.patch.object(sent_store, 'load_log', return_value=[{'t': (datetime.now(log.ITALY_TZ) - timedelta(days=40)).isoformat(), 'level': 'INFO', 'area': 'A', 'text': 'scaduta'},
                                                                 {'t': (datetime.now(log.ITALY_TZ) - timedelta(minutes=2)).isoformat(timespec='seconds'), 'level': 'INFO', 'area': 'A', 'text': 'vecchia'}]),
            mock.patch.object(sent_store, 'save_log', side_effect=lambda rows: self.saved.append(list(rows))),
            mock.patch.object(sent_store, 'load_workflow_log', return_value=[{'t': (datetime.now(log.ITALY_TZ) - timedelta(minutes=1)).isoformat(timespec='seconds'), 'level': 'INFO', 'area': 'EMOJI', 'text': 'dal workflow'}]),
            mock.patch.object(log, '_recent', None),
            mock.patch.object(log, 'PERSIST', True),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_recent_newest_first_with_past_sessions(self):
        log.info('SESSIONE', 'Sessione aperta')
        rows = log.recent()
        self.assertEqual([r['text'] for r in rows], ['Sessione aperta', 'dal workflow', 'vecchia'])
        self.assertEqual(rows[0]['area'], 'SESSIONE')
        self.assertEqual(self.saved, [])          # INFO: si salva a fine sessione

    def test_warning_saved_at_once(self):
        log.warn('INVIO', 'Telegram non risponde')
        self.assertEqual(self.saved[-1][-1]['level'], 'WARN')

    def test_keeps_last_rows(self):
        with redirect_stdout(io.StringIO()):
            for i in range(log.KEEP + 5):
                log.info('X', f'riga {i}')
        self.assertEqual(len(log.recent()), log.KEEP)
        self.assertNotIn('vecchia', [r['text'] for r in log.recent()])   # oltre KEEP: via le più vecchie
        self.assertEqual(log.recent()[0]['text'], f'riga {log.KEEP + 4}')

    def test_old_rows_dropped(self):
        log.info('SESSIONE', 'Sessione aperta')
        self.assertNotIn('scaduta', [r['text'] for r in log.recent()])

    def test_error_has_where_and_context(self):
        def boom():
            raise KeyError('kind')
        try:
            boom()
        except KeyError as exc:
            with redirect_stdout(io.StringIO()):
                log.error('RICHIESTA', 'non riuscita', exc, {'azione': 'submit', 'grafica': 'Gol'})
        row = log.recent()[0]
        self.assertIn('azione: submit · grafica: Gol', row['detail'])
        self.assertIn("KeyError: 'kind'", row['detail'])
        self.assertIn('test_log_page.py', row['detail'])
        self.assertIn('boom', row['detail'])
        self.assertEqual(self.saved[-1][-1]['level'], 'ERROR')

    def test_tests_and_tools_never_write(self):
        with mock.patch.object(log, 'PERSIST', False), redirect_stdout(io.StringIO()):
            log.warn('INVIO', 'prova')
        self.assertEqual(self.saved, [])


class EmojiLogTest(unittest.TestCase):
    def test_add_log_appends_and_marks_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            es.add_log(tmp, ['Emoji squadre: controllo dei pack', '❌ Pack sparito', ''])
            rows = json.loads((Path(tmp) / 'imagegen' / 'log_workflow.json').read_text(encoding='utf-8'))
        self.assertEqual([r['level'] for r in rows], ['INFO', 'WARN'])
        self.assertEqual(rows[0]['area'], 'EMOJI')


if __name__ == '__main__':
    unittest.main()
