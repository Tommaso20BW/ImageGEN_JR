"""Impostazioni › Emoji del canale: le emoji personalizzate che ImageGEN mette nei testi Telegram, divise in
Competizioni, Grafiche e didascalie, Bandiere (una riga per paese), Dichiarazioni ed Emoji del testo.
Le emoji delle fonti si cambiano in Fonti delle News (anche loro passano da qui).

Cambiarne una vale ovunque: la scelta (emoji del JR Pack o di RestrictedEmoji) si salva in team_overrides/channel_emoji.json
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

# Emoji delle didascalie (caption.py): sezione e nome. Le fonti (Romano...) stanno in Fonti delle News.
CAPTION_LABELS = {
    'E_ITA': ('Competizioni', 'Serie A'), 'E_CI': ('Competizioni', 'Coppa Italia'),
    'E_UCL': ('Competizioni', 'Champions League'), 'E_UEFA': ('Competizioni', 'Europa League'),
    'E_UECL': ('Competizioni', 'Conference League'), 'E_FRIENDLY': ('Competizioni', 'Amichevole'),
    'SIGN': ('Grafiche e didascalie', 'Firma 👉 @Juventus_Reborn'), 'E_NEWS': ('Grafiche e didascalie', 'Notizia'),
    'E_STATS': ('Grafiche e didascalie', 'Statistiche'), 'E_DAY': ('Grafiche e didascalie', 'Giornata'),
    'E_HOME': ('Grafiche e didascalie', 'In casa'), 'E_AWAY': ('Grafiche e didascalie', 'Trasferta'),
    'E_VS': ('Grafiche e didascalie', 'Sfida'), 'E_TIME': ('Grafiche e didascalie', 'Orario'),
    'E_TV': ('Grafiche e didascalie', 'Canale TV'), 'E_UP': ('Grafiche e didascalie', 'Aggiornamento'),
    'E_FIRE': ('Grafiche e didascalie', 'Fuoco'), 'E_PHONE': ('Grafiche e didascalie', 'Fonte (social)'),
    'E_OFFICIAL': ('Grafiche e didascalie', 'Ufficiale'), 'E_NEW': ('Grafiche e didascalie', 'Novità'),
    'E_CHECK': ('Grafiche e didascalie', 'Spunta'), 'E_NOTE': ('Grafiche e didascalie', 'Nota'),
    'E_WORLD': ('Grafiche e didascalie', 'Mondo'), 'E_CAKE': ('Grafiche e didascalie', 'Compleanno'),
    'E_STAR': ('Grafiche e didascalie', 'Stella'), 'E_TOP': ('Grafiche e didascalie', 'Top'),
    'E_EYES': ('Grafiche e didascalie', 'Occhi'), 'E_SIGNED': ('Grafiche e didascalie', 'Firma del contratto'),
}
SOURCE_KIND_LABELS = {'📲': 'Fonte senza emoji (social)', '📰': 'Fonte senza emoji (giornale)', '🖥': 'Video'}
DICH_LABELS = {'🗣': 'Dichiarazione', '🎙': 'Conferenza stampa', '👨‍🦲': 'Allenatore', '🤵‍♂': 'Dirigente',
               '👀': 'Occhi'}
COUNTRIES = {
    'IT': 'Italia', 'AR': 'Argentina', 'BR': 'Brasile', 'FR': 'Francia', 'PT': 'Portogallo', 'NL': 'Olanda',
    'NO': 'Norvegia', 'DK': 'Danimarca', 'CA': 'Canada', 'DE': 'Germania', 'ES': 'Spagna', 'BE': 'Belgio',
    'SE': 'Svezia', 'TR': 'Turchia', 'ME': 'Montenegro', 'GR': 'Grecia', 'HU': 'Ungheria', 'BA': 'Bosnia',
    'CL': 'Cile', 'CO': 'Colombia', 'UY': 'Uruguay', 'CZ': 'Rep. Ceca', 'CI': "Costa d'Avorio", 'US': 'Stati Uniti',
    'SN': 'Senegal', 'GB-ENG': 'Inghilterra',
}
# Sezioni della pagina, in ordine.
SECTIONS = ('Competizioni', 'Grafiche e didascalie', 'Bandiere', 'Dichiarazioni', 'Emoji del testo')


def _flag(code):
    if len(code) == 2 and code.isalpha():
        return ''.join(chr(0x1F1E6 + ord(c) - 65) for c in code.upper())
    return {'GB-ENG': '\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F'}.get(code, code)


def _parse(html):
    m = _EMOJI.search(str(html or ''))
    return (m.group(1), m.group(2)) if m else (None, '')


def source_ids():
    """Id delle emoji delle fonti (si cambiano in Fonti delle News, non qui)."""
    import notizie
    return {eid for eid, _k, _x in notizie.sources().values() if eid}


def catalog():
    """[(chiave della riga, id di base, nome, simbolo di riserva, sezione)] delle emoji personalizzate del codice.
    Le bandiere di uno stesso paese (didascalie e dichiarazioni) sono una riga sola."""
    import caption
    import dichiarazioni as dich
    import notizie
    out = []
    for name, (section, label) in CAPTION_LABELS.items():
        eid, fb = _parse(getattr(caption, name, ''))
        if eid:
            out.append((eid, eid, label, fb, section))
    for kind, (eid, fb) in notizie._SOURCE_EMOJI.items():
        out.append((eid, eid, SOURCE_KIND_LABELS.get(kind, kind), fb, 'Grafiche e didascalie'))
    for code, eid in [*caption.FLAGS.items(), *dich.CHANNEL_FLAGS.items()]:
        out.append(('flag:' + code, eid, COUNTRIES.get(code, code), _flag(code), 'Bandiere'))
    for fb, eid in dich.CUSTOM_EMOJI.items():
        out.append((eid, eid, DICH_LABELS.get(fb, fb), fb, 'Dichiarazioni'))
    for fb, eid in notizie._emoji_table().items():
        out.append((str(eid), str(eid), fb, fb, 'Emoji del testo'))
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
    """Elenco per la mini app, già in ordine: una riga per emoji (o per paese), con gli id di base `ids`,
    quella in uso (`current`, `pack`, `index`) e `manual` se è stata cambiata. Le fonti non ci sono."""
    assets = Path(assets or team_emoji._assets())
    manual = manual_rows(assets)
    where = team_emoji.channel_where(assets)
    skip = source_ids()
    by_key, seen = {}, set()
    for key, eid, label, fb, section in catalog():
        if eid in skip or (eid in seen and key == eid):
            continue                                   # stessa emoji già in una sezione prima
        seen.add(eid)
        row = by_key.setdefault(key, {'id': eid, 'ids': [], 'label': label, 'fallback': fb, 'section': section})
        if eid not in row['ids']:
            row['ids'].append(eid)
    out = []
    for row in by_key.values():
        pick = manual.get(row['id']) or {}
        current = str(pick.get('id') or row['id'])
        pack, index = where.get(current) or (None, None)
        out.append({**row, 'current': current, 'manual': any(i in manual for i in row['ids']), 'pack': pack,
                    'index': index})
    order = {s: n for n, s in enumerate(SECTIONS)}
    fixed = ('Competizioni', 'Grafiche e didascalie')       # come nel codice; le altre in ordine alfabetico
    return [r for _n, r in sorted(enumerate(out), key=lambda nr: (
        order.get(nr[1]['section'], 99), nr[0] if nr[1]['section'] in fixed else 0, nr[1]['label'].casefold()))]

def save(request, assets=None, env=None):
    """{id o ids (di base), pack, index} = emoji scelta da un pack del canale (JR Pack se manca il pack);
    {id o ids, reset: true} = torna a quella di base. Più id insieme: tutte le bandiere di un paese."""
    import team_settings
    env = os.environ if env is None else env
    assets = Path(assets or team_emoji._assets())
    ids = [str(i) for i in (request.get('ids') or [request.get('id')]) if str(i or '').isdigit()]
    if not ids:
        raise ValueError('Emoji mancante.')
    with _lock:
        old = manual_rows(assets)
        rows_ = dict(old)
        item = None if request.get('reset') else team_emoji.channel_item(request.get('pack'), request.get('index'), assets)
        for base in ids:
            if not item or item['id'] == base:
                rows_.pop(base, None)                  # scelta quella di base: niente da ricordare
            else:
                pack = request.get('pack') or team_emoji.OWN_PACK
                rows_[base] = {'id': item['id'], 'emoji': item.get('emoji') or '', 'pack': pack,
                               'index': item.get('index')}
        if rows_ == old:
            return {'remote': True, 'warning': ''}     # niente di cambiato: nessun commit
        text = json.dumps({'version': 1, 'emoji': dict(sorted(rows_.items()))}, ensure_ascii=False, indent=1) + '\n'
        path = assets / MANUAL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        _cache.pop(str(path), None)
        ok, why = team_settings._commit({MANUAL: text.encode('utf-8')}, 'Emoji del canale (mini app ImageGen)', env)
    return {'remote': ok, 'warning': '' if ok else why}
