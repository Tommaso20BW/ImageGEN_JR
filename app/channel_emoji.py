"""Impostazioni › Emoji del canale: tutte le emoji personalizzate che ImageGEN mette nei testi Telegram,
una riga per emoji con i punti dove si usa (DAZN: Fonti delle News e Matchday...).

Cambiarne una vale ovunque: la scelta (emoji del JR Pack) si salva in team_overrides/channel_emoji.json
(repo degli asset, {id di base: {id, emoji, pack, index}}) e ogni testo che parte per Telegram passa da
apply(), che mette l'id nuovo al posto di quello di base. Anche l'anteprima della mini app la usa.
"""
import json
import os
import re
import threading
from pathlib import Path

import team_emoji

MANUAL = 'team_overrides/channel_emoji.json'
_lock = threading.Lock()
_cache = {}
_TAG = re.compile(r'(<tg-emoji emoji-id=\\?")(\d+)(\\?")')     # anche dentro un JSON (album: \")
_EMOJI = re.compile(r'<tg-emoji emoji-id="(\d+)">(.*?)</tg-emoji>', re.S)

# Nomi delle emoji delle didascalie (caption.py).
CAPTION_LABELS = {
    'SIGN': 'Firma 👉 @Juventus_Reborn', 'E_NEWS': 'Notizia 📰', 'E_STATS': 'Statistiche', 'E_DAY': 'Giornata',
    'E_ITA': 'Serie A', 'E_CI': 'Coppa Italia', 'E_UEFA': 'Europa League', 'E_UCL': 'Champions League',
    'E_UECL': 'Conference League', 'E_FRIENDLY': 'Amichevole', 'E_HOME': 'In casa', 'E_TV': 'Canale TV',
    'E_UP': 'Aggiornamento 🆙', 'E_FIRE': 'Fuoco', 'E_VS': 'Sfida ⚔️', 'E_AWAY': 'Trasferta ✈️', 'E_TIME': 'Orario',
    'E_PHONE': 'Fonte 📲', 'E_OFFICIAL': 'Ufficiale ✅', 'E_NEW': 'Novità 🆕', 'E_CHECK': 'Spunta ☑️',
    'E_NOTE': 'Nota 📝', 'E_WORLD': 'Mondo 🌍', 'E_CAKE': 'Compleanno 🎂', 'E_STAR': 'Stella ⭐️', 'E_TOP': 'Top 🔝',
    'E_EYES': 'Occhi 👀', 'E_SOURCE': 'Fabrizio Romano', 'E_SIGNED': 'Firma del contratto ✍️',
}
# Sezioni della pagina, in ordine.
SECTIONS = ('Grafiche e didascalie', 'Fonti delle News', 'Probabili formazioni', 'Bandiere', 'Dichiarazioni',
            'News: emoji del testo')


def _flag(code):
    if len(code) == 2 and code.isalpha():
        return ''.join(chr(0x1F1E6 + ord(c) - 65) for c in code.upper())
    return {'GB-ENG': '\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F'}.get(code, code)


def _parse(html):
    m = _EMOJI.search(str(html or ''))
    return (m.group(1), m.group(2)) if m else (None, '')


def catalog():
    """[(id di base, nome, simbolo di riserva, dove si usa)] di tutte le emoji personalizzate del codice."""
    import caption
    import dichiarazioni as dich
    import notizie
    out = []
    for name, label in CAPTION_LABELS.items():
        eid, fb = _parse(getattr(caption, name, ''))
        if eid:
            out.append((eid, label, fb, 'Grafiche e didascalie'))
    for _key, (label, html, _x) in caption.PXI_SOURCES.items():
        eid, fb = _parse(html)
        if eid:
            out.append((eid, label, fb, 'Probabili formazioni'))
    for name, (eid, kind, _x) in notizie.sources().items():
        if eid:
            out.append((eid, name, kind, 'Fonti delle News'))
    for kind, (eid, fb) in notizie._SOURCE_EMOJI.items():
        out.append((eid, {'📲': 'Fonte 📲', '📰': 'Giornale 📰', '🖥': 'Video 🖥'}.get(kind, kind), fb, 'Fonti delle News'))
    for code, eid in caption.FLAGS.items():
        out.append((eid, f'Bandiera {_flag(code)}', _flag(code), 'Bandiere'))
    for fb, eid in dich.CUSTOM_EMOJI.items():
        out.append((eid, fb, fb, 'Dichiarazioni'))
    for code, eid in dich.CHANNEL_FLAGS.items():
        out.append((eid, f'Bandiera {_flag(code)}', _flag(code), 'Dichiarazioni'))
    for fb, eid in notizie._emoji_table().items():
        out.append((str(eid), fb, fb, 'News: emoji del testo'))
    return out


def manual_rows(assets=None):
    """{id di base: {id, emoji, pack, index}} scelte in Impostazioni (letto di nuovo solo se il file cambia)."""
    path = Path(assets or team_emoji._assets()) / MANUAL
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {}
    hit = _cache.get(str(path))
    if not hit or hit[0] != stamp:
        hit = _cache[str(path)] = (stamp, team_emoji._read(path, {}).get('emoji') or {})
    return hit[1]


def apply(html, assets=None):
    """Testo Telegram con le emoji cambiate in Impostazioni al posto di quelle di base."""
    if 'tg-emoji' not in str(html or ''):
        return html
    try:
        rows = manual_rows(assets)
    except Exception:  # noqa: BLE001 - senza asset restano quelle di base
        return html
    if not rows:
        return html
    return _TAG.sub(lambda m: m.group(1) + str((rows.get(m.group(2)) or {}).get('id') or m.group(2)) + m.group(3), html)


def mapping(assets=None):
    """{id di base: id in uso} per le emoji cambiate."""
    return {k: str(v.get('id')) for k, v in manual_rows(assets).items() if v.get('id')}


def rows(assets=None):
    """Elenco per la mini app: una riga per emoji (stesso id = stessa riga, con tutti i punti dove si usa)."""
    assets = Path(assets or team_emoji._assets())
    manual = manual_rows(assets)
    info = team_emoji.packs_info(assets)
    jr = {e['id']: e.get('index') for e in (info.get(team_emoji.OWN_PACK) or {}).get('items', [])}
    by_id = {}
    for eid, label, fb, use in catalog():
        row = by_id.setdefault(eid, {'id': eid, 'label': label, 'fallback': fb, 'uses': [], 'section': use})
        if use not in row['uses']:
            row['uses'].append(use)
    out = []
    for row in by_id.values():
        pick = manual.get(row['id']) or {}
        current = str(pick.get('id') or row['id'])
        out.append({**row, 'current': current, 'manual': bool(pick), 'index': jr.get(current),
                    'in_pack': row['id'] in jr})
    order = {s: n for n, s in enumerate(SECTIONS)}
    return sorted(out, key=lambda r: (order.get(r['section'], 99), r['label'].casefold()))


def save(request, assets=None, env=None):
    """{id (di base), index (JR Pack)} = emoji scelta; {id, reset: true} = torna a quella di base."""
    import team_settings
    env = os.environ if env is None else env
    assets = Path(assets or team_emoji._assets())
    base = str(request.get('id') or '')
    if not base.isdigit():
        raise ValueError('Emoji mancante.')
    with _lock:
        rows_ = dict(manual_rows(assets))
        if request.get('reset'):
            rows_.pop(base, None)
        else:
            item = next((e for e in (team_emoji.packs_info(assets).get(team_emoji.OWN_PACK) or {}).get('items', [])
                         if e.get('index') == request.get('index')), None)
            if not item:
                raise ValueError('Emoji non trovata nel JR Pack.')
            if item['id'] == base:
                rows_.pop(base, None)                      # scelta quella di base: niente da ricordare
            else:
                rows_[base] = {'id': item['id'], 'emoji': item.get('emoji') or '', 'pack': team_emoji.OWN_PACK,
                               'index': item.get('index')}
        text = json.dumps({'version': 1, 'emoji': dict(sorted(rows_.items()))}, ensure_ascii=False, indent=1) + '\n'
        path = assets / MANUAL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        _cache.pop(str(path), None)
        ok, why = team_settings._commit({MANUAL: text.encode('utf-8')}, 'Emoji del canale (mini app ImageGen)', env)
    return {'remote': ok, 'warning': '' if ok else why}
