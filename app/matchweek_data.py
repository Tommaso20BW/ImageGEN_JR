"""MATCHWEEK: partite della prossima giornata di Serie A da Diretta.it (pagina "calendario").

La prossima giornata è la prima del calendario. Se è già cominciata (es. l'anticipo del venerdì è
finito), le partite già giocate si prendono dai risultati, così la grafica ha sempre tutte e 10 le
partite. Accanto ai nomi: posizione e punti della classifica attuale (se Diretta.it non risponde,
la grafica esce senza).
"""
import re

import log
import risultati_data as R
from classifica_data import stagione_corrente_da_data, stagione_da_testo

PARTITE = 10        # Serie A: 20 squadre


class MatchweekError(ValueError):
    """Prossima giornata non disponibile: il messaggio si mostra nella Mini App."""


def fetch() -> dict:
    """Come _fetch, ma richieste uguali nello stesso momento (post e storia) leggono Diretta.it una volta sola."""
    import diretta_cache
    from classifica_data import SHARED_SECONDS
    return diretta_cache.shared(('matchweek', 'SA'), SHARED_SECONDS, _fetch)


def prossima(calendario, risultati):
    """(etichetta, righe) della prossima giornata: la prima del calendario, più le sue partite già giocate."""
    giornate = [g for g in R._giornate(calendario) if g[1]]
    if not giornate:
        raise MatchweekError('Diretta.it non mostra ancora la prossima giornata di Serie A.')
    etichetta, righe = giornate[0]
    visti = {(r.get('home'), r.get('away')) for r in righe}
    giocate = next((rows for label, rows in R._giornate(risultati) if label == etichetta), [])
    return etichetta, righe + [r for r in giocate if (r.get('home'), r.get('away')) not in visti]


def _fetch() -> dict:
    log.info('MATCHWEEK', 'Serie A: leggo la prossima giornata da Diretta.it')
    try:
        pagine, titolo = R._scrape({'calendario': R._url('SA', 'calendario'), 'risultati': R._url('SA', 'risultati')})
    except Exception as exc:  # noqa: BLE001 - errore della pagina -> messaggio leggibile
        log.warn('MATCHWEEK', f'Errore durante la lettura da Diretta.it: {exc}')
        raise MatchweekError('Non riesco a leggere il calendario da Diretta.it. Riprova tra poco.') from exc
    etichetta, righe = prossima(pagine.get('calendario', []), pagine.get('risultati', []))
    partite = [R._partita(r) for r in righe if r.get('home') and r.get('away')]
    if len(partite) < PARTITE and etichetta.lower().startswith('giornata'):
        log.warn('MATCHWEEK', f'{etichetta}: {len(partite)} partite su {PARTITE}')
        raise MatchweekError(f'Serie A, {etichetta}: Diretta.it mostra {len(partite)} partite su {PARTITE}. '
                             'Riprova tra qualche minuto.')
    partite.sort(key=R._ordine)
    R._loghi(partite)
    giorni = []
    for p in partite:
        d = p.pop('_giorno')
        p['giorno'], p['ora'] = (d.isoformat(), p.pop('_ora', '')) if d else ('', '')
        p.pop('_ora', None), p.pop('_home_url'), p.pop('_away_url')
        for k in ('gol_casa', 'gol_trasferta', 'rigori', 'dts', 'quando'):
            p.pop(k, None)
        if d:
            giorni.append(d)
    m = re.search(r'(\d+)', etichetta)
    log.info('MATCHWEEK', f'Serie A {etichetta}: {len(partite)} partite')
    return {
        'competition': 'SA',
        'giornata': int(m.group(1)) if m and etichetta.lower().startswith('giornata') else None,
        'date': R._date_label(giorni),
        'stagione': stagione_da_testo(titolo) or stagione_corrente_da_data(),
        'partite': partite,
        'classifica': _classifica(),
    }


def _classifica():
    """[{team, pos, pt}] della classifica attuale; [] se non si legge (la grafica esce senza)."""
    try:
        import classifica_data
        rows = classifica_data.fetch('SA')['classifica']
        return [{'team': r['team'], 'pos': r['pos'], 'pt': r['pt']} for r in rows]
    except Exception as exc:  # noqa: BLE001
        log.warn('MATCHWEEK', f'Classifica non letta, grafica senza posizioni: {exc}')
        return []
