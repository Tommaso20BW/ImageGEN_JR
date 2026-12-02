"""Emoji personalizzate per le anteprime della Mini App: il testo Telegram ha <tg-emoji emoji-id="...">,
qui diventa {id: miniatura} (data URI WebP) da mettere al posto del simbolo di riserva.

Da dove: prima le griglie dei pack delle squadre (team_emoji, già sul disco); le altre (emoji del
canale) si chiedono una volta a Telegram (getCustomEmojiStickers + miniatura) e restano nella cache
sul disco. Se qualcosa non va, l'emoji manca e nella Mini App resta il simbolo normale.
"""
import base64
import io
import json
import re
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SIZE = 64
CACHE = Path(tempfile.gettempdir()) / 'imagegen_jr_emoji'
_ids = re.compile(r'<tg-emoji emoji-id="(\d+)"')
_memory = {}
_failed = set()
_lock = threading.Lock()


def ids_in(html):
    return list(dict.fromkeys(_ids.findall(str(html or ''))))


def _data_uri(raw):
    return 'data:image/webp;base64,' + base64.b64encode(raw).decode('ascii')


def _from_packs(wanted):
    import team_emoji
    try:
        assets = team_emoji._assets()
        info = team_emoji.packs_info(assets)
    except Exception:
        return {}
    where = {e['id']: (p, e.get('index')) for p, m in info.items() for e in m.get('items', [])}
    out = {}
    for i in wanted:
        if i in where:
            thumb = team_emoji._thumb(assets, info, *where[i])
            if thumb:
                out[i] = thumb
    return out


def _webp(raw):
    from PIL import Image
    image = Image.open(io.BytesIO(raw)).convert('RGBA')
    image.thumbnail((SIZE, SIZE), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, 'WEBP', quality=85)
    return out.getvalue()


def _from_telegram(telegram, wanted):
    stickers = telegram.call('getCustomEmojiStickers', {'custom_emoji_ids': json.dumps(wanted)}, timeout=10) or []
    jobs = {}
    for st in stickers:
        cid = str(st.get('custom_emoji_id') or '')
        thumb = (st.get('thumbnail') or {}).get('file_id')
        static = not st.get('is_animated') and not st.get('is_video')
        file_id = thumb or (st.get('file_id') if static else None)
        if cid and file_id:
            jobs[cid] = file_id

    def one(item):
        cid, file_id = item
        try:
            raw = _webp(telegram.download(file_id, limit=2 * 1024 * 1024))
        except Exception:
            return cid, None
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            (CACHE / f'{cid}.webp').write_bytes(raw)
        except OSError:
            pass
        return cid, _data_uri(raw)

    with ThreadPoolExecutor(max_workers=8) as pool:
        return {cid: uri for cid, uri in pool.map(one, jobs.items()) if uri}


ANIM_LIMIT = 512 * 1024
_anim_failed = set()


def _anim_file(cid):
    for ext in ('json', 'webm'):
        path = CACHE / 'anim' / f'{cid}.{ext}'
        if path.is_file():
            return ext, path
    return None, None


def _anim_entry(ext, raw):
    if ext == 'json':
        return {'t': 'lottie', 'd': raw.decode('utf-8')}
    return {'t': 'webm', 'd': 'data:video/webm;base64,' + base64.b64encode(raw).decode('ascii')}


def animations(ids, telegram=None):
    """{id: {t: 'lottie', d: JSON Lottie} | {t: 'webm', d: data URI}} per le emoji animate di `ids`;
    le statiche e quelle non trovate mancano. I file restano nella cache sul disco."""
    import gzip
    out, missing = {}, []
    for i in dict.fromkeys(ids):
        ext, path = _anim_file(i)
        if path:
            out[i] = _anim_entry(ext, path.read_bytes())
        elif i not in _anim_failed:
            missing.append(i)
    if not missing or telegram is None:
        return _zoomed(out)
    try:
        stickers = telegram.call('getCustomEmojiStickers', {'custom_emoji_ids': json.dumps(missing[:200])},
                                 timeout=10) or []
    except Exception:  # noqa: BLE001 - rete: si riprova la prossima volta
        return _zoomed(out)
    jobs = {}
    for st in stickers:
        cid = str(st.get('custom_emoji_id') or '')
        if cid and (st.get('is_animated') or st.get('is_video')):
            jobs[cid] = ('json' if st.get('is_animated') else 'webm', st['file_id'])
    with _lock:
        _anim_failed.update(i for i in missing[:200] if i not in jobs)   # statiche: niente da animare

    def one(item):
        cid, (ext, file_id) = item
        try:
            raw = telegram.download(file_id, limit=ANIM_LIMIT)
            if ext == 'json':
                raw = gzip.decompress(raw)
                json.loads(raw)
        except Exception:  # noqa: BLE001 - resta la miniatura ferma
            return cid, None
        try:
            (CACHE / 'anim').mkdir(parents=True, exist_ok=True)
            (CACHE / 'anim' / f'{cid}.{ext}').write_bytes(raw)
        except OSError:
            pass
        return cid, _anim_entry(ext, raw)

    with ThreadPoolExecutor(max_workers=8) as pool:
        out.update({cid: v for cid, v in pool.map(one, jobs.items()) if v})
    return _zoomed(out)


def _zoomed(anim):
    """Aggiunge 'z' (ingrandimento) alle animazioni dei pack con il bordo vuoto (emoji classiche)."""
    try:
        import team_emoji
        zoom = team_emoji.pack_zoom(list(anim))
    except Exception:  # noqa: BLE001 - senza packs.json: grandezza com'è
        zoom = {}
    return {i: ({**a, 'z': zoom[i]} if i in zoom else a) for i, a in anim.items()}


def thumbs(html, telegram=None):
    """{id: data URI} per le emoji personalizzate di `html` (quelle che si trovano)."""
    wanted = ids_in(html)
    with _lock:
        out = {i: _memory[i] for i in wanted if i in _memory}
    missing = [i for i in wanted if i not in out]
    if missing:                                     # prima i pack (miniature già alla grandezza giusta)
        out.update(_from_packs(missing))
        missing = [i for i in missing if i not in out]
    for i in list(missing):
        path = CACHE / f'{i}.webp'
        if path.is_file():
            out[i] = _data_uri(path.read_bytes())
    missing = [i for i in missing if i not in out and i not in _failed]
    if missing and telegram is not None:
        try:
            got = _from_telegram(telegram, missing[:200])
            with _lock:
                _failed.update(i for i in missing if i not in got)   # Telegram non le ha: non richiederle
        except Exception:
            got = {}                                                  # rete: si riprova la prossima volta
        out.update(got)
    with _lock:
        _memory.update(out)
    return out
