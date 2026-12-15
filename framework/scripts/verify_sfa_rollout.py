"""Verify an explicitly prepared private SFA inventory; never start or configure VPNs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import socket

ROOT = Path(__file__).resolve().parents[1]


def main():
    import httpx
    from dotenv import dotenv_values
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, default=ROOT/'sessions/sfa-rollout/installed.json')
    parser.add_argument('--adb-path', type=Path)
    parser.add_argument('--update-catalog', action='store_true')
    parser.add_argument('--retry-failed', action='store_true')
    parser.add_argument('--native-probe', type=Path, help='Official Android sing-box executable for fallback')
    parser.add_argument('--workers', type=int, choices=(1, 2, 4), default=4)
    args = parser.parse_args()
    adb = args.adb_path
    if adb is None:
        adb = Path(json.loads((ROOT/'config/native_dependencies.local.json').read_text())['adb_path'])
    rows = json.loads(args.inventory.read_text())
    salt = dotenv_values(ROOT/'.env').get('PANDA_DEVICE_SALT')
    if not salt or not rows or any(not r.get('eligible') for r in rows):
        raise ValueError('Verified awake inventory and local identity salt required')
    jar = ROOT/'tools/sfa-probe/probe.jar'
    if not jar.is_file():
        raise ValueError('Build VpnEgressProbe first')
    checksum = hashlib.sha256(jar.read_bytes()).hexdigest()
    native_checksum = hashlib.sha256(args.native_probe.read_bytes()).hexdigest() if args.native_probe else None
    native_config = ROOT/'sessions/sfa-rollout/direct-probe.json'
    if args.native_probe:
        ips = sorted({item[4][0] for item in socket.getaddrinfo('api.ipify.org', 443, socket.AF_INET, socket.SOCK_STREAM)})
        native_config.write_text(json.dumps({'log': {'disabled': True},
            'dns': {'servers': [{'type': 'hosts', 'tag': 'known', 'predefined': {'api.ipify.org': ips}}], 'final': 'known'},
            'outbounds': [{'type': 'direct', 'tag': 'system-network', 'domain_resolver': 'known'}],
            'route': {'final': 'system-network'}}))
    destination = ROOT/'sessions/sfa-rollout/verification.json'
    preserved = {}
    if args.retry_failed and destination.is_file():
        preserved = {r['ref']: r for r in json.loads(destination.read_text())['devices'] if r['https']}

    def verify(row):
        result = {'ref': row['ref'], 'name': row.get('name'), 'vpn_running': False,
                  'https': False, 'status': 'failed', 'checked_at': datetime.now(timezone.utc).isoformat()}
        if (not re.fullmatch(r'192\.168\.1\.\d{1,3}:5555', row['adb'])
                or row['port'] not in (5037, 5038)):
            raise ValueError('Invalid private inventory transport')
        base = [str(adb), '-P', str(row['port']), '-s', row['adb']]
        remote = '/data/local/tmp/agx-vpn-probe.jar'
        def call(*parts, timeout=25):
            proc = subprocess.run(base+list(parts), capture_output=True, text=True, timeout=timeout)
            if proc.returncode:
                raise RuntimeError('adb_operation_failed')
            return proc.stdout
        try:
            serial = call('shell', 'getprop', 'ro.serialno').strip()
            if hashlib.sha256((serial+salt).encode()).hexdigest()[:16] != row['ref']:
                raise ValueError('identity_changed')
            state = call('shell', 'settings get secure always_on_vpn_app; dumpsys activity services io.nekohasekai.sfa; dumpsys power')
            result['awake'] = bool(re.search(r'mWakefulness=Awake\b', state))
            result['vpn_running'] = (state.splitlines()[0].strip() == 'io.nekohasekai.sfa'
                and '.bg.VPNService}' in state and 'isForeground=true' in state)
            if not result['vpn_running']:
                raise ValueError('vpn_not_running')
            call('push', str(jar), remote)
            if call('shell', 'sha256sum', remote).split()[0] != checksum:
                raise ValueError('probe_hash_mismatch')
            body = call('shell', 'CLASSPATH='+remote+' app_process /system/bin org.panda.qa.VpnEgressProbe', timeout=40)
            match = re.search(r'^VPN_EGRESS_IP=([0-9.]+)$', body, re.M)
            if not match or not ipaddress.ip_address(match[1]).is_global:
                raise ValueError('public_exit_unverified')
            result.update(https=True, ip=match[1], status='passed')
        except Exception as exc:
            result['error_type'] = type(exc).__name__
            if args.native_probe and result['vpn_running']:
                try:
                    native = '/data/local/tmp/agx-sfa-fetch'
                    config = '/data/local/tmp/agx-sfa-direct.json'
                    call('push', str(args.native_probe), native)
                    if call('shell', 'sha256sum', native).split()[0] != native_checksum:
                        raise ValueError('native_probe_hash_mismatch')
                    call('push', str(native_config), config)
                    call('shell', 'chmod', '700', native)
                    body = call('shell', native+' -c '+config+' tools fetch https://api.ipify.org', timeout=40)
                    ip = body.strip()
                    if not ipaddress.ip_address(ip).is_global:
                        raise ValueError('native_exit_invalid')
                    result.update(https=True, ip=ip, status='passed', probe='native_direct_system_network',
                                  dns_bootstrap='controller resolved api.ipify.org; TLS hostname unchanged')
                except Exception as fallback:
                    result['fallback_error_type'] = type(fallback).__name__
                finally:
                    try:
                        call('shell', 'rm', '-f', '/data/local/tmp/agx-sfa-fetch', '/data/local/tmp/agx-sfa-direct.json')
                    except Exception:
                        result['probe_cleanup_failed'] = True
        finally:
            try:
                call('shell', 'rm', '-f', remote)
            except Exception:
                result['probe_cleanup_failed'] = True
        print(json.dumps({'ref': row['ref'], 'vpn': result['vpn_running'], 'https': result['https']}), flush=True)
        return result

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        checked = list(pool.map(verify, [r for r in rows if r['ref'] not in preserved]))
    by_ref = {**preserved, **{r['ref']: r for r in checked}}
    results = [by_ref[r['ref']] for r in rows]
    geos = {}
    with httpx.Client(timeout=15, trust_env=False) as client:
        for ip in sorted({r['ip'] for r in results if r.get('https')}):
            for host, url in [('ipwho.is', 'https://ipwho.is/'+ip),
                              ('ipinfo.io', 'https://ipinfo.io/'+ip+'/json')]:
                try:
                    response = client.get(url)
                    response.raise_for_status()
                    data = response.json()
                    country = data.get('country_code') or data.get('country')
                    if data.get('ip') == ip and re.fullmatch('[A-Z]{2}', country or ''):
                        geos[ip] = {'country': country, 'city': data.get('city'), 'source': host}
                        break
                except (httpx.HTTPError, ValueError):
                    continue
        for result in results:
            if result.get('ip'):
                result['geo'] = geos.get(result['ip'])
            if args.update_catalog and result['https'] and result['vpn_running']:
                response = client.put('http://127.0.0.1:8765/api/device-health/'+result['ref']+'/vpn',
                                      headers={'X-Lab-Action': 'device-vpn'}, json={'configured': True})
                result['catalog_updated'] = response.status_code == 200
    report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'devices': results,
              'scope': 'SFA foreground VPN service plus direct Android HTTPS probe; no explicit proxy',
              'total': len(results), 'vpn_running': sum(r['vpn_running'] for r in results),
              'https_passed': sum(r['https'] for r in results),
              'spain_verified': sum((r.get('geo') or {}).get('country') == 'ES' for r in results)}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('total', 'vpn_running', 'https_passed', 'spain_verified')}), flush=True)
    return 0 if report['https_passed'] == len(results) else 2


if __name__ == '__main__':
    raise SystemExit(main())
