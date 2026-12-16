"""Read-only fleet network diagnosis; temporary verified probes, no VPN changes."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import socket
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def error_kind(text):
    low = text.lower()
    for label, fragments in [('proxy_auth_rejected', ('invalid username/password', 'username/password authentication failed')),
            ('proxy_rejected', ('socks5 server rejected', 'request rejected', 'reply: 1', 'code 1')),
            ('dns_failed', ('unknownhostexception', 'no such host', 'unable to resolve host', 'unknown host')),
            ('tls_failed', ('sslhandshake', 'certificate', 'tls:')),
            ('timeout', ('timeout', 'timed out', 'deadline exceeded')),
            ('connection_refused', ('connection refused',)), ('permission_denied', ('permission denied',))]:
        if any(fragment in low for fragment in fragments):
            return label
    return 'request_failed'


def classify(row):
    if row.get('error_type') or not row.get('identity_verified'):
        return 'unverified'
    tests = row.get('tests', {})
    https = any(tests.get('default_network_'+host, {}).get('ok') for host in ('ipify', 'gstatic'))
    socks = any(tests.get('local_socks_'+host, {}).get('ok') for host in ('ipify', 'gstatic'))
    if https and not row.get('sfa_foreground'):
        return 'https_without_sfa'
    if row.get('sfa_foreground') and https and socks:
        return 'sfa_https_passed'
    if row.get('sfa_foreground') and socks and not https:
        return 'vpn_route_unverified'
    if row.get('sfa_foreground') and not https and not socks:
        return 'vpn_upstream_failed'
    return 'connectivity_unverified'


def main():
    from dotenv import dotenv_values
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--workers', type=int, choices=(1, 2, 4), default=4)
    parser.add_argument('--skip-java', action='store_true', help='Use native HTTPS probes plus Android DNS observations')
    args = parser.parse_args()
    adb = json.loads((ROOT/'config/native_dependencies.local.json').read_text())['adb_path']
    salt = dotenv_values(ROOT/'.env')['PANDA_DEVICE_SALT']
    binary, jar = ROOT/'tools/sing-box/sing-box', ROOT/'tools/sfa-probe/probe.jar'
    checksums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (binary, jar)}
    hosts = {host: sorted({r[4][0] for r in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)})
             for host in ('api.ipify.org', 'www.gstatic.com')}
    folder = ROOT/'runs'/('network-config-'+uuid4().hex)
    folder.mkdir(parents=True)
    configs = {}
    for mode in ('default_network', 'local_socks'):
        outbound = {'type': 'direct', 'tag': 'probe', 'domain_resolver': 'known'} if mode == 'default_network' else {
            'type': 'socks', 'tag': 'probe', 'server': '127.0.0.1', 'server_port': 17891, 'version': '5'}
        config = {'log': {'disabled': True}, 'dns': {'servers': [{'type': 'hosts', 'tag': 'known', 'predefined': hosts}], 'final': 'known'},
                  'outbounds': [outbound], 'route': {'final': 'probe', 'default_domain_resolver': 'known'}}
        path = folder/(mode+'.json')
        path.write_text(json.dumps(config))
        configs[mode] = path
    inventory = json.loads(args.inventory.read_text())

    def diagnose(row):
        result = {'ref': row['ref'], 'name': row.get('name'), 'tile': row.get('tile'),
                  'checked_at': datetime.now(timezone.utc).isoformat(), 'tests': {}}
        remote = '/data/local/tmp/agx_net_'+uuid4().hex
        remote_created = False
        base = [adb, '-H', '127.0.0.1', '-P', str(row['port']), '-s', row['adb']]
        def call(*parts, timeout=15):
            return subprocess.run(base+list(parts), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        def checked(*parts, timeout=15):
            p = call(*parts, timeout=timeout)
            if p.returncode:
                raise RuntimeError('adb_operation_failed')
            return p.stdout
        try:
            if row['port'] not in (5037, 5038) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}', row['adb']):
                raise ValueError('invalid_route')
            serial = checked('shell', 'getprop ro.serialno').strip()
            if hashlib.sha256((serial+salt).encode()).hexdigest()[:16] != row['ref']:
                raise ValueError('identity_mismatch')
            result['identity_verified'] = True
            settings = checked('shell', 'settings get secure always_on_vpn_app; settings get secure always_on_vpn_lockdown; settings get global private_dns_mode; settings get global private_dns_specifier; settings get global http_proxy; command -v curl; dumpsys power')
            values = settings.splitlines()
            result.update(always_on=values[0], lockdown=values[1], private_dns_mode=values[2],
                private_dns_specifier=values[3], android_http_proxy=values[4],
                curl_installed=any('/curl' in line for line in values), awake='mWakefulness=Awake' in settings)
            service = checked('shell', 'dumpsys activity services io.nekohasekai.sfa')
            result['sfa_foreground'] = '.bg.VPNService}' in service and 'isForeground=true' in service
            sockets = checked('shell', 'cat /proc/net/tcp /proc/net/tcp6')
            result['mixed_listener'] = bool(re.search(r':45E3\s+\S+\s+0A\b', sockets, re.I))
            connectivity = checked('shell', 'dumpsys connectivity')
            vpn_lines = [line.strip()[:1200] for line in connectivity.splitlines() if any(s in line for s in ('TRANSPORT_VPN', 'Transports: VPN', 'UidRanges:', 'AllowedUids:', 'DisallowedUids:'))]
            result['vpn_network_summary'] = vpn_lines[:12]
            for name, host in [('dns_ipify', 'api.ipify.org'), ('dns_monitor', 'ipv4.icanhazip.com'), ('icmp_ip', '1.1.1.1')]:
                try:
                    p = call('shell', 'timeout 11 ping -c 1 -W 2 '+host, timeout=13)
                    result['tests'][name] = {'ok': p.returncode == 0,
                        'resolved': bool(re.search(r'PING .*\([0-9a-fA-F:.]+\)', p.stdout)),
                        'reason': None if p.returncode == 0 else error_kind(p.stdout+p.stderr)}
                except subprocess.TimeoutExpired as exc:
                    output = exc.stdout or b''
                    if isinstance(output, bytes):
                        output = output.decode('utf-8', 'replace')
                    result['tests'][name] = {'ok': False, 'resolved': bool(re.search(r'PING .*\([0-9a-fA-F:.]+\)', output)), 'reason': 'timeout'}
            checked('shell', 'mkdir -p '+remote)
            remote_created = True
            for source, dest in [(binary, 'fetch'), (jar, 'probe.jar'),
                    (configs['default_network'], 'default_network.json'), (configs['local_socks'], 'local_socks.json')]:
                checked('push', str(source), remote+'/'+dest)
                if source in (binary, jar) and checked('shell', 'sha256sum '+remote+'/'+dest).split()[0] != checksums[source.name]:
                    raise ValueError('probe_hash_mismatch')
            checked('shell', 'chmod 700 '+remote+'/fetch')
            for mode in ('default_network', 'local_socks'):
                for target, url in [('ipify', 'https://api.ipify.org'), ('gstatic', 'https://www.gstatic.com/generate_204')]:
                    if mode == 'local_socks' and not result['mixed_listener']:
                        result['tests'][mode+'_'+target] = {'ok': False, 'reason': 'listener_absent'}
                        continue
                    try:
                        p = call('shell', 'timeout 18 '+remote+'/fetch -c '+remote+'/'+mode+'.json tools fetch '+url, timeout=22)
                        output = p.stdout.strip()
                        ok = p.returncode == 0
                        if ok and target == 'ipify':
                            ok = ipaddress.ip_address(output).is_global
                        test = {'ok': ok, 'exit_code': p.returncode, 'reason': None if ok else error_kind(p.stdout+p.stderr)}
                        if ok and target == 'ipify':
                            test['ip'] = output
                        if not ok:
                            test['diagnostic'] = (p.stderr or p.stdout)[-700:]
                        result['tests'][mode+'_'+target] = test
                    except subprocess.TimeoutExpired:
                        result['tests'][mode+'_'+target] = {'ok': False, 'reason': 'timeout'}
            try:
                if args.skip_java:
                    if checked('shell', 'getprop ro.serialno').strip() != serial:
                        raise ValueError('identity_changed')
                    result['identity_rechecked'] = True
                    return result
                p = call('shell', 'CLASSPATH='+remote+'/probe.jar timeout 32 app_process /system/bin org.panda.qa.VpnEgressProbe', timeout=35)
                match = re.search(r'^VPN_EGRESS_IP=([0-9.]+)$', p.stdout, re.M)
                result['tests']['android_java_https'] = {'ok': bool(match), 'exit_code': p.returncode,
                    'reason': None if match else error_kind(p.stdout+p.stderr)}
                if match:
                    result['tests']['android_java_https']['ip'] = match[1]
                elif p.stderr:
                    result['tests']['android_java_https']['diagnostic'] = p.stderr[-700:]
            except subprocess.TimeoutExpired:
                result['tests']['android_java_https'] = {'ok': False, 'reason': 'timeout'}
            if checked('shell', 'getprop ro.serialno').strip() != serial:
                raise ValueError('identity_changed')
        except Exception as exc:
            result['error_type'] = type(exc).__name__
        finally:
            if remote_created:
                try:
                    checked('shell', 'rm -f '+remote+'/fetch '+remote+'/probe.jar '+remote+'/default_network.json '+remote+'/local_socks.json; rmdir '+remote)
                except Exception:
                    result['cleanup_failed'] = True
        return result

    report = {'started_at': datetime.now(timezone.utc).isoformat(), 'devices': [],
              'scope': 'No VPN or DNS settings changed; fixed HTTPS targets and temporary verified probes'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(diagnose, r) for r in inventory]):
            result = future.result()
            result['classification'] = classify(result)
            report['devices'].append(result)
            args.output.write_text(json.dumps(report, ensure_ascii=True))
            print(json.dumps({'completed': len(report['devices']), 'total': len(inventory),
                'vpn_services': sum(r.get('sfa_foreground', False) for r in report['devices']),
                'default_https': sum(r['tests'].get('default_network_ipify', {}).get('ok', False) for r in report['devices']),
                'local_socks_https': sum(r['tests'].get('local_socks_ipify', {}).get('ok', False) for r in report['devices'])}), flush=True)
    report['completed_at'] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(report, ensure_ascii=True))
    for path in configs.values():
        path.unlink()
    folder.rmdir()


if __name__ == '__main__':
    main()
