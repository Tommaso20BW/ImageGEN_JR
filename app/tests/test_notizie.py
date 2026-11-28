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

    def test_flag_second_and_surname_source(self):
        p = n.render('🇬🇧⚠️ Bruno Fernandes resta al Manchester United.\n\nOrnstein')
        self.assertTrue(p['x'].startswith('⚠️🇬🇧 #BrunoFernandes resta al'))
        self.assertTrue(p['x'].endswith('📲 @David_Ornstein'))
        self.assertNotIn('#Ornstein', p['x'])
        self.assertIn('<i>Ornstein</i>', p['tg'])

    def test_no_source(self):
        p = n.render('🆙 Kenan Yildiz rinnova.')
        self.assertNotIn('📲', p['x'])
        self.assertIn('<b>Kenan Yildiz</b>', p['tg'])

    def test_convert_mode_news(self):
        p = d.convert(TEXT, 'news')['post']
        self.assertEqual(p['raw']['mode'], 'news')
        self.assertIsNone(p['limit'])


class SendNewsTest(unittest.TestCase):
    def test_telegram_then_x_as_reply(self):
        tg = mock.Mock()
        tg.copy_text.side_effect = [21, 22]
        raw = d.convert(TEXT, 'news')['post']['raw']
        self.assertEqual(d.send(tg, {'raw': raw}), [21, 22])
        first, second = tg.copy_text.call_args_list
        self.assertIn('<b>Newcastle</b>', first.args[0])
        self.assertIn('#ComoJuve', second.args[0])
        self.assertEqual(second.kwargs['reply_to'], 21)


if __name__ == '__main__':
    unittest.main()
