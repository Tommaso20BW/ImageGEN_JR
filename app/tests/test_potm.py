import io
import unittest

from PIL import Image

from graphics import potm as P


def photo_and_cut(w=600, h=900):
    """Foto intera finta e scontornato della stessa misura."""
    photo = Image.new('RGBA', (w, h), (90, 140, 90, 255))
    cut = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    cut.paste((230, 190, 160, 255), (w // 3, h // 8, w * 2 // 3, h * 7 // 8))
    photo.alpha_composite(cut)
    return photo, cut


class MonthTest(unittest.TestCase):
    def test_months_in_season_order(self):
        self.assertEqual(P.clean_month(['settembre', 'Agosto', 'agosto']), 'AGOSTO/SETTEMBRE')
        self.assertEqual(P.clean_month('gennaio/dicembre'), 'DICEMBRE/GENNAIO')
        self.assertEqual(P.clean_month(''), '')
        self.assertEqual(P.clean_month('Fine stagione'), 'FINE STAGIONE')


class RenderTest(unittest.TestCase):
    def test_render_and_ghost(self):
        photo, cut = photo_and_cut()
        for kw in ({'person': cut, 'photo': photo}, {'person': cut}, {'ghost': True}):
            png = P.render(surname='Bremer', name='GLEISON', month='Agosto/Settembre', **kw)
            with Image.open(io.BytesIO(png)) as im:
                self.assertEqual(im.size, (P.W, P.H))

    def test_player_breaks_out_of_frame(self):
        photo, cut = photo_and_cut()
        lay, cl = P._photo_layers(photo, cut, (100, 200, 900, 1500))
        a = cl.getchannel('A').getbbox()
        self.assertLess(a[1], 200)              # esce sopra
        self.assertGreater(a[3], 1500)          # esce sotto

    def test_cut_body_stays_inside_frame_at_the_bottom(self):
        w, h = 600, 900
        green = (0, 255, 0, 255)                            # colore che nel resto della grafica non c'è
        full = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        full.paste(green, (w // 3, h // 8, w * 2 // 3, h * 7 // 8))
        self.assertTrue(P.whole_body(full))                 # piedi visibili
        low = full.crop((0, 0, w, h * 6 // 8))
        self.assertFalse(P.whole_body(low))                 # tagliato in fondo
        fy0, fy1 = round(P.FRAME[1] * P.H), round(P.FRAME[3] * P.H)

        def greens(png, box):
            with Image.open(io.BytesIO(png)) as im:
                px = im.convert('RGB').crop(box).getdata()
            return sum(1 for r, g, b in px if g > 200 and r < 80 and b < 80)

        for person, whole in ((full, True), (low, False)):
            png = P.render(surname='Bremer', month='Ottobre', person=person)
            self.assertGreater(greens(png, (0, 0, P.W, fy0)), 100)          # sopra esce sempre
            below = greens(png, (0, fy1 + 2, P.W, P.H))
            if whole:
                self.assertGreater(below, 100)              # esce sotto
            else:
                self.assertEqual(below, 0)                  # resta nel rettangolo

    def test_errors(self):
        with self.assertRaises(ValueError):
            P.render(surname='', month='Ottobre', ghost=True)
        with self.assertRaises(ValueError):
            P.render(surname='X', month='', ghost=True)
        with self.assertRaises(ValueError):
            P.render(surname='X', month='Ottobre')


class PayloadTest(unittest.TestCase):
    def test_payload(self):
        import webapp_payload
        env = {'v': 1, 'action': 'render', 'session': 's1', 'data': {
            'kind': 'potm', 'surname': 'bremer', 'name': 'GLEISON', 'months': ['SETTEMBRE', 'AGOSTO'],
            'photo_id': '0123456789abcdef'}}
        d = webapp_payload.parse_webapp_request(env, None, 0, 's1')['data']
        self.assertEqual((d['surname'], d['name'], d['month']), ('BREMER', 'Gleison', 'AGOSTO/SETTEMBRE'))
        env['data']['months'] = []
        with self.assertRaises(ValueError):
            webapp_payload.parse_webapp_request(env, None, 0, 's1')


if __name__ == '__main__':
    unittest.main()
