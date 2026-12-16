"""Explicitly remove SFA profiles while retaining the client and a protected pilot."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'io.nekohasekai.sfa'


def profile_artifact(path):
    return bool(re.fullmatch(r'/sdcard/Download/AGX-ES(?:[-_ .()A-Za-z0-9]*)?\.json', path)
        or re.fullmatch(r'/data/local/tmp/agx[-_A-Za-z0-9./]*\.json', path) and '..' not in path)


def reset_one(row, keep_ref, adb, salt, apk, runner=subprocess.run):
    result = {'ref': row['ref'], 'checked_at': datetime.now(timezone.utc).isoformat()}
    # No device command, including install/clear, may reach the protected pilot.
    if row['ref'] == keep_ref:
        return {**result, 'status': 'preserved'}
    if row['port'] not in (5037, 5038) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}', row['adb']):
        return {**result, 'status': 'failed', 'error_type': 'invalid_route'}
    base = [adb, '-H', '127.0.0.1', '-P', str(row['port']), '-s', row['adb']]
    def call(*args, timeout=15):
        p = runner(base+list(args), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        if p.returncode:
            raise RuntimeError('device_operation_failed')
        return p.stdout.strip()
    def identity():
        serial = call('shell', 'getprop ro.serialno')
        if hashlib.sha256((serial+salt).encode()).hexdigest()[:16] != row['ref']:
            raise ValueError('identity_changed')
    try:
        identity()
        selection = call('shell', 'settings get secure always_on_vpn_app')
        if selection == PACKAGE:
            call('shell', 'settings delete secure always_on_vpn_app')
            call('shell', 'settings delete secure always_on_vpn_lockdown')
            call('shell', 'settings delete secure always_on_vpn_lockdown_whitelist')
        elif selection not in ('null', '', '0'):
            return {**result, 'status': 'blocked', 'reason': 'different_vpn_selected'}
        installed = call('shell', 'pm path '+PACKAGE+' || true').startswith('package:')
        if not installed:
            identity()
            if 'Success' not in call('install', str(apk), timeout=120):
                raise RuntimeError('client_install_failed')
            result['client_installed_now'] = True
        identity()
        call('shell', 'am force-stop '+PACKAGE)
        if 'Success' not in call('shell', 'pm clear '+PACKAGE, timeout=35):
            raise RuntimeError('profile_clear_failed')
        result['app_data_cleared'] = True
        call('shell', 'cmd appops set '+PACKAGE+' ACTIVATE_VPN default')
        # Remove only our recognizable imported/diagnostic JSON copies, never
        # other app profiles or arbitrary shared-storage files.
        listing = call('shell', "find /sdcard/Download /data/local/tmp -maxdepth 2 -type f -name '*.json' 2>/dev/null || true")
        removed = 0
        for path in listing.splitlines():
            if not profile_artifact(path):
                continue
            try:
                content = call('shell', 'cat '+shlex.quote(path))
                if len(content) > 2_000_000:
                    continue
                config = json.loads(content)
                if not any(o.get('type') == 'socks' and o.get('tag') == 'provider'
                           for o in config.get('outbounds', [])):
                    continue
                identity()
                call('shell', 'rm -f '+shlex.quote(path))
                removed += 1
            except (ValueError, TypeError, AttributeError):
                continue
        result['imported_copies_removed'] = removed
        identity()
        result['client_installed'] = call('shell', 'pm path '+PACKAGE).startswith('package:')
        result['always_on_removed'] = call('shell', 'settings get secure always_on_vpn_app') != PACKAGE
        services = call('shell', 'dumpsys activity services '+PACKAGE)
        result['vpn_stopped'] = '.bg.VPNService}' not in services
        sockets = call('shell', 'cat /proc/net/tcp /proc/net/tcp6')
        result['proxy_listener_absent'] = not bool(re.search(r':45E3\s+\S+\s+0A\b', sockets, re.I))
        result['status'] = 'cleared' if all(result[k] for k in
            ('app_data_cleared', 'client_installed', 'always_on_removed', 'vpn_stopped', 'proxy_listener_absent')) else 'incomplete'
    except Exception as exc:
        result.update(status='failed', error_type=type(exc).__name__)
    return result


def main():
    from dotenv import dotenv_values
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--keep-ref', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--execute', action='store_true', required=True)
    args = parser.parse_args()
    rows = json.loads(args.inventory.read_text())
    if not re.fullmatch('[a-f0-9]{16}', args.keep_ref) or not rows or len({r['ref'] for r in rows}) != len(rows):
        parser.error('Distinct verified inventory and protected device reference required')
    native = json.loads((ROOT/'config/native_dependencies.local.json').read_text())
    salt = dotenv_values(ROOT/'.env')['PANDA_DEVICE_SALT']
    apk = ROOT/'tools/sing-box/SFA-1.14.9-arm64-v8a.apk'
    report = {'started_at': datetime.now(timezone.utc).isoformat(), 'keep_ref': args.keep_ref,
        'apk_sha256': hashlib.sha256(apk.read_bytes()).hexdigest(), 'devices': []}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(reset_one, row, args.keep_ref, native['adb_path'], salt, apk) for row in rows]):
            result = future.result()
            report['devices'].append(result)
            args.output.write_text(json.dumps(report, ensure_ascii=True))
            print(json.dumps({'completed': len(report['devices']), 'total': len(rows),
                'cleared': sum(r['status']=='cleared' for r in report['devices']),
                'preserved': sum(r['status']=='preserved' for r in report['devices'])}), flush=True)
    report['completed_at'] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(report, ensure_ascii=True))
    return 0 if all(r['status'] in ('cleared', 'preserved') for r in report['devices']) else 2


if __name__ == '__main__':
    raise SystemExit(main())
