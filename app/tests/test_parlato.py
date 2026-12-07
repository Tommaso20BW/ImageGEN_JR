import io
import unittest

from PIL import Image

from graphics import parlato


def _jpeg(color, size=(900, 1200)):
    out = io.BytesIO()
    Image.new('RGB', size, color).save(out, 'JPEG')
    return out.getvalue()


class ParlatoTest(unittest.TestCase):
    def test_logo_color_follows_the_corner(self):
        self.assertEqual(parlato.logo_color(_jpeg((20, 20, 20))), 'white')
        self.assertEqual(parlato.logo_color(_jpeg((235, 235, 235))), 'black')

    def test_text_is_required_and_limited(self):
        with self.assertRaises(ValueError):
            parlato.clean_text('   ')
        with self.assertRaises(ValueError):
            parlato.clean_text('a' * (parlato.MAX_TEXT + 1))
        self.assertEqual(parlato.clean_text(' Bella   partita. '), 'Bella partita.')

    def test_big_quotes_are_cut_on_the_band(self):
        svg = parlato.big_quotes()
        self.assertEqual(svg.count('<path'), 4)
        ys = [float(v.split(',')[1]) for v in svg.replace('Q', ' ').replace('M', ' ').replace('L', ' ').split()
              if ',' in v]
        self.assertGreaterEqual(min(ys), parlato.BAND - 0.5)             # niente sopra la riga del taglio

    def test_html_escapes_text(self):
        html = parlato.build_html(photo=_jpeg((20, 20, 20)), text='<b>Ciao</b>', source='Yildiz & co')
        self.assertIn('&lt;b&gt;Ciao&lt;/b&gt;', html)
        self.assertIn('Yildiz &amp; co', html)


if __name__ == '__main__':
    unittest.main()
