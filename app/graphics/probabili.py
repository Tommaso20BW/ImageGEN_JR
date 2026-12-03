"""PROBABILE XI: pagine 3-5 (home), 8-10 (away), 13-15 (third).

Ogni giocatore è una "carta" Canva: lastre sfumate, testa (ritaglio fisso della
foto braccia incrociate degli asset) ed etichetta col cognome. I moduli Canva
sono 4-2-3-1, 3-4-2-1 e 3-4-1-2; gli altri (anche quelli creati da te) stanno in data/probabili_layouts.json.
"""
import json
import unicodedata
from functools import lru_cache
from pathlib import Path

from graphics.common import (logo_fill, DESIGN_H, DESIGN_W, OUT_H, OUT_W, STORY_H, STORY_OUT_H, STORY_SAFE_BOTTOM,
                             STORY_JR_CUT, STORY_SAFE_TOP, asset_dir, data_uri, esc, render_html, story_bg, story_file,
                             story_jr_html, team_logo)

from graphics.uefa import ALL as KITS, base_kit, is_theme, meta_for, probabili_bg
from livescore.graphics.cutout import clean_path
# Foto della testa per maglia: (suffisso giocatori, maglia portiere).
PHOTO_KIT = {'home': ('', 'keeper_blue'), 'away': ('away_pink', 'keeper_green'),
             'third': ('third_black', 'keeper_orange')}
HEAD_CROP = (303, 2, 953, 652)     # stesso ritaglio usato su Canva (foto 1254x1254)
# Lastre sfumate: fascia di luce interna (più chiara) fra le colonne 41 e 375 dell'immagine larga 416
# (uguale per le 3 maglie), fascia esterna ai lati. La lastra si disegna in 3 pezzi: la fascia esterna
# resta allineata ai bordi dell'etichetta nera, quella interna cade esattamente sul taglio della foto
# (spalle del giocatore), invece di 5 px più dentro.
PLATE_INNER = (41, 375, 416)
NAME_FONT, NAME_SIZE, NAME_SPACING = 'Poppins', 26.17, 1.26
NAME_MAX_W = 214                   # oltre questa larghezza il nome si stringe

# Griglia di "Modifica" nella Mini App: le card si spostano solo su questi punti
# (centro x, alto dell'etichetta). 19 colonne (le 17 fra le fasce più una per lato,
# a 67,5 e 1012,5), 46 righe: 45 da attacco a portiere più una sotto il portiere,
# tutte alla stessa distanza (quella che prima c'era solo fra il portiere e l'ultima
# riga). Passo dimezzato rispetto alla griglia 19x24: i suoi punti restano tutti
# (una riga su due).
GRID_X = [round(120 + 52.5 * i, 2) for i in range(-1, 18)]
GRID_STEP_Y = (1228.16 - 295.4) / 44
GRID_Y = [round(295.4 + i * GRID_STEP_Y, 2) for i in range(45)]
GRID_Y.append(round(1228.16 + GRID_STEP_Y, 2))   # un passo sotto il portiere

# Parte visibile della card rispetto a (centro x, alto etichetta), a misura piena:
# lastre/etichetta ±117 in larghezza, dalla testa (-175,4) al fondo etichetta (+58,9).
CARD_EXTENT = (-117.0, 117.0, -175.42, 58.9)
FRIENDLY_LIFT = 88        # amichevoli (senza foto): i nomi salgono al centro della card
CARD_MARGIN = 12          # la card resta sempre dentro la pagina, a questa distanza dal bordo


def fit_card(cx, top, s=1.0):
    """Posizione disegnata: se la card uscirebbe dalla pagina (colonne esterne, card
    grandi) si sposta dentro quanto basta. La posizione salvata resta quella della griglia."""
    left, right, up, down = (v * s for v in CARD_EXTENT)
    cx = min(max(cx, CARD_MARGIN - left), DESIGN_W - CARD_MARGIN - right)
    top = min(max(top, CARD_MARGIN - up), DESIGN_H - CARD_MARGIN - down)
    return cx, top


LABEL_H = 58.9            # altezza della barra col nome (a misura piena)
LABEL_GAP = 12            # spazio minimo fra due barre col nome affiancate (come il bordo pagina)


def place_cards(cards, s=1.0):
    """Posizioni disegnate di tutte le card: dentro la pagina e con le barre del nome
    ad almeno LABEL_GAP l'una dall'altra.

    Due barre alla stessa altezza troppo vicine si allontanano in orizzontale, ognuna
    dalla sua parte, solo quanto basta. La spinta passa anche alle card vicine
    dall'altra parte (gli spazi fra card a contatto restano uguali) e, se una card è
    già al bordo, si sposta di più l'altra. Le foto sopra possono sovrapporsi un po'
    (lì c'è spazio libero). La posizione salvata non cambia.
    """
    width = (CARD_EXTENT[1] - CARD_EXTENT[0]) * s
    height = LABEL_H * s
    pos = [list(fit_card(x, top, s)) for x, top in cards]
    for _ in range(200):
        moved = False
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                (xi, ti), (xj, tj) = pos[i], pos[j]
                if abs(ti - tj) >= height + LABEL_GAP:
                    continue                                   # barre ad altezze diverse
                need = width + LABEL_GAP - abs(xi - xj)
                if need <= 0.01:
                    continue
                side = 1 if (xj, j) > (xi, i) else -1          # j a destra di i (a parità, l'ordine)
                pos[i][0] -= side * need / 2
                pos[j][0] += side * need / 2
                moved = True
        pos = [list(fit_card(x, top, s)) for x, top in pos]    # dentro la pagina: spinge l'altra
        if not moved:
            break
    # File impossibili (troppe card per la larghezza, es. 5 difensori grandi): a spazi
    # uguali fra i due bordi, il massimo spazio possibile.
    lo = CARD_MARGIN - CARD_EXTENT[0] * s
    hi = DESIGN_W - CARD_MARGIN - CARD_EXTENT[1] * s
    parent = list(range(len(pos)))

    def root(a):
        while parent[a] != a:
            a = parent[a]
        return a

    for i in range(len(pos)):
        for j in range(i + 1, len(pos)):
            if (abs(pos[i][1] - pos[j][1]) < height + LABEL_GAP
                    and abs(pos[i][0] - pos[j][0]) < width + LABEL_GAP - 0.5):
                parent[root(j)] = root(i)
    rows = {}
    for i in range(len(pos)):
        rows.setdefault(root(i), []).append(i)
    for row in rows.values():
        if len(row) > 1 and (width + LABEL_GAP) * (len(row) - 1) > hi - lo:
            row.sort(key=lambda i: (pos[i][0], i))
            for k, i in enumerate(row):
                pos[i][0] = lo + k * (hi - lo) / (len(row) - 1)
    return [tuple(p) for p in pos]


SHORT_NAMES = {'nicolas_gonzalez': 'Nico Gonzalez', 'douglas_luiz': 'Douglas Luiz',
               'randal_kolo_muani': 'Kolo Muani', 'khephren_thuram_ulien': 'Thuram',
               'neto_murara': 'Neto', 'lloyd_casius_kelly': 'Kelly', 'pape_matar_sarr': 'Sarr',
               'juan_david_cabal': 'Cabal'}


@lru_cache(maxsize=1)
def _meta():
    return json.loads((asset_dir() / 'canva' / 'probabili.json').read_text(encoding='utf-8'))


def plain(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))


PARTICLES = {'de', 'di', 'da', 'del', 'della', 'dei', 'van', 'von', 'dos', 'das', 'do', 'la', 'le', 'mc', 'mac', 'el', 'al'}


def guest_surname(name):
    """Amichevoli, giocatore fuori rosa: cognome da quello che è stato scritto.
    Si toglie solo il nome di battesimo ("Kevin De Santis" -> "De Santis"); se il testo
    comincia già con il cognome ("De Santis", "Rossi") resta com'è."""
    words = name.split()
    if len(words) < 2 or words[0].casefold() in PARTICLES:
        return name
    return ' '.join(words[1:])


def label_name(player):
    """Nome sull'etichetta: cognome come su Canva, senza accenti."""
    if not getattr(player, 'slug', ''):          # fuori rosa (amichevoli)
        return plain(guest_surname(player.name)).upper()
    if player.slug in SHORT_NAMES:
        return SHORT_NAMES[player.slug].upper()
    singles = [a for a in player.aliases if '.' not in a and ' ' not in a.strip()]
    return plain(singles[-1] if singles else player.name.split()[-1]).upper()


def label_names(players):
    """label_name per ogni giocatore; con due cognomi uguali si aggiunge l'iniziale del nome
    (S. ESPOSITO, P. ESPOSITO)."""
    base = [label_name(p) for p in players]
    labels = list(base)
    for i, (player, lab) in enumerate(zip(players, base)):
        if base.count(lab) > 1:
            first = plain(str(getattr(player, 'name', '') or '')).split()
            if len(first) > 1 and first[0][0].isalpha():
                labels[i] = f'{first[0][0].upper()}. {lab}'
    return labels


def head_photo(player, kit, shirt=None):
    suffix, keeper = PHOTO_KIT[shirt if shirt in PHOTO_KIT else base_kit(kit)]
    folder = asset_dir() / 'players' / player.slug
    tag = keeper if player.role == 'goalkeeper' else suffix
    name = f'{player.slug}_{tag}_pose_01_arms_crossed.png' if tag else f'{player.slug}_pose_01_arms_crossed.png'
    path = folder / name
    if not path.is_file():
        path = folder / f'{player.slug}_pose_01_arms_crossed.png'
    if not path.is_file():
        raise ValueError(f'Foto mancante per {player.name}.')
    return path


def _plate_slices(px, py, pw, ph, hx, hw):
    """Lastra in 3 pezzi (immagine nella regola .plate): lato sinistro da px al taglio della foto,
    fascia interna larga come la foto (hx, hw), lato destro fino a px+pw."""
    left, right, full = PLATE_INNER
    out = []
    for x0, x1, a, b in ((px, hx, 0, left), (hx, hx + hw, left, right), (hx + hw, px + pw, right, full)):
        w = x1 - x0
        if w <= 0:
            continue
        size = w * full / (b - a)                  # larghezza dell'immagine intera a questa scala
        out.append(f'<div class="abs plate" style="left:{x0:.2f}px;top:{py}px;width:{w:.2f}px;height:{ph}px;'
                   f'background-position:{-a * size / full:.2f}px 0;background-size:{size:.2f}px {ph}px"></div>')
    return ''.join(out)


def _rect(base, rel, s=1.0):
    """Riquadro relativo alla carta; s = scala della carta (1 = misura Canva)."""
    return base[0] + rel[0] * s, base[1] + rel[1] * s, rel[2] * s, rel[3] * s


def check_layout(module):
    """Nessuna etichetta deve coprire un'altra carta (testa o etichetta)."""
    meta = _meta()['home']
    boxes = []
    import layouts
    layout = layouts.get(module)
    s = layout['scale']
    for cx, top in layout['cards']:
        boxes.append((_rect((cx, top), meta['box'], s), _rect((cx, top), meta['head_rect'], s)))
    clashes = []
    for i, (label_i, _h) in enumerate(boxes):
        for j, (label_j, head_j) in enumerate(boxes):
            if i == j:
                continue
            for other in ((label_j, head_j) if i < j else (head_j,)):
                x, y, w, h = label_i
                ox, oy, ow, oh = other
                if x < ox + ow and ox < x + w and y < oy + oh and oy < y + h:
                    clashes.append((i, j))
    return clashes


# Storia IG (1080x1920): loghi delle squadre subito sotto la zona alta di Instagram, poi il titolo,
# campo allungato in verticale fino al logo JR in basso. Le card non si deformano: cambia solo
# dove stanno in altezza (e sono un po' più grandi).
STORY_TITLE = 186                  # fine della fascia del titolo nel 3:4
STORY_FIELD_END = 1320             # fondo del campo (col rilievo) nel 3:4
STORY_LOGO_ROW = 110               # storia: loghi delle squadre in alto, sopra il titolo (alti 95)
STORY_TITLE_TOP = STORY_SAFE_TOP + STORY_LOGO_ROW
STORY_FIELD_TOP = STORY_TITLE_TOP + STORY_TITLE
STORY_K = (STORY_SAFE_BOTTOM - 10 - STORY_FIELD_TOP) / (STORY_FIELD_END - STORY_TITLE)
STORY_BIG = 1.06


def story_y(y):
    """Altezza nel 3:4 -> altezza nella storia."""
    if y <= STORY_TITLE:
        return y + STORY_TITLE_TOP
    if y <= STORY_FIELD_END:
        return STORY_FIELD_TOP + (y - STORY_TITLE) * STORY_K
    return STORY_FIELD_TOP + (STORY_FIELD_END - STORY_TITLE) * STORY_K + (y - STORY_FIELD_END)


@lru_cache(maxsize=6)
def story_field_bg(bg_path, kit, logos=()):
    """Sfondo storia: sfondo 9:16 di Meta AI (canva/story/bg_<maglia>.jpg) con sopra titolo, JR
    e campo del 3:4 (maschera del campo), il campo allungato in verticale. Data uri JPEG."""
    import base64
    import io

    import numpy as np
    from PIL import Image, ImageOps
    from graphics.uefa import _pitch_mask

    ready = story_file(f'bg_{kit}', logos)
    if ready is None:
        return story_bg(bg_path)
    page = ImageOps.fit(Image.open(ready).convert('RGB'), (OUT_W, STORY_OUT_H), Image.LANCZOS)
    src = Image.open(bg_path).convert('RGB').resize((OUT_W, OUT_H), Image.LANCZOS)
    mask = _pitch_mask()
    if not isinstance(mask, Image.Image):
        mask = Image.fromarray(np.clip(np.asarray(mask, dtype=np.float32) * 255 + .5, 0, 255).astype('uint8'))
    f = OUT_W / DESIGN_W
    title, end = round(STORY_TITLE * f), round(STORY_FIELD_END * f)
    # titolo senza il JR in alto a destra: nella storia il logo sta in basso (story_jr_html)
    title_mask = mask.crop((0, 0, OUT_W, title))
    title_mask.paste(0, (round(OUT_W * STORY_JR_CUT), 0, OUT_W, title))
    page.paste(src.crop((0, 0, OUT_W, title)), (0, round(STORY_TITLE_TOP * f)), title_mask)
    h = round((end - title) * STORY_K)
    field = src.crop((0, title, OUT_W, end)).resize((OUT_W, h), Image.LANCZOS)
    field_mask = mask.crop((0, title, OUT_W, end)).resize((OUT_W, h), Image.LANCZOS)
    page.paste(field, (0, round(STORY_FIELD_TOP * f)), field_mask)
    buf = io.BytesIO()
    page.save(buf, 'JPEG', quality=95, subsampling=0)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')


def build_html(*, kit, module, players, shirt=None, home_name, home_id, away_name, away_id, layout=None, story=False, **_):
    """story=True: storia IG 9:16 (campo allungato fra le zone di Instagram, vedi story_y)."""
    if kit not in KITS:
        raise ValueError('Maglia non valida.')
    import layouts
    if layouts.sizes(module) is None:
        raise ValueError('Modulo non valido.')
    if len(players) != 11:
        raise ValueError('Servono 11 giocatori.')
    meta = meta_for('probabili', kit, _meta())
    if is_theme(kit):
        meta['bg'] = str(probabili_bg(kit))
    canva = asset_dir() / 'canva'
    plates = data_uri(canva / meta['plates'])
    label = data_uri(canva / meta['label'])
    text = meta['text']
    # Posizioni e grandezza: quelle passate (Modifica), altrimenti salvate o Canva.
    if layout is None:
        import layouts
        layout = layouts.get(module)
    s = layout['scale']
    placed = place_cards(layout['cards'], s * STORY_BIG if story else s)
    if story:
        s *= STORY_BIG
        placed = [(cx, story_y(top)) for cx, top in placed]
    page_h = STORY_H if story else DESIGN_H
    k = meta['head_rect'][2] * s / (HEAD_CROP[2] - HEAD_CROP[0])

    # Amichevoli: solo i nomi, senza foto dei giocatori e senza lastre sfumate (effetto luce).
    names_only = kit == 'friendly'
    cards, labels, names = [], [], []   # lastre+teste sotto, blocchi coi nomi sempre sopra
    shown = label_names(players)
    for i, ((cx, top), player) in enumerate(zip(placed, players)):
        if names_only:
            # Niente foto sopra il nome: l'etichetta sale al centro dello spazio della card,
            # dove starebbe il giocatore (le posizioni salvate restano quelle di sempre).
            top -= FRIENDLY_LIFT * s
        px, py, pw, ph = _rect((cx, top), meta['plates_rect'], s)
        hx, hy, hw, hh = _rect((cx, top), meta['head_rect'], s)
        lx, ly, lw, lh = _rect((cx, top), meta['label_rect'], s)
        if not names_only:
            cards.append(
                _plate_slices(px, py, pw, ph, hx, hw) +
                f'<div class="head" style="left:{hx}px;top:{hy}px;width:{hw}px;height:{hh}px">'
                f'<img src="{data_uri(clean_path(head_photo(player, kit, shirt)))}" style="left:{-HEAD_CROP[0] * k}px;'
                f'top:{-HEAD_CROP[1] * k}px;width:{1254 * k}px;height:{1254 * k}px"></div>'
            )
        # Etichetta: solo il blocco colorato (l'alone dell'immagine Canva resta fuori), con l'ombra vera
        # della regola .lab sotto: sembra appoggiata sul campo invece che incollata.
        bx, by, bw, bh = _rect((cx, top), meta['box'], s)
        labels.append(f'<div class="lab" style="left:{bx:.2f}px;top:{by:.2f}px;width:{bw:.2f}px;height:{bh:.2f}px">'
                      f'<img src="{label}" style="left:{lx - bx:.2f}px;top:{ly - by:.2f}px;width:{lw}px;height:{lh}px">'
                      f'</div>')
        x, base = cx + text['cx'] * s, top + text['base'] * s
        t = (f'<text x="{x}" y="{base}" text-anchor="middle" font-family="{NAME_FONT}" font-weight="500" '
             f'font-size="{NAME_SIZE * s}" letter-spacing="{NAME_SPACING * s}" data-fit="{NAME_MAX_W * s}">'
             f'{esc(shown[i])}</text>')
        if 'texture' in text:
            bx, by, bw, bh = _rect((cx, top), meta['box'], s)
            names.append(f'<clipPath id="n{i}">{t}</clipPath><image href="{data_uri(canva / text["texture"])}" '
                         f'x="{bx}" y="{by}" width="{bw}" height="{bh}" preserveAspectRatio="none" '
                         f'clip-path="url(#n{i})"/>')
        else:
            names.append(t.replace('<text ', f'<text fill="{text["color"]}" ', 1))

    boxes = [(x, STORY_SAFE_TOP + 5, size) for x, y, size in meta['logos']] if story else meta['logos']
    logos = ''.join(
        f'<div class="logo" style="left:{x}px;top:{y}px;width:{size}px;height:{size}px;background:{logo_fill(meta, kit, text.get('texture'))};'
        f'--m:url({data_uri(team_logo(name, team_id))})"></div>'
        for (x, y, size), (name, team_id) in zip(boxes, ((home_name, home_id), (away_name, away_id)))
    )
    poppins = data_uri(asset_dir() / 'fonts' / 'Poppins-Medium.ttf')
    bg = (story_field_bg(str(canva / meta['bg']), kit, tuple((x, y, x + s, y + s) for x, y, s in boxes)) if story
          else data_uri(canva / meta['bg']))
    bg = f'<img class="abs" src="{bg}" style="left:0;top:0;width:{DESIGN_W}px;height:{page_h}px">'
    body = (f'{bg}{"".join(cards)}{"".join(labels)}{logos}'
            f'<svg width="{DESIGN_W}" height="{page_h}" viewBox="0 0 {DESIGN_W} {page_h}">{"".join(names)}</svg>')
    if story:
        body += story_jr_html(meta.get('logo_color') or '#121212')

    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{DESIGN_W}px;height:{page_h}px;overflow:hidden;background:#fff}}
.abs{{position:absolute}}
.plate{{background-image:url({plates});background-repeat:no-repeat}}
.head{{position:absolute;overflow:hidden}} .head img{{position:absolute}}
.lab{{position:absolute;overflow:hidden;box-shadow:0 1px 1px rgba(0,0,0,.40),0 3px 5px rgba(0,0,0,.26),
0 10px 16px -2px rgba(0,0,0,.24),0 22px 34px -6px rgba(0,0,0,.20)}} .lab img{{position:absolute}}
.logo{{position:absolute;-webkit-mask:var(--m) center/100% 100% no-repeat;mask:var(--m) center/100% 100% no-repeat}}
@font-face{{font-family:'Poppins';font-weight:500;src:url({poppins})}}
svg{{position:absolute;left:0;top:0}}
</style></head><body>
{body}
<script>
// Nomi lunghi: si stringono per restare dentro l'etichetta.
document.fonts.ready.then(() => document.querySelectorAll('text[data-fit]').forEach(t => {{
  const max = Number(t.dataset.fit), w = t.getComputedTextLength();
  if (w > max) {{ t.setAttribute('textLength', max); t.setAttribute('lengthAdjust', 'spacingAndGlyphs'); }}
}}));
</script>
</body></html>'''


def render(**kwargs):
    return render_html(build_html(**kwargs), page=(DESIGN_W, STORY_H) if kwargs.get('story') else None)
