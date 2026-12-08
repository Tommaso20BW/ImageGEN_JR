"""Validate ImageGEN Mini App requests."""
import hashlib
import json
import math
import re
import uuid

from constants import COMPETITIONS, ITALY_COMPETITIONS, KINDS, STATS, parse_minute, parse_stat_pair
from graphics.squad_list import parse_squad
from graphics.starting_xi import FREE_ZOOM_MIN, PLAYERS as PLAYERS_IN_XI, parse_lineup
from graphics.matchday import parse_info
from graphics import ig_story, photo_jr
from graphics.calendar import parse_matches

VALID_KINDS = {value for _, value in KINDS}
TABLE_COMPETITIONS = {'SA', 'CI', 'UCL', 'UEL', 'UECL'}
# Serie A solo classifica, Coppa Italia solo tabellone; le coppe europee tutti e due.
VALID_COMPETITIONS = {value for _, value in COMPETITIONS}
VALID_KITS = {'home', 'away', 'third'}
from graphics.uefa import THEMES as UEFA_THEMES, theme_for as uefa_theme_for  # noqa: E402
VALID_SIDES = {'home', 'away'}
ITALY_KINDS = {'kick', 'second', 'half', 'end_of_90', 'full', 'goal', 'saved', 'stats', 'xi'}
ITALY_KITS = {'ita_home', 'ita_away'}
GOAL_TYPES = {'goal', 'penalty', 'own', 'nophoto'}   # gol, rigore, autogol, senza foto
VALID_POSES = {'arms_crossed', 'pointing', 'scream', 'point_sky', 'kiss_crest', 'shush'}
BASE_POSES = {'arms_crossed', 'pointing'}   # le esultanze possono mancare per qualche maglia
VALID_MOMENTS = {'HT', '2H_END', 'FT'}
BUSY = {'ready', 'rendering', 'sending'}


def _score(value, *, optional=False, shootout=False):
    if value in (None, '', []):
        if optional:
            return None
        raise ValueError('Risultato mancante.')
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError('Risultato non valido.')
    try:
        home, away = int(value[0]), int(value[1])
    except (TypeError, ValueError):
        raise ValueError('Risultato non valido.') from None
    if not (0 <= home <= 99 and 0 <= away <= 99):
        raise ValueError('Risultato fuori intervallo.')
    if shootout and home == away:
        raise ValueError('I rigori devono avere un vincitore.')
    return home, away


def _canonical_team(catalog, value):
    if not isinstance(value, dict):
        raise ValueError('Avversario non valido.')
    name = str(value.get('name') or '').strip()
    if not name:
        raise ValueError('Avversario mancante.')
    matches = catalog.teams(name)
    if not matches:
        raise ValueError('Avversario non presente nel catalogo.')
    exact = [row for row in matches if row['name'].casefold() == name.casefold()]
    return exact[0] if exact else matches[0]


def _free_name(value, limit=40):
    """Nome scritto a mano (giocatore o squadra): spazi uniti, lunghezza massima."""
    name = re.sub(r'\s+', ' ', str(value or '')).strip()
    if len(name) > limit:
        raise ValueError(f'Nome troppo lungo (massimo {limit} caratteri).')
    return name


def _stats_fields(incoming):
    moment = str(incoming.get('moment') or '')
    if moment not in VALID_MOMENTS:
        raise ValueError('Momento statistiche non valido.')
    rows = _rows(incoming.get('rows'))
    if not rows:
        raise ValueError('Inserisci almeno una statistica.')
    return {'moment': moment, 'rows': rows}


def _italy_state(incoming, kind, competition, kit, side, now):
    if kind not in ITALY_KINDS:
        raise ValueError("Grafica non disponibile per l'Italia.")
    if competition not in {value for _, value in ITALY_COMPETITIONS}:
        raise ValueError('Competizione non valida.')
    if kit not in ITALY_KITS:
        raise ValueError('Scegli la maglia Home o Away.')
    if side not in VALID_SIDES:
        raise ValueError('Casa/trasferta non valido.')
    opponent = _free_name((incoming.get('opponent') or {}).get('name') if isinstance(incoming.get('opponent'), dict) else '')
    if not opponent:
        raise ValueError('Scrivi la squadra avversaria.')
    data = {'kind': kind, 'team': 'italy', 'competition': competition, 'kit': kit, 'side': side,
            'opponent': {'name': opponent, 'id': ''}}
    if kind in ('goal', 'saved'):
        goal_type = str(incoming.get('goal_type') or 'goal') if kind == 'goal' else 'goal'
        if goal_type not in GOAL_TYPES:
            raise ValueError('Tipo di gol non valido.')
        name = _free_name(incoming.get('player'))
        if not name:
            raise ValueError('Scrivi il nome del portiere.' if kind == 'saved'
                             else "Scrivi chi ha fatto l'autogol." if goal_type == 'own' else 'Scrivi il nome del marcatore.')
        data.update(player=name, goal_type=goal_type,
                    minute=parse_minute(str(incoming.get('minute') or '')),
                    score=_score(incoming.get('score'), optional=True))
    elif kind in ('second', 'half', 'full', 'end_of_90'):
        data['score'] = _score(incoming.get('score'))
        if kind == 'full':
            data['extra_time'] = incoming.get('extra_time') is True
            data['shootout'] = _score(incoming.get('shootout'), optional=True, shootout=True)
    elif kind == 'stats':
        data.update(_stats_fields(incoming))
    elif kind == 'xi':
        # STARTING XI dell'Italia (stessa grafica del LiveScore): modulo e 11 cognomi scritti a
        # mano, in ordine: portiere, poi ogni linea dalla difesa all'attacco, da sinistra a destra.
        from livescore.graphics import lineup as italy_xi
        formation = str(incoming.get('formation') or '')
        if formation not in italy_xi.FORMATIONS:
            raise ValueError('Modulo non valido.')
        names = incoming.get('players')
        if not isinstance(names, list) or len(names) != 11:
            raise ValueError('Scrivi gli 11 titolari.')
        names = [_free_name(n, 30) for n in names]
        if not all(names):
            raise ValueError('Scrivi gli 11 titolari.')
        # Due cognomi uguali: servono iniziali diverse (S. Esposito, P. Esposito), se no si chiede.
        folded = [' '.join(n.split()).casefold() for n in names]
        bare = [re.sub(r'^\w\.\s+', '', n) for n in folded]
        for i, j in ((i, j) for i in range(11) for j in range(i + 1, 11)):
            if bare[i] == bare[j] and (folded[i] == folded[j] or bare[i] in (folded[i], folded[j])):
                surname = re.sub(r'^\w\.\s+', '', ' '.join(names[i].split()))
                raise ValueError(f"Ci sono due {surname.upper()}: scrivi anche l'iniziale del nome "
                                 f"(es. S. {surname}).")
        data.update(formation=formation, players=names)
    return {'id': uuid.uuid4().hex[:10], 'data': data, 'status': 'ready', 'updated': now,
            'source': 'webapp-direct'}


def _canonical_player(catalog, value, *, goalkeeper=False):
    name = str(value or '').strip()
    if not name:
        raise ValueError('Giocatore mancante.')
    matches = catalog.players(name, goalkeeper=goalkeeper)
    if not matches:
        raise ValueError('Giocatore non presente nel catalogo.')
    exact = [candidate for candidate in matches if candidate.casefold() == name.casefold()]
    if exact:
        return exact[0]
    if len(matches) == 1:
        return matches[0]
    raise ValueError('Giocatore ambiguo: selezionalo dall’elenco.')


def _lineup_name(catalog, value):
    """Amichevoli: nome del catalogo se il giocatore è in rosa, altrimenti il nome scritto.
    In rosa solo se il nome (o un alias, es. "McKennie") corrisponde per intero: con la ricerca
    per parte del nome un nome inventato ("Wes", "Kennie") diventava un giocatore della rosa."""
    name = ' '.join(str(value or '').split())
    if not name or len(name) > 30:
        raise ValueError('Nome giocatore non valido.')
    from livescore.graphics import goal as g
    key = g.normalize_name(name)
    for player in g.load_players():
        if key in {g.normalize_name(n) for n in [player.name, *player.aliases]}:
            return player.name
    return name


MAX_SUBS = 5
MAX_SUBS_FRIENDLY = 11                  # in amichevole si può cambiare tutta la squadra


def _subs(catalog, value, competition=''):
    """CAMBIO: da 1 a 5 coppie (esce, entra), 11 in amichevole; ogni giocatore [numero di maglia, nome].
    Chi è in rosa prende il nome del catalogo; un nome scritto a mano (es. un ragazzo della
    Primavera) resta come scritto."""
    limit = MAX_SUBS_FRIENDLY if 'friendly' in competition else MAX_SUBS
    if not isinstance(value, list) or not 1 <= len(value) <= limit:
        raise ValueError(f'Scegli da 1 a {limit} cambi.')
    pairs, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise ValueError('Cambio non valido.')
        pair = []
        for side in ('out', 'in'):
            player = item.get(side)
            if not isinstance(player, dict):
                raise ValueError('Scegli chi entra e chi esce.')
            name = _lineup_name(catalog, player.get('name'))
            number = str(player.get('number') or '').strip()
            if not re.fullmatch(r'[1-9]\d?', number):
                raise ValueError(f'Manca il numero di maglia di {name}.')
            if name in seen:
                raise ValueError(f'{name} è stato scelto due volte.')
            seen.add(name)
            pair.append([int(number), name])
        pairs.append(pair)
    return pairs



def _nation(incoming):
    """Nazionalità scelta a mano per la bandiera del testo: {'nation': 'Argentina'} o {} se vuota."""
    text = str(incoming.get('nation') or '').strip()[:40]
    if not text:
        return {}
    from graphics import convocati
    return {'nation': convocati.nation(text)[1]}


def _photo_id(value):
    value = str(value or '')
    if not re.fullmatch(r'[0-9a-f]{16}', value):
        raise ValueError('Carica una foto.')
    return value


def _frame(value, min_zoom=1.0):
    """Posizione della foto: spostamento del centro (frazione pagina) e zoom."""
    if not isinstance(value, dict):
        raise ValueError('Posizione foto non valida.')
    try:
        frame = {k: float(value.get(k, d)) for k, d in (('x', 0), ('y', 0), ('zoom', 1))}
    except (TypeError, ValueError):
        raise ValueError('Posizione foto non valida.') from None
    if not all(math.isfinite(v) for v in frame.values()):
        raise ValueError('Posizione foto non valida.')
    frame['x'] = max(-3.0, min(3.0, frame['x']))
    frame['y'] = max(-3.0, min(3.0, frame['y']))
    frame['zoom'] = max(min_zoom, min(6.0, frame['zoom']))
    # Rotazione (rotella stile iPhone), -45..45 gradi: solo se c'è.
    try:
        rot = float(value.get('rot', 0))
    except (TypeError, ValueError):
        rot = 0.0
    if math.isfinite(rot) and rot:
        frame['rot'] = max(-45.0, min(45.0, rot))
    return {k: round(v, 5) for k, v in frame.items()}


def _rows(value):
    if not isinstance(value, list):
        return []
    rows, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise ValueError('Statistiche non valide.')
        label = str(item.get('label') or '').strip()
        if label not in STATS or label in seen:
            raise ValueError('Statistica non valida.')
        home = str(item.get('home') or '').strip()
        away = str(item.get('away') or '').strip()
        if not home and not away:
            continue
        if not home or not away:
            raise ValueError(f'{label}: inserisci entrambi i valori.')
        pair = parse_stat_pair(f'{home}/{away}')
        if not pair:
            continue
        if label in ('POSSESSO', 'PRECISIONE PASSAGGI'):
            if any(float(v.rstrip('%')) > 100 for v in pair):
                raise ValueError(f'{label}: percentuale oltre 100.')
            pair = tuple(v.rstrip('%') + '%' for v in pair)
        for cell in pair:
            number = float(cell.rstrip('%'))
            if not math.isfinite(number):
                raise ValueError('Statistica non valida.')
        rows.append((label, pair[0], pair[1]))
        seen.add(label)
    return sorted(rows, key=lambda row: STATS.index(row[0]))


def _build_state(envelope, catalog, now, expected_session):
    if not isinstance(envelope, dict):
        raise ValueError('Richiesta non valida.')

    raw_size = len(json.dumps(envelope, ensure_ascii=False).encode('utf-8'))
    if raw_size > 4096:
        raise ValueError('Dati Mini App troppo lunghi.')

    if str(envelope.get('session') or '') != str(expected_session):
        raise ValueError('Sessione non valida.')

    if envelope.get('v') != 1 or envelope.get('action') != 'render':
        raise ValueError('Versione Mini App non supportata.')

    incoming = envelope.get('data')
    if not isinstance(incoming, dict):
        raise ValueError('Richiesta non valida.')

    kind = str(incoming.get('kind') or '')
    competition = str(incoming.get('competition') or '')
    kit = str(incoming.get('kit') or '')
    side = str(incoming.get('side') or '')

    if kind not in VALID_KINDS:
        raise ValueError('Tipo grafica non valido.')

    # CALENDARIO: mese e partite (avversario e casa/trasferta per riga).
    if kind == 'cal':
        try:
            month, year = int(incoming.get('month')), int(incoming.get('year'))
        except (TypeError, ValueError):
            raise ValueError('Mese non valido.') from None
        if not 2000 <= year <= 2100:
            raise ValueError('Anno non valido.')
        rows = incoming.get('matches')
        matches = parse_matches(month, year, rows)
        for match in matches:
            match['opponent'] = _canonical_team(catalog, match['opponent'])
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'cal', 'month': month, 'year': year, 'matches': matches},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # CONVOCATI IN NAZIONALE: giocatori della rosa (serve la foto), nazione e nome come scritto.
    if kind == 'conv':
        from graphics import convocati
        rows = incoming.get('players')
        if not isinstance(rows, list) or not rows:
            raise ValueError('Incolla i convocati: una riga per giocatore.')
        if len(rows) > convocati.MAX_PLAYERS:
            raise ValueError(f'Al massimo {convocati.MAX_PLAYERS} giocatori.')
        players, order = [], []
        for row in rows:
            row = row if isinstance(row, dict) else {}
            name = _canonical_player(catalog, row.get('name'))
            base, under = convocati.split_under(row.get('nation'))
            code, country = convocati.nation(base)
            shown = _free_name(row.get('shown')) or name
            first = row.get('first')      # parole del nome scelte nella Mini App (None: salvate o la prima)
            first = first if isinstance(first, int) and 1 <= first < len(shown.split()) else None
            players.append([name, code, f'{country} U{under}' if under else country, shown, first])
            order.append((convocati._key(country), under or 0, convocati._key(shown)))
        if len({p[0] for p in players}) != len(players):
            raise ValueError('Lo stesso giocatore compare due volte.')
        # In ordine di nazionale (poi le giovanili della stessa nazione, poi il nome).
        players = [p for _o, p in sorted(zip(order, players), key=lambda t: t[0])]
        footer = incoming.get('footer')
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'conv', 'players': players,
                     'footer': _free_name(footer, 60) if isinstance(footer, str) else None},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # CLASSIFICA / TABELLONE: solo competizione e vista; i dati si leggono da Diretta.it al render.
    if kind == 'table':
        if competition not in TABLE_COMPETITIONS:
            raise ValueError('Scegli Serie A, Coppa Italia, Champions, Europa o Conference League.')
        # Coppa Italia: solo tabellone. Serie A: solo classifica. Coppe europee: classifica o tabellone.
        # "results": i risultati della giornata da soli (l'anteprima della Mini App per l'album).
        view = 'bracket' if competition == 'CI' else str(incoming.get('view') or 'table')
        # "matchweek": le partite della prossima giornata (solo Serie A), post e storia.
        if (view not in ('table', 'bracket', 'results', 'matchweek') or (competition == 'SA' and view == 'bracket')
                or (competition != 'SA' and view == 'matchweek')):
            raise ValueError('Scegli classifica o tabellone.')
        data = {'kind': 'table', 'competition': competition}
        if view != 'table':
            data['view'] = view
        # Solo la classifica: il post è un album con i risultati come seconda foto. Il tabellone
        # (Coppa Italia compresa) i risultati li ha già dentro, quindi niente seconda foto.
        if incoming.get('with_results') is True and view == 'table':
            data['with_results'] = True
        # Solo alcune partite nella foto dei risultati (nessuna = tutte).
        if view == 'results' and incoming.get('album') is True:     # seconda foto dell'album: sfondo disteso
            data['album'] = True
        matches = incoming.get('matches')
        if matches and (view == 'results' or data.get('with_results')):
            if (not isinstance(matches, list) or len(matches) > 40
                    or not all(isinstance(m, str) and 0 < len(m) <= 100 and '|' in m for m in matches)):
                raise ValueError('Partite scelte non valide.')
            data['matches'] = list(dict.fromkeys(matches))
        return {
            'id': uuid.uuid4().hex[:10],
            'data': data,
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # CITAZIONE IG: foto scelta del post, testo (modificabile), nome e foto profilo dell'account.
    if kind in ('igq', 'xq', 'thq'):
        from graphics import ig_quote
        text = ig_quote.clean_text(incoming.get('text'))
        story = kind == 'igq' and incoming.get('story') is True        # storia: il testo può mancare
        if not text and not story:
            raise ValueError('Scrivi il testo della citazione.')
        data = {'kind': kind, 'photo_id': _photo_id(incoming.get('photo_id')), 'text': text,
                'name': ig_quote.clean_name(incoming.get('name')), 'frame': _frame(incoming.get('frame'))}
        data['handle'] = ig_quote.clean_name(incoming.get('handle'))
        data['verified'] = incoming.get('verified') is True
        if story:
            data['story'] = True
            bars = incoming.get('bars')
            if isinstance(bars, list) and 1 <= len(bars) <= 30 and all(
                    isinstance(b, (int, float)) and not isinstance(b, bool) and 0 <= b <= 1 for b in bars):
                data['bars'] = [round(float(b), 2) for b in bars]
        if incoming.get('vertical') is True:                           # la stessa citazione in formato 9:16
            data['vertical'] = True
        if incoming.get('avatar_id'):
            data['avatar_id'] = _photo_id(incoming.get('avatar_id'))
        return {
            'id': uuid.uuid4().hex[:10],
            'data': data,
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # COMMENTO IG: foto del post con un commento scelto, nel 3:4 e nella storia.
    if kind == 'igc':
        from graphics import ig_comment, ig_quote
        text = ig_quote.clean_text(incoming.get('text'))[:ig_comment.MAX_TEXT]
        name = ig_quote.clean_name(incoming.get('name'))
        if not text:
            raise ValueError('Scrivi il testo del commento.')
        if not name:
            raise ValueError('Scrivi il nome di chi ha commentato.')
        data = {'kind': kind, 'photo_id': _photo_id(incoming.get('photo_id')), 'text': text, 'name': name,
                'frame': _frame(incoming.get('frame')), 'verified': incoming.get('verified') is True,
                'time': ig_comment.clean_short(incoming.get('time'), 12),
                'likes': ig_comment.clean_short(incoming.get('likes'), 10),
                'position': ig_comment.clean_position(incoming.get('position'))}
        if incoming.get('avatar_id'):
            data['avatar_id'] = _photo_id(incoming.get('avatar_id'))
        return {
            'id': uuid.uuid4().hex[:10],
            'data': data,
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # STORIE IG - Breaking News: niente partita, solo testo e/o foto (almeno uno dei due).
    if kind == 'igbn':
        raw, found = ig_story.split_source(incoming.get('text'))
        text = ig_story.clean_text(raw)
        source = ig_story.clean_source(incoming.get('source') or found)
        photo_id = incoming.get('photo_id')
        if not text and not photo_id:
            raise ValueError('Scrivi un testo o scegli una foto.')
        # seed: gli angoli delle strisce cambiano a ogni grafica, ma la stessa grafica rifatta resta uguale
        # (deciso dal contenuto più sotto: anteprima e file salvato devono essere identici)
        data = {'kind': 'igbn', 'text': text, 'color': ig_story.text_color(incoming.get('color')),
                'label': ig_story.label_key(incoming.get('label'))}
        if data['label'] == 'custom':
            # titolo scritto a mano: se resta vuoto (solo emoji o spazi) niente titolo
            data['label_text'] = ig_story.clean_label(incoming.get('label_text'))
            if not data['label_text']:
                data['label'] = 'none'
                del data['label_text']
        if source:
            data['source'] = source
        if incoming.get('link'):
            # spazio vuoto per il pulsante link di Instagram
            data['link'] = True
            # testo che si metterà sul pulsante di Instagram: decide quanto è lunga la striscia
            words = ig_story.clean_link_text(incoming.get('link_text'))
            if words:
                data['link_text'] = words
        if photo_id:
            data['photo_id'] = _photo_id(photo_id)
        content = json.dumps(data, sort_keys=True, ensure_ascii=False).encode('utf-8')
        data['seed'] = int.from_bytes(hashlib.sha256(content).digest()[:4], 'big') % (1 << 30)
        return {
            'id': uuid.uuid4().hex[:10],
            'data': data,
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # RINNOVI: maglia home con nome e anno di scadenza (font dello Juventus Store).
    if kind == 'rin':
        from graphics import rinnovo
        name, year = rinnovo.clean_name(incoming.get('name')), rinnovo.clean_year(incoming.get('year'))
        if not name:
            raise ValueError('Scrivi il nome.')
        if len(year) != 4:
            raise ValueError("Scrivi l'anno con 4 cifre.")
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'rin', 'name': name, 'year': year, **_nation(incoming)},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # COMPLEANNO: giocatore, una sua posa dagli asset, nome scritto sulla striscia, data ed età.
    if kind == 'bday':
        from graphics import compleanno
        from livescore.graphics import goal as g
        if incoming.get('photo_id'):
            # giocatore non in elenco: foto caricata a mano (scontornata dal servizio)
            name, photo, photo_id = '', '', _photo_id(incoming.get('photo_id'))
        else:
            name = _canonical_player(catalog, incoming.get('player'))
            player = next((p for p in g.load_players() if p.name == name), None)
            if player is None:
                raise ValueError('Giocatore non presente nel catalogo.')
            photo, photo_id = str(incoming.get('photo') or ''), ''
            compleanno.photo_path(photo, player)
        label = compleanno.clean_name(incoming.get('name') or name)
        if not label:
            raise ValueError('Scrivi il nome.')
        born = compleanno.parse_birth(incoming.get('birth'))
        if not born:
            raise ValueError('Scrivi la data di nascita.')
        age = str(incoming.get('age') or '').strip()
        age = int(age) if age.isdigit() and 0 < int(age) < 100 else compleanno.age_on_birthday(born)
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'bday', 'player': name, 'photo': photo, 'name': label,
                     'birth': born.isoformat(), 'age': age, 'frame': compleanno.clean_frame(incoming.get('frame')),
                     **({'photo_id': photo_id} if photo_id else {}), **_nation(incoming)},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # COMPLEANNO STORICO: foto caricata (scontornata dal servizio), nome sopra il titolo.
    if kind == 'bdold':
        from graphics import compleanno
        label = compleanno.clean_name(incoming.get('name'))
        if not label:
            raise ValueError('Scrivi il nome.')
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'bdold', 'name': label, 'photo_id': _photo_id(incoming.get('photo_id')),
                     'frame': compleanno.clean_frame(incoming.get('frame')),
                     'vintage': incoming.get('vintage') is not False, **_nation(incoming)},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # MAN OF THE MATCH: foto caricata (scontornata dal servizio), cognome, nome in firma e partita.
    if kind == 'motm':
        from graphics import motm
        surname = motm.clean_text(incoming.get('surname'), motm.SURNAME_MAX)
        if not surname:
            raise ValueError('Scrivi il cognome.')
        home, away = motm.clean_text(incoming.get('home'), motm.TEAM_MAX), motm.clean_text(incoming.get('away'), motm.TEAM_MAX)
        if not home or not away:
            raise ValueError('Scrivi le squadre.')
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'motm', 'surname': surname, 'name': motm.clean_name(incoming.get('name')),
                     'home': home, 'away': away, 'comp': motm.clean_text(incoming.get('comp'), motm.COMP_MAX),
                     'photo_id': _photo_id(incoming.get('photo_id')), 'frame': motm.clean_frame(incoming.get('frame'))},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # PLAYER OF THE MONTH: foto intera caricata (scontornata dal servizio), cognome, nome e uno o più mesi.
    if kind == 'potm':
        from graphics import motm, potm
        surname = motm.clean_text(incoming.get('surname'), motm.SURNAME_MAX)
        if not surname:
            raise ValueError('Scrivi il cognome.')
        month = potm.clean_month(incoming.get('months') or incoming.get('month'))
        if not month:
            raise ValueError('Scegli il mese.')
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'potm', 'surname': surname, 'name': motm.clean_name(incoming.get('name')),
                     'month': month, 'photo_id': _photo_id(incoming.get('photo_id'))},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # AFFARE FATTO: foto caricata (scontornata dal servizio) e spostata a mano, nome e cognome.
    if kind == 'af':
        from graphics import affare_fatto as af
        surname = af.M.clean_text(incoming.get('surname'), af.SURNAME_MAX)
        if not surname:
            raise ValueError('Scrivi il cognome.')
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'af', 'surname': surname, 'name': af.M.clean_text(incoming.get('name'), af.NAME_MAX),
                     'photo_id': _photo_id(incoming.get('photo_id')), 'frame': af.clean_frame(incoming.get('frame')),
                     **_nation(incoming)},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # EDITOR LIBERO: immagine già disegnata nella Mini App, didascalia scritta a mano (facoltativa).
    if kind == 'free':
        caption = '\n'.join(' '.join(line.split()) for line in str(incoming.get('caption') or '').replace('\r', '').split('\n')).strip()
        return {
            'id': uuid.uuid4().hex[:10],
            'data': {'kind': 'free', 'photo_id': _photo_id(incoming.get('photo_id')),
                     'title': ' '.join(str(incoming.get('title') or '').split())[:40], 'caption': caption[:900]},
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }

    # FOTO + JR: niente partita, solo foto e colore del logo.
    if kind == 'jr':
        try:
            color = photo_jr.clean_color(incoming.get('color'))      # PNG pronto, hex o sfumatura
        except ValueError:
            raise ValueError('Scegli il colore del JR.') from None
        style = str(incoming.get('style') or 'classic')
        if style not in photo_jr.STYLES:
            raise ValueError('Stile non valido.')
        if style == 'blur':
            # Sfocata (pagina 26 Canva): 1-4 foto con posizione e larghezza, una è lo sfondo.
            cards = incoming.get('cards')
            if not isinstance(cards, list) or not 1 <= len(cards) <= photo_jr.MAX_CARDS:
                raise ValueError(f'Carica da 1 a {photo_jr.MAX_CARDS} foto.')
            cards = [{'photo_id': _photo_id(c.get('photo_id') if isinstance(c, dict) else None),
                      **photo_jr.clean_card(c)} for c in cards]
            background = _photo_id(incoming.get('background_id'))
            if background not in {c['photo_id'] for c in cards}:
                raise ValueError('Scegli la foto per lo sfondo.')
            jr_data = {'kind': 'jr', 'style': 'blur', 'color': color,
                       'background_id': background, 'cards': cards}
        elif style == 'collage':
            # Collage: da 2 a 9 riquadri già calcolati dalla Mini App, ognuno con la sua foto.
            jr_data = {'kind': 'jr', 'style': 'collage', 'color': color,
                       'cells': photo_jr.clean_cells(incoming.get('cells'), _photo_id)}
        elif style == 'title':
            # Titolo: foto 3:4 spostabile, titolo in basso con il suo colore.
            jr_data = {'kind': 'jr', 'style': 'title', 'color': color,
                       'title': photo_jr.clean_title(incoming.get('title')),
                       'title_color': photo_jr.clean_title_color(incoming.get('title_color')),
                       'photo_id': _photo_id(incoming.get('photo_id')),
                       'frame': _frame(incoming.get('frame'))}
        else:
            ratio = str(incoming.get('ratio') or photo_jr.DEFAULT_RATIO)
            if ratio not in photo_jr.RATIOS:
                raise ValueError('Formato non valido.')
            jr_data = {'kind': 'jr', 'style': 'classic', 'color': color, 'ratio': ratio,
                       'photo_id': _photo_id(incoming.get('photo_id')),
                       'frame': _frame(incoming.get('frame'))}
        shade = photo_jr.clean_shade(incoming.get('shade'))
        if shade:
            jr_data['shade'] = shade            # ombra dell'angolo dietro al logo (regolatore Ombra)
        return {
            'id': uuid.uuid4().hex[:10],
            'data': jr_data,
            'status': 'ready',
            'updated': now,
            'source': 'webapp-direct',
        }
    # ITALIA (Nazionale): grafiche LiveScore senza foto, colori azzurro (home) o bianco (away),
    # avversaria scritta a mano (al posto degli stemmi vanno i nomi delle squadre).
    if incoming.get('team') == 'italy':
        return _italy_state(incoming, kind, competition, kit, side, now)

    if competition not in VALID_COMPETITIONS:
        raise ValueError('Competizione non valida.')
    # UCL / UEL / Conference: colori della competizione, solo per Matchday, Starting XI e
    # Probabile XI e solo con una partita di quella competizione.
    if kit in UEFA_THEMES:
        if kind not in ('md', 'xi', 'pxi') or uefa_theme_for(competition) != kit:
            raise ValueError('Tema UEFA non valido per questa partita.')
    elif kit not in VALID_KITS:
        raise ValueError('Kit non valido.')
    if side not in VALID_SIDES:
        raise ValueError('Casa/trasferta non valido.')

    data = {
        'kind': kind,
        'competition': competition,
        'kit': kit,
        'side': side,
        'opponent': _canonical_team(catalog, incoming.get('opponent')),
    }
    # Amichevoli: grafiche senza foto dei calciatori e senza foto caricate (solo testo,
    # risultato e loghi) in Gol, Parata, Half time, End of 90', Full time e Probabile XI.
    friendly = uefa_theme_for(competition) == 'friendly'

    goal_type = str(incoming.get('goal_type') or 'goal') if kind == 'goal' else 'goal'
    if goal_type not in GOAL_TYPES:
        raise ValueError('Tipo di gol non valido.')
    if kind == 'goal' and goal_type in ('own', 'nophoto'):
        # Autogol (giocatore avversario) o gol senza foto: nome scritto a mano, card senza foto.
        name = _free_name(incoming.get('player'))
        if not name:
            raise ValueError("Scrivi chi ha fatto l'autogol." if goal_type == 'own' else 'Scrivi il nome del marcatore.')
        data.update(player=name, goal_type=goal_type,
                    minute=parse_minute(str(incoming.get('minute') or '')),
                    score=_score(incoming.get('score'), optional=True))
    elif kind in ('goal', 'saved'):
        data['player'] = _canonical_player(
            catalog,
            incoming.get('player'),
            goalkeeper=(kind == 'saved'),
        )
        data['minute'] = parse_minute(str(incoming.get('minute') or ''))
        if goal_type == 'penalty':      # rigore: foto del giocatore e "(RIGORE)" accanto al nome
            data['goal_type'] = 'penalty'
        # Score shown next to the minute on the card; older clients may not send it.
        data['score'] = _score(incoming.get('score'), optional=True)
        pose = str(incoming.get('pose') or ('arms_crossed' if friendly else ''))
        if pose not in VALID_POSES:
            raise ValueError('Posa non valida.')
        if pose not in BASE_POSES:
            # Senza il PNG la card ripiegherebbe in silenzio su un'altra posa: meglio dirlo subito.
            from livescore.graphics import goal as g
            player = next((p for p in g.load_players() if p.name == data['player']), None)
            assets = getattr(catalog, 'assets', g.DEFAULT_ASSET_DIR)
            if player and pose not in (g.available_poses(player, kit, assets) or ()):
                raise ValueError(f'Manca questa esultanza di {player.name} con questa maglia: scegli un\'altra posa.')
        data['pose'] = pose

    elif kind == 'sub':
        # CAMBIO: coppie (esce, entra) con numero e nome; il minuto va solo nel testo.
        data['subs'] = _subs(catalog, incoming.get('subs'), competition)
        data['minute'] = parse_minute(str(incoming.get('minute') or ''))

    elif kind in ('second', 'half', 'full', 'end_of_90'):
        data['score'] = _score(incoming.get('score'))
        if kind != 'second' and not friendly:
            # Sfondo (foto) + persona: scontornata dalla foto stessa (person_id
            # assente) o caricata a parte; person_frame assente = segue lo sfondo.
            data['photo_id'] = _photo_id(incoming.get('photo_id'))
            # Sfondo sempre fermo e a pagina piena: la posizione dal client non conta.
            data['frame'] = {'x': 0.0, 'y': 0.0, 'zoom': 1.0}
            person_id = incoming.get('person_id')
            data['person_id'] = _photo_id(person_id) if person_id else None
            person_frame = incoming.get('person_frame')
            data['person_frame'] = _frame(person_frame, min_zoom=0.2) if person_frame else None
        if kind == 'full':
            # Spunta "Supplementari": solo dicitura sotto il risultato.
            data['extra_time'] = incoming.get('extra_time') is True
            data['shootout'] = _score(
                incoming.get('shootout'),
                optional=True,
                shootout=True,
            )

    elif kind == 'xi':
        lineup = parse_lineup(incoming.get('lineup'))
        if isinstance(incoming.get('lineup'), list):
            # Chi è in rosa prende il nome del catalogo; gli altri restano come scritti.
            lineup = [(number, _lineup_name(catalog, name)) for number, name in lineup]
            if len({name for _n, name in lineup}) != PLAYERS_IN_XI:
                raise ValueError('Lo stesso giocatore è stato scelto due volte.')
        data['lineup'] = lineup
        data['photo_id'] = _photo_id(incoming.get('photo_id'))
        data['frame'] = _frame(incoming.get('frame'), min_zoom=FREE_ZOOM_MIN)
        # Effetto movimento: acceso di default, "trail": false lo spegne.
        data['trail'] = incoming.get('trail') is not False

    elif kind == 'md':
        data['photo_id'] = _photo_id(incoming.get('photo_id'))
        data['frame'] = _frame(incoming.get('frame'), min_zoom=FREE_ZOOM_MIN)
        data['info'] = parse_info(incoming.get('stadium'), incoming.get('time'), incoming.get('date'))
        # Effetto movimento: acceso di default, "trail": false lo spegne.
        data['trail'] = incoming.get('trail') is not False

    elif kind == 'pxi':
        module = str(incoming.get('module') or '')
        import layouts as _layouts
        if not _layouts.exists(module):
            raise ValueError('Modulo non valido.')
        names = incoming.get('players')
        if not isinstance(names, list) or len(names) != 11:
            raise ValueError('Scegli 11 giocatori.')
        # Amichevoli: solo nomi, niente foto, quindi va bene anche chi non è in rosa.
        players = [(_lineup_name if friendly else _canonical_player)(catalog, n) for n in names]
        if len(set(players)) != 11:
            raise ValueError('Lo stesso giocatore è stato scelto due volte.')
        data['module'] = module
        data['players'] = players
        source = str(incoming.get('source') or '')       # sito da cui e' presa (Sky / Gazzetta)
        data['source'] = source if source in ('sky', 'gazzetta') else ''
        # Colori UEFA: la maglia serve comunque per le foto dei giocatori.
        if kit in UEFA_THEMES and not friendly:
            shirt = str(incoming.get('shirt') or '')
            if shirt not in VALID_KITS:
                raise ValueError('Scegli la maglia dei giocatori.')
            data['shirt'] = shirt
        # Disposizione di "Modifica" (assente = salvata o Canva).
        if incoming.get('layout') is not None:
            import layouts
            data['layout'] = layouts.clean(module, incoming.get('layout'))

    elif kind == 'squad':
        data['players'] = parse_squad(incoming.get('squad'))

    elif kind == 'stats':
        data.update(_stats_fields(incoming))

    return {
        'id': uuid.uuid4().hex[:10],
        'data': data,
        'status': 'ready',
        'updated': now,
        'source': 'webapp-direct',
    }


# Grafiche in due formati: 3:4 e storia IG (9:16). "story": true chiede la storia.
STORY_KINDS = ('bday', 'bdold', 'xi', 'pxi', 'squad', 'table', 'motm', 'igc')
# Citazioni: "story" vuol dire citare una storia altrui, il formato 9:16 si chiede con "vertical".
VERTICAL_KINDS = ('igq', 'xq', 'thq')


def is_story_version(data):
    """La richiesta è la versione 9:16 di una grafica doppia."""
    return (data.get('story') is True and data.get('kind') in STORY_KINDS
            or data.get('vertical') is True and data.get('kind') in VERTICAL_KINDS)


def parse_webapp_request(envelope, catalog, now, expected_session):
    state = _build_state(
        envelope,
        catalog,
        now,
        expected_session,
    )
    data = state['data']
    if (data.get('kind') in STORY_KINDS and data.get('team') != 'italy'
            and data.get('view') not in ('results', 'matchweek')
            and envelope['data'].get('story') is True):          # risultati e matchweek: solo post, niente storia
        data['story'] = True
        data.pop('with_results', None)                           # la storia è della sola classifica
    return state


def parse_webapp_envelope(state, envelope, catalog, now, expected_session):
    if state.get('status') in BUSY:
        return state, [{
            'text': 'Sto già generando una grafica. Attendi il PNG prima di inviarne un’altra.'
        }]

    try:
        return parse_webapp_request(
            envelope,
            catalog,
            now,
            expected_session,
        ), []
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return state, [{'text': f'Mini App: {exc}'}]


def parse_webapp_update(state, update, catalog, now, expected_session):
    """Legacy Telegram web_app_data parser, kept only for compatibility/tests."""
    try:
        message = update.get('message') or {}
        raw = str((message.get('web_app_data') or {}).get('data') or '')
        if not raw or len(raw.encode('utf-8')) > 4096:
            raise ValueError('Dati Mini App mancanti o troppo lunghi.')
        envelope = json.loads(raw)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return state, [{'text': f'Mini App: {exc}'}]

    return parse_webapp_envelope(
        state,
        envelope,
        catalog,
        now,
        expected_session,
    )
