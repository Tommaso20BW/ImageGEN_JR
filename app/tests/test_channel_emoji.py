"""Impostazioni › Emoji del canale: una scelta per emoji vale ovunque; Aggiorna JR Pack; faccia nelle News."""
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _percorsi  # noqa: F401
from PIL import Image

import caption
import channel_emoji as ce
import notizie as n
import player_emoji
import team_emoji
import telegram


def _png(color):
    out = io.BytesIO()
    Image.new('RGBA', (64, 64), color).save(out, 'PNG')
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        items = [{'id': '111', 'emoji': '📰', 'index': 0}, {'id': '222', 'emoji': '📰', 'index': 1}]
        (self.tmp / 'team_emoji/packs').mkdir(parents=True)
        (self.tmp / 'team_emoji/packs.json').write_text(json.dumps(
            {team_emoji.OWN_PACK: {'name': 'JR Pack', 'cell': 64, 'cols': 12, 'file': 'packs/AroundJuventus.webp',
                                   'items': items}}), encoding='utf-8')
        (self.tmp / 'team_emoji/packs/AroundJuventus.webp').write_bytes(team_emoji.build_sprite([_png('red'), _png('blue')]))
        commit = mock.patch('team_settings._commit', return_value=(True, ''))
        self.commit = commit.start()
        self.addCleanup(mock.patch.stopall)


class ChannelEmojiTest(Base):
    def test_same_emoji_one_row_with_every_use(self):
        gazzetta = caption.PXI_SOURCES['gazzetta'][1].split('"')[1]
        (row,) = [r for r in ce.rows(self.tmp) if r['id'] == gazzetta]
        self.assertEqual(set(row['uses']), {'Probabili formazioni', 'Fonti delle News'})

    def test_changed_once_everywhere(self):
        base = caption.E_UP.split('"')[1]
        ce.save({'id': base, 'index': 1}, self.tmp)
        html = f'{caption.E_UP} Kalulu {caption.E_UP}'
        self.assertEqual(ce.apply(html, self.tmp).count('emoji-id="222"'), 2)
        album = json.dumps([{'caption': html}])                        # anche dentro il JSON dell'album
        self.assertIn('emoji-id=\\"222\\"', ce.apply(album, self.tmp))
        (row,) = [r for r in ce.rows(self.tmp) if r['id'] == base]
        self.assertEqual((row['current'], row['manual'], row['index']), ('222', True, 1))
        ce.save({'id': base, 'reset': True}, self.tmp)
        self.assertEqual(ce.apply(html, self.tmp), html)
        self.assertEqual(self.commit.call_count, 2)

    def test_telegram_sends_the_new_emoji(self):
        base = caption.E_UP.split('"')[1]
        with mock.patch.object(ce, 'apply', side_effect=lambda t, a=None: t.replace(base, '222')):
            sent = {}
            resp = mock.Mock(status_code=200, json=lambda: {'ok': True, 'result': {}})
            bot = telegram.Telegram('t', 1, session=mock.Mock(post=lambda url, data=None, **k: sent.update(data) or resp))
            bot.call('sendMessage', {'text': caption.E_UP + ' ciao', 'chat_id': 1})
        self.assertIn('emoji-id="222"', sent['text'])


class PackRefreshTest(Base):
    def test_refresh_only_when_pack_changed(self):
        same = {'stickers': [{'custom_emoji_id': '111', 'emoji': '📰', 'file_id': 'a'},
                             {'custom_emoji_id': '222', 'emoji': '📰', 'file_id': 'b'}]}
        self.assertFalse(team_emoji.refresh_pack(self.tmp, same, lambda f: _png('red'))['changed'])
        more = {'stickers': same['stickers'] + [{'custom_emoji_id': '333', 'emoji': '📲', 'file_id': 'c'}]}
        out = team_emoji.refresh_pack(self.tmp, more, lambda f: _png('green'))
        self.assertEqual((out['changed'], out['count'], out['before']), (True, 3, 2))
        self.assertEqual(sorted(out['files']), ['team_emoji/packs.json', 'team_emoji/packs/AroundJuventus.webp'])
        ids = [e['id'] for e in team_emoji.packs_info(self.tmp)[team_emoji.OWN_PACK]['items']]
        self.assertEqual(ids, ['111', '222', '333'])

    def test_button_saves_in_assets_repo(self):
        tg = mock.Mock()
        tg.call.return_value = {'stickers': [{'custom_emoji_id': '999', 'emoji': '📲', 'file_id': 'z'}]}
        tg.download.return_value = _png('red')
        out = team_emoji.refresh_own_pack(tg, self.tmp, env={})
        self.assertEqual((out['changed'], out['count'], out['remote']), (True, 1, True))
        self.assertIn('team_emoji/packs.json', self.commit.call_args.args[0])


class FacciaNelleNewsTest(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(player_emoji, 'manual_rows', return_value={})
        p.start()
        self.addCleanup(p.stop)

    def test_flag_becomes_the_face_of_the_only_player(self):
        face = player_emoji.DEFAULTS['yildiz'][1]
        self.assertIn(f'emoji-id="{face}">🇹🇷', n.telegram_version('🇹🇷 Yildiz rinnova con la Juventus.', sign=False))

    def test_two_players_or_other_flag_keep_the_flag(self):
        face = player_emoji.DEFAULTS['yildiz'][1]
        self.assertNotIn(face, n.telegram_version('🇹🇷 Yildiz e Celik convocati.', sign=False))
        self.assertNotIn(face, n.telegram_version('🇮🇹 Yildiz rinnova.', sign=False))
        self.assertTrue(n.x_version('🇹🇷 Yildiz rinnova.').startswith('🇹🇷'))


if __name__ == '__main__':
    unittest.main()
