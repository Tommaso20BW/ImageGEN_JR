"""PARLATO: grafica delle Dichiarazioni (4:5, 1080x1350 design, uscita 1920x2400).

Ricalcata sul post di Sky Sport con le virgolette, in nero al posto del blu:
- la foto a tutta pagina (tagliata in alto, dove di solito c'è il viso) e in basso una sfumatura nera
  che sale insieme al testo;
- dietro il testo due virgolette giganti “ ” solo contorno, sottili e trasparenti, riempite di puntini,
  tagliate da una riga netta in alto: non si spostano, crescono dal fondo quando il testo è lungo;
- sopra il testo le “ ” piccole squadrate, poi il parlato completo, centrato, tutte le righe della stessa
  grandezza (Inter Bold): si rimpicciolisce da solo finché il blocco non sale oltre TOP_MIN;
- sotto, in corsivo, chi parla e dove (Nick Woltemade a Sky Sport dopo Juve-Udinese);
- logo JR in alto a destra come le altre grafiche: bianco o nero in automatico, secondo quanto è
  chiara la foto in quell'angolo.
"""
import io
import json
import math

from graphics.common import DESIGN_W, OUT_W, asset_dir, data_uri, esc, font_face, render_html

PAGE_W, PAGE_H = DESIGN_W, 1350
OUT_H = round(OUT_W * PAGE_H / PAGE_W)
FOCUS_Y = .22                  # taglio verticale della foto: si tiene la parte alta (il viso)
MAX_TEXT, MAX_SOURCE = 900, 140
FS_MAX, FS_MIN = 58, 30        # grandezza del parlato (px design): parte da FS_MAX e scende se serve
TOP_MIN = 860                  # il blocco del testo non sale oltre questa riga (sopra resta la foto)
LOGO_LIGHT = 150               # luminosità media (0-255) dell'angolo oltre la quale il logo va nero

# Virgolettone chiuso ” (ricalcato sul post Sky): blocco in alto, coda lunga che scende a sinistra.
# La “ è lo stesso girato. Tutti partono dalla riga BAND (taglio netto, col contorno).
CLOSE = [(0, 0), (267, 0), (216, 253), (-3, 600), (-90, 600), (-67, 443), (-37, 328), (110, 255), (-37, 255)]
ROUND = [6, 6, 34, 0, 0, 20, 44, 6, 6]
BAND = 949
PLACES = [(90, 1445, True), (410, 1445, True), (625, 949, False), (947, 949, False)]
SMALL = 'M0,0 L22,0 L22,26 L15,36 L6,36 L10,22 L0,22 Z'      # “ ” piccole sopra il testo


def clean_text(value):
    text = ' '.join(str(value or '').split())
    if not text:
        raise ValueError('Scrivi il parlato della grafica.')
    if len(text) > MAX_TEXT:
        raise ValueError(f'Parlato troppo lungo per la grafica (massimo {MAX_TEXT} caratteri): accorcialo.')
    return text


def clean_source(value):
    return ' '.join(str(value or '').split())[:MAX_SOURCE]


def _clip(poly, y0):
    """Il poligono sotto la riga y0 (Sutherland-Hodgman su un solo lato): (x, y, vertice originale?)."""
    out = []
    for i, (x1, y1) in enumerate(poly):
        x2, y2 = poly[(i + 1) % len(poly)]
        in1, in2 = y1 >= y0, y2 >= y0
        if in1:
            out.append((x1, y1, True))
        if in1 != in2:
            t = (y0 - y1) / (y2 - y1)
            out.append((x1 + t * (x2 - x1), y0, False))
    return out


def _rounded(pts):
    """Percorso SVG chiuso con gli angoli arrotondati (raggio per vertice)."""
    d = []
    for i, (x, y, r) in enumerate(pts):
        px, py, _ = pts[i - 1]
        nx, ny, _ = pts[(i + 1) % len(pts)]
        a = math.hypot(px - x, py - y) or 1
        b = math.hypot(nx - x, ny - y) or 1
        r = min(r, a / 2.2, b / 2.2)
        p1 = (x + (px - x) * r / a, y + (py - y) * r / a)
        p2 = (x + (nx - x) * r / b, y + (ny - y) * r / b)
        d.append(f'{"M" if i == 0 else "L"}{p1[0]:.1f},{p1[1]:.1f} Q{x:.1f},{y:.1f} {p2[0]:.1f},{p2[1]:.1f}')
    return ' '.join(d) + ' Z'


def big_quotes():
    out = []
    for dx, dy, flip in PLACES:
        pts = [((-x if flip else x) + dx, (-y if flip else y) + dy, r) for (x, y), r in zip(CLOSE, ROUND)]
        radius = {(round(x, 1), round(y, 1)): r for x, y, r in pts}
        clipped = [(x, y, radius.get((round(x, 1), round(y, 1)), 0) if orig else 4)
                   for x, y, orig in _clip([(x, y) for x, y, _ in pts], BAND)]
        out.append(f'<path d="{_rounded(clipped)}"/>')
    return ''.join(out)


def small_quotes():
    def mark(flip):
        t = ' transform="rotate(180 11 18)"' if flip else ''
        g = f'<path d="{SMALL}" fill="#fff"{t}/>'
        return (f'<svg viewBox="-4 0 58 36" width="46" height="29"><g transform="skewX(-8)">'
                f'<g>{g}</g><g transform="translate(27,0)">{g}</g></g></svg>')
    return mark(True) + mark(False)


def _cover(size):
    """Riquadro (left, top, width, height) della foto che copre la pagina, tagliata in alto (FOCUS_Y)."""
    w, h = size
    k = max(PAGE_W / w, PAGE_H / h)
    width, height = w * k, h * k
    return (PAGE_W - width) / 2, (PAGE_H - height) * FOCUS_Y, width, height


def logo_color(photo):
    """'white' o 'black': luminosità media della foto sotto il logo (angolo in alto a destra)."""
    from PIL import Image, ImageStat
    with Image.open(io.BytesIO(photo)) as image:
        image = image.convert('L')
        left, top, width, height = _cover(image.size)
        k = image.width / width
        box = ((990 - left) * k, (0 - top) * k, (PAGE_W - left) * k, (100 - top) * k)
        corner = image.crop(tuple(round(v) for v in box))
        return 'black' if ImageStat.Stat(corner).mean[0] > LOGO_LIGHT else 'white'


SCRIPT = '''
const C = %s;
function fit() {
  const box = document.getElementById('box'), txt = document.getElementById('t'), src = document.getElementById('s');
  let f = C.max;
  const apply = () => {
    txt.style.fontSize = f + 'px';
    if (src) src.style.fontSize = Math.max(19, 23 * Math.sqrt(f / C.max)) + 'px';
  };
  apply();
  while (box.getBoundingClientRect().top < C.top && f > C.min) { f -= 1; apply(); }
  const top = box.getBoundingClientRect().top;
  const st = (y, a) => `rgba(0,0,0,${a}) ${Math.max(0, Math.round(y))}px`;
  document.getElementById('shade').style.background = 'linear-gradient(180deg,' +
    [st(top - 330, 0), st(top - 210, .25), st(top - 110, .58), st(top, .74), st(top + 180, .84), st(C.h, .9)].join(',') + ')';
  // i virgolettoni non si spostano: crescono dal fondo finché il bordo arriva alle virgolette piccole
  const band = document.getElementById('q').getBoundingClientRect().top + 12;
  const k = Math.max(1, (C.h - band) / (C.h - C.band));
  document.getElementById('bq').setAttribute('transform', `translate(${C.w / 2},${C.h}) scale(${k}) translate(${-C.w / 2},${-C.h})`);
  document.getElementById('dots').setAttribute('patternTransform', `scale(${1 / k})`);
}
window.__ready = (async () => {
  try { await document.fonts.load('700 58px ParlatoH'); await document.fonts.load('italic 23px ParlatoS'); } catch (e) {}
  for (const img of document.images) { try { await img.decode(); } catch (e) {} }
  fit();
})();
'''


def build_html(*, photo, text, source=''):
    from graphics.starting_xi import check_photo
    size = check_photo(photo)
    text, source = clean_text(text), clean_source(source)
    left, top, width, height = _cover(size)
    mime = 'image/png' if photo.startswith(b'\x89PNG') else 'image/jpeg'
    import base64
    uri = f'data:{mime};base64,' + base64.b64encode(photo).decode('ascii')
    logo = data_uri(asset_dir() / 'canva' / f'jr_{logo_color(photo)}_overlay.png')
    script = SCRIPT % json.dumps({'max': FS_MAX, 'min': FS_MIN, 'top': TOP_MIN, 'h': PAGE_H, 'w': PAGE_W, 'band': BAND})
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
{font_face('ParlatoH', 'Inter-Bold.ttf')}
{font_face('ParlatoS', 'Inter-Italic.ttf')}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{PAGE_W}px;height:{PAGE_H}px;overflow:hidden;background:#000}}
body{{position:relative}}
#ph{{position:absolute;left:{left:.1f}px;top:{top:.1f}px;width:{width:.1f}px;height:{height:.1f}px}}
#shade{{position:absolute;inset:0}}
svg.big{{position:absolute;left:0;top:0}}
#bq path{{vector-effect:non-scaling-stroke}}
#box{{position:absolute;left:60px;right:60px;bottom:70px;text-align:center;color:#fff}}
#q{{display:flex;justify-content:center;gap:12px;height:30px;align-items:center;margin-bottom:10px}}
#t{{font:700 {FS_MAX}px/1.08 ParlatoH;letter-spacing:-.5px;text-wrap:balance}}
#s{{font:italic 23px ParlatoS;margin-top:22px;opacity:.95}}
#logo{{position:absolute;left:0;top:0;width:{DESIGN_W}px;height:1440px}}
</style></head><body>
<img id="ph" src="{uri}"><div id="shade"></div>
<svg class="big" width="{PAGE_W}" height="{PAGE_H}"><defs>
<pattern id="dots" width="9" height="9" patternUnits="userSpaceOnUse"><circle cx="4.5" cy="4.5" r="1.05" fill="rgba(255,255,255,.12)"/></pattern></defs>
<g id="bq" fill="url(#dots)" stroke="rgba(255,255,255,.24)" stroke-width="2" stroke-linejoin="round">{big_quotes()}</g></svg>
<div id="box"><div id="q">{small_quotes()}</div><div id="t">{esc(text)}</div>{f'<div id="s">{esc(source)}</div>' if source else ''}</div>
<img id="logo" src="{logo}">
<script>{script}</script>
</body></html>'''


def render(*, photo, text, source=''):
    """PNG 1920x2400 della grafica."""
    return render_html(build_html(photo=photo, text=text, source=source), page=(PAGE_W, PAGE_H))
