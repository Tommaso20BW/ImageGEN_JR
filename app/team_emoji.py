"""Emoji personalizzate delle squadre, per le didascalie e Impostazioni › squadra › Emoji.

Tutto nella cartella degli asset (repo LiveScore_Assets_JR):
  team_emoji/auto.json       scelta automatica (la aggiorna a ogni stagione tools/emoji_squadre.py)
  team_emoji/packs.json      emoji di ogni pack, in ordine; packs/<pack>.webp le miniature
  team_overrides/emoji.json  scelte fatte a mano in Impostazioni (vincono sulla automatica)
Chiave della squadra: slug FCLogo, oppure la chiave new:... delle squadre aggiunte da te.
"""
import base64
import io
import json
import os
import threading
from pathlib import Path

AUTO = 'team_emoji/auto.json'
PACKS = 'team_emoji/packs.json'
MANUAL = 'team_overrides/emoji.json'
_lock = threading.Lock()


def _assets():
    from graphics.common import asset_dir
    return Path(asset_dir())


def _read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def _norm(name):
    return ' '.join(str(name or '').casefold().split())


def auto_rows(assets=None):
    return _read((assets or _assets()) / AUTO, {}).get('teams') or {}


def manual_rows(assets=None):
    return _read((assets or _assets()) / MANUAL, {}).get('teams') or {}


def key_of(team):
    return str(team.get('slug') or team.get('override_key') or team.get('key') or '')


def current(team, assets=None, auto=None, manual=None):
    """Riga in uso per la squadra: {'id', 'emoji', 'pack', 'index', 'manual'} oppure None."""
    if not isinstance(team, dict):
        return None
    assets = assets or _assets()
    auto = auto_rows(assets) if auto is None else auto
    manual = manual_rows(assets) if manual is None else manual
    key = key_of(team)
    if not key or (key not in auto and key not in manual):
        names = {_norm(n) for n in [team.get('name'), team.get('display_name'), *(team.get('aliases') or [])] if n}
        key = next((k for k, r in auto.items() if names & {_norm(n) for n in [r.get('name'), *(r.get('aliases') or [])]}), '')
    if key in manual:
        row = manual[key]
        return None if row.get('none') or not row.get('id') else {**row, 'manual': True}
    row = auto.get(key)
    return {**row, 'manual': False} if row and row.get('id') else None


def find(team, assets=None):
    """(id, simbolo di riserva) dell'emoji della squadra, oppure None (nel testo resta 🆚)."""
    try:
        row = current(team, assets)
    except Exception:
        return None
    return (str(row['id']), row.get('emoji') or '🆚') if row else None


# ---------- Impostazioni › Emoji squadre ----------

def packs_info(assets=None):
    return _read((assets or _assets()) / PACKS, {})


_sheets = {}


def _sheet(path):
    """Griglia del pack aperta una volta sola (si riapre se il file cambia)."""
    from PIL import Image
    stamp = path.stat().st_mtime
    hit = _sheets.get(str(path))
    if not hit or hit[0] != stamp:
        image = Image.open(path)
        image.load()
        hit = _sheets[str(path)] = (stamp, image)
    return hit[1]


def _thumb(assets, info, pack, index):
    """Miniatura (data URI WebP) di una emoji, ritagliata dalla griglia del pack."""
    meta = info.get(pack) or {}
    pos = next((n for n, e in enumerate(meta.get('items', [])) if e.get('index') == index), None)
    if pos is None:
        return ''
    cell, cols = int(meta.get('cell', 64)), int(meta.get('cols', 12))
    try:
        sheet = _sheet(Path(assets) / 'team_emoji' / meta['file'])
    except (OSError, KeyError, ValueError):
        return ''
    x, y = (pos % cols) * cell, (pos // cols) * cell
    pad = _pad(sheet, x, y, cell, pack)                 # bordo vuoto del pack: via, così è grande come le altre
    out = io.BytesIO()
    image = sheet.crop((x + pad, y + pad, x + cell - pad, y + cell - pad))
    if pad:
        from PIL import Image
        image = image.resize((cell, cell), Image.LANCZOS)
    image.save(out, 'WEBP', quality=85)
    return 'data:image/webp;base64,' + base64.b64encode(out.getvalue()).decode('ascii')


CELL, COLS = 64, 12
OWN_PACK = 'AroundJuventus'      # JR Pack
# Pack da cui si scelgono le emoji del canale e delle fonti (tasto Aggiorna pack). RestrictedEmoji non ha
# squadre: non compare tra i pack delle squadre e il workflow Emoji squadre lo lascia com'è.
CHANNEL_PACKS = {OWN_PACK: 'JR Pack', 'RestrictedEmoji': 'Emoji Animate'}
NOT_FOR_TEAMS = {'RestrictedEmoji'}
# Bordo vuoto attorno alle emoji di un pack (parte della cella): le Emoji Animate (RestrictedEmoji) occupano ~78% della cella,
# quelle personalizzate quasi tutta. Nelle miniature e nelle animazioni si toglie, così hanno la stessa grandezza.
PACK_PAD = {'RestrictedEmoji': 7 / 64}


def _pad(sheet, x, y, cell, pack):
    """Bordo da togliere attorno all'emoji della cella (x, y): quello del pack (PACK_PAD), ma mai più del suo
    bordo vuoto vero, se no l'emoji resta tagliata (✅ e 📈 delle Emoji Animate arrivano a 3-5 px dal bordo)."""
    base = round(cell * PACK_PAD.get(pack, 0))
    if not base:
        return 0
    box = sheet.crop((x, y, x + cell, y + cell)).convert('RGBA').getchannel('A').point(lambda v: 255 if v > 8 else 0)
    bbox = box.getbbox()
    if not bbox:
        return base
    return max(0, min(base, bbox[0], bbox[1], cell - bbox[2], cell - bbox[3]))


def pack_zoom(ids, assets=None):
    """{id: ingrandimento} per le emoji di `ids` che stanno in un pack con il bordo vuoto (PACK_PAD)."""
    wanted, out = set(ids), {}
    if not wanted:
        return out
    assets = assets or _assets()
    info = packs_info(assets)
    for pack in PACK_PAD:
        meta = info.get(pack) or {}
        cell, cols = int(meta.get('cell', 64)), int(meta.get('cols', 12))
        try:
            sheet = _sheet(Path(assets) / 'team_emoji' / meta['file'])
        except (OSError, KeyError, ValueError):
            sheet = None
        for pos, e in enumerate(meta.get('items', [])):
            if e.get('id') in wanted:
                x, y = (pos % cols) * cell, (pos // cols) * cell
                pad = _pad(sheet, x, y, cell, pack) if sheet else round(cell * PACK_PAD[pack])
                if pad:
                    out[e['id']] = round(cell / (cell - 2 * pad), 3)
    return out


def channel_packs(assets=None):
    """[{pack, name, count}] dei pack del canale già letti (in packs.json)."""
    info = packs_info(assets)
    return [{'pack': p, 'name': n, 'count': len((info.get(p) or {}).get('items', []))}
            for p, n in CHANNEL_PACKS.items() if p in info]


def channel_item(pack, index, assets=None):
    """Emoji `index` del pack del canale `pack` ({id, emoji, index}), o ValueError."""
    pack = pack or OWN_PACK
    if pack not in CHANNEL_PACKS:
        raise ValueError('Pack non valido.')
    item = next((e for e in (packs_info(assets).get(pack) or {}).get('items', []) if e.get('index') == index), None)
    if not item:
        raise ValueError(f'Emoji non trovata nel pack {CHANNEL_PACKS[pack]}.')
    return item


_faces_cache = {}


def player_faces(assets=None):
    """Id delle facce dei giocatori nel JR Pack (quelle con una bandiera o una persona come simbolo, prime 35)
    e quelle di player_emoji: si usano solo per il giocatore giusto, mai come emoji qualsiasi."""
    try:
        stamp = (Path(assets or _assets()) / PACKS).stat().st_mtime
    except Exception:  # noqa: BLE001
        stamp = None
    if _faces_cache.get('stamp') == stamp and 'ids' in _faces_cache:
        return _faces_cache['ids']
    out = set()
    try:
        import player_emoji
        out.update(str(v[1]) for v in player_emoji.DEFAULTS.values() if v and v[1])
    except Exception:  # noqa: BLE001
        pass
    try:
        for e in (packs_info(assets).get(OWN_PACK) or {}).get('items', []):
            if 1 <= (e.get('index') or 0) <= 34:
                out.add(str(e.get('id')))
    except Exception:  # noqa: BLE001
        pass
    _faces_cache.update(stamp=stamp, ids=out)
    return out


_flag_cache = {}


def pack_flag(char, assets=None):
    """Id della bandiera `char` (🇫🇷) nel pack RestrictedEmoji, '' se non c'è."""
    try:
        path = Path(assets or _assets()) / PACKS
        stamp = path.stat().st_mtime
    except Exception:  # noqa: BLE001
        return ''
    hit = _flag_cache.get(str(path))
    if not hit or hit[0] != stamp:
        flags = {}
        for e in (packs_info(assets).get('RestrictedEmoji') or {}).get('items', []):
            flags.setdefault(str(e.get('emoji') or '').replace('\ufe0f', ''), str(e.get('id')))
        hit = _flag_cache[str(path)] = (stamp, flags)
    return hit[1].get(str(char or '').replace('\ufe0f', ''), '')


def channel_where(assets=None):
    """{id emoji: (pack, index)} dei pack del canale (prima il JR Pack)."""
    info = packs_info(assets)
    out = {}
    for p in CHANNEL_PACKS:
        for e in (info.get(p) or {}).get('items', []):
            out.setdefault(e.get('id'), (p, e.get('index')))
    return out


def build_sprite(images, cell=CELL, cols=COLS):
    """Miniature (bytes, nell'ordine del pack) -> griglia WebP, cell px a cella, cols per riga."""
    from PIL import Image
    rows = max(1, (len(images) + cols - 1) // cols)
    sheet = Image.new('RGBA', (cols * cell, rows * cell))
    for n, raw in enumerate(images):
        if not raw:
            continue
        try:
            im = Image.open(io.BytesIO(raw)).convert('RGBA')
        except Exception:  # noqa: BLE001 - miniatura animata o rotta: cella vuota
            continue
        im.thumbnail((cell, cell), Image.LANCZOS)
        x, y = (n % cols) * cell, (n // cols) * cell
        sheet.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2), im)
    out = io.BytesIO()
    sheet.save(out, 'WEBP', quality=82, method=6)
    return out.getvalue()


def refresh_pack(assets, sticker_set, download, pack=OWN_PACK, name='JR Pack'):
    """Pack riletto da Telegram (risposta di getStickerSet): se ha emoji nuove o tolte rifà la sua griglia
    e la sua voce in packs.json (gli altri pack e le squadre restano com'erano).
    Ritorna {changed, count, before, files: {percorso nel repo degli asset: bytes}}."""
    base = Path(assets) / 'team_emoji'
    index = _read(base / 'packs.json', {})
    items, thumbs = [], {}
    for n, st in enumerate(sticker_set.get('stickers') or []):
        i = st.get('custom_emoji_id')
        if i:
            items.append({'id': i, 'emoji': st.get('emoji') or '', 'index': n})
            thumbs[i] = (st.get('thumbnail') or {}).get('file_id') or st['file_id']
    old = (index.get(pack) or {}).get('items', [])
    out = {'changed': False, 'count': len(items), 'before': len(old), 'files': {}}
    if not items:
        raise ValueError('Pack vuoto o non letto.')
    if [(e['id'], e.get('index')) for e in old] == [(e['id'], e['index']) for e in items]             and (base / f'packs/{pack}.webp').is_file():
        return out

    def raw(i):
        try:
            return download(thumbs[i])
        except Exception:  # noqa: BLE001 - miniatura non scaricata: cella vuota
            return None

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=16) as pool:
        sprite = build_sprite(list(pool.map(raw, [e['id'] for e in items])))
    index[pack] = {'name': (index.get(pack) or {}).get('name') or name, 'cell': CELL, 'cols': COLS,
                   'file': f'packs/{pack}.webp', 'items': items}
    text = (json.dumps(index, ensure_ascii=False, indent=1) + '\n').encode('utf-8')
    (base / 'packs').mkdir(parents=True, exist_ok=True)
    (base / f'packs/{pack}.webp').write_bytes(sprite)
    (base / 'packs.json').write_bytes(text)
    out.update(changed=True, files={f'team_emoji/packs/{pack}.webp': sprite, PACKS: text})
    return out


def refresh_own_pack(telegram, assets=None, env=None):
    """Impostazioni › Aggiorna pack: rilegge i pack del canale (JR Pack, RestrictedEmoji) e li salva anche
    nel repo degli asset. Ritorna {changed, packs: [{pack, name, count, before, changed, error?}]}."""
    import team_settings
    env = os.environ if env is None else env
    assets = Path(assets or _assets())
    rows, files = [], {}
    with _lock:
        for pack, name in CHANNEL_PACKS.items():
            try:
                info = telegram.call('getStickerSet', {'name': pack})
                result = refresh_pack(assets, info or {}, telegram.download, pack, name)
            except Exception as exc:  # noqa: BLE001 - un pack non letto non ferma l'altro
                rows.append({'pack': pack, 'name': name, 'changed': False, 'error': str(exc)[:200]})
                continue
            files.update(result.pop('files', {}))
            rows.append({'pack': pack, 'name': name, **result})
        if all(r.get('error') for r in rows):
            raise ValueError('Pack non letti: ' + rows[0]['error'])
        ok, why = True, ''
        if files:
            ok, why = team_settings._commit(files, 'Emoji: pack del canale aggiornati (mini app ImageGen)', env)
    return {'changed': bool(files), 'packs': rows, 'remote': ok, 'warning': '' if ok else why}


def resolve_key(team, auto, manual):
    """Chiave della squadra in auto.json / emoji.json (slug FCLogo o new:...), anche partendo dal nome."""
    key = key_of(team)
    if key and (key in auto or key in manual):
        return key
    names = {_norm(n) for n in [team.get('name'), team.get('display_name'), *(team.get('aliases') or [])] if n}
    return next((k for k, r in auto.items() if names & {_norm(n) for n in [r.get('name'), *(r.get('aliases') or [])]}),
                next((k for k, r in manual.items() if names & {_norm(r.get('name'))}), key))


def team_detail(team, assets=None):
    """Pagina Emoji di una squadra: emoji in uso, quella automatica, le consigliate e l'elenco dei pack."""
    assets = assets or _assets()
    info = packs_info(assets)
    auto, manual = auto_rows(assets), manual_rows(assets)
    key = resolve_key(team or {}, auto, manual)
    where = {e['id']: (p, e.get('index')) for p, m in info.items() for e in m.get('items', [])}

    def cell(pack, index, **extra):
        return {'pack': pack, 'name': (info.get(pack) or {}).get('name') or pack, 'index': index,
                'thumb': _thumb(assets, info, pack, index), **extra}

    row = current({'key': key}, assets, auto, manual) if key else None
    base = auto.get(key) or {}
    suggest = []
    for s in base.get('suggest') or []:
        if s.get('id') in where and (s.get('score') or 0) >= 0.95:   # solo quelle quasi identiche al logo
            suggest.append(cell(*where[s['id']], score=s.get('score')))
    return {'key': key,
            'current': cell(row['pack'], row.get('index')) if row and row.get('pack') in info else None,
            'manual': key in manual,
            'auto': cell(base['pack'], base.get('index')) if base.get('id') and base.get('pack') in info else None,
            'suggest': suggest,
            'packs': [{'pack': p, 'name': m.get('name') or p, 'count': len(m.get('items', []))} for p, m in info.items()
                      if p not in NOT_FOR_TEAMS]}


def pack_sheet(pack, assets=None):
    """Griglia del pack per il selettore: immagine (data URI) e emoji in ordine."""
    assets = assets or _assets()
    meta = packs_info(assets).get(pack)
    if not meta:
        raise ValueError('Pack non trovato.')
    raw = (Path(assets) / 'team_emoji' / meta['file']).read_bytes()
    return {'pack': pack, 'name': meta.get('name') or pack, 'cell': meta.get('cell', 64), 'cols': meta.get('cols', 12),
            'items': [{'index': e.get('index')} for e in meta.get('items', [])],
            'sprite': 'data:image/webp;base64,' + base64.b64encode(raw).decode('ascii')}


def save(request, assets=None, env=None):
    """{key, name, pack, index} = emoji scelta; {key, none: true} = 🆚; {key, reset: true} = automatica.
    Salva in team_overrides/emoji.json (copia locale subito, poi un commit nel repo degli asset)."""
    import team_settings
    env = os.environ if env is None else env
    assets = assets or _assets()
    key = str(request.get('key') or '').strip()
    if not key:
        raise ValueError('Squadra mancante.')
    with _lock:
        rows = dict(manual_rows(assets))
        if request.get('reset'):
            rows.pop(key, None)
        elif request.get('none'):
            rows[key] = {'name': str(request.get('name') or ''), 'none': True}
        else:
            pack, index = str(request.get('pack') or ''), request.get('index')
            item = next((e for e in (packs_info(assets).get(pack) or {}).get('items', []) if e.get('index') == index), None)
            if not item:
                raise ValueError('Emoji non trovata nel pack.')
            rows[key] = {'name': str(request.get('name') or ''), 'id': item['id'], 'emoji': item.get('emoji') or '',
                         'pack': pack, 'index': index}
        text = json.dumps({'version': 1, 'teams': dict(sorted(rows.items()))}, ensure_ascii=False, indent=1) + '\n'
        path = Path(assets) / MANUAL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        label = request.get('name') or key
        ok, why = team_settings._commit({MANUAL: text.encode('utf-8')}, f'Emoji squadre: {label} (mini app ImageGen)', env)
    return {'remote': ok, 'warning': '' if ok else why}
