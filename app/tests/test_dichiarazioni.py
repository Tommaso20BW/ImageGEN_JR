"""Dichiarazioni: testo già scritto -> versione Telegram (come il canale) e versione X (come il profilo)."""
import unittest
from unittest import mock

import _percorsi  # noqa: F401

import dichiarazioni as d

TEXT = '''COMPLETO

🗣️ Luciano Spalletti a Sky Sport dopo #JuveOmonia

PARTITA – “Cambiaso ha rimesso a posto le cose con un grande gol”.

EKHATOR – “Ha disputato una buona partita. Merita i complimenti”.

280

🇮🇹🗣️ Spalletti a Sky Sport dopo #JuveOmonia: “Cambiaso ha rimesso a posto le cose. Ekhator merita i complimenti”.'''


class BlocchiTest(unittest.TestCase):
    def test_labels_split_blocks(self):
        parts = d.blocks(TEXT)
        self.assertEqual([label for label, _ in parts], ['COMPLETO', '280'])
        self.assertTrue(parts[0][1].startswith('🗣️ Luciano Spalletti'))
        self.assertEqual(d.blocks('🗣️ Gatti: “Bene”.'), [('', '🗣️ Gatti: “Bene”.')])

    def test_complete_on_telegram_280_on_x(self):
        p = d.convert(TEXT)['post']
        self.assertEqual((p['tg_label'], p['x_label'], p['limit']), ('COMPLETO', '280', 280))
        tg = p['tg']
        self.assertIn('5382013970905309819', tg)                       # 🎙 del canale (versione completa)
        self.assertIn('</tg-emoji> <b>Luciano Spalletti</b> a <i>Sky Sport</i> post #JuveOmonia:\n', tg)   # ":" aggiunti
        # parlato in corsivo col punto, nomi nelle virgolette normali
        self.assertIn('<b>PARTITA</b> – <i>“Cambiaso ha rimesso a posto le cose con un grande gol”.</i>\n', tg)
        self.assertNotIn('Ekhator merita', tg)                          # il 280 non va su Telegram
        self.assertTrue(tg.endswith('@Juventus_Reborn'))
        self.assertEqual(p['x'], '👨🏻‍🦲🗣️ Luciano #Spalletti a @SkySport post #JuveOmonia: '
                                 '“Cambiaso ha rimesso a posto le cose. Ekhator merita i complimenti”.')
        self.assertEqual((p['x_len'], p['over']), (d.x_length(p['x']), False))

    def test_mediaset_da_solo_e_testata(self):
        p = d.convert('🗣 Juan Cabal a Mediaset pre #JuveSassuolo: “Dobbiamo vincere”.')['post']
        self.assertIn(' a <i>Mediaset</i> pre ', p['tg'])
        self.assertIn(' a @SportMediaset pre ', p['x'])
        self.assertIn('<b>Juan Cabal</b>', p['tg'])
        self.assertIn('🗣 Juan #Cabal a', p['x'])                      # niente secondo nome (David)

    def test_single_block_on_both(self):
        p = d.convert(TEXT.split('280\n\n')[1])['post']
        self.assertIn('<b>Luciano Spalletti</b> a <i>Sky Sport</i> post #JuveOmonia: <i>“Cambiaso', p['tg'])
        self.assertIn('complimenti”.</i>\n\n', p['tg'])
        self.assertTrue(p['x'].startswith('👨🏻‍🦲🗣️ Luciano #Spalletti a @SkySport'))
        self.assertEqual(p['limit'], 280)                              # senza etichetta: il limite di X
        only_full = d.convert(TEXT.split('\n\n280')[0])['post']        # solo COMPLETO: solo Telegram
        self.assertIn('<b>PARTITA</b>', only_full['tg'])
        self.assertEqual((only_full['x'], only_full['raw']['x']), ('', ''))
        long_bare = d.convert(TEXT.split('\n\n280')[0].replace('COMPLETO\n\n', '') + ' ' + 'parola ' * 40)['post']
        self.assertEqual(long_bare['x'], '')                           # senza etichetta ma lungo: è un completo

    def test_two_versions_without_labels(self):
        bare = TEXT.replace('COMPLETO\n\n', '').replace('280\n\n', '')
        for text in (bare, '\n\n'.join(bare.rsplit('\n\n', 1)[::-1])):
            p = d.convert(text)['post']
            self.assertIn('<b>PARTITA</b>', p['tg'])
            self.assertNotIn('Ekhator merita', p['tg'])
            self.assertTrue(p['x'].startswith('👨🏻‍🦲🗣️ Luciano #Spalletti'))
        self.assertEqual(len(d.blocks(TEXT.split('\n\n280')[0].replace('COMPLETO\n\n', ''))), 1)

    def test_over_limit_and_outlets_only_outside_quotes(self):
        p = d.convert('280\n\n⚪🗣️ Kenan Yildiz a DAZN: “Guardo Sky Sport. ' + 'parola ' * 40 + '”.')['post']
        self.assertTrue(p['over'])
        self.assertTrue(p['x'].startswith('🇹🇷🗣️ Kenan #Yildiz a @DAZN_IT: “Guardo Sky Sport.'))

    def test_full_name_and_pre_post(self):
        x = lambda t: d.convert(t)['post']['x']     # noqa: E731
        self.assertEqual(x('🗣 Kolo Muani prima di #ComoJuve: “Dopo #ComoJuve vediamo”.'),
                         '🇫🇷🗣 Randal #KoloMuani pre #ComoJuve: “Dopo #ComoJuve vediamo”.')   # dentro le virgolette nulla
        self.assertEqual(x('🗣 Carnevali dopo la partita #JuveOmonia: “Ok”.'), '🇮🇹🗣 Giovanni #Carnevali post #JuveOmonia: “Ok”.')
        self.assertEqual(x('🗣 Gatti dopo l’allenamento: “Ok”.'), '🇮🇹🗣 Federico #Gatti dopo l’allenamento: “Ok”.')  # senza partita
        self.assertEqual(x('🗣 Mario Rossi: “Ok”.'), '🗣 Mario #Rossi: “Ok”.')            # sconosciuto: com'è

    def test_x_length(self):
        self.assertEqual(d.x_length('abc'), 3)
        self.assertEqual(d.x_length('⚪ ok'), 5)
        self.assertEqual(d.x_length('🇨🇮🗣️'), 4)
        self.assertEqual(d.x_length('“è”'), 3)

    def test_empty(self):
        with self.assertRaises(ValueError):
            d.convert('  ')


class SendTest(unittest.TestCase):
    def test_only_telegram(self):
        tg = mock.Mock()
        tg.copy_text.side_effect = [11]
        raw = d.convert(TEXT)['post']['raw']
        self.assertEqual(d.send(tg, {'raw': raw}), [11])
        (first,) = tg.copy_text.call_args_list                          # il 280 per X non va nel bot
        self.assertIn('<b>PARTITA</b>', first.args[0])                 # Telegram: il completo
        self.assertNotIn('reply_to', first.kwargs)

    def test_only_full_goes_only_to_telegram(self):
        tg = mock.Mock()
        tg.copy_text.side_effect = [31]
        raw = d.convert(TEXT.split('\n\n280')[0])['post']['raw']
        self.assertEqual(d.send(tg, {'raw': raw}), [31])
        self.assertEqual(tg.copy_text.call_count, 1)



class TestateSenzaArticoloTest(unittest.TestCase):
    def test_outlet_without_article(self):
        p = d.convert('🇮🇹🗣️ Spalletti a La Gazzetta dello Sport: “Bene La Gazzetta”.')['post']
        self.assertIn('a <i>Gazzetta dello Sport</i>:', p['tg'])
        self.assertIn('“Bene La Gazzetta”', p['tg'])                    # dentro le virgolette non si tocca
        self.assertIn('a @Gazzetta_it:', p['x'])



class ComeIlCanaleTest(unittest.TestCase):
    """Come i post veri del canale: faccia di chi parla, 🎙 in conferenza, titoli in grassetto."""

    def test_face_instead_of_flag_and_mic_in_press_conference(self):
        tg = d.convert('🇮🇹🗣️ Spalletti in conferenza stampa prima di #JuveSassuolo:\n\n'
                       'INFORTUNATI: “Abbiamo recuperato Nico”.\n\nKOLO MUANI – “Ci ho parlato”.')['post']['tg']
        self.assertTrue(tg.startswith('<tg-emoji emoji-id="5785405760431207322">👨‍🦲</tg-emoji>'
                                      '<tg-emoji emoji-id="5382013970905309819">🎙</tg-emoji> <b>Luciano Spalletti</b>'), tg)
        self.assertIn('<b>INFORTUNATI</b>: <i>“Abbiamo recuperato Nico”.</i>', tg)
        self.assertIn('<b>KOLO MUANI</b> – <i>“Ci ho parlato”.</i>', tg)

    def test_interview_keeps_speech_and_player_face(self):
        tg = d.convert('🇧🇷🗣️ Bremer a DAZN post #ComoJuve: “Siamo tutti responsabili”.')['post']['tg']
        self.assertTrue(tg.startswith('<tg-emoji emoji-id="5789828275370992311">🇧🇷</tg-emoji>'
                                      '<tg-emoji emoji-id="5370765563226236970">'), tg)

    def test_manager_face_added_in_front(self):
        tg = d.convert('🗣️ Carnevali al Sole 24 Ore: “La Juventus è l’unico club”.')['post']['tg']
        self.assertTrue(tg.startswith('<tg-emoji emoji-id="5940305400933917185">'), tg)

    def test_complete_version_with_titles_alone(self):
        p = d.convert('COMPLETO\n\n🇮🇹🗣️ Spalletti a Sky Sport:\n\nINFORTUNATI\n“Recuperati”.\n\n'
                      '280\n\n🇮🇹🗣️ Spalletti a Sky Sport: “Recuperati”.')['post']
        self.assertEqual((p['tg_label'], p['x_label']), ('COMPLETO', '280'))
        self.assertIn('5382013970905309819', p['tg'])                     # completo: 🎙
        self.assertIn('<b>INFORTUNATI</b>\n<i>“Recuperati”.</i>', p['tg'])
        self.assertTrue(p['x'].startswith('👨🏻‍🦲🗣️'))                         # su X: Spalletti pelato, 🗣 com'è scritto


    def test_x_lead_emoji(self):
        x = lambda t: d.convert(t)['post']['x']                             # noqa: E731
        self.assertTrue(x('🇮🇹🗣️ Spalletti a DAZN: “Bene”.').startswith('👨🏻‍🦲🗣️ Luciano #Spalletti'))
        self.assertTrue(x('🗣️ Bremer a DAZN: “Bene”.').startswith('🇧🇷🗣️ Gleison #Bremer'))
        self.assertTrue(x('🤵‍♂️🗣️ Carnevali a Sky Sport: “Bene”.').startswith('🇮🇹🗣️ Giovanni #Carnevali'))
        self.assertTrue(x('🇦🇷🗣️ Carlos Tevez a TyC: “Bene”.').startswith('🇦🇷🗣️ Carlos'))

    def test_graphic_text(self):
        g = lambda t: d.convert(t)['post']['graphic']                       # noqa: E731
        wolt = g('🇩🇪🗣️ Nick Woltemade a Sky Sport post #JuveUdinese: “Bella partita. Il ginocchio? '
                 'Tutto a posto”.\n👉 @Juventus_Reborn')
        self.assertEqual({k: wolt[k] for k in ('text', 'source')},
                         {'text': 'Bella partita. Il ginocchio? Tutto a posto.',
                          'source': 'Nick Woltemade a Sky Sport dopo Juve-Udinese'})
        ig = wolt['ig'].split('\n\n')                                        # descrizione del post IG: corta
        self.assertEqual(ig[0], '🇩🇪🗣️ Le parole di Nick Woltemade a Sky Sport dopo Juve-Udinese')
        self.assertTrue(ig[1].startswith('👉 @juventus_reborn |'))
        self.assertEqual(ig[2], '#juve #juventus #woltemade #juveudinese')
        self.assertEqual(len(ig), 3)
        other = g('🗣️ Comolli alla Gazzetta dello Sport: “Il progetto è chiaro”.')['ig'].split('\n\n')
        self.assertTrue(other[0].endswith('Le parole di Damien Comolli alla Gazzetta dello Sport'))
        self.assertEqual(other[2], '#juve #juventus #comolli')               # niente partita: niente hashtag
        self.assertTrue(g('🗣️ Spalletti: “Siamo pronti”.')['ig'].startswith('👨🏻‍🦲'))  # pelato rosa, come su X
        self.assertEqual(g('🗣️ Yildiz a DAZN: “Sono felice”, poi ha aggiunto: “Voglio vincere tutto”.')['text'],
                         'Sono felice. Voglio vincere tutto.')                 # più pezzi: uniti
        self.assertEqual(g('🇮🇹🗣️ Spalletti in conferenza stampa pre #JuveOmonia:\nPARTITA – “Serve una grande '
                           'partita”.')['source'], 'Luciano Spalletti in conferenza stampa prima di Juve-Omonia')
        long = 'COMPLETO\n🗣️ Spalletti a Sky Sport: “' + 'Frase lunga di prova. ' * 40 + '”.\n280\n' \
               '🗣️ Spalletti a Sky Sport: “Frase corta”.'
        self.assertEqual(g(long)['text'], 'Frase corta.')                    # il completo non entra: il 280
        cut = g('🗣️ Spalletti a Sky Sport: “' + 'Frase lunga di prova. ' * 40 + '”.')['text']
        self.assertLessEqual(len(cut), d.GRAPHIC_MAX)                        # senza 280: le frasi che ci stanno
        self.assertTrue(cut.endswith('prova.'))


if __name__ == '__main__':
    unittest.main()
