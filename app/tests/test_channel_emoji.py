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
                                   'items': items},
             'RestrictedEmoji': {'name': 'RestrictedEmoji', 'cell': 64, 'cols': 12, 'file': 'packs/RestrictedEmoji.webp',
                                 'items': [{'id': '777', 'emoji': '🔥', 'index': 0}]}}), encoding='utf-8')
        (self.tmp / 'team_emoji/packs/AroundJuventus.webp').write_bytes(team_emoji.build_sprite([_png('red'), _png('blue')]))
        (self.tmp / 'team_emoji/packs/RestrictedEmoji.webp').write_bytes(team_emoji.build_sprite([_png('green')]))
        commit = mock.patch('team_settings._commit', return_value=(True, ''))
        self.commit = commit.start()
        self.addCleanup(mock.patch.stopall)


class ChannelEmojiTest(Base):
    def test_sources_stay_in_their_page(self):
        gazzetta = caption.PXI_SOURCES['gazzetta'][1].split('"')[1]
        rows = ce.rows(self.tmp)
        self.assertFalse([r for r in rows if gazzetta in r['ids']])
        self.assertEqual(rows[0]['section'], 'Competizioni')
        self.assertEqual(len({r['id'] for r in rows}), len(rows))          # ogni emoji una volta sola

    def test_one_flag_row_per_country_saved_on_every_id(self):
        (row,) = [r for r in ce.rows(self.tmp) if r['section'] == 'Bandiere' and r['label'] == 'Germania']
        self.assertEqual(row['ids'], [caption.FLAGS['DE']])
        ce.save({'ids': row['ids'] + ['123'], 'pack': 'RestrictedEmoji', 'index': 0}, self.tmp)
        self.assertEqual(set(ce.mapping(self.tmp).values()), {'777'})
        self.assertEqual(len(ce.mapping(self.tmp)), 2)
        (row,) = [r for r in ce.rows(self.tmp) if r['label'] == 'Germania']
        self.assertEqual((row['current'], row['pack'], row['manual']), ('777', 'RestrictedEmoji', True))
        ce.save({'ids': row['ids'], 'pack': 'RestrictedEmoji', 'index': 0}, self.tmp)   # uguale: nessun commit
        self.assertEqual(self.commit.call_count, 1)
        with self.assertRaises(ValueError):
            ce.save({'id': row['id'], 'pack': 'ItalianFootballEmoji', 'index': 0}, self.tmp)

    def test_base_source_emoji_goes_everywhere(self):
        sky = n.SOURCES['Sky Sport'][0]
        with mock.patch('sent_store.save_sources'), mock.patch.object(n, '_custom_sources', return_value={}):
            n.save_source({'name': 'Sky Sport', 'x': 'SkySport', 'kind': '📰', 'old_name': 'Sky Sport',
                           'pack': 'RestrictedEmoji', 'index': 0}, self.tmp)
        self.assertIn('emoji-id="777"', ce.apply(caption.PXI_SOURCES['sky'][1], self.tmp))   # anche nelle Probabili
        self.assertEqual(ce.mapping(self.tmp), {sky: '777'})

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
        self.assertEqual((out['changed'], out['remote']), (True, True))
        self.assertEqual([(p['pack'], p['count']) for p in out['packs']],
                         [(team_emoji.OWN_PACK, 1), ('RestrictedEmoji', 1)])
        self.assertEqual(self.commit.call_count, 1)                        # un commit per tutti e due
        self.assertIn('team_emoji/packs/RestrictedEmoji.webp', self.commit.call_args.args[0])
        detail = team_emoji.team_detail({'name': 'Juventus'}, self.tmp)
        self.assertNotIn('RestrictedEmoji', [p['pack'] for p in detail['packs']])

    def test_animations_from_telegram_then_cache(self):
        import gzip
        import emoji_preview
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        tg = mock.Mock()
        tg.call.return_value = [{'custom_emoji_id': '5', 'is_animated': True, 'file_id': 'a'},
                                {'custom_emoji_id': '6', 'is_video': True, 'file_id': 'b'},
                                {'custom_emoji_id': '7', 'file_id': 'c'}]
        tg.download.side_effect = lambda f, limit=None: gzip.compress(b'{"v":"5"}') if f == 'a' else b'webm'
        with mock.patch.object(emoji_preview, 'CACHE', tmp):
            out = emoji_preview.animations(['5', '6', '7'], tg)
            self.assertEqual(out['5'], {'t': 'lottie', 'd': '{"v":"5"}'})
            self.assertTrue(out['6']['d'].startswith('data:video/webm;base64,'))
            self.assertNotIn('7', out)
            self.assertEqual(emoji_preview.animations(['5', '6', '7'], None).keys(), {'5', '6'})


class FacciaNelleNewsTest(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(player_emoji, 'manual_rows', return_value={})
        p.start()
        self.addCleanup(p.stop)

    def test_flag_becomes_the_face_of_the_only_player(self):
        face = player_emoji.DEFAULTS['yildiz'][1]
        self.assertIn(f'emoji-id="{face}">🇹🇷', n.telegram_version('🇹🇷 Yildiz rinnova con la Juventus.', sign=False))

    def test_flags_and_emoji_never_random_player_faces(self):
        faces = team_emoji.player_faces()
        for fb, eid in n._emoji_table().items():
            self.assertNotIn(str(eid), faces, fb)
        self.assertNotIn(player_emoji.DEFAULTS['bremer'][1], n.telegram_version('🇧🇷 Bremer e Kalulu convocati.', sign=False))

    def test_rename_to_other_name_of_same_source(self):
        with mock.patch('sent_store.save_sources'), mock.patch.object(n, '_custom_sources', return_value={}):
            n.save_source({'name': 'CM•COM', 'x': 'cmdotcom', 'kind': '📰', 'old_name': 'Calciomercato.com'})
            with self.assertRaises(ValueError):
                n.save_source({'name': 'Sky sport', 'x': 'altro', 'kind': '📰'})

    def test_rename_with_new_emoji_of_source_without_base_emoji(self):
        item = {'id': '5000000000000000001', 'emoji': '🟩', 'index': 7}
        with mock.patch('sent_store.save_sources') as saved, mock.patch.object(n, '_custom_sources', return_value={}),                 mock.patch.object(team_emoji, 'channel_item', return_value=item),                 mock.patch('channel_emoji.save', side_effect=AssertionError('non deve passare da Emoji del canale')):
            n.save_source({'name': 'CM•COM', 'x': 'cmdotcom', 'kind': '📰', 'old_name': 'Calciomercato.com',
                           'pack': 'RestrictedEmoji', 'index': 7})
        row = saved.call_args[0][0]['CM•COM']
        self.assertEqual((row['id'], row['old']), (item['id'], 'Calciomercato.com'))

    def test_classic_emoji_same_size_as_custom(self):
        import base64, io
        from PIL import Image
        assets = team_emoji._assets()
        info = team_emoji.packs_info(assets)
        items = (info.get('RestrictedEmoji') or {}).get('items') or []
        if not items:
            self.skipTest('pack non letto')
        uri = team_emoji._thumb(assets, info, 'RestrictedEmoji', items[0]['index'])
        image = Image.open(io.BytesIO(base64.b64decode(uri.split(',')[1]))).convert('RGBA')
        x0, y0, x1, y1 = image.getchannel('A').getbbox()
        self.assertGreater(x1 - x0, 58)
        self.assertEqual(team_emoji.pack_zoom([items[0]['id']]), {items[0]['id']: 1.28})
        self.assertEqual({p['pack']: p['name'] for p in team_emoji.channel_packs(assets)}.get('RestrictedEmoji'),
                         'Emoji classiche')

    def test_two_players_or_other_flag_keep_the_flag(self):
        face = player_emoji.DEFAULTS['yildiz'][1]
        self.assertNotIn(face, n.telegram_version('🇹🇷 Yildiz e Celik convocati.', sign=False))
        self.assertNotIn(face, n.telegram_version('🇮🇹 Yildiz rinnova.', sign=False))
        self.assertTrue(n.x_version('🇹🇷 Yildiz rinnova.').startswith('🇹🇷'))


if __name__ == '__main__':
    unittest.main()
