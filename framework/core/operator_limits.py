"""Conservative per-plate daily ceilings for recorded input attempts."""
from contextlib import closing
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sqlite3

from core.operator_audit import ZONE


ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/operator_audit.sqlite'
DATA = Path.home() / 'OneDrive/Documents/data'


class DailyLimitReached(RuntimeError):
    """An operator configured ceiling blocked further input on this plate."""


def ceilings():
    values = (int(os.environ.get('OPERATOR_DAILY_LIKES', '20')),
              int(os.environ.get('OPERATOR_DAILY_COMMENTS', '5')))
    if min(values) < 0:
        raise ValueError('DAILY_LIMIT_INVALID')
    return values


def telemetry_counts(path, serial, app, day):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return (0, 0)
    if not isinstance(data, dict):
        raise ValueError('DAILY_TELEMETRY_INVALID')
    row = data.get(serial, {})
    if not isinstance(row, dict):
        raise ValueError('DAILY_TELEMETRY_INVALID')
    if row.get('simulado') is True:
        return (0, 0)
    keys = ('total_likes_hoy', 'total_comentarios_hoy') if app == 'tiktok' else ('likes', 'comentarios')
    values = tuple(row.get(key, 0) for key in keys)
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError('DAILY_TELEMETRY_INVALID')
    if not any(values):
        return values
    stamp = row.get('ultima_vez_visto') if app == 'tiktok' else row.get('ultimo_evento')
    if not isinstance(stamp, str):
        raise ValueError('DAILY_TELEMETRY_MISSING_DATE')
    parsed = datetime.fromisoformat(stamp)
    observed_day = (parsed.astimezone(ZONE) if parsed.tzinfo else parsed).date()
    return values if observed_day == day else (0, 0)


def _audit_counts(db, serial, app, day):
    from core.interaction_history import LEGACY_EXCLUDE

    start, end = day.isoformat(), (day + timedelta(days=1)).isoformat()
    tables = {row[0] for row in db.execute('SELECT name FROM sqlite_master WHERE type="table"')}
    counts = dict.fromkeys(('like', 'comment'), 0)
    params = (serial, start, end)
    if 'operator_interactions' in tables:
        if 'interaction_evidence' in tables:
            sql = """SELECT i.action,count(*) FROM operator_interactions i
                LEFT JOIN interaction_evidence ev ON ev.id=i.id
                WHERE i.serial=? AND i.timestamp>=? AND i.timestamp<?
                AND i.action IN ('like','comment') AND coalesce(ev.app,'tiktok')=?
                AND coalesce(ev.simulated,0)=0 GROUP BY i.action"""
            counts.update(dict(db.execute(sql, (*params, app))))
        elif app == 'tiktok':
            counts.update(dict(db.execute("""SELECT action,count(*) FROM operator_interactions
                WHERE serial=? AND timestamp>=? AND timestamp<? AND action IN ('like','comment')
                GROUP BY action""", params)))
    if app == 'tiktok' and 'operator_events' in tables:
        exclude = LEGACY_EXCLUDE if 'operator_interactions' in tables else ''
        sql = """SELECT e.action,count(*) FROM operator_events e WHERE e.serial=? AND e.timestamp>=?
            AND e.timestamp<? AND e.action IN ('like','comment') AND e.outcome='input_finished_unconfirmed' """ + exclude
        for action, count in db.execute(sql + ' GROUP BY e.action', params):
            counts[action] += count
    return counts['like'], counts['comment']


def check_in_transaction(db, serial, app, telemetry, day):
    """Reconcile the snapshot under the same lock as the next audit row."""
    if app not in ('tiktok', 'x'):
        raise ValueError('DAILY_LIMIT_INVALID_APP')
    reported = telemetry_counts(telemetry, serial, app, day)
    limits = ceilings()
    counted = _audit_counts(db, serial, app, day)
    db.execute("""CREATE TABLE IF NOT EXISTS operator_daily_floor (
        day TEXT, app TEXT, serial TEXT, likes INTEGER, comments INTEGER, PRIMARY KEY(day,app,serial))""")
    key = (day.isoformat(), app, serial)
    previous = db.execute('SELECT likes,comments FROM operator_daily_floor WHERE day=? AND app=? AND serial=?',
                          key).fetchone() or (0, 0)
    floor = tuple(max(old, value - known) for old, value, known in zip(previous, reported, counted))
    if floor != previous:
        db.execute('INSERT OR REPLACE INTO operator_daily_floor VALUES (?,?,?,?,?)', (*key, *floor))
    return all(known + old < cap for known, old, cap in zip(counted, floor, limits))


def verificar_limites_diarios(serial, app, *, db_path=DB, telemetry=None, day=None):
    if telemetry is None:
        telemetry = DATA / ('estado_placas_x.json' if app == 'x' else 'estado_placas.json')
    day = day or datetime.now(ZONE).date()
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        return check_in_transaction(db, serial, app, telemetry, day)
