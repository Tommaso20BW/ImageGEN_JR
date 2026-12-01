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


if __name__ == '__main__':
    unittest.main()
