"""Ultimi invii: si ripubblicano (Invia, Post, Storia) con i dati salvati e la grafica a piena qualità."""
import io
import threading
import unittest
from unittest import mock

from PIL import Image

import _percorsi  # noqa: F401

import sent_store
import service


def jpeg():
    out = io.BytesIO()
    Image.new('RGB', (30, 40), 'red').save(out, 'JPEG')
    return out.getvalue()


class RipubblicaTest(unittest.TestCase):
    def setUp(self):
        s = object.__new__(service.Service)
        s.history_lock = threading.Lock()
        s.preview_cache_lock = threading.Lock()
        s.saved_files = {}
        s.history = [{'id': 7, 'name': 'Compleanno', 'kind': 'bday', 'file_id': 'F', 'png': b'PNG7',
                      'req': {'kind': 'bday', 'player': 'Gatti'}, 'story': False},
                     {'id': 8, 'name': 'Starting XI', 'kind': 'xi', 'file_id': 'G'}]
        s.telegram = mock.Mock()
        s.telegram.download.return_value = jpeg()
        self.s = s

    def test_dati_della_richiesta_senza_formati(self):
        self.assertEqual(service._replay_request({'kind': 'bday', 'formats': ['post', 'story'], 'player': 'X'}),
                         {'kind': 'bday', 'player': 'X'})
        self.assertIsNone(service._replay_request({'kind': 'bday', 'text': 'x' * 5000}))    # troppo grande
        self.assertIsNone(service._replay_request(None))

    def test_elenco_con_dati_e_storia(self):
        first = self.s.history_list()[0]
        self.assertEqual((first['req'], first['story']), ({'kind': 'bday', 'player': 'Gatti'}, False))
        self.assertNotIn('png', first)

    def test_grafica_della_sessione_e_da_telegram(self):
        path = self.s.history_file(7)['paths'][0]
        self.assertEqual(self.s.saved_files[path.split('/')[-1][:-4]][0], b'PNG7')
        path = self.s.history_file(8)['paths'][0]                     # sessione passata: JPEG -> PNG
        raw = self.s.saved_files[path.split('/')[-1][:-4]][0]
        self.assertTrue(raw.startswith(b'\x89PNG'))
        with self.assertRaises(ValueError):
            self.s.history_file(99)

    def test_salvati_nel_repo(self):
        with mock.patch.object(sent_store, '_save') as save:
            sent_store.save_history(self.s.history)
        rows = save.call_args.args[1]
        self.assertEqual(rows[0]['req'], {'kind': 'bday', 'player': 'Gatti'})


if __name__ == '__main__':
    unittest.main()
