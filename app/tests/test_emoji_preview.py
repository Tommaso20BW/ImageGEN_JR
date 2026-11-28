"""Anteprima: miniature delle emoji personalizzate del testo Telegram."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _percorsi  # noqa: F401

import emoji_preview as ep


def png():
    from PIL import Image
    out = io.BytesIO()
    Image.new('RGBA', (100, 100), (255, 0, 0, 255)).save(out, 'PNG')
    return out.getvalue()


class FakeTelegram:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def call(self, method, data=None, timeout=25):
        self.calls.append((method, json.loads(data['custom_emoji_ids'])))
        if self.fail:
            raise RuntimeError('rete')
        return [{'custom_emoji_id': '111', 'is_animated': True, 'file_id': 'tgs', 'thumbnail': {'file_id': 't111'}},
                {'custom_emoji_id': '222', 'is_animated': True, 'file_id': 'tgs2'}]   # animata senza miniatura

    def download(self, file_id, limit=0):
        assert file_id == 't111'
        return png()


class ThumbsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        patches = [mock.patch.object(ep, 'CACHE', Path(self.tmp.name)), mock.patch.object(ep, '_memory', {}),
                   mock.patch.object(ep, '_failed', set()), mock.patch.object(ep, '_from_packs', lambda ids: {})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    HTML = '<tg-emoji emoji-id="111">🗣</tg-emoji> <b>Gatti</b> <tg-emoji emoji-id="222">📲</tg-emoji> <tg-emoji emoji-id="111">🗣</tg-emoji>'

    def test_ids(self):
        self.assertEqual(ep.ids_in(self.HTML), ['111', '222'])

    def test_from_telegram_then_cache(self):
        tg = FakeTelegram()
        out = ep.thumbs(self.HTML, tg)
        self.assertEqual(list(out), ['111'])
        self.assertTrue(out['111'].startswith('data:image/webp;base64,'))
        self.assertTrue((Path(self.tmp.name) / '111.webp').is_file())
        ep._memory.clear()
        self.assertEqual(list(ep.thumbs(self.HTML, tg)), ['111'])     # dal disco; 222 non si richiede più
        self.assertEqual(len(tg.calls), 1)

    def test_network_error_retries_later(self):
        self.assertEqual(ep.thumbs(self.HTML, FakeTelegram(fail=True)), {})
        self.assertEqual(ep._failed, set())
        self.assertEqual(ep.thumbs('testo senza emoji', FakeTelegram()), {})


if __name__ == '__main__':
    unittest.main()
