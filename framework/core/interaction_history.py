"""Local interaction ledger. An input attempt is never a published action."""
import base64
from contextlib import closing
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from core.operator_audit import ZONE


LEGACY_EXCLUDE = """AND NOT EXISTS (
    SELECT 1 FROM operator_interactions n WHERE n.run_id=e.run_id AND n.serial=e.serial
    AND n.action=e.action AND n.timestamp<=e.timestamp AND n.updated_at>=e.timestamp)"""


def schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS operator_interactions (
        id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, updated_at TEXT NOT NULL,
        serial TEXT NOT NULL, run_id TEXT NOT NULL, action TEXT NOT NULL,
        outcome TEXT NOT NULL, author TEXT, description TEXT, post_url TEXT,
        post_id TEXT, comment_text TEXT, context_quality TEXT NOT NULL)''')
    db.execute('CREATE INDEX IF NOT EXISTS interactions_time ON operator_interactions(timestamp DESC, id DESC)')
    db.execute('CREATE INDEX IF NOT EXISTS interactions_device ON operator_interactions(serial, action, timestamp DESC)')
    db.execute("""CREATE TABLE IF NOT EXISTS interaction_evidence (
        id TEXT PRIMARY KEY, app TEXT NOT NULL, simulated INTEGER NOT NULL,
        advertising INTEGER, before_png INTEGER NOT NULL, after_png INTEGER NOT NULL DEFAULT 0,
        vision_context INTEGER NOT NULL DEFAULT 0)""")


def context_from_nodes(nodes):
    """Read only explicitly labelled post fields, never infer author from mentions."""
    context = dict(author=None, description=None, post_url=None, post_id=None,
                   context_quality='unidentified')
    authors, descriptions, links = set(), set(), set()
    for node in nodes:
        field = node.get('resource-id', '').rsplit('/', 1)[-1].lower()
        text = (node.get('text') or node.get('content-desc') or '').strip()
        if field in ('video_description', 'video_caption', 'desc', 'caption') and text:
            descriptions.add(text[:2000])
        if field in ('author_unique_id', 'author_name', 'unique_id') and re.fullmatch(r'@[\w.]{1,64}', text):
            authors.add(text)
        # A full canonical URL is evidence; a description hash is not a post ID.
        match = re.fullmatch(r'https://(?:www\.)?tiktok\.com/(@[A-Za-z0-9_.]+)/video/(\d+)', text)
        if match and field in ('video_url', 'current_video_url', 'share_link'):
            links.add((text, match[2], match[1]))
    if len(authors) == 1:
        context['author'] = next(iter(authors))
    if len(descriptions) == 1:
        context['description'] = next(iter(descriptions))
    if len(links) == 1 and len(authors) <= 1 and len(descriptions) <= 1:
        url, post_id, author = next(iter(links))
        if not authors or author in authors:
            context.update(post_url=url, post_id=post_id, author=author)
    if context['post_id']:
        context['context_quality'] = 'post_identified'
    elif context['author'] or context['description']:
        context['context_quality'] = 'partial'
    return context


def begin(path, serial, run_id, action, context, comment_text=None, *, app='tiktok',
          simulated=False, before_png=False, timestamp=None, limits_telemetry=None):
    if app not in ('tiktok', 'x') or action not in ('like', 'comment', 'retweet'):
        raise ValueError('Accion invalida')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    identifier = uuid4().hex
    observed = timestamp or datetime.now(ZONE)
    now = observed.isoformat()
    fields = {key: context.get(key) for key in ('author', 'description', 'post_url', 'post_id')}
    # Revalidate external UI data at the persistence boundary.
    if fields['post_url'] and not re.fullmatch(r'https://(?:www\.)?tiktok\.com/@[A-Za-z0-9_.]+/video/\d+', fields['post_url']):
        fields['post_url'] = fields['post_id'] = None
    quality = 'post_identified' if fields['post_url'] else ('partial' if fields['author'] or fields['description'] else 'unidentified')
    values = [str(fields[key])[:2000] if fields[key] is not None else None
              for key in ('author', 'description', 'post_url', 'post_id')]
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        if limits_telemetry is not None and not simulated:
            from core.operator_limits import DailyLimitReached, check_in_transaction

            db.execute('BEGIN IMMEDIATE')
            if not check_in_transaction(db, serial, app, limits_telemetry, observed.astimezone(ZONE).date()):
                raise DailyLimitReached('LIMITE_DIARIO')
        schema(db)
        db.execute('INSERT INTO operator_interactions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                   (identifier, now, now, serial, run_id, action, 'attempt_started_unconfirmed',
                    *values, comment_text[:2000] if comment_text else None, quality))
        ad = context.get('advertising')
        db.execute('INSERT INTO interaction_evidence VALUES (?,?,?,?,?,0,?)',
                   (identifier, app, int(simulated), ad if type(ad) is bool else None,
                    int(before_png), int(context.get('vision_context') is True)))
    return identifier


def finish(path, identifier, failed=False, *, after_png=False):
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        changed = db.execute('UPDATE operator_interactions SET outcome=?, updated_at=? WHERE id=?',
                             ('failed_unconfirmed' if failed else 'input_finished_unconfirmed',
                              datetime.now(ZONE).isoformat(), identifier)).rowcount
        if changed != 1:
            raise ValueError('Intento no encontrado')
        if after_png:
            db.execute('UPDATE interaction_evidence SET after_png=1 WHERE id=?', (identifier,))


def listing(path, since, until, *, action='', serial='', q='', outcome='', context='', cursor='', limit=50, app='', simulated=None):
    start, end = date.fromisoformat(since), date.fromisoformat(until)
    if end < start or (end-start).days > 366 or not 1 <= limit <= 100 or len(q) > 200 or len(serial) > 200:
        raise ValueError('Filtros invalidos')
    if app not in ('', 'tiktok', 'x') or action not in ('', 'like', 'comment', 'retweet') or outcome not in ('', 'attempt_started_unconfirmed', 'input_finished_unconfirmed', 'failed_unconfirmed'):
        raise ValueError('Filtro invalido')
    if context not in ('', 'identified', 'missing'):
        raise ValueError('Contexto invalido')
    boundary = None
    if cursor:
        try:
            boundary = json.loads(base64.urlsafe_b64decode(cursor.encode('ascii')))
            if not isinstance(boundary, list) or len(boundary) != 2 or not all(isinstance(x, str) for x in boundary):
                raise ValueError()
        except Exception:
            raise ValueError('Cursor invalido') from None
    empty = dict(items=[], summary=dict(total=0, likes=0, comments=0, identified=0, failed=0,
                                       publications=0, repeated_comments=0), next_cursor=None)
    if not Path(path).exists():
        return empty
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.create_function('casefold', 1, lambda text: str(text or '').casefold(), deterministic=True)
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        sources = []
        if 'operator_interactions' in tables:
            extra = """coalesce(ev.app,'tiktok') AS app, coalesce(ev.simulated,0) AS simulated,
                ev.advertising, coalesce(ev.before_png,0) AS before_png, coalesce(ev.after_png,0) AS after_png,
                coalesce(ev.vision_context,0) AS vision_context"""
            join = ' LEFT JOIN interaction_evidence ev ON ev.id=i.id'
            if 'interaction_evidence' not in tables:
                extra = "'tiktok' AS app, 0 AS simulated, NULL AS advertising, 0 AS before_png, 0 AS after_png, 0 AS vision_context"
                join = ''
            sources.append("SELECT i.*, 'structured' AS source, " + extra + ' FROM operator_interactions i' + join)
        if 'operator_events' in tables:
            # Old rows never had a post description/ID. Preserve that uncertainty.
            # Match text only between this comment's start and completion, in the same run/device.
            exclude = LEGACY_EXCLUDE if 'operator_interactions' in tables else ''
            sources.append('''SELECT 'legacy-' || e.rowid AS id, e.timestamp, e.timestamp AS updated_at,
                e.serial, e.run_id, e.action, e.outcome, e.target AS author, NULL AS description,
                NULL AS post_url, NULL AS post_id,
                CASE WHEN e.action='comment' THEN (SELECT substr(t.outcome,18) FROM operator_events t
                    WHERE t.action='comment_text' AND t.serial=e.serial AND t.run_id=e.run_id
                    AND t.rowid<e.rowid AND t.rowid>(SELECT coalesce(max(s.rowid),e.rowid)
                        FROM operator_events s WHERE s.action='comment' AND s.outcome='attempt_started_unconfirmed'
                        AND s.serial=e.serial AND s.run_id=e.run_id AND s.rowid<e.rowid)
                    ORDER BY t.rowid DESC LIMIT 1) END AS comment_text,
                'legacy_unidentified' AS context_quality, 'legacy' AS source,
                'tiktok' AS app, 0 AS simulated, NULL AS advertising, 0 AS before_png, 0 AS after_png, 0 AS vision_context
                FROM operator_events e WHERE e.action IN ('like','comment')
                AND e.outcome='input_finished_unconfirmed' ''' + exclude)
        if not sources:
            return empty
        conditions = ['timestamp>=?', 'timestamp<?']
        params = [start.isoformat(), (end+timedelta(days=1)).isoformat()]
        for column, value in (('action', action), ('serial', serial), ('outcome', outcome), ('app', app)):
            if value:
                conditions.append(column+'=?')
                params.append(value)
        if simulated is not None:
            conditions.append('simulated=?')
            params.append(int(simulated))
        if q:
            conditions.append("instr(casefold(coalesce(author,'') || ' ' || coalesce(description,'') || ' ' || coalesce(comment_text,'') || ' ' || coalesce(post_id,'') || ' ' || coalesce(serial,'')), casefold(?))>0")
            params.append(q)
        if context:
            conditions.append('post_url IS NOT NULL' if context == 'identified' else 'post_url IS NULL')
        cte = 'WITH ledger AS ('+' UNION ALL '.join(sources)+'), filtered AS (SELECT * FROM ledger WHERE '+' AND '.join(conditions)+') '
        summary = dict(db.execute(cte+'''SELECT count(*) AS total, coalesce(sum(action='like'),0) AS likes,
            coalesce(sum(action='comment'),0) AS comments, coalesce(sum(post_url IS NOT NULL),0) AS identified,
            coalesce(sum(outcome='failed_unconfirmed'),0) AS failed,
            count(DISTINCT post_url) AS publications FROM filtered''', params).fetchone())
        summary['repeated_comments'] = db.execute(cte+'''SELECT coalesce(sum(n-1),0) FROM (
            SELECT count(*) n FROM filtered WHERE action='comment' AND post_url IS NOT NULL
            AND comment_text IS NOT NULL GROUP BY post_url,comment_text HAVING count(*)>1)''', params).fetchone()[0]
        page_filter, page_params = '', list(params)
        if boundary:
            page_filter = ' WHERE (timestamp, id)<(?,?)'
            page_params.extend(boundary)
        page_params.append(limit+1)
        rows = [dict(row) for row in db.execute(cte+'SELECT * FROM filtered'+page_filter+' ORDER BY timestamp DESC,id DESC LIMIT ?', page_params)]
        has_more = len(rows)>limit
        items = rows[:limit]
        next_cursor = base64.urlsafe_b64encode(json.dumps([items[-1]['timestamp'], items[-1]['id']]).encode()).decode() if has_more else None
        return dict(items=items, summary=summary, next_cursor=next_cursor)


def activity_by_day(path, today, days):
    """Aggregate recorded real attempts without reading comments or screenshots."""
    start = today - timedelta(days=days - 1)
    end = today + timedelta(days=1)
    metrics = ('total', 'likes', 'comments', 'retweets', 'completed', 'failed', 'open', 'devices')
    by_day = {
        (start + timedelta(days=index)).isoformat():
            {app: dict.fromkeys(metrics, 0) for app in ('tiktok', 'x')}
        for index in range(days)
    }
    if not Path(path).is_file():
        return by_day, False
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        sources = []
        if 'operator_interactions' in tables:
            if 'interaction_evidence' in tables:
                sources.append("""SELECT i.timestamp, coalesce(ev.app,'tiktok') AS app,
                    i.action, i.outcome, i.serial FROM operator_interactions i
                    LEFT JOIN interaction_evidence ev ON ev.id=i.id
                    WHERE i.timestamp>=? AND i.timestamp<? AND coalesce(ev.simulated,0)=0""")
            else:
                sources.append("""SELECT timestamp, 'tiktok' AS app, action, outcome, serial
                    FROM operator_interactions WHERE timestamp>=? AND timestamp<?""")
        if 'operator_events' in tables:
            exclude = LEGACY_EXCLUDE if 'operator_interactions' in tables else ''
            sources.append("""SELECT e.timestamp, 'tiktok' AS app, e.action, e.outcome, e.serial
                FROM operator_events e WHERE e.timestamp>=? AND e.timestamp<?
                AND e.action IN ('like','comment') AND e.outcome='input_finished_unconfirmed' """ + exclude)
        if not sources:
            return by_day, False
        sql = 'WITH ledger AS (' + ' UNION ALL '.join(sources) + """)
            SELECT substr(timestamp,1,10) AS day, app, count(*) AS total,
                   sum(action='like') AS likes, sum(action='comment') AS comments,
                   sum(action='retweet') AS retweets, sum(outcome='input_finished_unconfirmed') AS completed,
                   sum(outcome='failed_unconfirmed') AS failed, sum(outcome='attempt_started_unconfirmed') AS open,
                   count(DISTINCT serial) AS devices
            FROM ledger WHERE app IN ('tiktok','x') GROUP BY day,app"""
        for row in db.execute(sql, (start.isoformat(), end.isoformat()) * len(sources)):
            if row['day'] in by_day:
                by_day[row['day']][row['app']] = {key: row[key] for key in metrics}
    return by_day, True
