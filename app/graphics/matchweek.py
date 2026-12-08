"""MATCHWEEK: le partite della prossima giornata di Serie A (da mandare il venerdì).

Stessa pagina della classifica (intestazione, sfondo, font e logo JR): al posto della tabella le
partite divise per giorno (data/classifica/matchweek.html). 3:4 1920x2560 o storia IG 1920x3413.
"""
import json
import re
from pathlib import Path

from graphics import classifica as cl
from graphics import risultati
from graphics.common import render_html

_last = {}      # 'SA' -> ultima giornata letta (per la didascalia)
FRAGMENT = Path(__file__).resolve().parent.parent / 'data' / 'classifica' / 'matchweek.html'

READY = '''<script>
window.__ready = new Promise(r => setTimeout(r, 0))
  .then(() => Promise.all([...document.images].map(i => i.decode().catch(() => {}))))
  .then(() => {
    const broken = [...document.querySelectorAll('.t-logo img')].filter(i => !i.naturalWidth).length;
    const rows = document.querySelectorAll('#tableArea .r').length;
    if (broken || !rows) throw new Error(`Matchweek incompleta: ${rows} partite, ${broken} loghi mancanti`);
  });
</script>'''

# Storia: più spazio in altezza, stemmi e nomi un po' più grandi.
STORY_CSS = cl.STORY_CSS + '''
html.story .t-logo img{width:50px;height:50px;}
html.story .dv{padding-top:18px;}
'''


def render(story=False):
    import matchweek_data
    data = matchweek_data.fetch()
    png = render_data(data, story)
    _last['SA'] = data
    return png


def render_data(data, story=False):
    data = json.loads(json.dumps(data))
    risultati._embed_logos(data)
    html = build_html(data)
    if story:
        html = cl.story_html(html, STORY_CSS)
    try:
        png = render_html(html, page=cl.STORY_PAGE if story else cl.PAGE)
    except Exception as exc:  # noqa: BLE001 - errore della pagina -> messaggio leggibile
        if 'Matchweek incompleta' in str(exc):
            raise ValueError('Matchweek incompleta: alcuni loghi non si vedono. Riprova tra poco.') from exc
        raise
    return cl._texture(png, cl.TEXTURES['SA'], story)


def build_html(data):
    html = cl.TEMPLATE.read_text(encoding='utf-8')
    # Via lo script della classifica (l'ultimo <script> della pagina): lo sostituisce quello della matchweek.
    i = html.rindex('<script>')
    j = html.index('</script>', i) + len('</script>')
    fragment = FRAGMENT.read_text(encoding='utf-8')
    style = re.search(r'<style>.*?</style>', fragment, re.S).group(0)
    script = re.search(r'<script>.*?</script>', fragment, re.S).group(0)
    payload = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    html = html[:i] + f'<script>window.__MATCHWEEK__ = {payload};</script>\n' + script + html[j:]
    html = html.replace('</head>', style + '\n</head>', 1)
    for name in cl.IMAGES:
        html = html.replace(name, cl._data_uri(cl.images_dir() / name))
    match = re.search(r'href="(https://fonts\.googleapis\.com/css2[^"]+)"', html)
    html = re.sub(r'<link[^>]+fonts\.(?:googleapis|gstatic)[^>]*>', '', html)
    fonts = cl._font_css(match.group(1)) if match else ''
    if fonts:
        html = html.replace('<head>', f'<head>\n<style>\n{fonts}\n</style>', 1)
    return html.replace('</body>', READY + '\n</body>', 1)
