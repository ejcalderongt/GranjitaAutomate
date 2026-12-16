"""Explicit bounded account inventory. Private input/output; no social actions."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.device_metadata import MetadataStore
from core.device_metadata_reader import AndroidMetadataReader


def inventory_one(row, apps, adb_path, salt, store, account_phone=False):
    results = []
    for app in apps:
        try:
            if row.get('host', '127.0.0.1') not in ('127.0.0.1', 'localhost') or row['port'] not in (5037, 5038):
                raise ValueError('unsupported_route')
            identity = subprocess.run([adb_path, '-H', row.get('host', '127.0.0.1'), '-P', str(row['port']),
                '-s', row['adb'], 'shell', 'getprop', 'ro.serialno'], capture_output=True, text=True,
                encoding='utf-8', errors='replace', timeout=15)
            serial = identity.stdout.strip()
            if identity.returncode or not salt or hashlib.sha256((serial+salt).encode()).hexdigest()[:16] != row['ref']:
                raise ValueError('identity_unverified')
            result = AndroidMetadataReader(adb_path, salt).collect(ref=row['ref'], serial=serial,
                transport=row['adb'], port=row['port'], host=row.get('host', '127.0.0.1'),
                visible=True, screen=not account_phone, navigate_profile=True, open_app=app, read_phone=account_phone)
            run_id = store.save(row['ref'], result)
            verified = (result['parts'].get('account_phone',{}).get('status') == 'read' if account_phone
                else any(a['app'] == app for a in result['accounts']))
            results.append({'ref': row['ref'], 'app': app, 'run_id': run_id,
                'outcome': 'verified' if verified else 'failed' if result['status'] == 'partial' else 'pending',
                'read_status': result['status'], 'parts': result['parts'],
                'phone_state': result['parts'].get('account_phone',{}).get('state') if account_phone else None})
        except Exception as exc:
            failure = {'ref': row.get('ref'), 'app': app, 'outcome': 'failed', 'error_type': type(exc).__name__}
            try:
                failure['run_id'] = store.save(row['ref'], {'status': 'failed', 'facts': None, 'accounts': [],
                    'parts': {'inventory': {'status': 'failed', 'app': app, 'error_type': type(exc).__name__}}})
            except Exception:
                pass
            results.append(failure)
    return results


def main():
    from dotenv import dotenv_values
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apps', nargs='+', choices=('tiktok', 'x'), required=True)
    parser.add_argument('--workers', type=int, choices=(1, 2), default=2)
    parser.add_argument('--account-phone', action='store_true', help='Explicit account-settings phone census')
    args = parser.parse_args()
    rows = json.loads(args.inventory.read_text())
    if not rows or len(rows) > 40 or len({r['ref'] for r in rows}) != len(rows):
        parser.error('Expected 1..40 distinct verified device references')
    apps = list(dict.fromkeys(args.apps))
    salt = dotenv_values(ROOT/'.env').get('PANDA_DEVICE_SALT')
    adb_path = json.loads((ROOT/'config/native_dependencies.local.json').read_text())['adb_path']
    store = MetadataStore(ROOT)
    store.migrate()
    report = {'started_at': datetime.now(timezone.utc).isoformat(), 'devices': len(rows), 'results': []}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(inventory_one, row, apps, adb_path, salt, store, args.account_phone): row for row in rows}
        for future in as_completed(pending):
            report['results'].extend(future.result())
            temporary = args.output.with_suffix(args.output.suffix+'.tmp')
            temporary.write_text(json.dumps(report, ensure_ascii=True), encoding='ascii')
            temporary.replace(args.output)
            print(json.dumps({'completed_devices': len(report['results'])//len(apps),
                'total_devices': len(rows), 'outcomes': dict(Counter(r['outcome'] for r in report['results']))}), flush=True)
    report['completed_at'] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(report, ensure_ascii=True), encoding='ascii')
    return 2 if any(r['outcome'] == 'failed' for r in report['results']) else 0


if __name__ == '__main__':
    raise SystemExit(main())
