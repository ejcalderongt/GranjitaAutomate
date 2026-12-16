"""Private, versioned device observations. GET reads never contact Android."""
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

DB = Path('data/device_metadata.sqlite')


def now():
    return datetime.now(timezone.utc).isoformat()


def valid_ref(ref):
    if not isinstance(ref, str) or not re.fullmatch('[a-f0-9]{16}', ref):
        raise ValueError('invalid_device_reference')


class MetadataStore:
    def __init__(self, root):
        self.path = Path(root)/DB

    def migrate(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        existed = self.path.exists()
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > 3:
                raise ValueError('unsupported_metadata_schema')
            if version == 3:
                return
            if existed:
                backup = self.path.with_name(self.path.name+'.before-v'+('2' if version < 2 else '3')+'-'+uuid4().hex+'.bak')
                with closing(sqlite3.connect(backup)) as target:
                    db.backup(target)
            with db:
                db.executescript('''
                    CREATE TABLE IF NOT EXISTS metadata_runs (
                        id TEXT PRIMARY KEY, device_ref TEXT NOT NULL,
                        read_at TEXT NOT NULL, status TEXT NOT NULL,
                        reader_version INTEGER NOT NULL, results_json TEXT NOT NULL);
                    CREATE INDEX IF NOT EXISTS metadata_runs_device ON metadata_runs(device_ref,read_at);
                    CREATE TABLE IF NOT EXISTS metadata_accounts (
                        device_ref TEXT NOT NULL, app TEXT NOT NULL,
                        identifier TEXT NOT NULL, profile_url TEXT,
                        linked_email TEXT, link_state TEXT NOT NULL DEFAULT 'unverified',
                        state TEXT NOT NULL, source TEXT NOT NULL,
                        first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
                        run_id TEXT NOT NULL, present INTEGER NOT NULL DEFAULT 1,
                        PRIMARY KEY(device_ref,app,identifier));
                    CREATE TABLE IF NOT EXISTS metadata_facts (
                        device_ref TEXT PRIMARY KEY, facts_json TEXT NOT NULL,
                        observed_at TEXT NOT NULL, run_id TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS metadata_screens (
                        id TEXT PRIMARY KEY, device_ref TEXT NOT NULL,
                        observed_at TEXT NOT NULL, run_id TEXT NOT NULL,
                        observation_json TEXT NOT NULL);
                    CREATE INDEX IF NOT EXISTS metadata_screens_device ON metadata_screens(device_ref,observed_at);
                    CREATE TABLE IF NOT EXISTS metadata_phones (
                        device_ref TEXT NOT NULL, app TEXT NOT NULL, identifier TEXT NOT NULL,
                        observed_at TEXT NOT NULL, run_id TEXT NOT NULL,
                        observation_json TEXT NOT NULL,
                        PRIMARY KEY(run_id,app,identifier));
                    CREATE INDEX IF NOT EXISTS metadata_phones_account ON metadata_phones(device_ref,app,identifier,observed_at);
                    PRAGMA user_version=3;
                ''')

    def save(self, ref, result):
        valid_ref(ref)
        self.migrate()
        stamp, run_id = now(), uuid4().hex
        # Only structured adapter output is stored. Raw dumps and exception text
        # are deliberately absent from the reader contract.
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            snapshot = {'parts': result['parts'], 'accounts': result.get('accounts', []),
                        'facts': result.get('facts')}
            db.execute('INSERT INTO metadata_runs VALUES(?,?,?,?,?,?)',
                       (run_id, ref, stamp, result['status'], result.get('reader_version',1), json.dumps(snapshot)))
            for phone in result.get('phones', []):
                from core.account_phone import validate_observation
                validate_observation(phone)
                db.execute('INSERT INTO metadata_phones VALUES(?,?,?,?,?,?)',
                    (ref,phone['app'],phone['identifier'],stamp,run_id,json.dumps(phone)))
            if result.get('screen') is not None:
                screen = result['screen']
                if not isinstance(screen.get('text'), str) or len(screen['text']) > 20000:
                    raise ValueError('invalid_screen_text')
                db.execute('INSERT INTO metadata_screens VALUES(?,?,?,?,?)',
                    (uuid4().hex, ref, stamp, run_id, json.dumps(screen)))
            if result.get('facts') is not None:
                db.execute('''INSERT INTO metadata_facts VALUES(?,?,?,?)
                    ON CONFLICT(device_ref) DO UPDATE SET facts_json=excluded.facts_json,
                    observed_at=excluded.observed_at,run_id=excluded.run_id''',
                           (ref, json.dumps(result['facts']), stamp, run_id))
            if result['parts'].get('google', {}).get('status') == 'read':
                db.execute("UPDATE metadata_accounts SET present=0 WHERE device_ref=? AND app='google'", (ref,))
            for item in result.get('accounts', []):
                app, identifier = item['app'], item['identifier']
                if app not in ('google', 'tiktok', 'x') or not isinstance(identifier, str) or len(identifier) > 254:
                    raise ValueError('invalid_account_observation')
                url = None
                if app == 'google':
                    if not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+', identifier):
                        raise ValueError('invalid_google_email')
                else:
                    pattern = r'@[A-Za-z0-9_]{1,15}' if app == 'x' else r'@[A-Za-z0-9._]{1,64}'
                    if not re.fullmatch(pattern, identifier):
                        raise ValueError('invalid_public_handle')
                    url = ('https://x.com/' if app == 'x' else 'https://www.tiktok.com/@')+identifier.lstrip('@')
                db.execute('''INSERT INTO metadata_accounts
                    (device_ref,app,identifier,profile_url,state,source,first_seen,last_seen,run_id,present)
                    VALUES(?,?,?,?,?,?,?,?,?,1)
                    ON CONFLICT(device_ref,app,identifier) DO UPDATE SET
                    profile_url=excluded.profile_url,state=excluded.state,source=excluded.source,
                    last_seen=excluded.last_seen,run_id=excluded.run_id,present=1''',
                    (ref, app, identifier, url, item['state'], item['source'], stamp, stamp, run_id))
        return run_id

    def read(self, ref=None):
        if ref:
            valid_ref(ref)
        if not self.path.is_file():
            return {'accounts': [], 'facts': [], 'runs': [], 'screens': [], 'phones': []}
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro', uri=True, timeout=3)) as db:
            db.row_factory = sqlite3.Row
            where, params = (' WHERE device_ref=?', (ref,)) if ref else ('', ())
            accounts = [dict(r) for r in db.execute('SELECT * FROM metadata_accounts'+where+' ORDER BY device_ref,app,last_seen DESC', params)]
            facts = [dict(r) for r in db.execute('SELECT * FROM metadata_facts'+where, params)]
            runs = [dict(r) for r in db.execute('SELECT * FROM metadata_runs'+where+' ORDER BY read_at DESC LIMIT 200', params)]
            has_phones = db.execute("SELECT 1 FROM sqlite_master WHERE name='metadata_phones'").fetchone()
            phones = [dict(r) for r in db.execute('SELECT * FROM metadata_phones'+where+' ORDER BY observed_at DESC,run_id DESC', params)] if has_phones else []
            has_screens = db.execute("SELECT 1 FROM sqlite_master WHERE name='metadata_screens'").fetchone()
            screens = [dict(r) for r in db.execute('SELECT * FROM metadata_screens'+where+' ORDER BY observed_at DESC LIMIT 20', params)] if has_screens else []
        for row in facts:
            row['facts'] = json.loads(row.pop('facts_json'))
        for row in runs:
            snapshot = json.loads(row.pop('results_json'))
            row['parts'] = snapshot.get('parts', snapshot)
            row['observed_accounts'] = [{'app': a['app'], 'identifier': a['identifier']}
                                        for a in snapshot.get('accounts', [])]
            row['observed_facts'] = snapshot.get('facts')
        for row in screens:
            row['observation'] = json.loads(row.pop('observation_json'))
        for row in phones:
            row['observation'] = json.loads(row.pop('observation_json'))
        return {'accounts': accounts, 'facts': facts, 'runs': runs, 'screens': screens, 'phones': phones}
