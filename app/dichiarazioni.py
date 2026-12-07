"""Dichiarazioni: testo già scritto (conferenza, intervista) -> versione Telegram e versione X.

Si incolla il testo così come va pubblicato, anche diviso in blocchi con un'etichetta da sola sulla
riga (COMPLETO, 280...): il completo va su Telegram, il 280 su X; con un blocco solo, il 280 va su tutti e due e il completo solo su Telegram.
  Telegram: emoji del canale, chi parla in grassetto, temi in grassetto, parlato e testata in corsivo
            (<b>PARTITA</b> – <i>“…”.</i> o <b>PARTITA</b>: <i>“…”.</i>, anche col titolo da solo sulla riga),
            all'inizio la faccia di chi parla (giocatore, Spalletti 👨‍🦲, dirigenti 🤵) al posto della bandiera
            e 🎙 al posto di 🗣 in conferenza stampa e nella versione completa con i temi,
            firma 👉 @Juventus_Reborn in fondo, come i post del canale;
  X:        chi parla con l'hashtag sul cognome e la testata con la sua pagina, come il profilo:
            🇮🇹🗣️ Luciano #Spalletti a @SkySport post #JuveOmonia: “…”.
Chi parla sempre con nome e cognome (rosa del motore grafico + staff). Prima di una partita
"pre #Hashtag", dopo "post #Hashtag" (mai prima/dopo); senza hashtag della partita resta com'è.
Dentro le virgolette non si tocca niente. Un'etichetta numerica (280) è il limite di caratteri,
contato come X (emoji = 2).
"""
from __future__ import annotations

import html
import re

MAX_TEXT = 40000

# Testate con la loro pagina su X (come le scrive il profilo); le altre restano scritte.
OUTLETS = {
    'Sky Sport': '@SkySport', 'SkySport': '@SkySport', 'DAZN': '@DAZN_IT',
    'Gazzetta dello Sport': '@Gazzetta_it', 'Gazzetta': '@Gazzetta_it',
    'Tuttosport': '@tuttosport', 'La Stampa': '@LaStampa', 'Corriere dello Sport': '@CorSport',
    'Sportmediaset': '@SportMediaset', 'Sport Mediaset': '@SportMediaset', 'Mediaset': '@SportMediaset', 'Rai Sport': '@RaiSport',
    'Prime Video': '@PrimeVideoIT', 'Juventus TV': '@juventusfc', 'JTV': '@juventusfc',
}
_OUTLET_RE = re.compile(r'(?<![\w@#])(' + '|'.join(re.escape(k) for k in sorted(OUTLETS, key=len, reverse=True))
                        + r')(?!\w)', re.I)

# Emoji personalizzate usate dal canale nelle dichiarazioni (le bandiere arrivano da caption.flag).
CUSTOM_EMOJI = {
    '🗣': '5370765563226236970', '👨‍🦲': '5785405760431207322', '🤵‍♂': '5940305400933917185',
    '👀': '5424885441100782420', '🎙': '5382013970905309819',
}
SPEAK, MIC = '🗣', '🎙'                      # intervista / conferenza stampa e versione completa con i temi
# Bandiere per le nazioni che caption.FLAGS non ha: ora arrivano da RestrictedEmoji (caption.flag).
# Quelle prese dai post erano facce di giocatori (🇩🇪 Woltemade, 🇺🇸 McKennie...): tolte.
CHANNEL_FLAGS = {}

# Allenatore e dirigenti come li scrive il canale (i giocatori arrivano dalla rosa del motore grafico).
STAFF = ['Luciano Spalletti', 'Giovanni Carnevali', 'Frederic Massara', 'Giorgio Chiellini', 'Gianluca Ferrero',
         'Damien Comolli', 'John Elkann']

_UP = 'A-ZÀ-ÖØ-Þ'
_LABEL = re.compile(rf'^[{_UP}0-9][{_UP}0-9 ]{{0,24}}$')                     # COMPLETO, 280 (da sola sulla riga)
# Etichette dei blocchi: le altre righe in maiuscolo da sole sono titoli dei temi (INFORTUNATI).
_BLOCK_LABELS = {'COMPLETO', 'COMPLETA', 'VERSIONE COMPLETA', 'BREVE', 'CORTO', 'CORTA', 'TELEGRAM', 'X'}
_THEME = re.compile(rf'^([{_UP}0-9][{_UP}0-9’\'.,&/?! ]{{0,60}}?)(\s+[–—-]\s+|:\s+)(.*)$')  # PARTITA – “…” / PARTITA: “…”
_TITLE = re.compile(rf'^[{_UP}0-9][{_UP}0-9’\'.,&/?! ]{{1,60}}:?$')            # INFORTUNATI (da solo sulla riga)
_NAME_WORD = rf"[{_UP}][\w’'.\-]*"
_SPEAKER = re.compile(rf"{_NAME_WORD}(?:\s+(?:(?:de|da|di|del|dos|van|der|von)\s+)*{_NAME_WORD})*")


# --- conteggio come X ----------------------------------------------------------------------------
def _joins(cp, prev):
    return (cp == 0x200D or prev == 0x200D or 0xFE00 <= cp <= 0xFE0F or 0x1F3FB <= cp <= 0x1F3FF
            or 0xE0020 <= cp <= 0xE007F or cp == 0x20E3)


def graphemes(text):
    """Caratteri come li vede chi legge: un'emoji composta (bandiera, 👨‍🦲) è uno solo."""
    out, prev, flag_open = [], None, False
    for ch in str(text or ''):
        cp = ord(ch)
        regional = 0x1F1E6 <= cp <= 0x1F1FF
        if out and (_joins(cp, prev) or (regional and flag_open)):
            out[-1] += ch
            flag_open = False if regional else flag_open
        else:
            out.append(ch)
            flag_open = regional
        prev = cp
    return out


def _is_emoji(g):
    return any(ord(c) >= 0x1F000 or 0x2100 <= ord(c) <= 0x2BFF or ord(c) in (0x203C, 0x2049, 0x3030, 0x303D)
               for c in g)                              # anche ℹ️ ⁉️ ‼️ ⬆️


def x_length(text):
    """Lunghezza contata come X: emoji 2, lettere latine e punteggiatura 1 (anche “ ” ’ –), il resto 2."""
    n = 0
    for g in graphemes(text):
        if _is_emoji(g):
            n += 2
            continue
        for c in g:
            cp = ord(c)
            n += 1 if cp <= 4351 or 8192 <= cp <= 8205 or 8208 <= cp <= 8223 or 8242 <= cp <= 8247 else 2
    return n


# --- lettura del testo ----------------------------------------------------------------------------
# Testate senza articolo, come le scrive il canale: Gazzetta dello Sport, Corriere dello Sport, Repubblica...
# L'articolo resta solo dove fa parte del nome (La Stampa, La Maglia Bianconera). Il Bianconero -> ilBianconero.
_NO_ARTICLE = re.compile(
    r"(?<![\w@#])(?:Il|La|Lo)\s+(?=(?:Gazzetta|Corriere|Messaggero|Mattino|Giornale|Sole 24 Ore|Fatto Quotidiano"
    r"|Secolo XIX|Resto del Carlino|Repubblica(?!\s+(?:Ceca|Slovacca|Dominicana|Centrafricana|Democratica|Popolare"
    r"|Federale|Islamica|Araba|Sudafricana|di|d['’]|del|della|dello|dei|degli|delle)))(?!\w))")
_IL_BIANCONERO = re.compile(r"(?<![\w@#])Il\s+Bianconero(?!\w)")


def outlet_names(text):
    """Testate senza articolo (La Gazzetta dello Sport -> Gazzetta dello Sport). Dentro le virgolette niente."""
    pieces = re.split(r'(“[^”]*”|"[^"]*")', str(text or ''))
    for i in range(0, len(pieces), 2):
        pieces[i] = _IL_BIANCONERO.sub('ilBianconero', _NO_ARTICLE.sub('', pieces[i]))
    return ''.join(pieces)


_SIGNED = re.compile(r'^(?:👉️?\s*)?@juventus_reborn\b.*$', re.I)   # firma incollata: la rimette chi pubblica


def _clean(text):
    text = str(text or '').replace('\r', '')
    text = '\n'.join(re.sub(r'[ \t]+', ' ', line).strip() for line in text.split('\n')
                     if not _SIGNED.match(line.strip()))
    return outlet_names(re.sub(r'\n{3,}', '\n\n', text).strip())


def blocks(text):
    """[(etichetta, testo)]: le righe COMPLETO / 280 da sole dividono i blocchi ('' se non ce ne sono)."""
    out, label, lines = [], '', []
    for line in _clean(text).split('\n'):
        if _LABEL.match(line) and (line.strip().isdigit() or line.strip() in _BLOCK_LABELS):
            if '\n'.join(lines).strip():
                out.append((label, '\n'.join(lines).strip()))
            label, lines = line.strip(), []
        else:
            lines.append(line)
    if '\n'.join(lines).strip():
        out.append((label, '\n'.join(lines).strip()))
    if len(out) == 1 and not out[0][0]:
        return _split_versions(out[0][1])
    return out


def _is_head(line):
    """Riga d'apertura: emoji e poi chi parla (🇮🇹🗣️ Spalletti a Sky Sport…)."""
    lead, rest = _lead(line)
    return bool(lead and _SPEAKER.match(rest.strip()))


def _split_versions(block):
    """Senza COMPLETO / 280: una nuova riga d'apertura dopo una riga vuota è un'altra versione.
    La più lunga è il completo (Telegram), la più corta la breve (X)."""
    lines, starts = block.split('\n'), [0]
    for n in range(1, len(lines)):
        if not lines[n - 1].strip() and _is_head(lines[n]):
            starts.append(n)
    if len(starts) != 2:
        return [('', block)]
    a, b = ('\n'.join(lines[i:j]).strip() for i, j in zip(starts, starts[1:] + [len(lines)]))
    full, short = (a, b) if x_length(a) >= x_length(b) else (b, a)
    return [('COMPLETO', full), ('BREVE', short)]


def _lead(line):
    """(emoji iniziali, resto della riga)."""
    gs = graphemes(line)
    i = 0
    while i < len(gs) and _is_emoji(gs[i]):
        i += 1
    return ''.join(gs[:i]), ''.join(gs[i:])


def _parts(block):
    """Righe del blocco come pezzi: ('head', emoji, spazio, chi parla, resto) / ('theme', tema, resto) / ('text', riga)."""
    lines = block.split('\n')
    has_themes = any(_THEME.match(line) or _is_title(line) for line in lines[1:])
    out = []
    for n, line in enumerate(lines):
        lead, rest = _lead(line)
        theme = _THEME.match(line) if n else None
        if lead and n == 0:
            gap = rest[:len(rest) - len(rest.lstrip())]
            rest = rest.lstrip()
            m = _SPEAKER.match(rest)
            who, rest = (full_name(m.group(0)), rest[m.end():]) if m else ('', rest)
            rest = _outside_quotes(rest, _pre_post)
            if has_themes and rest and not rest.rstrip().endswith(':'):   # come il canale: "dopo #JuveOmonia:"
                rest = rest.rstrip() + ':'
            out.append(('head', lead, gap, who, rest))
        elif theme:
            out.append(('theme', theme.group(1).strip(), theme.group(3), theme.group(2).strip() or '–'))
        elif n and _is_title(line):
            out.append(('title', line.strip()))
        else:
            out.append(('text', line))
    return out


def _is_title(line):
    """Titolo di un tema da solo sulla riga (INFORTUNATI, KOLO MUANI:), con almeno due lettere."""
    line = line.strip()
    return bool(_TITLE.match(line) and re.search(rf'[{_UP}]{{2}}', line))


def _key(text):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(text or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z]', '', text.lower())


def _people():
    """{cognome (o alias) senza accenti -> nome e cognome}: rosa del motore grafico + staff."""
    out = {}
    try:
        from livescore.graphics import goal as g
        for player in g.load_players():
            names = [player.name, *(getattr(player, 'aliases', None) or [])]
            # nome come lo scrive il canale: senza secondi nomi se la rosa ha la forma corta
            # (Juan David Cabal -> Juan Cabal, Lloyd Casius Kelly -> Lloyd Kelly; Randal Kolo Muani resta)
            first = player.name.split()[0]
            shown = min((a for a in names if a and len(a.split()) > 1 and a.split()[0] == first
                         and not re.search(r'\b\w\.', a)), key=len, default=player.name)
            for alias in names:
                if alias and not re.match(r'^\w\.', alias):
                    out.setdefault(_key(alias), shown)
            out.setdefault(_key(player.name.split()[-1]), shown)
    except Exception:  # noqa: BLE001 - senza rosa i nomi restano come scritti
        pass
    for name in STAFF:
        out.setdefault(_key(name.split()[-1]), name)
        out.setdefault(_key(name), name)
    return out


def full_name(name):
    """'Spalletti' -> 'Luciano Spalletti', 'Kolo Muani' -> 'Randal Kolo Muani' (anche su X serve nome e
    cognome); chi non è nella rosa né nello staff resta com'è."""
    found = _people().get(_key(name))
    return found if found and len(found.split()) > len(name.split()) else name


def _pre_post(text):
    """Come il canale: "pre #JuveOmonia" e "post #JuveOmonia" (non prima/dopo), fuori dalle virgolette."""
    text = re.sub(r'\b(?:dopo|post)\s+(?:la\s+partita\s+)?(?=#\w)', 'post ', text, flags=re.I)
    return re.sub(r'\b(?:prima\s+(?:della\s+partita\s+|di\s+)?|pre\s+)(?=#\w)', 'pre ', text, flags=re.I)


def _outside_quotes(text, fn):
    """Applica fn solo fuori dalle virgolette (“…” e "…")."""
    pieces = re.split(r'(“[^”]*”|"[^"]*")', text)
    return ''.join(p if i % 2 else fn(p) for i, p in enumerate(pieces))


# --- le due versioni ------------------------------------------------------------------------------
def _premium(g):
    """Emoji come la usa il canale: bandiere animate e le emoji del pack."""
    import caption
    custom = {k.replace('️', ''): v for k, v in CUSTOM_EMOJI.items()}.get(g.replace('️', ''))
    if custom:
        return caption.emoji(custom, g)
    cps = [ord(c) for c in g]
    code = ''
    if len(cps) == 2 and all(0x1F1E6 <= c <= 0x1F1FF for c in cps):
        code = ''.join(chr(c - 0x1F1E6 + ord('A')) for c in cps)
    elif cps[:1] == [0x1F3F4] and len(cps) > 2:                       # Inghilterra, Scozia, Galles
        tag = ''.join(chr(c - 0xE0000) for c in cps[1:-1]).upper()
        code = f'GB-{tag[2:]}' if tag.startswith('GB') else ''
    if code:
        if code not in caption.FLAGS and code in CHANNEL_FLAGS:
            return caption.emoji(CHANNEL_FLAGS[code], g)
        return caption.flag(code) or g
    return caption.PREMIUM.get(g, g)


def _tg_text(text, outlets=False):
    """Escape HTML, parlato in corsivo come il canale (<i>“…”.</i>, punto compreso) e, nella riga di chi
    parla, la testata in corsivo (a <i>Sky Sport</i>)."""
    pieces = re.split(r'(“[^”]*”\.?|"[^"]*"\.?)', text)
    out = []
    for i, piece in enumerate(pieces):
        piece = html.escape(piece, quote=False)
        if i % 2:
            out.append(f'<i>{piece}</i>')
        else:
            out.append(_OUTLET_RE.sub(lambda m: f'<i>{m.group(1)}</i>', piece) if outlets else piece)
    return ''.join(out)


def _face(who):
    """(id, riserva) della faccia di chi parla nel JR Pack (giocatori, Spalletti, dirigenti) o None."""
    if not who:
        return None
    try:
        import player_emoji
        return player_emoji.find(who)
    except Exception:  # noqa: BLE001 - senza pack resta l'emoji scritta
        return None


def _head_emoji(lead, who, rest, has_themes):
    """Emoji d'apertura come il canale: la faccia di chi parla al posto della bandiera (o davanti) e
    🎙 al posto di 🗣 in conferenza stampa o nella versione completa con i temi."""
    import caption
    gs = graphemes(lead)
    bare = [g.replace('️', '') for g in gs]
    if (has_themes or re.search(r'conferenza', rest, re.I)) and SPEAK in bare:
        gs[bare.index(SPEAK)] = MIC
    out = [_premium(g) for g in gs]
    face = _face(who)
    if face:
        eid, fb = face
        pos = next((i for i, g in enumerate(bare) if g not in (SPEAK, MIC)), None)
        if pos is None:
            out.insert(0, caption.emoji(eid, fb))
        else:
            out[pos] = caption.emoji(eid, fb)
    return ''.join(out)


BALD = '👨🏻‍🦲'                               # su X Spalletti è l'emoji pelato chiara
STAFF_X = '🇮🇹'                               # su X i dirigenti hanno la bandiera (sono tutti italiani)


def _is_flag(g):
    cps = [ord(c) for c in g]
    return (len(cps) == 2 and all(0x1F1E6 <= c <= 0x1F1FF for c in cps)) or (cps[:1] == [0x1F3F4] and len(cps) > 2)


def _x_lead(lead, who):
    """Emoji d'apertura su X (emoji normali): Spalletti 👨🏻‍🦲, giocatori la bandiera della loro nazione,
    dirigenti 🇮🇹; al posto della prima emoji che non è 🗣/🎙 (o davanti). Chi non si conosce: com'è scritto."""
    face = _face(who)
    if not face:
        return lead
    fb = face[1]
    bare_fb = fb.replace('️', '')
    if bare_fb == '👨‍🦲':
        mine = BALD
    elif bare_fb == '🤵‍♂':
        mine = STAFF_X
    elif _is_flag(fb):
        mine = fb
    else:
        return lead
    gs = graphemes(lead)
    pos = next((i for i, g in enumerate(gs) if g.replace('️', '') not in (SPEAK, MIC)), None)
    if pos is None:
        gs.insert(0, mine)
    else:
        gs[pos] = mine
    return ''.join(gs)


def telegram_version(block, sign=True):
    """HTML di Telegram: emoji del canale, chi parla e i temi in grassetto, parlato in corsivo, firma in fondo."""
    import caption
    lines = []
    parts = _parts(block)
    has_themes = any(p[0] in ('theme', 'title') for p in parts)
    for p in parts:
        if p[0] == 'head':
            _, lead, gap, who, rest = p
            lines.append(_head_emoji(lead, who, rest, has_themes) + gap
                         + (f'<b>{html.escape(who, quote=False)}</b>' if who else '') + _tg_text(rest, outlets=True))
        elif p[0] == 'theme':
            sep = ': ' if p[3] == ':' else f' {p[3]} '
            lines.append(f'<b>{html.escape(p[1], quote=False)}</b>{sep}{_tg_text(p[2])}')
        elif p[0] == 'title':
            lines.append(f'<b>{html.escape(p[1], quote=False)}</b>')
        else:
            lines.append(_tg_text(p[1]))
    body = '\n'.join(lines)
    return f'{body}\n\n{caption.SIGN} @Juventus_Reborn' if sign else body


def x_version(block):
    """Testo per X: hashtag sul cognome di chi parla, testata con la sua pagina, niente firma."""
    import caption
    lines = []
    for p in _parts(block):
        if p[0] == 'head':
            _, lead, gap, who, rest = p
            rest = _outside_quotes(rest, lambda s: _OUTLET_RE.sub(
                lambda m: next(v for k, v in OUTLETS.items() if k.lower() == m.group(1).lower()), s))
            lines.append(_x_lead(lead, who) + gap + (caption.x_person(who) if who else '') + rest)
        elif p[0] == 'theme':
            lines.append(f'{p[1]}: {p[2]}' if p[3] == ':' else f'{p[1]} {p[3]} {p[2]}')
        else:
            lines.append(p[1])
    return '\n'.join(lines)


SHORT_LIMIT = 280                                           # limite di X: un testo senza etichetta fino a qui è un 280


def pick(parts):
    """(blocco per Telegram, blocco per X o None): con COMPLETO e 280 il completo va su Telegram e il 280 su X.
    Un blocco solo: il 280 (o un testo corto senza etichetta) va su tutti e due, il completo solo su Telegram."""
    if not parts:
        return None, None
    short = lambda p: p[0].isdigit() or p[0] == 'BREVE'      # noqa: E731
    tg = next((p for p in parts if not short(p)), parts[0])
    x = next((p for p in parts if short(p)), None)
    if x is None and not tg[0] and x_length(x_version(tg[1])) <= SHORT_LIMIT:
        x = tg                                              # senza etichetta e corto: è già un 280
    return tg, x


def render(parts):
    """Un risultato solo: versione Telegram e versione X pronte, con i caratteri contati come X."""
    import caption
    (tg_label, tg_block), x_part = pick(parts)
    x_label, x_block = x_part or ('', '')
    tg, x = telegram_version(tg_block), (x_version(x_block) if x_part else '')
    limit = int(x_label) if x_label.isdigit() else (SHORT_LIMIT if x else None)
    x_len = x_length(x)
    return {'tg_label': tg_label, 'x_label': x_label, 'raw': {'tg': tg_block, 'x': x_block}, 'tg': tg, 'x': x,
            'tg_len': x_length(caption.plain(telegram_version(tg_block, sign=False))), 'x_len': x_len,
            'limit': limit, 'over': bool(limit and x_len > limit)}


# --- grafica (Parlato) ----------------------------------------------------------------------------
GRAPHIC_MAX = 650                       # oltre, alla grandezza minima il parlato non entra nella grafica
_QUOTE = re.compile(r'“([^”]*)”|"([^"]*)"')


def _hashtag_words(m):
    """#JuveUdinese -> Juve-Udinese (squadre dell'hashtag della partita, divise sulle maiuscole)."""
    words = re.findall(rf'[{_UP}0-9][^{_UP}0-9]*', m.group(1))
    return '-'.join(words) if len(words) > 1 else m.group(1)


def _graphic_quote(block):
    """Il parlato del blocco: tutti i pezzi tra virgolette, uniti, con il punto finale."""
    pieces = []
    for line in block.split('\n'):
        for m in _QUOTE.finditer(line):
            piece = ' '.join((m.group(1) if m.group(1) is not None else m.group(2)).split()).strip()
            if piece:
                pieces.append(piece if re.search(r'[.!?…]$', piece) else piece + '.')
    return ' '.join(pieces)


def _fit_quote(text, limit=GRAPHIC_MAX):
    """Parlato troppo lungo per la grafica: le frasi intere che ci stanno."""
    if len(text) <= limit:
        return text
    out = ''
    for sentence in re.findall(r'[^.!?…]+[.!?…]+[”"]?\s*', text):
        if len(out) + len(sentence) > limit:
            break
        out += sentence
    return out.strip() or text[:limit].rsplit(' ', 1)[0] + '…'


def graphic_text(parts):
    """{'text', 'source'} della grafica Parlato: il parlato completo e, sotto, chi parla e dove
    (Nick Woltemade a Sky Sport dopo Juve-Udinese). Dal blocco completo; se non entra nella grafica,
    dal 280; se non entra nemmeno quello, le prime frasi che ci stanno."""
    if not parts:
        return {'text': '', 'source': ''}
    tg, x = pick(parts)
    text = _graphic_quote(tg[1])
    if len(text) > GRAPHIC_MAX and x:
        text = _graphic_quote(x[1]) or text
    source = ''
    for p in _parts(tg[1]):
        if p[0] != 'head':
            continue
        _, _lead_, _gap, who, rest = p
        rest = _QUOTE.split(rest)[0] if _QUOTE.search(rest) else rest
        rest = re.sub(r'\bpost\s+(?=#)', 'dopo ', rest)
        rest = re.sub(r'\bpre\s+(?=#)', 'prima di ', rest)
        rest = re.sub(r'#(\w+)', _hashtag_words, rest)
        source = ' '.join(f'{who}{rest}'.split()).strip(' :–—-,')
        break
    return {'text': _fit_quote(text), 'source': source, 'ig': ig_version(tg[1], source)}


def ig_version(block, source=''):
    """Descrizione del post IG con la grafica Parlato (il parlato è già nella grafica): le emoji del canale,
    "Le parole di" + chi parla e dove, la firma di Instagram, #juve #juventus #cognome #partita."""
    import caption
    head = next((p for p in _parts(block) if p[0] == 'head'), None)
    who, lead, tags = '', '', ['#juve', '#juventus']
    if head:
        _, lead, _gap, who, rest = head
        lead = caption.plain(_head_emoji(lead, who, rest, False)).strip()
        normal = {'👨‍🦲': BALD, '🤵‍♂': STAFF_X}                   # emoji normali come su X (pelato rosa)
        lead = ''.join(normal.get(g.replace('️', ''), g) for g in graphemes(lead))
        if who:
            tags.append(caption.ig_tag(who.split()[-1]))
        before = _QUOTE.split(rest)[0] if _QUOTE.search(rest) else rest
        tags += [f'#{t.lower()}' for t in re.findall(r'#(\w+)', before)]
    line = f'Le parole di {source}' if source else caption.plain(telegram_version(block, sign=False))
    line = f'{lead} {line}'.strip() if source else line
    return '\n\n'.join([line, caption.IG_SIGN, ' '.join(dict.fromkeys(t for t in tags if t))])


def convert(text, mode=None):
    """{'post': {...}}: Telegram dal blocco completo, X dal blocco con il limite (o dallo stesso)."""
    text = str(text or '')
    if len(text.strip()) < 5:
        raise ValueError('Incolla il testo da sistemare.')
    if len(text) > MAX_TEXT:
        raise ValueError(f'Testo troppo lungo (massimo {MAX_TEXT} caratteri).')
    if mode == 'news':                         # News: notizie.py
        import notizie
        return {'post': notizie.render(_clean(text))}
    parts = blocks(text)
    if not parts:
        raise ValueError('Incolla il testo da sistemare.')
    post = render(parts)
    post['graphic'] = graphic_text(parts)
    return {'post': post}


def send(telegram, post):
    """Bot JR: solo la versione Telegram (pronta per il canale). Quella per X la apre la Mini App in X. -> [id]."""
    raw = (post or {}).get('raw')
    tg_block = _clean(raw.get('tg') if isinstance(raw, dict) else raw)
    if not tg_block:
        raise ValueError('Nessun testo da mandare.')
    if isinstance(raw, dict) and raw.get('mode') == 'news':
        import notizie
        return [int(telegram.copy_text(notizie.telegram_version(tg_block)))]
    return [int(telegram.copy_text(telegram_version(tg_block)))]
