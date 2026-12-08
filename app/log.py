"""Log di ImageGen, ordinati come quelli di LiveScore:

    [21:08:45] INFO   AVVIO      | Loghi incorporati: 148/148

Una riga per evento: ora italiana, livello, area (colonne fisse) e un messaggio in
italiano. Alla fine della sessione un riepilogo (grafiche inviate, avvisi) va nel
"Summary" del run su GitHub.

Gli stessi eventi vanno anche in Impostazioni › Log della mini app (recent()): restano tra una
sessione e l'altra in imagegen/log.json (repo degli asset). Un avviso o un errore si salva subito,
il resto alla chiusura della sessione. Nella chat del bot finiscono solo grafiche e testi.

Per capire un problema dopo, una riga può avere anche:
- detail: dove è successo (file:riga funzione, solo codice di ImageGEN) e cosa si stava facendo;
- run:    il run di GitHub Actions, con il log completo di quella sessione.
Le righe più vecchie di 30 giorni si tolgono da sole.
"""
import os
import re
import sys
import threading
import traceback
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ITALY_TZ = ZoneInfo('Europe/Rome')
# Sessione di ImageGEN (avvio del processo): Impostazioni › Log raggruppa le righe per sessione.
SESSION = datetime.now(ITALY_TZ).strftime('%Y%m%d-%H%M%S')
_SECRET_ENV = ('MANUAL_GRAPHICS_TELEGRAM_TOKEN', 'IMAGEGEN_GH_PAT', 'IMAGEGEN_ASSETS_PAT', 'GH_TOKEN')
_BOT_TOKEN_RE = re.compile(r'(?<!\d)\d{6,}:[A-Za-z0-9_-]{30,}')

# Nome di ogni grafica come nella Mini App.
KIND_NAMES = {
    'goal': 'Gol', 'saved': 'Parata', 'sub': 'Cambio', 'stats': 'Statistiche',
    'kick': 'Kick Off', 'half': 'Half Time', 'second': '2nd Half', 'end_of_90': 'End Of 90’', 'full': 'Full Time',
    'md': 'Matchday', 'pxi': 'Probabile XI', 'squad': 'Squad List', 'xi': 'Starting XI',
    'cal': 'Calendario', 'table': 'Classifica', 'conv': 'Convocati', 'jr': 'Post', 'igbn': 'Storia Instagram', 'rin': 'Rinnovo', 'bday': 'Compleanno', 'bdold': 'Compleanno ex giocatore', 'motm': 'Man of the Match', 'potm': 'Player of the Month', 'af': 'Here We Go', 'free': 'Editor libero', 'igq': 'Citazione Instagram', 'igc': 'Commento Instagram', 'xq': 'Citazione X', 'thq': 'Citazione Threads',
}

_lock = threading.Lock()
_sent = []        # (ora, grafica, dettagli) inviate in questa sessione
_warnings = 0
KEEP = 3000                     # tetto di righe in imagegen/log.json (oltre ai 30 giorni)
DAYS = 30                       # righe più vecchie: tolte da sole
LOG_SAVE_MESSAGE = 'ImageGen: log'
_recent = None                  # righe del log (le più vecchie prima), caricate alla prima riga
PERSIST = False                 # True solo nel servizio (service.main): i test non scrivono negli asset
_saving = threading.local()     # salvataggio del log in corso: un suo avviso non lo fa ripartire


def now():
    return datetime.now(ITALY_TZ).strftime('%H:%M:%S')


def kind_name(kind):
    return KIND_NAMES.get(str(kind), str(kind))


def graphic_name(data):
    """Nome della grafica per il log: "Half Time", "Italia · Half Time"..."""
    view = data.get('view') if data.get('kind') == 'table' else None
    name = {'bracket': 'Tabellone', 'results': 'Risultati', 'matchweek': 'Matchweek'}.get(view) or kind_name(data.get('kind'))
    return f'Italia · {name}' if data.get('team') == 'italy' else name


def redact(message):
    """Niente token o segreti nel log (i log di Actions si possono leggere)."""
    for name in _SECRET_ENV:
        secret = os.getenv(name)
        if secret and len(secret) >= 8:
            message = message.replace(secret, '***')
    return _BOT_TOKEN_RE.sub('***', message)


def run_url():
    """Run di GitHub Actions di questa sessione (log completo), se c'è."""
    run = os.getenv('GITHUB_RUN_ID')
    repo = os.getenv('GITHUB_REPOSITORY')
    if not (run and repo):
        return ''
    return f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{run}"


def where(exc):
    """Dove è nato l'errore: ultimi passaggi nel codice di ImageGEN (file:riga funzione)."""
    frames = traceback.extract_tb(exc.__traceback__) if exc is not None and exc.__traceback__ else []
    own = [f for f in frames if 'site-packages' not in f.filename and 'Python3' not in f.filename
           and os.sep + 'lib' + os.sep not in f.filename.lower()] or frames
    return [f'{os.path.basename(f.filename)}:{f.lineno} {f.name}' + (f' · {f.line.strip()}' if f.line else '')
            for f in own[-5:]]


def _detail(exc, context):
    rows = []
    if context:
        rows.append(' · '.join(f'{k}: {v}' for k, v in context.items() if v not in (None, '')))
    if exc is not None:
        rows.append(exc_text(exc))
        cause = exc.__cause__ or exc.__context__
        if cause is not None and cause is not exc:
            rows.append(f'causa: {exc_text(cause)}')
        rows += where(exc)
    return redact('\n'.join(r for r in rows if r))[:2000]


def line(level, area, message, exc=None, context=None):
    global _warnings
    level = level.upper()
    if level in ('WARN', 'ERROR'):
        _warnings += 1
    text = redact(str(message)).replace('\n', ' · ')
    row = {'t': datetime.now(ITALY_TZ).isoformat(timespec='seconds'), 'level': level, 'area': area.upper(), 'text': text,
           's': SESSION}
    detail = _detail(exc, context) if (exc is not None or context) else ''
    if detail:
        row['detail'] = detail
    if level != 'INFO' and run_url():
        row['run'] = run_url()
    with _lock:
        print(f'[{now()}] {level:<6} {area.upper():<10} | {text}', flush=True)
        if detail and level == 'ERROR':
            print('    ' + detail.replace('\n', '\n    '), flush=True)
        _remember(row)
    if level in ('WARN', 'ERROR') and not getattr(_saving, 'on', False):
        save()


def _remember(row):
    global _recent
    if _recent is None:
        _recent = _load()
    _recent.append(row)
    del _recent[:-KEEP]              # i 30 giorni si controllano a caricamento, lettura e salvataggio


def fresh(rows, today=None):
    """Solo le righe degli ultimi 30 giorni (al massimo KEEP)."""
    limit = ((today or datetime.now(ITALY_TZ)) - timedelta(days=DAYS)).isoformat(timespec='seconds')
    out = []
    for r in rows:
        try:
            if datetime.fromisoformat(str(r.get('t'))).isoformat(timespec='seconds') >= limit:
                out.append(r)
        except (TypeError, ValueError):
            continue                     # riga senza ora valida: non si sa quando, via
    return out[-KEEP:]


def _load():
    """Righe salvate: quelle delle sessioni (log.json) e quelle dei workflow (log_workflow.json)."""
    if not PERSIST:
        return []
    try:
        import sent_store
        rows = sent_store.load_log()
    except Exception:  # noqa: BLE001 - senza asset (avvio): si parte vuoti
        rows = []
    return fresh([r for r in rows if isinstance(r, dict) and r.get('text')])


def _workflow_rows():
    """Righe scritte dai workflow (Emoji squadre): file a parte, così nessuno cancella le righe dell'altro."""
    if not PERSIST:
        return []
    try:
        import sent_store
        rows = sent_store.load_workflow_log()
    except Exception:  # noqa: BLE001
        return []
    return [r for r in rows if isinstance(r, dict) and r.get('text')]


def recent():
    """Righe del log per la mini app, dalla più recente."""
    with _lock:
        rows = _load() if _recent is None else list(_recent)
    rows = fresh(sorted(rows + _workflow_rows(), key=lambda r: str(r.get('t', ''))))
    return list(reversed(rows))


def save():
    """imagegen/log.json nel repo degli asset (in coda con gli altri salvataggi)."""
    with _lock:
        rows = fresh(list(_recent or []))
    if not rows or not PERSIST:
        return
    _saving.on = True
    try:
        import sent_store
        sent_store.save_log(rows)
    except Exception:  # noqa: BLE001
        pass
    finally:
        _saving.on = False


def info(area, message, context=None):
    line('INFO', area, message, context=context)


def warn(area, message, exc=None, context=None):
    line('WARN', area, message, exc, context)


def error(area, message, exc=None, context=None):
    line('ERROR', area, message, exc, context)


def catch_crashes():
    """Un errore che ferma un thread o il servizio finisce nel log con il punto in cui è nato."""
    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        name = getattr(args.thread, 'name', '') or 'thread'
        error('ERRORE', f'Errore non gestito in {name}: {exc_text(args.exc_value)}', args.exc_value)

    def main_hook(kind, value, tb):
        if not issubclass(kind, (SystemExit, KeyboardInterrupt)):
            error('ERRORE', f'Errore non gestito: {exc_text(value)}', value)
        sys.__excepthook__(kind, value, tb)

    threading.excepthook = thread_hook
    sys.excepthook = main_hook


def exc_text(exc):
    """Errore breve: tipo e messaggio."""
    return f'{type(exc).__name__}: {exc}'


def kb(size):
    return f'{size / 1024 / 1024:.1f} MB' if size >= 1024 * 1024 else f'{size // 1024} KB'


def sent(name, details=''):
    """Grafica inviata su Telegram: finisce anche nel riepilogo del run."""
    with _lock:
        _sent.append((now(), name, details))


def write_summary(started, ended, extra=None):
    """Riepilogo della sessione nel "Summary" del run GitHub (se disponibile)."""
    path = os.getenv('GITHUB_STEP_SUMMARY')
    if not path:
        return
    rows = [f'### ImageGen · sessione {started}–{ended}', '']
    if _sent:
        rows += ['| Ora | Grafica | Dettagli |', '| --- | --- | --- |']
        rows += [f'| {t} | {name} | {details} |' for t, name, details in _sent]
    else:
        rows.append('Nessuna grafica inviata.')
    rows.append('')
    rows.append(f'Avvisi nel log: **{_warnings}**' if _warnings else 'Nessun avviso nel log.')
    for item in extra or ():
        rows.append(f'- {item}')
    try:
        with open(path, 'a', encoding='utf-8') as out:
            out.write('\n'.join(rows) + '\n')
    except OSError:
        pass
