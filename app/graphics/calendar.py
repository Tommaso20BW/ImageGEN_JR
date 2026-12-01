"""CALENDARIO del mese (pagina 24): carte da gioco in oro appoggiate su carta di cotone.

Regole (approvate a dicembre 2026):
  - in alto il mese in maiuscolo (Anton), in oro a caldo, largo al massimo 880 px;
  - una carta per partita: numero del giorno in alto a sinistra, casa o aereo in alto a
    destra, turno (14ª, 1/8, FINALE) in basso a sinistra, simbolo della competizione in basso
    a destra, logo dell'avversario grande al centro; dietro, lo stesso logo gigante tono su
    tono e un po' ruotato, carta con trama di lino;
  - un solo oro scuro per tutto (mese, numeri, loghi, competizioni, JR);
  - file dispari: le più lunghe al centro (7 partite = 2/3/2);
  - foto della carta con la luce di una finestra (strisce d'ombra leggere che passano anche
    sopra le carte) e il riflesso dell'oro che segue quella luce: l'oro brilla solo dove batte
    il sole, un po' di più verso la finestra (in alto a destra), uguale per tutta la pagina.
"""
import calendar as cal
import io
import math
import re
from functools import lru_cache

from graphics.common import DESIGN_H, DESIGN_W, asset_dir, data_uri, esc, render_html, team_logo

MONTHS = ('gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio',
          'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre')
MAX_ROWS = 14

# Simbolo della competizione (canva/classifica). Amichevoli: nessun simbolo.
MARKS = {'ita.1': 'serie-a-scudetto.png', 'ita.coppa_italia': 'coppa-italia-mark.png',
         'ita.super_cup': 'supercoppa-mark.png', 'uefa.champions': 'ucl-mark.png',
         'uefa.europa': 'uel-mark.png', 'uefa.europa.conf': 'uecl-mark.png',
         'uefa.super_cup': 'usc-mark.png', 'fifa.cwc': 'cwc-mark.png'}
COMPETITIONS = set(MARKS) | {'club.friendly'}
# Simboli grandi uguali a occhio: ritagliati sul disegno, stessa area (lato medio MARK_SIZE,
# in unità carta), nessun lato oltre MARK_MAX, tutti centrati nello stesso punto
# (MARK_CENTER = distanza dal bordo destro e dal fondo della carta)
MARK_SIZE, MARK_MAX = 42, 48
MARK_CENTER = (55, 57)
# Un elemento per angolo, tutti alla stessa distanza CORNER (unità carta) dai due bordi vicini,
# misurata sul disegno (cifre, lettere, simboli), così stanno sugli spigoli dello stesso rettangolo:
#   alto sinistra il giorno, alto destra casa o aereo, basso sinistra il turno corto
#   (14ª, 1/8, FINALE...) in Oranienbaum, basso destra la competizione.
# Casa e aereo (inclinato verso l'alto a destra): icone Material (licenza Apache 2.0), alte
# SIDE_H del numero.
SIDE_ICONS = {
    'home': ('2 3 20 17', 'M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z', ''),
    'away': ('2.1 4.13 17.06 17.06', 'M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V9l-8 5v2l8-2.5V19'
             'l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z', 'rotate(45 12 12)'),
}
CORNER = 32
SIDE_H = .44
ROUND_FONT = 'Oranienbaum-Regular.ttf'      # in imagegen/calendario, con la licenza OFL accanto
ROUND_SIZE, ROUND_TRACK, ROUND_MAX_W = 26, .06, 150
ROUND_MAX_LEN = 8

# Titolo
TITLE_TOP = 80              # dall'alto alle lettere (minimo: con poche carte scende a metà del vuoto)
TITLE_MAX_W, TITLE_MAX_SIZE = 880, 330
TITLE_GAP = 46              # dal fondo delle lettere alle carte
# Carte (proporzioni delle carte da gioco) e zona dove stanno
RATIO = 1.4
CARDS_BOTTOM, CARDS_LEFT, CARDS_RIGHT, CARDS_GAP = 1405, 35, 1045, 24
ROT = (-2.2, 1.6, -1.1, 2.4, -1.8, 1.2, -2.6, 1.9, -0.9, 2.1, -1.5, 1.4)   # carte un po' storte
# Luce della finestra: forza delle strisce d'ombra; riflesso dell'oro
SHADE_OP = .35
SHEEN_COLOR = (255, 228, 172)       # oro chiaro caldo
SHEEN_SUN, SHEEN_TOWARD = .10, .24  # riflesso dove batte il sole, in più verso la finestra

GOLD = '#A9844B'
CREAM = '#FCFAF4'
GOLD_BASE = 'linear-gradient(165deg,#A27C45 0%,#8A6834 50%,#7E5E2C 100%)'
# oro nella carta: solo un'ombra scura sottile (niente filo chiaro attorno, tolto il 2026-12-01)
PRESS = 'filter:drop-shadow(.6px -.8px 0 rgba(70,45,10,.35))'
EMBOSS = 'filter:drop-shadow(.9px -.9px 0 rgba(60,40,10,.42)) drop-shadow(0 0 .6px rgba(60,40,10,.25))'
JR_BOX = (1006, 6, 64, 80)          # JR in alto a destra (pagina), ingrandito da JR_ORIGIN
JR_SCALE, JR_ORIGIN = 1.18, (1066, 12)


def _dir():
    return asset_dir() / 'imagegen' / 'calendario'


# ------------------------------------------------------------------ dati
def parse_matches(month, year, rows):
    """rows: [{'day': 5, 'opponent': {...}, 'side': 'home'|'away', 'competition': 'ita.1', 'round': '14ª giornata'}]
    -> ordinate per giorno. Competizione e turno sono facoltativi (senza: niente simbolo / niente scritta)."""
    if not 1 <= int(month) <= 12:
        raise ValueError('Mese non valido.')
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError(f'Da 1 a {MAX_ROWS} partite.')
    last = cal.monthrange(int(year), int(month))[1]
    out = []
    for row in rows:
        try:
            day = int(row.get('day'))
        except (TypeError, ValueError, AttributeError):
            raise ValueError('Giorno non valido.') from None
        if not 1 <= day <= last:
            raise ValueError(f'Il giorno {day} non esiste in {MONTHS[int(month) - 1]}.')
        if row.get('side') not in ('home', 'away'):
            raise ValueError('Casa/trasferta non valido.')
        comp = row.get('competition')
        out.append({'day': day, 'side': row['side'], 'opponent': row.get('opponent'),
                    'competition': comp if comp in COMPETITIONS else '', 'round': round_label(row.get('round'))})
    return sorted(out, key=lambda r: r['day'])


def round_label(text):
    """Turno come sulla carta: maiuscolo, al massimo ROUND_MAX_LEN caratteri; un numero da solo
    (anche 14° o 14a) diventa la giornata 14ª."""
    label = ' '.join(str(text or '').split()).upper()
    day = re.fullmatch(r'(\d{1,2})\s*[ªº°A]?', label)
    return f'{int(day[1])}ª' if day and int(day[1]) else label[:ROUND_MAX_LEN]


# ------------------------------------------------------------------ misure del testo
def _font_file(kind):
    return asset_dir() / 'fonts' / 'Anton-Regular.ttf' if kind == 'anton' else _dir() / ROUND_FONT


@lru_cache(maxsize=4)
def _font(kind='anton'):
    from PIL import ImageFont
    return ImageFont.truetype(str(_font_file(kind)), 100)


def _anton():
    return _font('anton')


def _text_w(s, size, kind='anton'):
    return _font(kind).getlength(s) * size / 100


def _glyphs(s, size, kind='anton'):
    """(alto, basso) del disegno delle lettere rispetto alla riga (line-height:1)."""
    a, d = _font(kind).getmetrics()
    bb = _font(kind).getbbox(s)
    base = (100 - (a + d)) / 2 + a
    return (base - a + bb[1]) * size / 100, (base - a + bb[3]) * size / 100


def _text_box_top(size, kind='anton'):
    """Inizio dello sfondo di una scritta in riga (line-height:1): l'oro parte da qui."""
    a, d = _font(kind).getmetrics()
    return (100 - (a + d)) / 2 * size / 100


def _ink_x(s, size, kind='anton'):
    """(sinistra, destra) del disegno delle lettere rispetto all'inizio della scritta."""
    bb = _font(kind).getbbox(s)
    return bb[0] * size / 100, bb[2] * size / 100


# ------------------------------------------------------------------ disposizione delle carte
def _plan(n, box, gap=CARDS_GAP, cap=360, thr=.9):
    """Larghezza delle carte e file: quella che le rende più grandi; con più file se restano
    quasi grandi uguali (riempie meglio l'altezza)."""
    top, bottom, left, right = box
    best = None
    for nr in range(1, 5):
        if nr > n:
            break
        k = -(-n // nr)
        if k == 1 and n > 1:
            break
        sizes = [n // nr + (1 if i < n % nr else 0) for i in range(nr)]
        wh = ((bottom - top) - (nr - 1) * gap) / nr / RATIO
        ww = (right - left - (k - 1) * gap) / k
        w = min(wh, ww, {1: 440, 2: 400}.get(n, cap))
        if best is None or w >= best[0] * thr:
            best = (w, sizes)
    return best


def layout(n, box):
    """(larghezza carta, [(x, y)]): file centrate, le più lunghe al centro (7 = 2/3/2)."""
    top, bottom, left, right = box
    W, sizes = _plan(n, box)
    H = W * RATIO
    block = len(sizes) * H + (len(sizes) - 1) * CARDS_GAP
    y0 = top + (bottom - top - block) / 2
    order = sorted(range(len(sizes)), key=lambda i: (abs(i - (len(sizes) - 1) / 2), i))
    rows = [0] * len(sizes)
    for p, c in zip(order, sorted(sizes, reverse=True)):
        rows[p] = c
    out = []
    for ri, cnt in enumerate(rows):
        x0 = left + (right - left - (cnt * W + (cnt - 1) * CARDS_GAP)) / 2
        out += [(x0 + j * (W + CARDS_GAP), y0 + ri * (H + CARDS_GAP)) for j in range(cnt)]
    return W, out


# ------------------------------------------------------------------ luce e oro
@lru_cache(maxsize=1)
def _sheen_uri():
    """Riflesso dell'oro per tutta la pagina: dove batte il sole (fuori dalle strisce d'ombra
    della finestra), un po' di più verso la finestra in alto a destra."""
    import base64

    import numpy as np
    from PIL import Image
    w, h = DESIGN_W // 2, DESIGN_H // 2
    shade = np.asarray(Image.open(_dir() / 'ombre.png').convert('L').resize((w, h), Image.BILINEAR), np.float32) / 255
    eff = 1 - SHADE_OP * (1 - shade)
    lo, hi = np.percentile(eff, 3), np.percentile(eff, 97)
    sun = np.clip((eff - lo) / (hi - lo), 0, 1)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    toward = np.clip(((xx / w) * .9 + (1 - yy / h) * .6) / 1.5, 0, 1)
    k = sun ** 1.5 * (SHEEN_SUN + SHEEN_TOWARD * toward)
    rgb = k[..., None] * np.array(SHEEN_COLOR, np.float32)
    buf = io.BytesIO()
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(buf, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


@lru_cache(maxsize=1)
def _foil_uri():
    return data_uri(asset_dir() / 'canva' / 'calendar_title_ink.png')


def _gold(px, py, scale=1.0):
    """Oro a caldo con il riflesso della pagina: (px, py) = angolo in alto a sinistra
    dell'elemento sulla pagina, così il riflesso è uguale per tutti gli elementi."""
    return (f'url({_sheen_uri()}) {-px / scale:.1f}px {-py / scale:.1f}px/{DESIGN_W / scale:.1f}px '
            f'{DESIGN_H / scale:.1f}px no-repeat,url({_foil_uri()}) 40% 40%/500% auto,{GOLD_BASE};'
            'background-blend-mode:screen,soft-light,normal')


def _foil():
    """Oro dei filetti della cornice."""
    return ('linear-gradient(118deg,rgba(255,255,255,0) 22%,rgba(255,248,225,.75) 40%,rgba(255,255,255,0) 55%,'
            'rgba(255,255,255,0) 70%,rgba(255,244,215,.4) 80%,rgba(255,255,255,0) 90%),'
            f'url({_foil_uri()}) 35% 45%/600% auto')


# ------------------------------------------------------------------ pezzi
class _Masks:
    """Maschere (loghi, simboli): ogni immagine una volta sola nel CSS."""

    def __init__(self):
        self.ids = {}

    def cls(self, path):
        key = str(path)
        if key not in self.ids:
            self.ids[key] = (f'mk{len(self.ids)}', path)
        return self.ids[key][0]

    def css(self):
        return ''.join(f'.{c}{{-webkit-mask-image:url({p if str(p).startswith("data:") else data_uri(p)})}}'
                       for c, p in self.ids.values())


def _ab(x, y, inner, extra=''):
    return f'<div style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;{extra}">{inner}</div>'


def _shape(masks, path, w, h, fill, extra=''):
    return (f'<div class="{masks.cls(path)}" style="flex:0 0 auto;width:{w:.1f}px;height:{h:.1f}px;background:{fill};'
            f'-webkit-mask-size:contain;-webkit-mask-repeat:no-repeat;-webkit-mask-position:center;{extra}"></div>')


def _gold_text(s, size, px, py, extra='', cls='anton'):
    return (f'<span class="{cls}" style="font-size:{size:.1f}px;line-height:1;color:transparent;{extra}'
            f'background:{_gold(px, py)};-webkit-background-clip:text;background-clip:text;{EMBOSS}">{esc(s)}</span>')


def _ring(x, y, w, h, pad, radius, op=1):
    return (f'<div class="foil ring" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;'
            f'padding:{pad:.2f}px;border-radius:{radius};opacity:{op}"></div>')


@lru_cache(maxsize=16)
def _mark(file):
    """Simbolo della competizione ritagliato sul disegno (senza margini vuoti): (immagine, larghezza/altezza)."""
    import base64

    from PIL import Image
    im = Image.open(asset_dir() / 'canva' / 'classifica' / file).convert('RGBA')
    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    if box:
        im = im.crop(box)
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode(), im.width / im.height


def _area_box(ratio, size, most):
    w, h = size * math.sqrt(ratio), size / math.sqrt(ratio)
    k = min(1.0, most / max(w, h))
    return w * k, h * k


def mark_size(ratio):
    """Larghezza e altezza del simbolo (unità carta): stessa area per tutti, nessun lato oltre MARK_MAX."""
    return _area_box(ratio, MARK_SIZE, MARK_MAX)


@lru_cache(maxsize=2)
def _side_icon(side):
    """Casa o aereo come immagine SVG ritagliata sul disegno: (immagine, larghezza/altezza)."""
    from urllib.parse import quote
    box, path, turn = SIDE_ICONS[side]
    w, h = (float(v) for v in box.split()[2:])
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}"><path d="{path}"'
           + (f' transform="{turn}"' if turn else '') + '/></svg>')
    return 'data:image/svg+xml,' + quote(svg), w / h


def round_size(label):
    """Grandezza del turno (unità carta): ROUND_SIZE, più piccolo se non sta in ROUND_MAX_W."""
    per = _text_w(label, 1, 'serif') + len(label) * ROUND_TRACK
    return min(ROUND_SIZE, ROUND_MAX_W / per) if per else ROUND_SIZE


def _card(masks, match, x, y, W, rot, z):
    """Carta: numero, logo grande e competizione in oro; dietro il logo gigante tono su tono."""
    u, H = W / 300, W * RATIO
    th = math.radians(rot)

    def page_xy(lx, ly):                     # punto della carta -> pagina (carta ruotata sul centro)
        dx, dy = lx - W / 2, ly - H / 2
        return (x + W / 2 + dx * math.cos(th) - dy * math.sin(th),
                y + H / 2 + dx * math.sin(th) + dy * math.cos(th))

    opp = match['opponent'] or {}
    logo = team_logo(opp.get('name', ''), opp.get('id', ''))
    inner = (f'<div class="lino"></div>'
             # logo gigante tono su tono, un po' ruotato, dentro la cornice
             f'<div style="position:absolute;left:{21 * u:.1f}px;top:{21 * u:.1f}px;width:{W - 42 * u:.1f}px;'
             f'height:{H - 42 * u:.1f}px;border-radius:{6 * u:.1f}px;overflow:hidden">'
             + _ab(W / 2 - 21 * u - 320 * u, H / 2 - 21 * u - 320 * u, _shape(masks, logo, 640 * u, 640 * u, GOLD),
                   'transform:rotate(-9deg);opacity:.065') + '</div>'
             + _ring(13 * u, 13 * u, W - 26 * u, H - 26 * u, 1.6 * u, f'{8 * u:.1f}px')
             + _ring(19 * u, 19 * u, W - 38 * u, H - 38 * u, .7 * u, f'{5 * u:.1f}px', .8))
    # logo grande al centro
    s = 220 * u
    lx, ly = W / 2 - s / 2, H / 2 + 4 * u - s / 2
    inner += _ab(lx, ly, _shape(masks, logo, s, s, _gold(*page_xy(lx, ly))), PRESS)
    # alto sinistra: numero del giorno, con le cifre a CORNER dal bordo sinistro e da quello di sopra
    day, size = str(match['day']), 72 * u
    top, bottom = _glyphs(day, size)
    dx, dy = CORNER * u - _ink_x(day, size)[0], CORNER * u - top
    inner += _ab(dx, dy, _gold_text(day, size, *page_xy(dx, dy + _text_box_top(size))))
    side, foot = CORNER * u, H - CORNER * u
    # alto destra: casa o aereo
    uri, ratio = _side_icon(match['side'])
    h = (bottom - top) * SIDE_H
    w = h * ratio
    sx, sy = W - CORNER * u - w, CORNER * u
    inner += _ab(sx, sy, _shape(masks, uri, w, h, _gold(*page_xy(sx, sy))), PRESS)
    # basso sinistra: turno, con il fondo delle lettere sul margine di sotto
    label = match.get('round') or ''
    if label:
        rs = round_size(label) * u
        rx, ry = side - _ink_x(label, rs, 'serif')[0], foot - _glyphs(label, rs, 'serif')[1]
        inner += _ab(rx, ry, _gold_text(label, rs, *page_xy(rx, ry + _text_box_top(rs, 'serif')),
                                           f'letter-spacing:{ROUND_TRACK}em;', 'serif'))
    # basso destra: competizione, sullo stesso margine di sotto
    mark = MARKS.get(match.get('competition') or '')
    if mark:
        uri, ratio = _mark(mark)
        w, h = (v * u for v in mark_size(ratio))
        mx, my = W - side - w, foot - h
        inner += _ab(mx, my, _shape(masks, uri, w, h, _gold(*page_xy(mx, my))), PRESS)
    face = (f'<div class="face" style="--r:{15 * u:.1f}px"><div class="grain"></div>{inner}<div class="bow"></div></div>')
    return (f'<div class="card" style="left:{x:.1f}px;top:{y:.1f}px;width:{W:.1f}px;height:{H:.1f}px;z-index:{z};'
            f'transform:rotate({rot}deg)">{face}</div>')


def _jr():
    """JR nello stesso oro, solo un'ombra scura morbida."""
    x, y, w, h = JR_BOX
    ox, oy = JR_ORIGIN
    px, py = ox + (x - ox) * JR_SCALE, oy + (y - oy) * JR_SCALE      # angolo dell'elemento ingrandito
    return (f'<div style="position:absolute;inset:0;z-index:110;transform-origin:{ox}px {oy}px;transform:scale({JR_SCALE});'
            f'filter:drop-shadow(.5px .8px .8px rgba(60,40,10,.28))">'
            f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{_gold(px, py, JR_SCALE)};'
            f'-webkit-mask:url({data_uri(asset_dir() / "canva" / "jr_gold_overlay.png")}) {-x}px {-y}px/'
            f'{DESIGN_W}px {DESIGN_H}px no-repeat"></div></div>')


# ------------------------------------------------------------------ pagina
def build_html(*, month, matches, **_):
    word = MONTHS[int(month) - 1].upper()
    masks = _Masks()

    # Mese: largo al massimo TITLE_MAX_W, centrato.
    size = min(TITLE_MAX_SIZE, TITLE_MAX_W / _text_w(word, 1))
    g0, g1 = _glyphs(word, size)
    tx = (DESIGN_W - _text_w(word, size)) / 2
    W, spots = layout(len(matches), (TITLE_TOP + (g1 - g0) + TITLE_GAP, CARDS_BOTTOM, CARDS_LEFT, CARDS_RIGHT))
    # Mese a metà tra il bordo in alto e le carte: stesso spazio sopra e sotto le lettere.
    cards_top = min((y for _x, y in spots), default=CARDS_BOTTOM)
    top = max(TITLE_TOP, (cards_top - (g1 - g0)) / 2)
    head = (f'<div style="position:absolute;left:0;right:0;top:{top - g0:.1f}px;display:flex;'
            f'justify-content:center;align-items:center">'
            + _gold_text(word, size, tx, top - g0) + '</div>')
    cards = ''.join(_card(masks, m, x, y, W, ROT[i % len(ROT)], i + 1) for i, (m, (x, y)) in enumerate(zip(matches, spots)))
    jr = _jr()
    d = _dir()
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{DESIGN_W}px;height:{DESIGN_H}px;overflow:hidden;background:#fff}}
@font-face{{font-family:'Anton';src:url({data_uri(asset_dir() / 'fonts' / 'Anton-Regular.ttf')})}}
.anton{{font-family:'Anton';white-space:nowrap}}
@font-face{{font-family:'Oranienbaum';src:url({data_uri(_font_file('serif'))})}}
.serif{{font-family:'Oranienbaum';white-space:nowrap}}
.card{{position:absolute}}
.face{{position:absolute;inset:0;border-radius:var(--r);overflow:hidden;background:{CREAM};
  box-shadow:inset 1px -1px 0 rgba(255,255,255,.95),inset -1px 1px 0 rgba(120,95,60,.10),
  0 0 0 .6px rgba(90,70,40,.4),-1px 1px 0 0 #E2D8C4,-2px 2px 0 0 #CFC2A8,
  -3px 4px 2px 0 rgba(60,40,15,.32),-9px 13px 10px -3px rgba(60,40,15,.28),-22px 32px 34px -12px rgba(60,40,15,.24)}}
.grain{{position:absolute;inset:0;background:url({data_uri(asset_dir() / 'canva' / 'calendar_bg.png')}) 50% 50%/300% auto;
  mix-blend-mode:multiply;opacity:.45}}
.lino{{position:absolute;inset:0;background:url({data_uri(d / 'lino.png')}) 0 0/192px 192px;mix-blend-mode:multiply;opacity:.28}}
.bow{{position:absolute;inset:0;background:
  radial-gradient(120% 80% at 85% 0%,rgba(255,255,255,.35),rgba(255,255,255,0) 55%),
  linear-gradient(225deg,rgba(255,255,255,0) 40%,rgba(80,60,30,.06))}}
.foil{{background:{_foil()}}}
.ring{{-webkit-mask:linear-gradient(#000,#000) content-box,linear-gradient(#000,#000);-webkit-mask-composite:xor;mask-composite:exclude}}
.shade{{position:absolute;inset:0;background:url({data_uri(d / 'ombre.png')}) 0 0/100% 100%;mix-blend-mode:multiply;
  pointer-events:none;z-index:100;opacity:{SHADE_OP}}}
{masks.css()}
</style></head><body>
<img src="{data_uri(d / 'carta.jpg')}" style="position:absolute;left:0;top:0;width:{DESIGN_W}px;height:{DESIGN_H}px">
<div style="position:absolute;inset:0">{head}{cards}</div>
<div class="shade"></div>
{jr}
</body></html>'''


def render(**kwargs):
    return render_html(build_html(**kwargs))
