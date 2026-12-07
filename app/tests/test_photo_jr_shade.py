"""Post JR: ombra dell'angolo dietro al logo (regolatore Ombra della Mini App)."""
import unittest

import _percorsi  # noqa: F401

from graphics import photo_jr as P


class ShadeTest(unittest.TestCase):
    def test_valori(self):
        self.assertEqual(P.clean_shade(None), 0.0)
        self.assertEqual(P.clean_shade('x'), 0.0)
        self.assertEqual(P.clean_shade(1.7), 1.0)
        self.assertEqual(P.clean_shade(-1), 0.0)
        self.assertEqual(P.clean_shade(0.456), 0.46)
        self.assertEqual(P.clean_shade(float('nan')), 0.0)

    def test_html(self):
        self.assertEqual(P._shade(0), '')
        css = P.shade_css(1)
        self.assertIn('at 100% 0%', css)
        self.assertIn(f'rgba(0,0,0,{P.SHADE_MAX:.3f}) 0%', css)
        self.assertIn('rgba(0,0,0,0.000) 100%', css)
        html = P.build_html(color='white', style='blur', shade=.5)
        self.assertLess(html.index('radial-gradient'), html.rindex('<img'))      # sotto il logo

    def test_payload(self):
        import webapp_payload
        env = {'v': 1, 'action': 'render', 'session': 's1', 'data': {
            'kind': 'jr', 'color': 'white', 'photo_id': '0123456789abcdef', 'frame': {}}}
        self.assertNotIn('shade', webapp_payload.parse_webapp_request(env, None, 0, 's1')['data'])
        env['data']['shade'] = .4
        self.assertEqual(webapp_payload.parse_webapp_request(env, None, 0, 's1')['data']['shade'], .4)


if __name__ == '__main__':
    unittest.main()
