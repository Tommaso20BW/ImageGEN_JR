import unittest

import _percorsi  # noqa: F401
from graphics import calendar as C


class PartiteTest(unittest.TestCase):
    def test_ordinate_per_giorno_con_competizione(self):
        rows = [{'day': 20, 'side': 'away', 'opponent': {'name': 'Torino'}, 'competition': 'uefa.champions'},
                {'day': 3, 'side': 'home', 'opponent': {'name': 'Inter'}, 'competition': 'ita.1'}]
        out = C.parse_matches(12, 2026, rows)
        self.assertEqual([r['day'] for r in out], [3, 20])
        self.assertEqual([r['competition'] for r in out], ['ita.1', 'uefa.champions'])

    def test_competizione_mancante_o_sconosciuta_senza_simbolo(self):
        rows = [{'day': 1, 'side': 'home', 'opponent': {'name': 'Inter'}},
                {'day': 2, 'side': 'home', 'opponent': {'name': 'Milan'}, 'competition': 'boh'}]
        self.assertEqual([r['competition'] for r in C.parse_matches(12, 2026, rows)], ['', ''])

    def test_turno_corto(self):
        for text, label in (('14', '14ª'), ('14ª', '14ª'), ('3°', '3ª'), ('6a', '6ª'), (' 1/8 ', '1/8'),
                            ('finale', 'FINALE'), ('playoff', 'PLAYOFF'), ('', ''), (None, ''), ('0', '0')):
            self.assertEqual(C.round_label(text), label)
        self.assertLessEqual(len(C.round_label('Ottavi di finale')), C.ROUND_MAX_LEN)

    def test_turno_nelle_partite(self):
        rows = [{'day': 3, 'side': 'home', 'opponent': {'name': 'Inter'}, 'round': '14'},
                {'day': 5, 'side': 'away', 'opponent': {'name': 'Milan'}}]
        self.assertEqual([r['round'] for r in C.parse_matches(12, 2026, rows)], ['14ª', ''])

    def test_giorno_che_non_esiste(self):
        with self.assertRaises(ValueError):
            C.parse_matches(2, 2026, [{'day': 30, 'side': 'home', 'opponent': {'name': 'Inter'}}])


class CarteTest(unittest.TestCase):
    def rows(self, n):
        W, spots = C.layout(n, (300, C.CARDS_BOTTOM, C.CARDS_LEFT, C.CARDS_RIGHT))
        ys = sorted({round(y, 1) for _x, y in spots})
        return W, [sum(1 for _x, y in spots if round(y, 1) == yy) for yy in ys]

    def test_file_dispari_piu_lunghe_al_centro(self):
        self.assertEqual(self.rows(7)[1], [2, 3, 2])

    def test_carte_dentro_la_pagina(self):
        for n in range(1, C.MAX_ROWS + 1):
            W, spots = C.layout(n, (300, C.CARDS_BOTTOM, C.CARDS_LEFT, C.CARDS_RIGHT))
            self.assertEqual(len(spots), n)
            for x, y in spots:
                self.assertGreaterEqual(x, C.CARDS_LEFT - .1)
                self.assertLessEqual(x + W, C.CARDS_RIGHT + .1)
                self.assertLessEqual(y + W * C.RATIO, C.CARDS_BOTTOM + .1)


class SimboliTest(unittest.TestCase):
    def test_stessa_area_per_tutti(self):
        for ratio in (.77, .83, .87, .92, 1.04):   # Supercoppa, Coppa Italia, Serie A, UECL, CWC
            w, h = C.mark_size(ratio)
            self.assertAlmostEqual(w / h, ratio, places=6)
            self.assertAlmostEqual(w * h, C.MARK_SIZE ** 2, places=6)

    def test_troppo_alti_o_larghi_non_oltre_il_massimo(self):
        for ratio in (.56, .59, 1.6):                    # Supercoppa Europea, UCL, uno largo
            w, h = C.mark_size(ratio)
            self.assertAlmostEqual(w / h, ratio, places=6)
            self.assertAlmostEqual(max(w, h), C.MARK_MAX, places=6)


class AngoliTest(unittest.TestCase):
    def test_casa_e_aereo(self):
        for side in ('home', 'away'):
            uri, ratio = C._side_icon(side)
            self.assertTrue(uri.startswith('data:image/svg+xml,'))
            self.assertGreater(ratio, .5)
            self.assertLess(ratio, 2)
        self.assertIn('rotate', C._side_icon('away')[0])      # aereo inclinato

    def test_turno_lungo_piu_piccolo(self):
        self.assertEqual(C.round_size('1/8'), C.ROUND_SIZE)
        self.assertLess(C.round_size('PLAYOFFS'), C.ROUND_SIZE + 1e-9)
        w = C._text_w('WWWWWWWW', C.round_size('WWWWWWWW'), 'serif') + 8 * C.ROUND_TRACK * C.round_size('WWWWWWWW')
        self.assertLessEqual(w, C.ROUND_MAX_W + 1e-6)


if __name__ == '__main__':
    unittest.main()
