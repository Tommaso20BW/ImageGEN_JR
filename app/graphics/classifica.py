"""CLASSIFICA: Serie A, Champions, Europa e Conference League (dal vecchio bot Classifica_JR).

La pagina è la stessa del vecchio bot (data/classifica/template.html, 900x1200): qui
si incorporano dati, loghi, immagini e font, così il browser non scarica niente
durante lo scatto. Uscita 1920x2560 con la texture sopra, come prima.

Le immagini (sfondi, loghi delle coppe, texture, loghi Juventus e Roma) stanno nella
repo asset, in canva/classifica/.
"""
import log
import base64
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import requests
from PIL import Image

from graphics.common import asset_dir, render_html

TEMPLATE = Path(__file__).resolve().parent.parent / 'data' / 'classifica' / 'template.html'
PAGE = (900, 1200)
# Storia IG: pagina 900x1600 (uscita 1920x3413). Intestazione sotto la zona alta di Instagram
# (~160 px), legenda sopra il logo JR (in basso come nelle Storie IG); le righe si allungano e il testo cresce.
STORY_PAGE = (900, 1600)
STORY_PAD_TOP, STORY_PAD_BOTTOM = 160, 240
# Sfondi UEFA 9:16 fatti con Meta AI (canva/story/cl_<coppa>.jpg).
STORY_BG = {'UCL': ('cl_ucl', '#050f61'), 'UEL': ('cl_uel', '#ff6900'), 'UECL': ('cl_uecl', '#00c91a')}


def story_backgrounds(prefix):
    """CSS degli sfondi UEFA per la storia (body.<prefix>UCL ...), se gli sfondi 9:16 ci sono."""
    from graphics.common import story_file
    css = []
    for comp, (name, color) in STORY_BG.items():
        path = story_file(name)
        if path:
            css.append(f'html.story body.{prefix}{comp}{{background:{color} url("{_data_uri(path, "image/jpeg")}") '
                       f'center / cover no-repeat;}}')
    return '\n'.join(css)


def story_html(html, css):
    """Pagina in versione storia: classe "story" su <html> e regole in più."""
    html = html.replace('<html lang="it">', '<html lang="it" class="story">', 1)
    return html.replace('</head>', f'<style>\n{css}\n</style>\n</head>', 1)


STORY_CSS = f'''html.story,html.story body{{height:{STORY_PAGE[1]}px;}}
html.story{{font-size:17.5px;}}
html.story body{{box-sizing:border-box;padding-bottom:{STORY_PAD_BOTTOM}px;}}
html.story .header{{height:calc(var(--head-h) + {STORY_PAD_TOP}px);padding-top:{STORY_PAD_TOP + 13}px;}}
html.story body.comp-SA{{padding-bottom:0;}}
html.story body.comp-SA .legend{{height:calc(var(--leg-h) + {STORY_PAD_BOTTOM}px);padding-bottom:{STORY_PAD_BOTTOM}px;}}
html.story body.comp-SA{{background:
  linear-gradient(180deg,transparent 0 {136 + STORY_PAD_TOP}px,rgba(239,246,255,.80) {136 + STORY_PAD_TOP}px 100%),
  repeating-linear-gradient(135deg,rgba(22,111,255,.035) 0 2px,transparent 2px 34px),#f6f9fd;}}
'''

# Serie A e UCL: texture bianca; UEL e UECL: nera.
TEXTURES = {'SA': 'texture_white.png', 'UCL': 'texture_white.png',
            'UEL': 'texture_black.png', 'UECL': 'texture_black.png'}
IMAGES = ('bg-ucl.png', 'bg-uel.png', 'bg-uecl.png',
          'serie-a-scudetto.png', 'ucl-mark.png', 'uel-mark.png', 'uecl-mark.png')

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36')
LOGO_HEADERS = {'User-Agent': UA,
                'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8'}

# Loghi personalizzati (Juventus bianco, Roma): copia nella repo asset, niente download.
CUSTOM_LOGOS = {
    'https://upload.wikimedia.org/wikipedia/commons/9/99/Juventus_FC_2017_squared_icon_%28white%29.png':
        'juventus-custom.png',
    'https://assets.football-logos.cc/logos/italy/512x512/roma.8dfa8968.png': 'roma-custom.png',
}


def images_dir():
    return asset_dir() / 'canva' / 'classifica'

# Durante una sessione loghi e font restano in memoria: la seconda classifica è più veloce.
_logos = {}
_last = {}      # competizione -> ultima classifica letta (per riconoscere i doppioni)
_fonts = {}

# Pronto quando tutte le immagini sono caricate; errore se un logo non si vede.
READY = '''<script>
window.__ready = new Promise(r => setTimeout(r, 0))
  .then(() => Promise.all([...document.images].map(i => i.decode().catch(() => {}))))
  .then(() => {
    const broken = [...document.querySelectorAll('.c-logo img')].filter(i => !i.naturalWidth).length;
    const chips = document.querySelectorAll('.c-logo .c-init').length;
    const rows = document.querySelectorAll('#tableArea .row').length;
    if (broken || chips || !rows) throw new Error(`Classifica incompleta: ${rows} righe, ${broken + chips} loghi mancanti`);
  });
</script>'''


def render(competition, story=False, pano=None):
    """PNG 1920x2560 della classifica aggiornata (SA, UCL, UEL o UECL); story=True: storia IG 1920x3413.
    pano='L': prima foto dell'album con i risultati (sfondo disteso sulle due foto, vedi pano_html)."""
    import classifica_data

    data = classifica_data.fetch(competition)
    png = render_data(data, story, pano)
    _last[data['competition']] = data
    return png


def render_data(data, story=False, pano=None):
    data = json.loads(json.dumps(data))
    _embed_logos(data)
    html = build_html(data)
    if story:
        html = story_html(html, STORY_CSS + story_backgrounds('comp-'))
    elif pano:
        html = pano_html(html, pano, data['competition'])
    try:
        png = render_html(html, page=STORY_PAGE if story else PAGE)
    except Exception as exc:  # noqa: BLE001 - errore della pagina -> messaggio leggibile
        if 'Classifica incompleta' in str(exc):
            raise ValueError('Classifica incompleta: alcuni loghi non si vedono. Riprova tra poco.') from exc
        raise
    return _texture(png, TEXTURES.get(data['competition']), story)


@lru_cache(maxsize=4)
def _pano_uri(comp):
    """Sfondo largo 3:2 della coppa (allungato con Meta AI): canva/classifica/bg-<coppa>-pano.jpg."""
    return _data_uri(images_dir() / f'bg-{comp.lower()}-pano.jpg')


def pano_html(html, side, comp=None):
    """Album di 2 foto (classifica + risultati): lo sfondo è uno solo, disteso sulle due foto, così
    scorrendole sembra un'unica immagine. side 'L' = metà sinistra, 'R' = metà destra. Serie A: le
    fasce in alto e in basso larghe il doppio, ognuna ne mostra metà. Coppe: sfondo largo 1800x1200,
    ogni foto ne mostra metà."""
    x = '-900px' if side == 'R' else '0'
    css = ['html.pano body.comp-SA :is(.header,.legend){background-size:1800px 100%;background-repeat:no-repeat;'
           f'background-position:{x} 0;}}']
    if comp in ('UCL', 'UEL', 'UECL'):
        css.append(f'html.pano body.comp-{comp}{{background-image:url("{_pano_uri(comp)}");'
                   f'background-size:1800px 1200px;background-position:{x} 0;background-repeat:no-repeat;}}')
    if comp == 'UCL':   # linee chiare dietro titolo e sottotitolo: sfumatura nel blu dello sfondo
        css.append('html.pano body.comp-UCL{background-image:linear-gradient(180deg,rgb(2,26,194) 0,'
                   'rgb(2,26,194) 170px,rgba(2,26,194,.85) 260px,rgba(2,26,194,0) 420px),'
                   f'url("{_pano_uri(comp)}");background-size:100% 100%,1800px 1200px;'
                   f'background-position:0 0,{x} 0;background-repeat:no-repeat;}}'
                   'html.pano body.comp-UCL :is(.header-title,.header-sub){text-shadow:0 2px 10px rgba(0,0,60,.5);}')
    html = html.replace('<html lang="it">', '<html lang="it" class="pano">', 1)
    return html.replace('</head>', '<style>' + ''.join(css) + '</style></head>', 1)


def build_html(data):
    html = TEMPLATE.read_text(encoding='utf-8')
    for name in IMAGES:
        html = html.replace(name, _data_uri(images_dir() / name))
    match = re.search(r'href="(https://fonts\.googleapis\.com/css2[^"]+)"', html)
    html = re.sub(r'<link[^>]+fonts\.(?:googleapis|gstatic)[^>]*>', '', html)
    fonts = _font_css(match.group(1)) if match else ''
    if fonts:
        html = html.replace('<head>', f'<head>\n<style>\n{fonts}\n</style>', 1)
    payload = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    html = html.replace('<body>', f'<body>\n<script>window.__CLASSIFICA__ = {payload};</script>', 1)
    return html.replace('</body>', READY + '\n</body>', 1)


def _data_uri(path, mime='image/png'):
    return f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def _logo(url):
    import diretta_cache
    if url.startswith('data:'):
        return url
    if url not in _logos:
        custom = CUSTOM_LOGOS.get(url)
        saved = None if custom else diretta_cache.disk_get(f'stemma:{url}', 30 * 86400)
        if custom:
            _logos[url] = _data_uri(images_dir() / custom)
        elif isinstance(saved, str) and saved.startswith('data:image/'):
            _logos[url] = saved            # stemma già scaricato nei giorni scorsi
        else:
            response = requests.get(url, headers=LOGO_HEADERS, timeout=25)
            response.raise_for_status()
            kind = response.headers.get('Content-Type', '').split(';', 1)[0]
            if not kind.startswith('image/') or not response.content:
                raise ValueError(f'risposta non valida ({kind or "senza tipo"})')
            _logos[url] = f'data:{kind};base64,' + base64.b64encode(response.content).decode('ascii')
            diretta_cache.disk_put(f'stemma:{url}', _logos[url])
    return _logos[url]


def _embed_logos(data):
    """Tutti i loghi dentro la pagina: se uno non si scarica, niente grafica a metà."""
    fields = ('logo', 'logo_light_bg', 'logo_dark_bg')
    rows = data.get('classifica', [])
    urls = sorted({row[f] for row in rows for f in fields if row.get(f)})
    if not urls:
        raise ValueError('Classifica senza loghi.')
    with ThreadPoolExecutor(max_workers=min(8, len(urls))) as pool:
        jobs = {url: pool.submit(_logo, url) for url in urls}
    errors = []
    found = {}
    for url, job in jobs.items():
        try:
            found[url] = job.result()
        except Exception as exc:  # noqa: BLE001 - si riassume sotto
            errors.append(f'{url}: {exc}')
    if errors:
        log.warn('DATI', 'Loghi classifica non scaricati:\n' + '\n'.join(errors))
        raise ValueError(f'Non riesco a scaricare {len(errors)} loghi della classifica. Riprova tra poco.')
    for row in rows:
        for f in fields:
            if row.get(f):
                row[f] = found[row[f]]


FONT_SUBSETS = ('latin', 'latin-ext')   # basta per i nomi delle squadre (ç, ø, ü, ł...)


def _font_css(css_url):
    """Font di Google incorporati (stessi del template). Se non si scaricano, font di sistema.
    Solo alfabeto latino ed esteso (Google ne dà anche cirillico, greco, vietnamita: 99 file
    invece di 50) e scaricati in parallelo: da circa 33 secondi a pochi."""
    import diretta_cache
    if css_url in _fonts:
        return _fonts[css_url]
    saved = diretta_cache.disk_get(f'font:{css_url}', 30 * 86400)
    if isinstance(saved, str) and saved:       # font su disco: niente download (stasera fallivano dopo 24 s)
        _fonts[css_url] = saved
        return saved
    try:
        css = requests.get(css_url, headers={'User-Agent': UA}, timeout=20)
        css.raise_for_status()
        parts = re.split(r'(?=/\* [\w-]+ \*/)', css.text)
        text = ''.join(p for p in parts if not p.startswith('/*')
                       or re.match(r'/\* ([\w-]+) \*/', p).group(1) in FONT_SUBSETS)
        urls = sorted(set(re.findall(r'url\((https://[^)]+)\)', text)))

        def get(url):
            font = requests.get(url, headers={'User-Agent': UA}, timeout=20)
            font.raise_for_status()
            return font.content
        with ThreadPoolExecutor(max_workers=12) as pool:
            files = dict(zip(urls, pool.map(get, urls)))
        for url, content in files.items():
            fmt = 'woff2' if 'woff2' in url else 'woff' if 'woff' in url else 'truetype'
            text = text.replace(url, f'data:font/{fmt};base64,' + base64.b64encode(content).decode('ascii'))
        _fonts[css_url] = text
        diretta_cache.disk_put(f'font:{css_url}', text)
    except Exception as exc:  # noqa: BLE001 - meglio i font di sistema che nessuna grafica
        log.warn('DATI', f'Font della classifica non scaricati: {exc}')
        return ''
    return text


def warm_up_fonts():
    """All'avvio del servizio: font pronti prima della prima classifica o tabellone."""
    match = re.search(r'href="(https://fonts\.googleapis\.com/css2[^"]+)"', TEMPLATE.read_text(encoding='utf-8'))
    if match and _font_css(match.group(1)):
        log.info('AVVIO', 'Font di classifica e tabellone pronti')


def _texture(png, name, story=False):
    """Logo JR in alto a destra (texture 3:4). Storia: in basso al centro, come il timbro delle Storie IG."""
    base = Image.open(io.BytesIO(png)).convert('RGBA')
    if name:
        if story:            # logo JR in basso, dove sta il timbro delle Storie IG
            from graphics.common import story_jr_paste
            story_jr_paste(base, (255, 255, 255) if 'white' in name else (5, 5, 5))
        else:
            texture = Image.open(images_dir() / name).convert('RGBA')
            if texture.size != base.size:
                texture = texture.resize(base.size, Image.Resampling.LANCZOS)
            base.paste(texture, (0, 0), texture)
    out = io.BytesIO()
    base.convert('RGB').save(out, 'PNG')
    return out.getvalue()
