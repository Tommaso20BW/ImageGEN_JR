import unittest

import _percorsi  # noqa: F401
import fixtures


def ev(i, date, slug, phase, season='2026-27 Italian Serie A', phase_id='1'):
    return {'id': str(i), 'date': date, 'league': {'slug': slug}, 'season': {'year': 2026, 'displayName': season},
            'seasonType': {'id': phase_id, 'name': phase}}


class TurniTest(unittest.TestCase):
    def test_campionato_contato_in_ordine_di_data(self):
        events = [ev(2, '2026-08-30T18:00Z', 'ita.1', '2026-27 Italian Serie A'),
                  ev(1, '2026-08-23T18:00Z', 'ita.1', '2026-27 Italian Serie A'),
                  ev(3, '2026-09-17T19:00Z', 'uefa.europa', 'League Phase', '2026-27 UEFA Europa League', '2')]
        self.assertEqual(fixtures.rounds(events), {'1': '1ª', '2': '2ª', '3': '1ª'})

    def test_eliminazione_diretta(self):
        names = {'Round of 16': '1/8', 'Quarterfinals': '1/4', 'Semifinals': '1/2', 'Final': 'FINALE',
                 'Knockout Round Playoffs': 'PLAYOFF', 'Round of 32': '1/16'}
        events = [ev(i, f'2027-0{i}-01T20:00Z', 'uefa.champions', n, '2026-27 UEFA Champions League', str(i))
                  for i, n in enumerate(names, 1)]
        self.assertEqual(list(fixtures.rounds(events).values()), list(names.values()))

    def test_amichevoli_e_fasi_sconosciute_senza_turno(self):
        events = [ev(1, '2026-08-05T18:00Z', 'club.friendly', '2026 Club Friendly', '2026 Club Friendly'),
                  ev(2, '2026-08-06T18:00Z', 'ita.coppa_italia', 'Boh', '2026-27 Coppa Italia')]
        self.assertEqual(fixtures.rounds(events), {})


if __name__ == '__main__':
    unittest.main()
