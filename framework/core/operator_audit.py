"""Private operator audit. Stores metadata, never screenshots or UI dumps."""
from contextlib import closing
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
import sqlite3
import json

ZONE = timezone(timedelta(hours=-6))

def record(path, serial, action, outcome, target=None, run_id=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS operator_events (timestamp TEXT, serial TEXT, action TEXT, outcome TEXT, target TEXT, run_id TEXT)')
        db.execute('INSERT INTO operator_events VALUES (?,?,?,?,?,?)',
                   (datetime.now(ZONE).isoformat(), serial, action, outcome, target, run_id))

def history(path, since, until, limit=500):
    start, end = date.fromisoformat(since), date.fromisoformat(until)
    if end < start or (end-start).days > 366:
        raise ValueError('Rango invalido: maximo 366 dias')
    if not Path(path).exists():
        return {'events': [], 'truncated': False}
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute('SELECT * FROM operator_events WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp DESC LIMIT ?',
                          (start.isoformat(), (end+timedelta(days=1)).isoformat(), limit+1)).fetchall()
    return {'events': [dict(row) for row in rows[:limit]], 'truncated':len(rows)>limit}

def legacy_history(folder, since, until):
    """Read existing aggregate events; destinations were never recorded."""
    start, end = date.fromisoformat(since), date.fromisoformat(until)
    if end < start or (end-start).days > 366:
        raise ValueError('Rango invalido')
    rows = []
    files = [Path(folder)/'actividad.log'] + sorted(Path(folder).glob('actividad.*.log'))
    for path in files:
        if not path.is_file() or path.is_symlink():
            continue
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                    if start <= date.fromisoformat(event['timestamp'][:10]) <= end:
                        rows.append(dict(timestamp=event['timestamp'], serial=event['serial'], action=event['accion'],
                                         outcome='Registro historico agregado; sin confirmacion individual', target=None))
                except (ValueError, KeyError, TypeError):
                    continue
    rows.sort(key=lambda r:r['timestamp'], reverse=True)
    return rows


def summarize(events):
    rows = {}
    for event in events:
        row = rows.setdefault(event['serial'], dict(estado_actual='REGISTRADO', total_scrolls_hoy=0, total_likes_hoy=0, total_comentarios_hoy=0, total_frenos_hoy=0))
        action = event['action']
        if action.startswith('PASS_'):
            row['total_scrolls_hoy'] += int('SCROLL' in action)
            row['total_likes_hoy'] += int('LIKE' in action)
            row['total_comentarios_hoy'] += int('COMMENT' in action)
        if event['outcome'] == 'input_finished_unconfirmed':
            metric = {'like':'likes', 'comment':'comentarios', 'scroll':'scrolls'}.get(action)
            if metric:
                row['total_'+metric+'_hoy'] += 1
        row['total_frenos_hoy'] += int(action == 'FRENO_BLOQUEO' or (action == 'vision' and event['outcome'] == 'BLOQUEO'))
    return rows
