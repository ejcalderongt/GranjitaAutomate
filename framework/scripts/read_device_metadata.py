"""Explicit device observations with optional read-only profile/settings navigation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.device_metadata import MetadataStore
from core.device_metadata_reader import AndroidMetadataReader


def main():
    from dotenv import dotenv_values
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True, help='Private verified inventory: ref, adb, port')
    parser.add_argument('--visible-profile', action='store_true', help='Read only a currently visible own profile')
    parser.add_argument('--screen-text', action='store_true', help='Local OCR of the currently visible supported app; do not save image')
    parser.add_argument('--own-profile', action='store_true', help='Navigate to own profile in the foreground social app and read text')
    parser.add_argument('--account-phone', action='store_true', help='Read visible account phone through bounded settings navigation')
    parser.add_argument('--app', choices=['tiktok','x'], help='Open this app before an explicit read')
    args = parser.parse_args()
    salt = dotenv_values(ROOT/'.env').get('PANDA_DEVICE_SALT')
    native = json.loads((ROOT/'config/native_dependencies.local.json').read_text())
    reader = AndroidMetadataReader(native['adb_path'], salt)
    store = MetadataStore(ROOT)
    failed = 0
    for row in json.loads(args.inventory.read_text()):
        try:
            proc = subprocess.run([reader.adb, '-P', str(row['port']), '-s', row['adb'],
                                   'shell', 'getprop', 'ro.serialno'], capture_output=True, text=True, timeout=15)
            if proc.returncode:
                raise ValueError('device_unavailable')
            serial = proc.stdout.strip()
            if not salt or hashlib.sha256((serial+salt).encode()).hexdigest()[:16] != row['ref']:
                raise ValueError('identity_mismatch')
            result = reader.collect(ref=row['ref'], serial=serial, transport=row['adb'],
                                    port=row['port'], visible=args.visible_profile or args.own_profile,
                                    screen=args.screen_text or args.own_profile, navigate_profile=args.own_profile, read_phone=args.account_phone, open_app=args.app)
            store.save(row['ref'], result)
            print(json.dumps({'ref': row['ref'], 'status': result['status'], 'parts': result['parts']}), flush=True)
        except Exception as exc:
            failed += 1
            print(json.dumps({'ref': row.get('ref'), 'status': 'failed', 'error_type': type(exc).__name__}), flush=True)
    return 2 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
