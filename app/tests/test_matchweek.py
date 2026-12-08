import unittest
from unittest.mock import patch

import _percorsi  # noqa: F401 - prima degli import del servizio
import caption
import log
import matchweek_data
import risultati_data
import webapp_payload
from graphics import classifica, matchweek


def envelope(competition, story=False):
    data = {'kind': 'table', 'competition': competition, 'view': 'matchweek'}
    if story:
        data['story'] = True
    return {'v': 1, 'action': 'render', 'session': 's1', 'data': data}


def riga(home, away, time='12.12. 15:00', hs='', as_=''):
    return {'home': home, 'away': away, 'hs': hs, 'as': as_, 'scheduled': not hs, 'live': False,
            'time': time, 'stage': '', 'home_logo': '', 'away_logo': '', 'link': ''}


SQUADRE = ['Juventus', 'Monza', 'Lazio', 'Roma', 'Inter', 'Torino', 'Napoli', 'Milan', 'Como', 'Bologna',
           'Udinese', 'Frosinone', 'Cagliari', 'Venezia', 'Lecce', 'Sassuolo', 'Parma', 'Fiorentina',
           'Atalanta', 'Genoa']
DATA = {'competition': 'SA', 'giornata': 15, 'date': '11–14 Dicembre', 'stagione': '2026/27',
        'partite': [{'home': 'Juventus', 'away': 'Monza', 'home_logo': 'data:image/png;base64,AA',
                     'away_logo': 'data:image/png;base64,AA', 'stato': 'da_giocare', 'giorno': '2026-12-14',
                     'ora': '20:45'}],
        'classifica': [{'team': 'Juventus', 'pos': 7, 'pt': 24}]}


class PayloadTests(unittest.TestCase):
    def test_serie_a_matchweek_post_and_story(self):
        state = webapp_payload.parse_webapp_request(envelope('SA'), None, 0, 's1')
        self.assertEqual(state['data'], {'kind': 'table', 'competition': 'SA', 'view': 'matchweek'})
        state = webapp_payload.parse_webapp_request(envelope('SA', story=True), None, 0, 's1')
        self.assertTrue(state['data']['story'])           # la matchweek ha anche la storia

    def test_only_serie_a(self):
        for comp in ('UCL', 'UEL'):
            with self.assertRaises(ValueError):
                webapp_payload.parse_webapp_request(envelope(comp), None, 0, 's1')


class DataTests(unittest.TestCase):
    def fetch(self, calendario, risultati=()):
        pagine = {'calendario': calendario, 'risultati': list(risultati)}
        with patch.object(risultati_data, '_scrape', return_value=(pagine, 'Serie A 2026/2027')), \
                patch.object(risultati_data, '_loghi', lambda partite: None), \
                patch.object(matchweek_data, '_classifica', return_value=[]):
            return matchweek_data._fetch()

    @staticmethod
    def giornata(n, label='Giornata 15', time='12.12. 15:00'):
        coppie = list(zip(SQUADRE[::2], SQUADRE[1::2]))[:n]
        return [{'round': label}, *[riga(h, a, time) for h, a in coppie]]

    def test_prima_giornata_del_calendario_in_ordine(self):
        cal = self.giornata(10) + self.giornata(10, 'Giornata 16', '19.12. 15:00')
        cal[1]['time'] = '14.12. 20:45'                    # Juventus-Monza il lunedì: va in fondo
        data = self.fetch(cal)
        self.assertEqual((data['giornata'], data['date'], len(data['partite'])), (15, '12–14 Dicembre', 10))
        last = data['partite'][-1]
        self.assertEqual((last['home'], last['giorno'], last['ora']), ('Juventus', '2026-12-14', '20:45'))
        self.assertNotIn('quando', last)

    def test_partite_gia_giocate_della_stessa_giornata(self):
        cal = self.giornata(10)
        giocata = cal.pop(1)                                # l'anticipo è già nei risultati
        risultati = [{'round': 'Giornata 15'}, {**giocata, 'hs': '2', 'as': '0', 'scheduled': False,
                                                'time': '11.12. 20:45'},
                     {'round': 'Giornata 14'}, riga('Inter', 'Milan', '06.12. 20:45', '1', '1')]
        data = self.fetch(cal, risultati)
        self.assertEqual(len(data['partite']), 10)
        self.assertEqual((data['partite'][0]['home'], data['partite'][0]['ora']), ('Juventus', '20:45'))
        self.assertNotIn('gol_casa', data['partite'][0])

    def test_giornata_incompleta_non_parte(self):
        with self.assertRaises(matchweek_data.MatchweekError) as err:
            self.fetch(self.giornata(9))
        self.assertIn('9 partite su 10', str(err.exception))

    def test_calendario_vuoto(self):
        with self.assertRaises(matchweek_data.MatchweekError):
            self.fetch([])


class PageTests(unittest.TestCase):
    def test_page_is_self_contained(self):
        with patch.object(classifica, '_font_css', return_value='@font-face{}'):
            html = matchweek.build_html(DATA)
        self.assertIn('window.__MATCHWEEK__ = {"competition": "SA"', html)
        self.assertIn('renderMatchweek', html)
        self.assertNotIn('const CFG', html)                 # via lo script della classifica
        self.assertNotIn('fonts.googleapis', html)
        for name in classifica.IMAGES:
            self.assertNotIn(name, html)

    def test_caption_and_log_name(self):
        matchweek._last['SA'] = DATA
        try:
            data = {'kind': 'table', 'competition': 'SA', 'view': 'matchweek'}
            text = caption.build(data)
            x = caption.x_text(data)
        finally:
            matchweek._last.pop('SA', None)
        self.assertIn('Serie A | Matchweek', text)
        self.assertIn('15ª Giornata', text)
        self.assertTrue(x.startswith('⚔️🇮🇹 #SerieA | Matchweek'), x)
        self.assertEqual(log.graphic_name({'kind': 'table', 'view': 'matchweek'}), 'Matchweek')


if __name__ == '__main__':
    unittest.main()
