"""Avvio in anticipo: Python parte mentre si scaricano le foto e aspetta tunnel, asset e Pages."""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _percorsi  # noqa: F401

import service


class AvvioAnticipoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def env(self, **values):
        return mock.patch.dict(os.environ, {k: str(v) for k, v in values.items()})

    def test_indirizzo_del_tunnel_dal_log(self):
        log = self.tmp / 'cloudflared.log'
        log.write_text('INF Requesting new quick Tunnel...\n')

        def scrive():
            time.sleep(0.3)
            with log.open('a') as fh:
                fh.write('INF |  https://alto-basso-12.trycloudflare.com  |\n')
        threading.Thread(target=scrive).start()
        with self.env(IMAGEGEN_TUNNEL_LOG=log, IMAGEGEN_TUNNEL_FAILED=self.tmp / 'failed'):
            self.assertEqual(service._tunnel_url_from_log(timeout=5), 'https://alto-basso-12.trycloudflare.com')

    def test_tunnel_non_partito_il_workflow_ne_apre_un_altro(self):
        (self.tmp / 'cloudflared.log').write_text('ERR 429 Too Many Requests\n')
        (self.tmp / 'failed').write_text('1')
        with self.env(IMAGEGEN_TUNNEL_LOG=self.tmp / 'cloudflared.log', IMAGEGEN_TUNNEL_FAILED=self.tmp / 'failed'):
            start = time.monotonic()
            with self.assertRaises(service.TunnelNotReady):
                service._tunnel_url_from_log(timeout=30)
            self.assertLess(time.monotonic() - start, 2)          # non aspetta inutilmente

    def test_senza_avvio_anticipo_niente_da_aspettare(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('IMAGEGEN_TUNNEL_LOG', None)
            os.environ.pop('IMAGEGEN_ASSETS_READY', None)
            self.assertEqual(service._tunnel_url_from_log(), '')
            service._wait_file('IMAGEGEN_ASSETS_READY', 'Foto')             # ritorna subito

    def test_aspetta_il_file_degli_asset(self):
        ready = self.tmp / 'assets.ready'
        threading.Timer(0.3, ready.write_text, args=('ok',)).start()
        with self.env(IMAGEGEN_ASSETS_READY=ready):
            service._wait_file('IMAGEGEN_ASSETS_READY', 'Foto', timeout=5)
        with self.env(IMAGEGEN_ASSETS_READY=self.tmp / 'mai'), self.assertRaises(RuntimeError):
            service._wait_file('IMAGEGEN_ASSETS_READY', 'Foto', timeout=0.3)


if __name__ == '__main__':
    unittest.main()
