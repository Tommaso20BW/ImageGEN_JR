"""Adapters to the production graphics core."""
import log
from functools import lru_cache
import io
import json
from pathlib import Path
import shutil
import tempfile
import threading


from constants import COMPETITIONS, ITALY, ITALY_COMPETITIONS


def teams(data):
    opponent = data['opponent']
    # Voce "Italia": la squadra seguita è la Nazionale (ID ESPN 162), non la Juventus.
    juve = dict(ITALY) if data.get('team') == 'italy' else {'name': 'Juventus', 'id': '111'}
    home, away = (
        (juve, opponent)
        if data['side'] == 'home'
        else (opponent, juve)
    )
    return {
        'home_name': home['name'],
        'home_id': home.get('id', ''),
        'away_name': away['name'],
        'away_id': away.get('id', ''),
    }


def _name_key(value):
    return ' '.join(str(value or '').casefold().split())


@lru_cache(maxsize=4)
def _team_display_names(core_dir_text):
    """Build display-name aliases from the LiveScore translation table.

    Example:
      AC Milan -> Milan
      FC Inter Milan -> Inter  (via manifest alias "Internazionale")
    """
    core_dir = Path(core_dir_text)
    teams_path = core_dir / 'data' / 'teams.json'
    logos_dir = core_dir / 'assets' / 'goal_graphics' / 'team_logos'
    manifest_path = logos_dir / 'manifest.json'
    if not manifest_path.is_file():
        manifest_path = logos_dir / 'fclogo_cache' / 'manifest.json'

    translated = {}

    try:
        payload = json.loads(teams_path.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        payload = {}

    if isinstance(payload, dict):
        for source_name, values in payload.items():
            display = None
            if isinstance(values, (list, tuple)) and values:
                display = values[0]
            elif isinstance(values, str):
                display = values

            if display:
                translated[_name_key(source_name)] = str(display).strip()

    aliases = dict(translated)

    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        rows = manifest.get('teams', []) if isinstance(manifest, dict) else []
    except (OSError, ValueError, TypeError):
        rows = []

    for row in rows:
        if not isinstance(row, dict):
            continue

        variants = [
            row.get('name'),
            *(row.get('aliases') or []),
        ]
        variants = [str(value).strip() for value in variants if value]

        display = None
        for variant in variants:
            display = translated.get(_name_key(variant))
            if display:
                break

        if display:
            for variant in variants:
                aliases[_name_key(variant)] = display

    return aliases


def translated_team_name(name, portrait_module):
    try:
        core_dir = Path(portrait_module.__file__).resolve().parents[2]
        return _team_display_names(str(core_dir)).get(
            _name_key(name),
            str(name),
        )
    except Exception:
        return str(name)


def _phase_with_translated_shootout(p, *, shootout=None, **kwargs):
    """Render a phase while translating only the shootout winner caption.

    Team names used for crest resolution stay untouched. Only the textual
    "X VINCE ... AI RIGORI" line is translated.
    """
    if not shootout:
        return p.phase(shootout=shootout, **kwargs)

    original_number = p.number

    def number_with_translated_winner(value, *args, **number_kwargs):
        text = str(value)
        marker = ' VINCE '

        if marker in text and text.endswith(' AI RIGORI'):
            winner, rest = text.split(marker, 1)
            display = translated_team_name(winner, p)
            text = f'{display}{marker}{rest}'.upper()

        return original_number(text, *args, **number_kwargs)

    p.number = number_with_translated_winner
    try:
        return p.phase(shootout=shootout, **kwargs)
    finally:
        p.number = original_number


class Renderer:
    def __init__(self):
        # Foto caricate dalla Mini App (id -> byte), riempito da service.Service.
        self.photos = {}
        # Persone scontornate (id foto -> PNG), riusate da anteprima e invio.
        self.cutouts = {}
        # Per thread: 3:4 e storia si preparano in parallelo e non devono azzerarsi il segnale.
        self._render_state = threading.local()
        self.cutout_lock = threading.RLock()
        # Foto del MATCHDAY e della STARTING XI con la scia (id foto -> JPEG).
        self.trails = {}

    @property
    def used_fast_cutout(self):
        """True se l'ultima grafica con foto di questo thread ha usato lo scontorno veloce."""
        return getattr(self._render_state, 'fast_cutout', False)

    @used_fast_cutout.setter
    def used_fast_cutout(self, value):
        self._render_state.fast_cutout = bool(value)

    def cutout(self, photo_id):
        """Persona scontornata da una foto caricata (PNG, calcolata una volta sola)."""
        from livescore.graphics import phase_layers

        with self.cutout_lock:
            if photo_id not in self.cutouts:
                raw = self.photos.get(photo_id)
                if not raw:
                    raise ValueError('Foto non trovata: ricaricala nella Mini App.')
                image = phase_layers.open_photo(raw)
                if phase_layers.has_transparency(image):
                    # PNG già scontornato caricato come persona: resta com'è.
                    self.cutouts[photo_id] = raw
                else:
                    out = io.BytesIO()
                    phase_layers.cutout(image).save(out, 'PNG')
                    self.cutouts[photo_id] = out.getvalue()
                while len(self.cutouts) > 6:
                    self.cutouts.pop(next(iter(self.cutouts)))
            return self.cutouts[photo_id]

    def start_fine(self, photo_id):
        """Scontorno fine (BiRefNet lite) in background per la grafica finale delle fasi."""
        from livescore.graphics import phase_layers

        raw = self.photos.get(photo_id)
        if not raw:
            return
        try:              # mai bloccare: senza scontorno fine si usa quello veloce
            phase_layers.start_fine_cutout(photo_id, phase_layers.open_photo(raw))
        except Exception as exc:  # noqa: BLE001
            log.warn('FOTO', f'Scontorno fine non avviato: {type(exc).__name__}: {exc}', exc)

    def final_cutout(self, photo_id):
        """Persona per la grafica vera: scontorno fine se pronto (aspetta fino a 20 s),
        altrimenti quello veloce dell'editor."""
        from livescore.graphics import phase_layers

        self.start_fine(photo_id)
        fine = phase_layers.fine_cutout(photo_id)
        if fine:
            return fine
        if photo_id in phase_layers._fine_jobs:      # avviato ma non pronto (o non riuscito)
            self.used_fast_cutout = True
            log.warn('FOTO', 'Scontorno fine non ancora pronto: uso quello veloce')
        return self.cutout(photo_id)

    def clean_background(self, photo_id):
        """Sfondo senza la persona ricostruito (JPEG), per l'editor."""
        from livescore.graphics import phase_layers

        raw = self.photos.get(photo_id)
        if not raw:
            raise ValueError('Foto non trovata: ricaricala nella Mini App.')
        return phase_layers.clean_background_jpeg(raw, self.cutout(photo_id))

    def _trail_photo(self, data):
        """Foto del MATCHDAY e della STARTING XI: ritocco automatico delle foto di HALF/END/FULL
        (nitidezza + chiarezza, _look_photo) e poi l'effetto movimento (scia a sinistra dal
        bordo della persona scontornata). Se lo scontorno non riesce, esce la foto senza scia."""
        key = data['photo_id']
        trail = data.get('trail') is not False
        with self.cutout_lock:
            cached = self.trails.get((key, trail))
        if cached is not None:
            return cached
        photo = self._look_photo(self._photo(data))
        if trail:
            from graphics import motion_trail
            try:
                photo = motion_trail.apply(photo, self.cutout(key))
            except Exception as exc:  # noqa: BLE001 - meglio la foto senza scia che nessuna grafica
                log.warn('GRAFICA', f'Effetto movimento non riuscito: {type(exc).__name__}: {exc}', exc)
                return photo
        with self.cutout_lock:
            self.trails[(key, trail)] = photo
            while len(self.trails) > 6:
                self.trails.pop(next(iter(self.trails)))
        return photo

    @staticmethod
    def _look_photo(raw):
        """Stesso ritocco delle foto di HALF/END/FULL (phase_layers.look: nitidezza e
        chiarezza). Foto girata come la mostra il telefono; trasparenza intatta."""
        from livescore.graphics import phase_layers

        image = phase_layers.open_photo(raw)
        cut = image.getchannel('A').getextrema()[0] < 250
        # PNG già scontornato: solo nitidezza, come nelle fasi (la chiarezza fa aloni sul bordo).
        image = phase_layers.look(image, clarity=not cut)
        out = io.BytesIO()
        if cut:
            image.save(out, 'PNG')
        else:
            image.convert('RGB').save(out, 'JPEG', quality=95, subsampling=0)
        return out.getvalue()

    def _photo(self, data):
        photo = self.photos.get(data.get('photo_id'))
        if not photo:
            raise ValueError('Foto non trovata: ricaricala nella Mini App.')
        return photo

    def render(self, data, progress=None, ghost=False):
        out = self._render(data, progress, ghost)
        # Tutte le storie IG 9:16 hanno l'effetto carta (anche citazioni e commento).
        if isinstance(data, dict) and isinstance(out, (bytes, bytearray)):
            from graphics.common import story_paper
            from webapp_payload import is_story_version
            if is_story_version(data):
                return story_paper(bytes(out))
        return out

    def _render(self, data, progress=None, ghost=False):
        """Render a graphic. ghost=True (grafiche con foto): versione leggera senza foto per l'editor. `progress(stage)` is called at the real steps of HALF/END/FULL TIME."""
        from livescore.graphics import goal as g
        from livescore.graphics import portrait as p

        def note(stage):
            if progress:
                try:
                    progress(stage)
                except Exception:
                    pass

        kind = data['kind']
        if kind == 'cal':
            from graphics import calendar

            return calendar.render(month=data['month'], matches=data['matches'])

        if kind == 'conv':
            from graphics import convocati

            roster = {p.name: p for p in g.load_players()}
            return convocati.render(
                [(roster[name], code, country, *rest) for name, code, country, *rest in data['players']],
                footer=data.get('footer'),
            )

        if kind == 'table':
            if data.get('view') == 'results':                     # risultati della giornata: solo 3:4
                from graphics import risultati

                return risultati.render(data['competition'], matches=data.get('matches'),
                                        pano='R' if data.get('album') else None)
            if data.get('view') == 'matchweek':                   # prossima giornata di Serie A
                from graphics import matchweek

                return matchweek.render(story=bool(data.get('story')))
            if data.get('view') == 'bracket':
                from graphics import tabellone

                return tabellone.render(data['competition'], story=bool(data.get('story')))
            from graphics import classifica

            story = bool(data.get('story'))
            return classifica.render(data['competition'], story=story,
                                     pano='L' if data.get('with_results') and not story else None)

        if kind in ('igq', 'xq', 'thq'):
            from graphics import ig_quote

            return ig_quote.render(photo=None if ghost else self._photo(data), text=data.get('text', ''),
                                   name=data.get('name', ''), frame=data.get('frame'), ghost=ghost,
                                   platform={'xq': 'x', 'thq': 'threads'}.get(kind, 'ig'), handle=data.get('handle', ''),
                                   verified=data.get('verified', False), story=data.get('story', False), bars=data.get('bars'),
                                   vertical=data.get('vertical', False),
                                   avatar=self.photos.get(data.get('avatar_id')) if data.get('avatar_id') else None)

        if kind == 'igc':
            from graphics import ig_comment

            return ig_comment.render(photo=None if ghost else self._photo(data), text=data.get('text', ''),
                                     name=data.get('name', ''), frame=data.get('frame'), ghost=ghost,
                                     verified=data.get('verified', False), time=data.get('time', ''),
                                     likes=data.get('likes', ''), position=data.get('position'),
                                     story=data.get('story', False),
                                     avatar=self.photos.get(data.get('avatar_id')) if data.get('avatar_id') else None)

        if kind == 'igbn':
            from graphics import ig_story

            return ig_story.render(text=data.get('text', ''),
                                   photo=self._photo(data) if data.get('photo_id') else None,
                                   color=data.get('color', 'black'), label=data.get('label', 'breaking'), label_text=data.get('label_text', ''),
                                   link=bool(data.get('link')),
                                   link_text=data.get('link_text', ''),
                                   seed=data.get('seed'), source=data.get('source', ''))

        if kind == 'rin':
            from graphics import rinnovo

            return rinnovo.render(name=data.get('name', ''), year=data.get('year', ''))

        if kind == 'bday':
            from graphics import compleanno

            # giocatore aggiunto a mano: la sua foto scontornata al posto della posa degli asset
            person = self.final_cutout(data['photo_id']) if data.get('photo_id') and not ghost else None
            return compleanno.render(name=data.get('name', ''), birth=data.get('birth', ''),
                                     age=data.get('age'), photo=data.get('photo', ''), person=person,
                                     frame=data.get('frame'), ghost=ghost, story=bool(data.get('story')))

        if kind == 'bdold':
            from graphics import compleanno_storico

            person = None if ghost else self.final_cutout(data['photo_id'])
            return compleanno_storico.render(name=data.get('name', ''), person=person,
                                             frame=data.get('frame'), ghost=ghost,
                                             vintage=data.get('vintage') is not False,
                                             story=bool(data.get('story')))

        if kind == 'motm':
            from graphics import motm

            person = None if ghost else self.final_cutout(data['photo_id'])
            return motm.render(surname=data.get('surname', ''), name=data.get('name', ''),
                               home=data.get('home', ''), away=data.get('away', ''), comp=data.get('comp', ''),
                               person=person, frame=data.get('frame'), ghost=ghost,
                               story=bool(data.get('story')))

        if kind == 'potm':
            from graphics import potm

            person = photo = None
            if not ghost:
                person = self.final_cutout(data['photo_id'])      # stessa misura della foto intera
                photo = self.photos.get(data['photo_id'])
            return potm.render(surname=data.get('surname', ''), name=data.get('name', ''),
                               month=data.get('month', ''), person=person, photo=photo, ghost=ghost)

        if kind == 'af':
            from graphics import affare_fatto

            person = None if ghost else self.final_cutout(data['photo_id'])
            return affare_fatto.render(surname=data.get('surname', ''), name=data.get('name', ''),
                                       person=person, frame=data.get('frame'), ghost=ghost)

        if kind == 'free':
            # Editor libero: l'immagine finita arriva dalla Mini App (quello che vedi è quello che invii)
            from PIL import Image

            raw = self.photos.get(data.get('photo_id'))
            if not raw:
                raise ValueError('Immagine non trovata: rifai l\'anteprima.')
            with Image.open(io.BytesIO(raw)) as image:
                out = io.BytesIO()
                image.convert('RGB').save(out, 'PNG')
                return out.getvalue()

        if kind == 'jr':
            from graphics import photo_jr

            def photo(photo_id):
                raw = self.photos.get(photo_id)
                if not raw:
                    raise ValueError('Foto non trovata: ricaricala nella Mini App.')
                return raw
            if data.get('style') == 'collage':
                return photo_jr.render(
                    color=data['color'], style='collage', ghost=ghost, shade=data.get('shade', 0),
                    cells=[] if ghost else [(photo(c['photo_id']), c) for c in data['cells']],
                )
            if data.get('style') == 'blur':
                return photo_jr.render(
                    color=data['color'], style='blur', ghost=ghost, shade=data.get('shade', 0),
                    background=None if ghost else photo(data['background_id']),
                    cards=[] if ghost else [(photo(c['photo_id']), c) for c in data['cards']],
                )
            if data.get('style') == 'title':
                return photo_jr.render(color=data['color'], style='title', photo=None if ghost else self._photo(data),
                                       frame=data['frame'], title=data['title'], title_color=data['title_color'],
                                       shade=data.get('shade', 0), ghost=ghost)
            return photo_jr.render(color=data['color'], photo=None if ghost else self._photo(data),
                                   frame=data['frame'], ratio=data.get('ratio', photo_jr.DEFAULT_RATIO),
                                   shade=data.get('shade', 0), ghost=ghost)

        common = {
            **teams(data),
            'kit': data['kit'],
            'competition': data['competition'],
        }

        friendly = 'friendly' in str(data.get('competition') or '')
        italy = data.get('team') == 'italy'
        goal_type = data.get('goal_type', 'goal')
        suffix = {'own': ' (AUTOGOL)', 'penalty': ' (RIGORE)'}.get(goal_type, '') if kind == 'goal' else ''

        if kind == 'sub':
            # CAMBIO: la stessa grafica del LiveScore (SUB/SUBS, IN sopra e OUT sotto).
            from livescore.graphics import substitution
            pairs = [tuple((str(number), name.split()[-1], name) for number, name in pair)
                     for pair in data['subs']]
            return substitution.render_png(pairs, **common)

        if kind in ('goal', 'saved') and (italy or goal_type in ('own', 'nophoto')):
            # Italia, autogol, gol senza foto: card senza foto (effetto eco).
            score = data.get('score') or (None, None)
            return p.event(
                player=None, scorer_name=data.get('player', ''), minute=data['minute'],
                saved=kind == 'saved', suffix=suffix,
                home_goals=score[0], away_goals=score[1], **common,
            ).png

        if kind in ('half', 'full', 'end_of_90') and italy:
            # Italia: fasi senza foto (scritta su due righe, risultato con i nomi delle squadre).
            score = data.get('score') or (0, 0)
            return _phase_with_translated_shootout(
                p, shootout=data.get('shootout') if kind == 'full' else None, layers=None,
                kind=kind, home_goals=score[0], away_goals=score[1],
                extra_time=kind == 'full' and bool(data.get('extra_time')), **common,
            )

        if kind in ('goal', 'saved') and friendly:
            # Amichevoli: card senza la foto del calciatore, solo scritte, risultato e loghi.
            score = data.get('score') or (None, None)
            return p.event(
                player=None, scorer_name=data['player'], minute=data['minute'],
                saved=kind == 'saved', suffix=suffix, home_goals=score[0], away_goals=score[1], **common,
            ).png

        if kind in ('half', 'full', 'end_of_90') and friendly:
            # Amichevoli: niente foto, solo scritta della fase, risultato e loghi.
            score = data.get('score') or (0, 0)
            return _phase_with_translated_shootout(
                p, shootout=data.get('shootout') if kind == 'full' else None, layers=None,
                kind=kind, home_goals=score[0], away_goals=score[1],
                extra_time=kind == 'full' and bool(data.get('extra_time')), **common,
            )

        if kind in ('goal', 'saved'):
            # Risultato accanto al minuto (assente nei payload vecchi: la card lo omette).
            score = data.get('score') or (None, None)
            args = {
                **common,
                'minute': data['minute'],
                'home_goals': score[0],
                'away_goals': score[1],
                'pose': data.get('pose', 'arms_crossed'),
            }
            if kind == 'goal':
                return g.render_goal_card(
                    **args,
                    goal_type='penalty goal' if goal_type == 'penalty' else 'goal',
                    scorer_name=data['player'],
                ).png
            return g.render_saved_card(
                **args,
                goalkeeper_name=data['player'],
            ).png

        if kind in ('half', 'full', 'end_of_90'):
            # Sfondo e persona dalle foto caricate nella Mini App (prima: pagina 1 Canva).
            from livescore.graphics import phase_layers

            score = data.get('score') or (0, 0)
            phase_args = {
                **common,
                'kind': kind,
                'home_goals': score[0],
                'away_goals': score[1],
                'extra_time': kind == 'full' and bool(data.get('extra_time')),
            }
            shootout = data.get('shootout') if kind == 'full' else None

            def draw(layers):
                return _phase_with_translated_shootout(p, shootout=shootout, layers=layers, **phase_args)

            # Ombra dietro la scritta (sfondo troppo chiaro): la decide il motore in build_layers().
            if ghost:
                return phase_layers.ghost(draw)

            note('cutout')
            person_id = data.get('person_id')
            same_photo = not person_id or person_id == data['photo_id']
            self.used_fast_cutout = False
            person = self.final_cutout(person_id or data['photo_id'])
            note('erase' if same_photo and phase_layers.moved(data.get('person_frame')) else 'compose')
            with tempfile.TemporaryDirectory(prefix='jr_manual_') as cache:
                layers = phase_layers.build_layers(
                    Path(cache),
                    background=self._photo(data),
                    person=person,
                    background_frame=data['frame'],
                    person_frame=data.get('person_frame'),
                    remove_person=same_photo,
                )
                return draw(layers)

        if kind in ('kick', 'second'):
            score = data.get('score') or (0, 0)
            # KICK OFF e 2ND HALF: senza foto (2ND HALF mostra il risultato).
            return p.phase(
                **common,
                kind=kind,
                home_goals=score[0] if kind == 'second' else 0,
                away_goals=score[1] if kind == 'second' else 0,
                shootout=None,
                layers=None,
            )

        if kind == 'xi' and data.get('team') == 'italy':
            # Italia: la STARTING XI del LiveScore (campo delle probabili, solo nomi, colori della maglia).
            from livescore.graphics import lineup as italy_xi

            rows = italy_xi.FORMATIONS[data['formation']]
            places = [1] + [place for row in rows for place in row]
            players = [{'place': place, 'pos': '', 'last': name, 'first': ''}
                       for place, name in zip(places, data['players'])]
            names = teams(data)
            return italy_xi.render_png(kit=data['kit'], formation=data['formation'], players=players,
                                       home_name=names['home_name'], away_name=names['away_name'])

        if kind == 'xi':
            from graphics import starting_xi

            from graphics.probabili import label_names, plain
            from livescore.graphics import goal as g

            # Nomi dalla rosa -> nome breve come su Canva ("MCKENNIE", "NICO GONZALEZ").
            roster = {p.name: p for p in g.load_players()}
            # Due cognomi uguali: S. ESPOSITO, P. ESPOSITO.
            shown = iter(label_names([roster[name] for _, name in data['lineup'] if name in roster]))
            lineup = [(number, next(shown) if name in roster else plain(name))
                      for number, name in data['lineup']]
            return starting_xi.render(
                **teams(data),
                kit=data['kit'],
                lineup=lineup,
                photo=None if ghost else self._trail_photo(data),
                ghost=ghost,
                frame=data['frame'],
                story=bool(data.get('story')),
            )

        if kind == 'md':
            from graphics import matchday

            return matchday.render(
                **teams(data),
                kit=data['kit'],
                photo=None if ghost else self._trail_photo(data),
                ghost=ghost,
                frame=data['frame'],
                info=data['info'],
                competition=data['competition'],
            )

        if kind == 'pxi':
            from graphics import probabili
            from livescore.graphics import goal as g

            from types import SimpleNamespace
            roster = {p.name: p for p in g.load_players()}
            # Amichevoli: chi non è in rosa ha solo il nome scritto (niente foto nella grafica).
            guest = lambda name: SimpleNamespace(name=name, slug='', aliases=[], role='')
            return probabili.render(
                **teams(data),
                kit=data['kit'],
                shirt=data.get('shirt'),
                module=data['module'],
                players=[roster.get(name) or guest(name) for name in data['players']],
                layout=data.get('layout'),
                story=bool(data.get('story')),
            )

        if kind == 'squad':
            from graphics import squad_list

            return squad_list.render(
                **teams(data),
                players=data['players'],
                competition=data['competition'],
                story=bool(data.get('story')),
            )

        if kind == 'stats':
            from livescore.graphics import stats

            html = stats.build_html(
                **common,
                rows=data.get('rows', []),
                momento=data['moment'],
                league_name=dict((v, k) for k, v in COMPETITIONS + ITALY_COMPETITIONS)[
                    data['competition']
                ],
            )
            target = Path(stats.render(html, hd_output=True))
            try:
                return target.read_bytes()
            finally:
                if (
                    target.name == 'stats.png'
                    and target.parent.name.startswith('jr_stats_')
                ):
                    shutil.rmtree(target.parent)

        raise ValueError('Tipo grafica non supportato')
