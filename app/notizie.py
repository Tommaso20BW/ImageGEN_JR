"""News: testo semplice già scritto -> versione Telegram e versione X, come le pubblica il canale.

Si incolla la notizia (emoji iniziali, testo, in fondo la fonte su una riga):
    🆙🏃 Verso Como-Juventus: Kalulu recuperato. Nico González non convocato.

    📲 Marco Baridon
Telegram: emoji del pack, nomi (giocatori, club, persone, competizioni) in grassetto, fonte con la sua
          emoji del pack e il nome in corsivo (estera: bandiera dentro il corsivo), firma 👉 @Juventus_Reborn.
X:        bandiera sempre come seconda emoji; persone "Nome #Cognome" (Gustavo #Varela), squadre e
          competizioni attaccate (#ManUnited, #EuropaLeague), partita della Juve -> #ComoJuve;
          fonte "📲 @profilo" (+ bandiera se estera), niente firma.
Regole prese da 477 notizie uscite su tutti e due (novembre 2026). Dentro le virgolette non si tocca niente.
"""
from __future__ import annotations

import contextvars
import html
import json
import re
from functools import lru_cache
from pathlib import Path

import dichiarazioni as dich

EMOJI_FILE = Path(__file__).parent / 'data' / 'news_emoji.json'   # emoji -> id del pack, dai post del canale

GENERIC_SOURCE = ('5406809207947142040', '📲')
# Fonti: nome -> (id emoji del pack, emoji, profilo su X). Senza id: 📲 generica (📰 se è un giornale).
SOURCES = {
    'Fabrizio Romano': ('5785366354106261925', '📲', '@FabrizioRomano'),
    'Gianluca Di Marzio': ('5785253271912324677', '📲', '@DiMarzio'),
    'Alfredo Pedullà': ('5785322627044220734', '📲', '@AlfredoPedulla'),
    'Nicolò Schira': ('5785305056333012850', '📲', '@NicoSchira'),
    'Mirko Di Natale': ('5810081494302992771', '📲', '@_Morik92_'),
    'Giovanni Albanese': ('5785204949235279563', '📲', '@GiovaAlbanese'),
    'Romeo Agresti': ('5784902446098685755', '📲', '@romeoagresti'),
    'Marco Baridon': ('', '📲', '@BaridonMarco'),
    'Matteo Moretto': ('5785259727248170398', '📲', '@MatteMoretto'),
    'Footy Headlines': ('', '📲', '@Footy_Headlines'),
    'FootyHeadlines': ('', '📲', '@Footy_Headlines'),
    'Calcio e Finanza': ('', '📲', '@CalcioFinanza'),
    'Transfermarkt': ('', '📲', '@TMit_news'),
    'JuventusNews24': ('', '📲', '@junews24com'),
    'TuttoJuve': ('', '📲', '@TUTTOJUVE_COM'),
    'La Maglia Bianconera': ('', '📲', '@La_Bianconera'),
    'Antonio Parrotto': ('', '📲', '@AntonioParr8'),
    'SassuoloNews': ('', '📲', '@sassuolonews'),
    'David Ornstein': ('', '📲', '@David_Ornstein'),
    'Ben Jacobs': ('', '📲', '@JacobsBen'),
    'Fabrice Hawkins': ('', '📲', '@FabriceHawkins'),
    'Fussball News': ('', '📲', '@fussball_news'),
    'A Bola': ('', '📲', '@abolapt'),
    'Gazzetta dello Sport': ('5974032198561439462', '📰', '@Gazzetta_it'),
    'Gazzetta': ('5974032198561439462', '📰', '@Gazzetta_it'),
    'Sky Sport': ('5974058122984038105', '📰', '@SkySport'),
    'Corriere dello Sport': ('5972246690462178631', '📰', '@CorSport'),
    'Tuttosport': ('5974087719603674267', '📰', '@tuttosport'),
    'La Stampa': ('5972135171636338818', '📰', '@LaStampa'),
    'ilBianconero': ('5972294171325636771', '📰', '@ilbianconerocom'),
    'SportItalia': ('5972158312920130122', '📰', '@tvdellosport'),
    'DAZN': ('5974244859572136001', '📰', '@DAZN_IT'),
    'Sport Mediaset': ('5974547938234342716', '📰', '@sportmediaset'),
    'Repubblica': ('5974527103348123316', '📰', '@repubblica'),
    'TuttoMercatoWeb': ('5972275325009141850', '📰', '@TuttoMercatoWeb'),
    'Calciomercato.com': ('', '📰', '@cmdotcom'),
    'CM.COM': ('', '📰', '@cmdotcom'),
}
# Bandiera delle fonti estere: va in fondo alla riga della fonte se non è scritta (📲 David Ornstein 🇬🇧).
SOURCE_FLAGS = {'David Ornstein': '🇬🇧', 'Ben Jacobs': '🇬🇧', 'Footy Headlines': '🇬🇧', 'Fabrice Hawkins': '🇫🇷',
                'Fussball News': '🇩🇪', 'A Bola': '🇵🇹'}
SOURCE_KINDS = ('📲', '📰')
_X_HANDLE = re.compile(r'^@?([A-Za-z0-9_]{1,15})$')
_SOURCE_EMOJI = {'📲': GENERIC_SOURCE, '📰': ('5433982607035474385', '📰'), '🖥': ('5974578526991425004', '🖥')}

# Parole maiuscole a inizio frase che non sono nomi (il nome dopo resta in grassetto).
STOP = set('''il lo la l i gli le un uno una dopo prima per con tra fra in su da di a e ed o ma anche nonostante
secondo come verso oggi domani ieri ora intanto inoltre possibile nuova nuovo nuovi nuove primi prime primo
stagione battendo ecco già non nessun nessuna nessuno mentre se quando questo questa questi queste quello quella
c ci è tutto tutti sono ha hanno stasera stamattina alla al allo agli alle del della dello dei degli delle
nel nella nei sul sulla dal dalla ufficiale ufficialmente attenzione occhio niente pista trattativa affare
accordo contatti si sì no tanti molti alcuni tutte sarà saranno contro seconda secondo terza uscita evento
preoccupano preoccupa designazione buone buona brutte cattive rientro sempre mai'''.split())
COMPETITIONS = ['Serie A', 'Serie B', 'Serie C', 'Champions League', 'Champions', 'Europa League',
                'Conference League', 'Coppa Italia', 'Supercoppa', 'UEFA', 'FIGC', 'Premier League', 'Liga',
                'Bundesliga', 'Ligue 1', 'Next Gen', 'Juventus', 'Juve', 'FA Cup', 'Youth League']
# Su X restano attaccati: squadre, competizioni, cose (#AllianzStadium), cognomi doppi (#DiGregorio) e
# questi nomi che il profilo scrive interi; le altre persone sono "Nome #Cognome" (Gustavo #Varela).
MERGED_PEOPLE = {'nicogonzalez', 'brunofernandes', 'douglasluiz', 'joaomario', 'thiagomotta', 'gabriveiga',
                 'jorgemendes', 'kolomuani', 'bernardosilva', 'aitnouri'}
PARTICLES = {'di', 'de', 'del', 'della', 'da', 'dal', 'van', 'von', 'ait', 'el', 'al', 'la', 'lo', 'mac', 'mc',
             'kolo', 'ten', 'ter', 'dos', 'das'}
THINGS = set('''club stadium stadio arena cup league united city real sporting women gen fc ac as ss inter
atletico palace hotspur athletic county rovers wanderers academy primavera serie coppa supercoppa trophy
continassa jtv tv news sport medical'''.split())
X_ALIASES = {'atleticomadrid': '#Atleti', 'manchestercity': '#ManCity'}
# Parole maiuscole che il canale non mette in grassetto (oltre alle nazioni).
PLAIN = {'instagram', 'continassa', 'home', 'away', 'third', 'under', 'natale', 'pasqua', 'telegram', 'tiktok',
         'facebook', 'youtube', 'mondiali', 'mondiale', 'europa', 'nazionale', 'm', 'mln',
         'borsa'}

X_ALIASES.update({'champions': '#UCL', 'championsleague': '#UCL'})
WORDS_FILE = Path(__file__).parent / 'data' / 'parole_comuni.txt'   # parole scritte minuscole su canale e X
DICTIONARY_FILE = Path(__file__).parent / 'data' / 'dizionario_it.txt'   # 50.000 parole italiane più usate

_CONNECT = r'(?:de|van|von|der|dos|ten|ter)'
_UPPER = re.escape(''.join(c for c in map(chr, range(0x41, 0x250)) if c.isupper()))   # anche Ž, Ć, Ł
_WORD = rf"[{_UPPER}][\w’']*(?:\.\w+)*"     # niente punto finale (fine frase) né trattino
_GROUP = re.compile(rf"(?<![\w@#]){_WORD}(?:\s+(?:{_CONNECT}\s+)?{_WORD})*")
_QUOTES = re.compile(r'(“[^”]*”\.?|"[^"]*"\.?)')
_FINE_FRASE = ('.', '!', '?', ':', '“', '"', '…', '|')
# Parole usate come nome a metà frase nel testo che si sta convertendo (vedi _nomi_nel_testo).
_NOMI_TESTO = contextvars.ContextVar('nomi_testo', default=frozenset())
_FACCIA = contextvars.ContextVar('faccia_giocatore', default=None)   # (bandiera, id) della notizia su un giocatore


# --- dati ------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _emoji_table():
    """{emoji: id} dai post del canale, senza bandiere (vanno con caption.flag) e senza facce di giocatori
    (nei post erano messe al posto di 👩‍🦰 o di una bandiera: qui sarebbero a caso)."""
    try:
        import team_emoji
        faces = team_emoji.player_faces()
    except Exception:  # noqa: BLE001
        faces = set()
    if _table_cache.get('faces') is not faces:
        try:
            table = json.loads(EMOJI_FILE.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            table = {}
        _table_cache.update(faces=faces, table={k: v for k, v in table.items() if str(v) not in faces and not _is_flag(k)})
    return _table_cache['table']


_table_cache = {}


def _teams():
    """{nome senza accenti -> (nome, tag)} da teams.json di LiveScore (Manchester United -> ManUnited)."""
    out = {}
    try:
        from livescore.core import team_names
        for key, entry in team_names.TEAM_MAP.items():
            if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                for name in (key, entry[0]):
                    out.setdefault(dich._key(name), (entry[0], entry[1]))
    except Exception:  # noqa: BLE001 - senza elenco squadre restano hashtag normali
        pass
    out.setdefault('juve', ('Juventus', 'Juve'))
    return out


@lru_cache(maxsize=1)
def _plain():
    """Parole da lasciare normali: nazioni (nations.json di LiveScore) e PLAIN."""
    out = set(PLAIN)
    try:
        from livescore.paths import DATA_DIR
        data = json.loads((Path(DATA_DIR) / 'nations.json').read_text(encoding='utf-8'))
        for code, names in data.items():
            if code != '_' and isinstance(names, list):
                out |= {dich._key(n) for n in names}
    except Exception:  # noqa: BLE001
        pass
    return out


@lru_cache(maxsize=1)
def _common():
    """Parole italiane comuni (se una parola maiuscola è una di queste, non è un nome)."""
    try:
        return set(WORDS_FILE.read_text(encoding='utf-8').split()) | STOP
    except OSError:
        return set(STOP)


@lru_cache(maxsize=1)
def _dizionario():
    """Parole italiane: una parola maiuscola a inizio frase che non c'è è un nome (Scamacca, non Clamoroso).
    None se il file manca: allora a inizio frase passano solo i nomi noti."""
    try:
        lines = DICTIONARY_FILE.read_text(encoding='utf-8').split('\n')
    except OSError:
        return None
    return {w.strip() for w in lines if w.strip() and not w.startswith('#')}


def _parola_italiana(word):
    """Parola del dizionario, anche flessa: Collocati, Ceduta (c'è collocato, ceduto)."""
    diz = _dizionario()
    low = re.sub(r'[’\'].*$', '', word.lower())
    if diz is None or word.lower() in diz or low in diz:
        return True
    return len(low) > 4 and low[-1] in 'aeio' and any(low[:-1] + v in diz for v in 'aeio')


def _known():
    """Nomi da mettere in grassetto anche a inizio frase: rosa, staff, squadre, competizioni."""
    return set(dich._people()) | set(_teams()) | {dich._key(c) for c in COMPETITIONS}


def _custom_sources():
    """Fonti aggiunte o cambiate in Impostazioni › Fonti delle News ({nome: {x, kind, id, ...}})."""
    try:
        import sent_store
        return sent_store.load_sources()
    except Exception:  # noqa: BLE001 - senza repo degli asset (es. Notizie_JR) restano quelle di base
        return {}


def sources():
    """Fonti di base + quelle salvate dalla mini app: {nome: (id emoji, simbolo, @profilo X)}."""
    out = dict(SOURCES)
    for name, row in _custom_sources().items():
        if isinstance(row, dict) and row.get('x'):
            # Fonte di base cambiata (anche solo maiuscole, o rinominata): quella vecchia non c'è più.
            for k in [k for k in SOURCES if k != name and (dich._key(k) == dich._key(name) or k == row.get('old'))]:
                out.pop(k, None)
            out[name] = (str(row.get('id') or ''), row.get('kind') if row.get('kind') in SOURCE_KINDS else '📲',
                         row['x'])
    return out


def _source_key(name):
    """Nome della fonte com'è nell'elenco: basta anche la fine del nome (Ornstein -> David Ornstein,
    Di Marzio -> Gianluca Di Marzio). Se la fine è di due fonti diverse non vale."""
    table, names = {}, sources()
    for k in names:
        words = k.split()
        for i in range(1, len(words)):
            end = dich._key(' '.join(words[i:]))
            table[end] = None if end in table and table[end] != k else k
    table.update({dich._key(k): k for k in names})
    return table.get(dich._key(name))


def _body_source(name):
    """Fonte citata dentro il testo: solo un giornale o una tv (📰) scritto per intero (secondo Gazzetta dello
    Sport). Un giornalista nel testo è un nome come gli altri, e mai un cognome da solo: "Romano" è il giocatore,
    non Fabrizio Romano."""
    names = sources()
    key = {dich._key(k): k for k in names}.get(dich._key(name))
    return key if key and names[key][1] == '📰' else None


def _aliases(names=None):
    """Nomi corti della stessa fonte (stesso profilo X): Gazzetta -> Gazzetta dello Sport,
    CM.COM -> Calciomercato.com. {nome corto: nome completo}; nell'elenco della mini app resta solo il completo."""
    names = sources() if names is None else names
    groups = {}
    for k, (_, _, x) in names.items():
        groups.setdefault(x.lower(), []).append(k)
    out = {}
    for same in groups.values():
        main = max(same, key=lambda k: (len(k), k))
        out.update({k: main for k in same if k != main})
    return out


def source_flag(name):
    """Bandiera della fonte ('' se italiana o non nell'elenco): quella salvata in Impostazioni o di base."""
    key = _source_key(name)
    if not key:
        return ''
    key = _aliases().get(key, key)
    row = _custom_sources().get(key)
    if isinstance(row, dict) and 'flag' in row:
        return row['flag'] or ''
    return SOURCE_FLAGS.get(key, '')


def full_source_name(name):
    """Nome completo della fonte (Di Marzio -> Gianluca Di Marzio, Gazzetta -> Gazzetta dello Sport);
    se non è nell'elenco resta com'è."""
    key = _source_key(name)
    return _aliases().get(key, key) if key else ' '.join(str(name or '').split())


# --- lettura ---------------------------------------------------------------------------------------
def _is_flag(g):
    cps = [ord(c) for c in g]
    return (len(cps) == 2 and all(0x1F1E6 <= c <= 0x1F1FF for c in cps)) or (cps[:1] == [0x1F3F4] and len(cps) > 2)


def _parse_source(line):
    """Riga della fonte -> {'emoji', 'parts': [(testo, separatore)], 'flag'} o None se non è una fonte."""
    text = line.strip()
    lead, rest = dich._lead(text)
    lead = lead.replace('️', '')
    rest = re.sub(r'^(?:fonte|fonti)\s*:\s*', '', rest.strip(), flags=re.I)
    gs = dich.graphemes(rest.rstrip())
    flag = ''
    if gs and _is_flag(gs[-1]):
        flag, rest = gs[-1], ''.join(gs[:-1]).strip()
    # con 📲 davanti (campo Fonte della Mini App) può essere più lunga: Fabrizio Romano - YouTube, un link...
    if not rest or len(rest) > (200 if lead in _SOURCE_EMOJI else 80) or re.search(r'[.!?:;]$', rest):
        return None
    pieces = re.split(r'\s+([-–&])\s+', rest)
    parts = [(pieces[i].strip(), pieces[i + 1] if i + 1 < len(pieces) else '') for i in range(0, len(pieces), 2)]
    if not (lead in _SOURCE_EMOJI or _source_key(parts[0][0]) or re.match(r'^(?:fonte|fonti)\s*:', text, re.I)):
        return None
    return {'emoji': lead if lead in _SOURCE_EMOJI else '', 'parts': parts, 'flag': flag or source_flag(parts[0][0])}


def _lead(line):
    """(emoji iniziali tutte attaccate, resto con un solo spazio davanti): "👀 🇮🇹Carnevali" -> "👀🇮🇹", " Carnevali"."""
    gs, lead = dich.graphemes(line), []
    i = 0
    while i < len(gs):
        if gs[i].isspace() and lead:
            i += 1
        elif dich._is_emoji(gs[i]):
            lead.append(gs[i]); i += 1
        else:
            break
    if not lead:
        return '', line
    rest = ''.join(gs[i:]).lstrip()
    return ''.join(lead), (' ' + rest if rest else '')


_SIGN_LINE = re.compile(r'^(?:👉️?\s*)?@juventus_reborn\s*$', re.I)


def parse(text):
    """(testo, fonte o None): la fonte è l'ultimo paragrafo, se è una riga sola con una fonte."""
    text = re.sub(r'#(?=\w)', '', dich._clean(text))    # hashtag incollati da X: resta la parola
    paras = text.split('\n\n')
    # firma scritta a mano in fondo (👉 @Juventus_Reborn): via, la mette già il bot (e su X non va)
    while len(paras) > 1 and _SIGN_LINE.match(paras[-1].strip()):
        paras.pop()
    source = _parse_source(paras[-1]) if len(paras) > 1 and '\n' not in paras[-1] else None
    return '\n\n'.join(paras[:-1] if source else paras), source


@lru_cache(maxsize=1)
def _whole_sources():
    """Fonti con parole minuscole (Gazzetta dello Sport, Calcio e Finanza, ilBianconero): nel testo un nome solo."""
    names = sorted((k for k in sources() if any(w[:1].islower() for w in k.split())), key=len, reverse=True)
    return re.compile(r'(?<![\w@#])(?:' + '|'.join(map(re.escape, names)) + r')(?!\w)')


def _groups(segment, line_start):
    """[(inizio, fine, nome)] dei nomi da evidenziare in un pezzo di testo fuori dalle virgolette."""
    known = _known()
    out = [(m.start(), m.end(), m.group(0)) for m in _whole_sources().finditer(segment)]
    whole = list(out)
    for m in _GROUP.finditer(segment):
        if any(s < m.end() and m.start() < e for s, e, _ in whole):
            continue                                     # pezzo di una fonte già presa intera
        start, name = m.start(), m.group(0)
        before = segment[:start].rstrip()
        sentence_start = (not before and line_start) or before.endswith(_FINE_FRASE)
        elision = re.match(r"^[A-Za-z]{1,4}[’']", name)        # L’Atletico, Dell’Inter -> Atletico, Inter
        if elision and len(name) > elision.end() and name[elision.end()].isupper():
            start, name, sentence_start = start + elision.end(), name[elision.end():], False
        words = name.split()
        first = re.sub(r'[’\'].*$', '', words[0])
        if (sentence_start and first.lower() in _common() and dich._key(words[0]) not in known) or len(first) == 1:
            rest = name[len(words[0]):].lstrip()        # "La Juventus" -> Juventus, "B UEFA" -> UEFA
            if not rest:
                continue
            start, name, sentence_start = start + len(name) - len(rest), rest, False
        single = len(name.split()) == 1
        if single and name.lower() in _common() and dich._key(name) not in known:
            continue                                     # parola comune maiuscola (Squadra, Possibile)
        if single and name.isupper() and segment[start + len(name):].startswith(':'):
            continue                                     # etichetta: "ARBITRO:"
        if sentence_start and single and dich._key(name) not in known and not _body_source(name) \
                and not _foreign_looking(name) and dich._key(name) not in _NOMI_TESTO.get() \
                and _parola_italiana(name):
            continue                                     # a inizio frase: nomi noti, stranieri o fuori dizionario
        if len(re.sub(r'\W', '', name)) < 2 or (single and dich._key(name) in _plain()):
            continue
        out.append((start, start + len(name), name))
    # cognomi col trattino (Kolo-Muani, Mac-Allister): un nome solo -> X #KoloMuani;
    # due squadre (Como-Juventus) restano separate: su X diventano la partita #ComoJuve
    joined = []
    for g in sorted(out):
        if joined and segment[joined[-1][1]:g[0]] == '-' and not (_team_tag(joined[-1][2]) and _team_tag(g[2])):
            s = joined.pop()[0]
            g = (s, g[1], segment[s:g[1]])
        joined.append(g)
    return joined


def _nomi_nel_testo(body):
    """Parole che nel testo compaiono come nome a metà frase: "Scamacca è finito… l'agente di Gianluca
    Scamacca" -> anche lo Scamacca a inizio frase è un nome."""
    out = set()
    for n, line in enumerate(body.split('\n')):
        rest = _lead(line)[1] if n == 0 else line
        for seg, _ in _segments(rest):
            for m in _GROUP.finditer(seg):
                before = seg[:m.start()].rstrip()
                if before and not before.endswith(_FINE_FRASE):
                    out |= {dich._key(w) for w in m.group(0).split() if w.lower() not in _common()}
    return frozenset(out)


def _con_nomi(fn, body, *args):
    token = _NOMI_TESTO.set(_nomi_nel_testo(body))
    try:
        return fn(body, *args)
    finally:
        _NOMI_TESTO.reset(token)


def _foreign_looking(word):
    """Non sembra una parola italiana: lettere straniere o finale in consonante / u (Adžić, Sorloth, Owusu)."""
    low = word.lower()
    return bool(re.search(r'[jkwxyhçćčšžñøåöüäßđłő]', low)) or low[-1:] not in set('aeioàèéìòù')


def _segments(line):
    """Pezzi della riga: (testo, è tra virgolette)."""
    return [(p, bool(i % 2)) for i, p in enumerate(_QUOTES.split(line)) if p]


# --- Telegram --------------------------------------------------------------------------------------
def _premium(g):
    import caption
    if not _is_flag(g):
        found = _emoji_table().get(g.replace('️', ''))
        if found:
            return caption.emoji(found, g)
    return dich._premium(g)


def _tg_line(line, first):
    import caption
    lead, rest = _lead(line) if first else ('', line)
    face = _FACCIA.get() if first else None          # bandiera del giocatore della notizia -> la sua faccia
    out = [''.join(caption.emoji(face[1], g) if face and g.replace('️', '') == face[0] else _premium(g)
                   for g in dich.graphemes(lead))]
    for n, (seg, quoted) in enumerate(_segments(rest)):
        if quoted:
            out.append(f'<i>{html.escape(seg, quote=False)}</i>')
            continue
        pos = 0
        for start, end, name in _groups(seg, n == 0):
            out.append(html.escape(seg[pos:start], quote=False))
            tag = 'i' if _body_source(name) else 'b'            # un giornale nel testo: corsivo, come il canale
            out.append(f'<{tag}>{html.escape(name, quote=False)}</{tag}>')
            pos = end
        out.append(html.escape(seg[pos:], quote=False))
    return ''.join(out)


def _tg_source(source):
    import caption
    eid, fallback, _ = sources().get(_source_key(source['parts'][0][0]), ('', '', ''))
    if not eid:
        eid, fallback = _SOURCE_EMOJI.get(source['emoji'] or fallback or '📲', GENERIC_SOURCE)
    icon = caption.emoji(eid, fallback)
    parts = [(full_source_name(p) if i == 0 else p, sep) for i, (p, sep) in enumerate(source['parts'])]
    name = html.escape(' '.join(f'{p} {sep}' if sep else p for p, sep in parts), quote=False)
    if source['flag']:
        return f'<i>{icon} {name} {_premium(source["flag"])}</i>'
    return f'{icon} <i>{name}</i>'


def _player_face(body):
    """Notizia su un solo giocatore con la faccia nel JR Pack: (bandiera, id della faccia) se la sua
    faccia ha come simbolo di riserva proprio quella bandiera (🇹🇷 -> faccia di Yildiz), altrimenti None."""
    try:
        import player_emoji
        faces = player_emoji.faces_in(body)
    except Exception:  # noqa: BLE001
        return None
    flag = faces[0][2].replace('️', '') if len(faces) == 1 else ''
    return (flag, faces[0][1]) if flag and _is_flag(flag) else None


def telegram_version(text, sign=True):
    """HTML di Telegram: emoji del pack, nomi in grassetto, fonte in corsivo, firma in fondo."""
    import caption
    body, source = parse(text)
    token = _FACCIA.set(_player_face(body))
    try:
        out = _con_nomi(lambda b: '\n'.join(_tg_line(line, n == 0) for n, line in enumerate(b.split('\n'))), body)
    finally:
        _FACCIA.reset(token)
    if source:
        out += '\n\n' + _tg_source(source)
    return f'{out}\n\n{caption.SIGN} @Juventus_Reborn' if sign else out


# --- X ---------------------------------------------------------------------------------------------
def _team_tag(name):
    found = _teams().get(dich._key(name))
    return found[1] if found else ''


def _x_name(name):
    """Nome in grassetto -> com'è sul profilo X."""
    import caption
    key = _body_source(name)
    if key:
        return sources()[key][2]
    words, key = name.split(), dich._key(name)
    if key in X_ALIASES:
        return X_ALIASES[key]
    team = _teams().get(key)
    if team and len(words) > 1 and dich._key(team[0]) == key:   # come il profilo: #ManUnited, #RealMadrid
        return f'#{team[1]}'
    if len(words) > 1 and not team and key not in {dich._key(c) for c in COMPETITIONS} \
            and not any(w.lower() in THINGS for w in words) and not name.isupper() \
            and words[0].lower() not in PARTICLES and key not in MERGED_PEOPLE:
        return caption.x_person(name)                 # persona: Gustavo #Varela
    return caption.x_tag(name)


def _x_line(line, first):
    lead, rest = _lead(line) if first else ('', line)
    gs = dich.graphemes(lead)
    if len(gs) >= 2 and _is_flag(gs[0]) and not _is_flag(gs[1]):
        gs[0], gs[1] = gs[1], gs[0]                       # su X la bandiera va per seconda
    out = [''.join(gs)]
    for n, (seg, quoted) in enumerate(_segments(rest)):
        if quoted:
            out.append(seg)
            continue
        groups = _groups(seg, n == 0)
        pos, i = 0, 0
        while i < len(groups):
            start, end, name = groups[i]
            out.append(seg[pos:start])
            nxt = groups[i + 1] if i + 1 < len(groups) else None
            tags = (_team_tag(name), _team_tag(nxt[2])) if nxt and seg[end:nxt[0]] == '-' else ('', '')
            if all(tags):                                     # Como-Juventus -> #ComoJuve
                out.append(f'#{tags[0]}{tags[1]}')
                pos, i = nxt[1], i + 2
                continue
            out.append(_x_name(name))
            pos, i = end, i + 1
        out.append(seg[pos:])
    return ''.join(out)


def _x_source(source):
    bits = []
    for part, sep in source['parts']:
        key = _source_key(part)
        bits.append((sources()[key][2] if key else part) + (f' {sep}' if sep else ''))
    line = '📲 ' + ' '.join(bits)
    return f'{line} {source["flag"]}' if source['flag'] else line


def x_version(text):
    """Testo per X: hashtag al posto del grassetto, fonte 📲 @profilo, niente firma."""
    body, source = parse(text)
    out = _con_nomi(lambda b: '\n'.join(_x_line(line, n == 0) for n, line in enumerate(b.split('\n'))), body)
    return f'{out}\n\n{_x_source(source)}' if source else out


MAX_PHOTOS = 10                                             # album di Telegram: al massimo 10 foto


def send(telegram, text, photos=None):
    """Nel bot: senza foto il testo da copiare; con le foto la foto (o l'album) con il testo sotto.
    Se Telegram rifiuta il testo sotto la foto (più di 1024 caratteri) parte da solo subito dopo. -> [id]."""
    body = telegram_version(text)
    photos = list(photos or [])[:MAX_PHOTOS]
    if not photos:
        return [int(telegram.copy_text(body))]
    if len(photos) == 1:
        ids = [int(telegram.photo(photos[0], 'notizia.jpg', caption=body))]
    else:
        ids = [int(i) for i in telegram.album(photos, 'notizia', caption=body)]
    if getattr(telegram, 'caption_dropped', False):
        ids.append(int(telegram.copy_text(body)))
    return ids


def render(text):
    """Come dichiarazioni.render: le due versioni pronte, con i caratteri contati come X."""
    import caption
    x = x_version(text)
    return {'tg_label': '', 'x_label': '', 'raw': {'tg': text, 'x': text, 'mode': 'news'},
            'tg': telegram_version(text), 'x': x,
            'tg_len': dich.x_length(caption.plain(telegram_version(text, sign=False))),
            'x_len': dich.x_length(x), 'limit': dich.SHORT_LIMIT,
            'over': dich.x_length(x) > dich.SHORT_LIMIT}


# --- Impostazioni › Fonti delle News ---------------------------------------------------------------
def sources_list(assets=None):
    """Tutte le fonti per la mini app: suggerimenti mentre si scrive e pagina delle Impostazioni."""
    custom = _custom_sources()
    try:
        import channel_emoji
        moved = channel_emoji.mapping(assets)          # emoji di una fonte di base cambiata: vale ovunque
    except Exception:  # noqa: BLE001
        moved = {}
    names = sources()
    thumbs = _pack_thumbs(assets, {moved.get(e, e) for e, _k, _x in names.values() if e})
    out = []
    aliases = _aliases(names)
    for name, (eid, kind, x) in sorted(names.items(), key=lambda kv: dich._key(kv[0])):
        if name in aliases:
            continue
        row = custom.get(name) if isinstance(custom.get(name), dict) else {}
        now = moved.get(eid, eid)
        pack, index = thumbs.get(('i', now)) or (None, None)
        out.append({'name': name, 'x': x, 'kind': kind, 'id': now, 'base_id': eid, 'thumb': thumbs.get(now, ''),
                    'flag': source_flag(name), 'pack': pack, 'index': index, 'custom': bool(row),
                    'moved': now != eid,
                    'base': name in SOURCES or bool(row.get('old')) or any(dich._key(k) == dich._key(name) for k in SOURCES)})
    return out


def _pack_thumbs(assets=None, wanted=None):
    """{id emoji: miniatura, ('i', id): (pack, index)} dei pack del canale (JR Pack, RestrictedEmoji),
    solo per gli id `wanted` (ritagliare tutte le 1000 e più emoji dei pack richiede troppo)."""
    try:
        import team_emoji
        assets = Path(assets or team_emoji._assets())
        info = team_emoji.packs_info(assets)
        out = {}
        for i, (pack, index) in team_emoji.channel_where(assets).items():
            if wanted is not None and i not in wanted:
                continue
            out[i] = team_emoji._thumb(assets, info, pack, index)
            out[('i', i)] = (pack, index)
        return out
    except Exception:  # noqa: BLE001 - senza pack niente miniature
        return {}


def save_source(request, assets=None):
    """{name, x, kind, pack + index (emoji di un pack del canale; no_emoji: true per toglierla), old_name} =
    aggiunge o cambia una fonte; {name, delete: true} = toglie quella aggiunta (o le modifiche a una di base).

    Fonte di base con la sua emoji (Sky Sport, Romano...): la scelta va in Emoji del canale (id di base -> nuovo),
    così cambia anche nelle Probabili formazioni e nella firma del Here We Go."""
    import sent_store
    name = ' '.join(str(request.get('name') or '').split())[:60]
    old = ' '.join(str(request.get('old_name') or '').split())
    rows = dict(_custom_sources())
    if request.get('delete'):
        if name not in rows:
            raise ValueError('Fonte non trovata.')
        rows.pop(name)
    else:
        if len(name) < 2:
            raise ValueError('Scrivi il nome della fonte.')
        m = _X_HANDLE.match(str(request.get('x') or '').strip())
        if not m:
            raise ValueError('Username X non valido: solo lettere, numeri e _, massimo 15.')
        kind = request.get('kind') if request.get('kind') in SOURCE_KINDS else '📲'
        flag = str(request.get('flag') or '').strip()
        if flag and not _is_flag(flag):
            raise ValueError('Bandiera non valida: metti una sola emoji bandiera.')
        row = {'x': '@' + m.group(1), 'kind': kind}
        if flag or name in SOURCE_FLAGS:
            row['flag'] = flag
        base = next((k for k in (name, old) if k in SOURCES and SOURCES[k][0]), None)
        if not base and old in rows and (rows[old] or {}).get('old') in SOURCES and SOURCES[rows[old]['old']][0]:
            base = rows[old]['old']
        item = None
        if request.get('index') is not None:
            import team_emoji
            item = team_emoji.channel_item(request.get('pack'), request.get('index'), assets)
        if base:
            row['id'] = SOURCES[base][0]                # l'emoji scelta passa da Emoji del canale
        elif item:
            row.update({'id': item['id'], 'emoji': item.get('emoji') or ''})
        elif not request.get('no_emoji') and (rows.get(old) or rows.get(name) or {}).get('id'):
            prev = rows.get(old) or rows.get(name)          # emoji non toccata: resta quella che aveva
            row.update({'id': prev['id'], 'emoji': prev.get('emoji') or ''})
        same = {s[2].lower() for k, s in SOURCES.items() if k in (name, old)} | {row['x'].lower()}
        other = next((k for k, s in sources().items() if dich._key(k) == dich._key(name) and k not in (name, old)
                      and not (k in SOURCES and SOURCES[k][2].lower() in same)), None)   # altro nome della stessa
        if other:
            raise ValueError(f'C’è già la fonte {other}.')
        if old and old != name:
            prev = rows.pop(old, None)
            hidden = old if old in SOURCES else (prev or {}).get('old')
            if hidden and dich._key(hidden) != dich._key(name):
                row['old'] = hidden                     # rinominata: la fonte di base resta nascosta
        rows[name] = row
        if base and (item or request.get('reset_emoji')):
            import channel_emoji
            channel_emoji.save({'id': SOURCES[base][0], 'pack': request.get('pack'), 'index': request.get('index')}
                               if item else {'id': SOURCES[base][0], 'reset': True}, assets)
    sent_store.save_sources(rows)
    return sources_list(assets)
