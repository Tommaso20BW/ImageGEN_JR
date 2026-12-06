import unittest
from datetime import date, timedelta
from unittest.mock import patch

import _percorsi  # noqa: F401 - prima degli import del servizio
import caption
import log
import risultati_data
import webapp_payload
from graphics import classifica, risultati


def envelope(competition, view=None, story=False):
    data = {'kind': 'table', 'competition': competition}
    if view:
        data['view'] = view
    if story:
        data['story'] = True
    return {'v': 1, 'action': 'render', 'session': 's1', 'data': data}


DATA = {'competition': 'SA', 'giornata': 12, 'turno': 'Giornata 12', 'date': '21–23 Novembre', 'stagione': '2026/27',
        'partite': [{'home': 'Juventus', 'away': 'Venezia', 'home_logo': 'data:image/png;base64,AA',
                     'away_logo': 'data:image/png;base64,AA', 'stato': 'finita', 'gol_casa': 4, 'gol_trasferta': 0,
                     'quando': 'Dom 22/11 · 12:30'}]}


class PayloadTests(unittest.TestCase):
    def test_results_view_for_serie_a_and_cups(self):
        for comp in ('SA', 'UCL'):
            state = webapp_payload.parse_webapp_request(envelope(comp, 'results'), None, 0, 's1')
            self.assertEqual(state['data'], {'kind': 'table', 'competition': comp, 'view': 'results'})

    def test_results_have_no_story(self):
        state = webapp_payload.parse_webapp_request(envelope('SA', 'results', story=True), None, 0, 's1')
        self.assertNotIn('story', state['data'])
        state = webapp_payload.parse_webapp_request(envelope('SA', story=True), None, 0, 's1')
        self.assertTrue(state['data']['story'])           # la classifica la storia ce l'ha

    def test_serie_a_has_no_bracket_and_ci_only_bracket(self):
        with self.assertRaises(ValueError):
            webapp_payload.parse_webapp_request(envelope('SA', 'bracket'), None, 0, 's1')
        state = webapp_payload.parse_webapp_request(envelope('CI', 'results'), None, 0, 's1')
        self.assertEqual(state['data']['view'], 'bracket')


class DataTests(unittest.TestCase):
    def test_team_pages_follow_names_not_link_order(self):
        row = {'home': 'Monza', 'away': 'Fiorentina',
               'link': 'https://www.diretta.it/partita/calcio/fiorentina-Q3A3IbXH/monza-4YSMlwj7/?mid=x'}
        self.assertEqual(risultati_data._team_urls(row), ('/squadra/monza/4YSMlwj7/', '/squadra/fiorentina/Q3A3IbXH/'))

    def test_date_label(self):
        self.assertEqual(risultati_data._date_label([date(2026, 11, 21), date(2026, 11, 23)]), '21–23 Novembre')
        self.assertEqual(risultati_data._date_label([date(2026, 11, 30), date(2026, 12, 1)]), '30 Novembre – 1 Dicembre')

    def test_match_states(self):
        base = {'home': 'A', 'away': 'B', 'time': '22.11. 18:00', 'link': ''}
        done = risultati_data._partita({**base, 'hs': '2', 'as': '1'})
        self.assertEqual((done['stato'], done['gol_casa'], done['gol_trasferta']), ('finita', 2, 1))
        todo = risultati_data._partita({**base, 'hs': '-', 'as': '-', 'scheduled': True})
        self.assertEqual(todo['stato'], 'da_giocare')
        self.assertTrue(todo['quando'].endswith('22/11 · 18:00'))

    def test_partita_in_corso_senza_orario_dopo_quelle_gia_giocate_nel_giorno(self):
        base = {'away': 'B', 'link': ''}
        oggi = date.today().strftime('%d.%m.')
        finita = risultati_data._partita({**base, 'home': 'Lecce', 'time': oggi + ' 18:30', 'hs': '1', 'as': '0'})
        live = risultati_data._partita({**base, 'home': 'Cagliari', 'time': oggi, 'hs': '0', 'as': '0', 'live': True})
        dopo = risultati_data._partita({**base, 'home': 'Roma', 'time': oggi + ' 23:59', 'hs': '-', 'as': '-',
                                        'scheduled': True})
        with patch.object(risultati_data, 'datetime') as dt:
            dt.now.return_value.strftime.return_value = '20:50'
            ordine = sorted([dopo, live, finita], key=risultati_data._ordine)
        self.assertEqual([p['home'] for p in ordine], ['Lecce', 'Cagliari', 'Roma'])


class GiornataTests(unittest.TestCase):
    """Fase intera per le coppe e andata/ritorno in una riga sola."""

    @staticmethod
    def riga(home, away, hs='', as_='', scheduled=False, time='22.11. 15:00'):
        return {'home': home, 'away': away, 'hs': hs, 'as': as_, 'scheduled': scheduled, 'live': False,
                'time': time, 'stage': '', 'home_logo': '', 'away_logo': '', 'link': ''}

    def fetch(self, risultati, calendario, riepilogo=()):
        pagine = {'risultati': risultati, 'calendario': calendario, 'riepilogo': list(riepilogo)}
        with patch.object(risultati_data, '_scrape', return_value=(pagine, 'Serie A 2026/2027')), \
                patch.object(risultati_data, '_loghi', lambda partite: None):
            return risultati_data._fetch('SA')

    def test_coppe_tutta_la_fase_senza_limite_di_settimana(self):
        """Coppa Italia ed europee: tutte le partite del turno, anche giocate in settimane diverse."""
        finite = [{'round': 'Ottavi di finale'}, self.riga('Juventus', 'Venezia', '2', '1', time='02.12. 21:00'),
                  self.riga('Milan', 'Lecce', '1', '0', time='16.12. 21:00')]
        da_giocare = [{'round': 'Ottavi di finale'}, self.riga('Inter', 'Como', '-', '-', True, '13.01. 21:00'),
                      {'round': 'Quarti di finale'}, self.riga('X', 'Y', '-', '-', True, '10.02. 21:00')]
        for comp in ('CI', 'UCL', 'UEL', 'UECL'):
            pagine = {'risultati': finite, 'calendario': da_giocare}
            with patch.object(risultati_data, '_scrape', return_value=(pagine, 'Coppa 2026/2027')), \
                    patch.object(risultati_data, '_loghi', lambda partite: None):
                out = risultati_data._fetch(comp)
            self.assertEqual(len(out['partite']), 3, comp)
            self.assertEqual(out['turno'], 'Ottavi di finale')

    def test_andata_e_ritorno_una_riga_col_totale(self):
        finite = [{'round': 'Ottavi di finale'},
                  self.riga('Inter', 'Porto', '2', '0', time='10.03. 21:00'),     # andata
                  self.riga('Porto', 'Inter', '1', '1', time='17.03. 21:00'),     # ritorno
                  self.riga('Milan', 'Lecce', '1', '0', time='10.03. 18:45')]     # partita secca
        out = self.fetch(finite, [])
        self.assertEqual(len(out['partite']), 2)
        tie = next(p for p in out['partite'] if p['home'] == 'Inter')
        self.assertEqual((tie['gol_casa'], tie['gol_trasferta']), (3, 1))        # totale 2-0 + 1-1
        self.assertEqual((tie['andata_res'], tie['ritorno_res']), ([2, 0], [1, 1]))
        self.assertEqual(out['date'], '10–17 Marzo')

    def test_ritorno_ai_rigori_nell_orientamento_dell_andata(self):
        a = risultati_data._partita(self.riga('Inter', 'Porto', '1', '0', time='10.03. 21:00'))
        r = risultati_data._partita({**self.riga('Porto', 'Inter', '1(4)', '0(5)', time='17.03. 21:00')})
        tie = risultati_data._accoppia([a, r])[0]
        self.assertEqual((tie['gol_casa'], tie['gol_trasferta']), (1, 1))
        self.assertEqual(tie['rigori'], [5, 4])                                   # Inter 5, Porto 4

    def test_solo_andata_giocata(self):
        finite = [{'round': 'Ottavi di finale'}, self.riga('Inter', 'Porto', '2', '0', time='10.03. 21:00')]
        calendario = [{'round': 'Ottavi di finale'},
                      self.riga('Porto', 'Inter', '-', '-', True, '17.03. 21:00')]
        out = self.fetch(finite, calendario)
        self.assertEqual(len(out['partite']), 1)
        p = out['partite'][0]
        self.assertEqual((p['stato'], p['gol_casa'], p['gol_trasferta']), ('finita', 2, 0))
        self.assertTrue(p['ritorno_quando'].endswith('17/3 · 21:00'))
        self.assertEqual(out['date'], '10–17 Marzo')

    def altre(self, n):
        """n partite finite di squadre finte, per arrivare alle 10 della giornata di Serie A."""
        return [self.riga(f'Casa{i}', f'Ospite{i}', '1', '0') for i in range(n)]

    def test_nessun_doppione_tra_risultati_e_calendario(self):
        finite = [{'round': 'Giornata 12'}, self.riga('Juventus', 'Venezia', '4', '0'), *self.altre(9)]
        calendario = [{'round': 'Giornata 12'}, self.riga('Juventus', 'Venezia', '-', '-', True)]
        self.assertEqual(len(self.fetch(finite, calendario)['partite']), 10)

    def test_partite_in_corso_dal_riepilogo(self):
        """In corso: solo nel riepilogo, senza giornata. Entrano se le due squadre non giocano già."""
        finite = [{'round': 'Giornata 12'}, *self.altre(8)]
        calendario = [{'round': 'Giornata 12'}, self.riga('Inter', 'Como', '-', '-', True, '23.11. 20:45'),
                      {'round': 'Giornata 13'}, self.riga('Juventus', 'Genoa', '-', '-', True, '29.11. 18:00')]
        riepilogo = [{**self.riga('Juventus', 'Venezia', '1', '1', time='67'), 'live': True},
                     {**self.riga('Casa0', 'Ospite1', '0', '0', time='12'), 'live': True},   # squadre già nella giornata
                     {'round': 'Giornata 12'}, self.riga('Casa0', 'Ospite0', '1', '0')]
        out = self.fetch(finite, calendario, riepilogo)
        self.assertEqual(len(out['partite']), 10)
        live = [p for p in out['partite'] if p['stato'] == 'live']
        self.assertEqual([(p['home'], p['gol_casa'], p['gol_trasferta']) for p in live], [('Juventus', 1, 1)])

    def test_partita_appena_finita_dal_riepilogo(self):
        """Appena finita: per qualche minuto non è nei risultati e nel riepilogo ha "Finale"."""
        finite = [{'round': 'Giornata 13'}, *self.altre(9)]
        riepilogo = [self.riga('Cagliari', 'Milan', '0', '1', time='Finale'),
                     self.riga('Milan', 'Parma', '-', '-', True, '06.12. 20:45'),
                     self.riga('Milan', 'Frosinone', '5', '1', time='22.11. 18:00')]
        out = self.fetch(finite, [], riepilogo)
        self.assertEqual(len(out['partite']), 10)
        ultima = out['partite'][-1]
        self.assertEqual((ultima['home'], ultima['stato'], ultima['gol_trasferta']), ('Cagliari', 'finita', 1))

    def test_ritorno_in_corso_si_unisce_all_andata(self):
        andata = (date.today() - timedelta(days=7)).strftime('%d.%m. 21:00')        # la settimana scorsa
        finite = [{'round': 'Ottavi di finale'}, self.riga('Inter', 'Porto', '2', '0', time=andata)]
        riepilogo = [{**self.riga('Porto', 'Inter', '1', '0', time='55'), 'live': True}]
        pagine = {'risultati': finite, 'calendario': [], 'riepilogo': riepilogo}
        with patch.object(risultati_data, '_scrape', return_value=(pagine, 'UCL 2026/2027')), \
                patch.object(risultati_data, '_loghi', lambda partite: None):
            tie = risultati_data._fetch('UCL')['partite'][0]
        self.assertEqual((tie['stato'], tie['gol_casa'], tie['gol_trasferta']), ('live', 2, 1))

    def test_giornata_incompleta_non_parte(self):
        finite = [{'round': 'Giornata 12'}, *self.altre(9)]
        with self.assertRaises(risultati_data.RisultatiError) as err:
            self.fetch(finite, [])
        self.assertIn('9 partite su 10', str(err.exception))


class PageTests(unittest.TestCase):
    def test_page_is_self_contained(self):
        with patch.object(classifica, '_font_css', return_value='@font-face{}'):
            html = risultati.build_html(DATA)
        self.assertIn('window.__RISULTATI__ = {"competition": "SA"', html)
        self.assertIn('renderRisultati', html)
        self.assertNotIn('const CFG', html)                 # via lo script della classifica
        self.assertNotIn('fonts.googleapis', html)
        for name in classifica.IMAGES:
            self.assertNotIn(name, html)

    def test_caption_and_log_name(self):
        risultati._last['SA'] = DATA
        try:
            text = caption.build({'kind': 'table', 'competition': 'SA', 'view': 'results'})
        finally:
            risultati._last.pop('SA', None)
        self.assertEqual(text, '')                     # personalizzata: foto senza testo
        self.assertEqual(caption.preview_texts({'kind': 'table', 'competition': 'SA', 'view': 'results'}),
                         {'tg': '', 'x': '', 'ig': ''})  # niente X né IG: solo Telegram
        self.assertEqual(log.graphic_name({'kind': 'table', 'view': 'results'}), 'Risultati')


if __name__ == '__main__':
    unittest.main()


class SceltaPartiteTests(unittest.TestCase):
    """Classifica › Partite: nella foto dei risultati solo le partite scelte."""

    def fetch_ucl(self):
        r = GiornataTests.riga
        finite = [{'round': 'Ottavi di finale'}, r('Juventus', 'Venezia', '2', '1', time='02.12. 21:00'),
                  r('Milan', 'Lecce', '1', '0', time='16.12. 21:00')]
        da_giocare = [{'round': 'Ottavi di finale'}, r('Inter', 'Como', '-', '-', True, '13.01. 21:00')]
        with patch.object(risultati_data, '_scrape', return_value=({'risultati': finite, 'calendario': da_giocare},
                                                                   'Coppa 2026/2027')), \
                patch.object(risultati_data, '_loghi', lambda partite: None):
            return risultati_data._fetch('UCL')

    def test_elenco_per_la_mini_app(self):
        out = risultati_data.elenco(self.fetch_ucl())
        self.assertEqual([m['key'] for m in out], ['Juventus|Venezia', 'Milan|Lecce', 'Inter|Como'])
        self.assertEqual(out[0]['info'], '2–1')
        self.assertIn('13/1 · 21:00', out[2]['info'])

    def test_solo_le_scelte_con_la_loro_data(self):
        data = self.fetch_ucl()
        self.assertIs(risultati_data.scegli(data, None), data)          # nessuna scelta: tutte
        out = risultati_data.scegli(data, ['Inter|Como', 'Juventus|Venezia'])
        self.assertEqual([p['home'] for p in out['partite']], ['Juventus', 'Inter'])   # ordine di calendario
        self.assertEqual(out['date'], '2 Dicembre – 13 Gennaio')
        self.assertEqual(risultati_data.scegli(data, ['Milan|Lecce'])['date'], '16 Dicembre')
        self.assertEqual(len(data['partite']), 3)                        # i dati letti restano interi
        with self.assertRaises(risultati_data.RisultatiError):
            risultati_data.scegli(data, ['Roma|Lazio'])

    def test_payload(self):
        env = envelope('SA')
        env['data'].update(with_results=True, matches=['Juventus|Milan', 'Inter|Como', 'Juventus|Milan'])
        state = webapp_payload.parse_webapp_request(env, None, 0, 's1')
        self.assertEqual(state['data']['matches'], ['Juventus|Milan', 'Inter|Como'])
        env = envelope('SA', 'results')
        env['data']['matches'] = ['Inter|Como']
        self.assertEqual(webapp_payload.parse_webapp_request(env, None, 0, 's1')['data']['matches'], ['Inter|Como'])
        env['data']['matches'] = ['senza barra']
        with self.assertRaises(ValueError):
            webapp_payload.parse_webapp_request(env, None, 0, 's1')
