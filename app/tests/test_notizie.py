"""Notizie: testo semplice -> post Telegram (grassetti, fonte, firma) e post X (hashtag, @fonte)."""
import unittest
from unittest import mock

import _percorsi  # noqa: F401

import dichiarazioni as d
import notizie as n

TEXT = '🆙 Il Newcastle vuole Kenan Yildiz dopo Como-Juventus.\n\nFabrizio Romano'


class NotizieTest(unittest.TestCase):
    def test_telegram(self):
        tg = n.render(TEXT)['tg']
        self.assertIn('</tg-emoji> Il <b>Newcastle</b> vuole <b>Kenan Yildiz</b> dopo', tg)
        self.assertIn('<tg-emoji emoji-id="5785366354106261925">📲</tg-emoji> <i>Fabrizio Romano</i>', tg)
        self.assertTrue(tg.endswith('@Juventus_Reborn'))

    def test_x(self):
        self.assertEqual(n.render(TEXT)['x'],
                         '🆙 Il #Newcastle vuole Kenan #Yildiz dopo #ComoJuve.\n\n📲 @FabrizioRomano')

    def test_hashtag_incollati_tolti(self):
        p = n.render('🆙 Il #Newcastle vuole Kenan #Yildiz dopo #ComoJuve.\n\nFabrizio Romano')
        self.assertNotIn('#', p['tg'])
        self.assertIn('Kenan Yildiz', p['tg'])
        self.assertIn('Kenan #Yildiz', p['x'])
        self.assertNotIn('##', p['x'])

    def test_cognomi_col_trattino(self):
        p = n.render('🆙 Il Liverpool vuole Alexis Mac-Allister e Kolo-Muani dopo Como-Juventus.')
        self.assertEqual(p['x'], '🆙 Il #Liverpool vuole Alexis #MacAllister e #KoloMuani dopo #ComoJuve.')
        self.assertIn('<b>Alexis Mac-Allister</b> e <b>Kolo-Muani</b>', p['tg'])

    def test_flag_second_and_surname_source(self):
        p = n.render('🇬🇧⚠️ Bruno Fernandes resta al Manchester United.\n\nOrnstein')
        self.assertTrue(p['x'].startswith('⚠️🇬🇧 #BrunoFernandes resta al'))
        self.assertTrue(p['x'].endswith('📲 @David_Ornstein 🇬🇧'))
        self.assertNotIn('#Ornstein', p['x'])
        self.assertRegex(p['tg'], r'David Ornstein (<tg-emoji[^>]*>)?🇬🇧(</tg-emoji>)?</i>')   # cognome -> nome e bandiera

    def test_moretto_youtube_photo_and_flag_after_tone_on_x(self):
        p = n.render('👀🇮🇹 Scamacca piace alla Juventus.\n\n📲 Matteo Moretto - YouTube')
        self.assertIn('emoji-id="5785259727248170398"', p['tg'])
        self.assertTrue(p['x'].startswith('👀🇮🇹 '), p['x'])

    def test_cognome_a_inizio_frase_se_nel_testo_e_un_nome(self):
        p = n.render('🇮🇹👀 Scamacca è finito nel radar. L’agente di Gianluca Scamacca ha parlato. Clamoroso: '
                     'Colpo in arrivo.')
        self.assertIn('<b>Scamacca</b> è finito', p['tg'])
        self.assertTrue(p['x'].startswith('👀🇮🇹 #Scamacca è finito'), p['x'])
        self.assertIn('Clamoroso: Colpo in arrivo', p['x'])

    def test_cognome_fuori_dizionario_a_inizio_frase(self):
        x = n.x_version('🚨 Clamoroso: Colpo in arrivo. Scamacca piace. Ufficiale: Zhegrova rinnova. Dell’Inter si parla.')
        self.assertEqual(x, '🚨 Clamoroso: Colpo in arrivo. #Scamacca piace. Ufficiale: #Zhegrova rinnova. '
                            'Dell’#Inter si parla.')

    def test_no_source(self):
        p = n.render('🆙 Kenan Yildiz rinnova.')
        self.assertNotIn('📲', p['x'])
        self.assertIn('<b>Kenan Yildiz</b>', p['tg'])

    def test_convert_mode_news(self):
        p = d.convert(TEXT, 'news')['post']
        self.assertEqual(p['raw']['mode'], 'news')
        self.assertEqual((p['limit'], p['over']), (280, False))


class FontiTest(unittest.TestCase):
    """Impostazioni › Fonti delle News: fonti aggiunte dalla mini app e nome completo dal cognome."""
    def setUp(self):
        self.rows = {}
        store = mock.patch('sent_store.load_sources', side_effect=lambda: dict(self.rows))
        save = mock.patch('sent_store.save_sources', side_effect=lambda r: self.rows.update(r) or [
            self.rows.pop(k) for k in list(self.rows) if k not in r])
        store.start(); save.start()
        self.addCleanup(mock.patch.stopall)

    def test_cognome_diventa_nome_completo(self):
        self.assertIn('<i>Gianluca Di Marzio</i>', n.render('🆙 Kalulu recuperato.\n\n📲 Di Marzio')['tg'])

    def test_fonte_aggiunta(self):
        n.save_source({'name': 'Mario Verdi', 'x': 'mverdi', 'kind': '📰'})
        self.assertEqual(self.rows['Mario Verdi'], {'x': '@mverdi', 'kind': '📰'})
        p = n.render('🆙 Kalulu recuperato.\n\n📲 Verdi')
        self.assertIn('<i>Mario Verdi</i>', p['tg'])
        self.assertTrue(p['x'].endswith('📲 @mverdi'), p['x'])
        n.save_source({'name': 'Mario Verdi', 'delete': True})
        self.assertNotIn('Mario Verdi', self.rows)

    def test_bandiera_della_fonte_estera(self):
        self.assertTrue(n.render('🆙 Kalulu.\n\n📲 Ornstein')['x'].endswith('📲 @David_Ornstein 🇬🇧'))
        self.assertTrue(n.render('🆙 Kalulu.\n\n📲 Ornstein 🇺🇸')['x'].endswith('📲 @David_Ornstein 🇺🇸'))
        n.save_source({'name': 'David Ornstein', 'x': 'David_Ornstein', 'flag': ''})   # tolta a mano
        self.assertTrue(n.render('🆙 Kalulu.\n\n📲 Ornstein')['x'].endswith('📲 @David_Ornstein'))
        with self.assertRaises(ValueError):
            n.save_source({'name': 'Mario Verdi', 'x': 'mverdi', 'flag': 'UK'})

    def test_fonte_di_base_cambiata_sostituisce_quella_vecchia(self):
        n.save_source({'name': 'TuttoSport', 'x': 'tuttosport', 'kind': '📰', 'old_name': 'Tuttosport'})
        self.assertNotIn('Tuttosport', n.sources())                       # solo maiuscole diverse
        (row,) = [r for r in n.sources_list() if r['x'] == '@tuttosport']
        self.assertEqual((row['name'], row['id'], row['base']), ('TuttoSport', n.SOURCES['Tuttosport'][0], True))
        self.rows['TuttoSport']['id'] = '5974087719603674267'
        self.assertIn('emoji-id="5974087719603674267"', n.render('🆙 Kalulu.\n\n📰 Tuttosport')['tg'])
        n.save_source({'name': 'Stampa Torino', 'x': 'LaStampa', 'kind': '📰', 'old_name': 'La Stampa'})
        self.assertNotIn('La Stampa', n.sources())                        # rinominata
        self.assertEqual(self.rows['Stampa Torino']['old'], 'La Stampa')
        n.save_source({'name': 'Stampa Torino', 'delete': True})
        self.assertIn('La Stampa', n.sources())                           # "Torna come prima"

    def test_username_non_valido_e_doppione(self):
        with self.assertRaises(ValueError):
            n.save_source({'name': 'Mario Verdi', 'x': 'non va bene'})
        with self.assertRaises(ValueError):
            n.save_source({'name': 'fabrizio romano', 'x': 'fr'})


class SendNewsTest(unittest.TestCase):
    def test_only_telegram(self):
        tg = mock.Mock()
        tg.copy_text.side_effect = [21]
        raw = d.convert(TEXT, 'news')['post']['raw']
        self.assertEqual(d.send(tg, {'raw': raw}), [21])
        (first,) = tg.copy_text.call_args_list                          # la versione X non va nel bot
        self.assertIn('<b>Newcastle</b>', first.args[0])

    def test_one_photo_with_text_under(self):
        tg = mock.Mock(caption_dropped=False)
        tg.photo.return_value = 30
        self.assertEqual(n.send(tg, TEXT, [b'\xff\xd8foto']), [30])
        self.assertIn('<b>Newcastle</b>', tg.photo.call_args.kwargs['caption'])
        tg.copy_text.assert_not_called()

    def test_album_and_long_text_apart(self):
        tg = mock.Mock(caption_dropped=True)                            # testo troppo lungo sotto le foto
        tg.album.return_value = [40, 41]
        tg.copy_text.return_value = 42
        self.assertEqual(n.send(tg, TEXT, [b'\xff\xd8a', b'\xff\xd8b']), [40, 41, 42])

    def test_source_field_with_dash_and_youtube(self):
        text = 'Il Newcastle vuole Kenan Yildiz.\n\n📲 Fabrizio Romano - YouTube'
        tg, x = n.telegram_version(text, sign=False), n.x_version(text)
        self.assertIn('<i>Fabrizio Romano - YouTube</i>', tg)
        self.assertTrue(x.endswith('📲 @FabrizioRomano - YouTube'), x)

    def test_long_source_with_emoji_is_still_a_source(self):
        text = 'Il Newcastle vuole Kenan Yildiz.\n\n📲 Fabrizio Romano - youtube.com/watch?v=abcdefghijk - Here We Go podcast'
        body, source = n.parse(text)
        self.assertEqual(body, 'Il Newcastle vuole Kenan Yildiz.')
        self.assertEqual(len(source['parts']), 3)



class TestateSenzaArticoloTest(unittest.TestCase):
    """Gazzetta dello Sport, Corriere dello Sport: l'articolo resta solo in La Stampa e La Maglia Bianconera."""
    def test_outlet_names(self):
        cases = {'📰 La Gazzetta dello Sport': '📰 Gazzetta dello Sport', 'secondo La Gazzetta': 'secondo Gazzetta',
                 'Il Corriere dello Sport': 'Corriere dello Sport', 'Il Corriere della Sera': 'Corriere della Sera',
                 'come scrive La Repubblica.': 'come scrive Repubblica.', 'Il Bianconero': 'ilBianconero',
                 'La Stampa': 'La Stampa', 'La Maglia Bianconera': 'La Maglia Bianconera',
                 'contro La Repubblica Ceca': 'contro La Repubblica Ceca', 'alla Gazzetta': 'alla Gazzetta',
                 'Lui: “Ho letto La Gazzetta”.': 'Lui: “Ho letto La Gazzetta”.'}       # tra virgolette niente
        for text, want in cases.items():
            self.assertEqual(d.outlet_names(text), want)

    def test_news_source_and_text(self):
        p = n.render(d._clean('🆙 Kalulu recuperato secondo La Gazzetta dello Sport.\n\n📰 Il Corriere dello Sport'))
        self.assertNotIn('La Gazzetta', p['tg'])
        self.assertIn('secondo <i>Gazzetta dello Sport</i>.', p['tg'])        # un nome solo, in corsivo
        self.assertIn('</tg-emoji> <i>Corriere dello Sport</i>', p['tg'])
        self.assertEqual(p['x'], '🆙 #Kalulu recuperato secondo @Gazzetta_it.\n\n📲 @CorSport')

    def test_convert_news(self):
        p = d.convert('🆙 Kalulu recuperato.\n\n📲 Giovanni Albanese - La Gazzetta dello Sport', 'news')['post']
        self.assertIn('Giovanni Albanese - Gazzetta dello Sport', p['tg'])
        self.assertNotIn('La Gazzetta', p['tg'] + p['raw']['tg'])


class GiornalistiNelTestoTest(unittest.TestCase):
    def test_cognome_o_giornalista_nel_testo_non_e_fonte(self):
        text = '👀 Nel mirino Palmisani e Romano. Lo dice Fabrizio Romano.\n\n📰 Tuttosport'
        x = n.x_version(text)
        self.assertNotIn('@FabrizioRomano', x)
        self.assertIn('#Palmisani e #Romano.', x)
        self.assertIn('<b>Romano</b>', n.telegram_version(text, sign=False))

    def test_emoji_iniziali_attaccate_e_uno_spazio(self):
        for text in ('👀 🇮🇹 Carnevali segue Udogie.', '👀🇮🇹Carnevali segue Udogie.', '👀  🇮🇹   Carnevali segue Udogie.'):
            self.assertTrue(n.x_version(text).startswith('👀🇮🇹 #Carnevali segue'), n.x_version(text))
            self.assertIn('</tg-emoji> <b>Carnevali</b>', n.telegram_version(text, sign=False))
            self.assertNotIn('</tg-emoji> <tg-emoji', n.telegram_version(text, sign=False))

    def test_firma_scritta_a_mano_tolta(self):
        text = '👀 Udogie nel mirino.\n\n📰 TuttoSport\n\n👉 @juventus_reborn'
        tg, x = n.telegram_version(text), n.x_version(text)
        self.assertEqual(tg.lower().count('@juventus_reborn'), 1)
        self.assertNotIn('juventus_reborn', x.lower())
        self.assertTrue(x.endswith('📲 @tuttosport'), x)

    def test_parole_comuni_maiuscole_non_in_grassetto(self):
        tg = n.telegram_version('✅ Venduti i diritti in Borsa. Collocati 7,53 milioni di diritti.', sign=False)
        self.assertNotIn('<b>Borsa</b>', tg)
        self.assertNotIn('<b>Collocati</b>', tg)


if __name__ == '__main__':
    unittest.main()
