"""Bounded Android observations with explicit own-profile navigation; no login."""
import hashlib
import json
import re
import subprocess
import time
from uuid import uuid4
from defusedxml import ElementTree as ET

VERSION = 1
PROPERTIES = ('ro.product.manufacturer', 'ro.product.model', 'ro.product.device',
              'ro.product.cpu.abi', 'ro.build.version.release', 'ro.build.version.sdk',
              'ro.build.version.security_patch', 'ro.build.fingerprint',
              'persist.sys.locale', 'persist.sys.timezone')
PACKAGES = {'tiktok': ('com.zhiliaoapp.musically', 'com.ss.android.ugc.trill', 'com.zhiliaoapp.musically.go'),
            'x': ('com.twitter.android',)}


def google_accounts(raw):
    if 'Permission Denial' in raw or 'Permission denied' in raw:
        raise ValueError('accounts_permission_denied')
    result, remaining, recognized = set(), 0, False
    for line in raw.splitlines():
        header = re.fullmatch(r'\s*Accounts:\s*(\d+)\s*', line)
        if header:
            recognized, remaining = True, int(header[1])
            continue
        account = re.fullmatch(r'\s*Account\s*\{name=([^,}]+),\s*type=([^}]+)\}\s*', line)
        if remaining and account:
            remaining -= 1
            if account[2].strip() == 'com.google':
                email = account[1].strip()
                if re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+', email):
                    result.add(email)
    if not recognized or remaining:
        raise ValueError('unrecognized_accounts_response')
    return sorted(result)


def visible_profile(xml, app):
    if app not in PACKAGES or len(xml.encode()) > 2_000_000:
        raise ValueError('invalid_profile_input')
    root = ET.fromstring(xml)
    nodes = [node for node in root.iter() if node.get('package') in PACKAGES[app]]
    parents = {child: parent for parent in root.iter() for child in parent}
    own_button = any(node.get('text', '').strip().casefold() in ('editar perfil', 'edit profile')
                     and (node.get('clickable') == 'true' or node.get('class', '').endswith('Button')
                          or parents.get(node) is not None and parents[node].get('clickable') == 'true')
                     for node in nodes)
    handles = {node.get('text', '').strip() for node in nodes
               if re.fullmatch(r'@[A-Za-z0-9_]{1,15}' if app == 'x' else r'@[A-Za-z0-9._]{1,64}', node.get('text', '').strip())}
    selected = any((node.get('text', '').casefold() in ('perfil', 'profile')
                    or node.get('content-desc', '').casefold() in ('perfil', 'profile'))
                   and (node.get('selected') == 'true' or node.get('checked') == 'true') for node in nodes)
    if own_button and len(handles) == 1 and (app == 'x' or selected):
        return next(iter(handles))
    return None


class AndroidMetadataReader:
    def __init__(self, adb_path, salt, runner=subprocess.run):
        self.adb, self.salt, self.runner = str(adb_path), salt, runner

    def collect(self, *, ref, serial, transport, host='127.0.0.1', port=5037, visible=False, screen=False, navigate_profile=False):
        if host not in ('127.0.0.1', 'localhost') or type(port) is not int or port not in (5037, 5038):
            raise ValueError('unsupported_adb_server')
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}', transport) or not self.salt:
            raise ValueError('invalid_target')
        base = [self.adb, '-H', host, '-P', str(port), '-s', transport, 'shell']
        def query(command, timeout=15):
            response = self.runner(base+[command], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
            if response.returncode or len(response.stdout.encode()) > 2_000_000:
                raise RuntimeError('device_query_failed')
            return response.stdout
        def identity():
            observed = query('getprop ro.serialno').strip()
            if observed != serial or hashlib.sha256((observed+self.salt).encode()).hexdigest()[:16] != ref:
                raise ValueError('identity_changed')
        def hierarchy():
            # Some Android builds acknowledge /dev/tty without returning XML.
            # Use a unique temporary hierarchy, read it, then always remove it.
            path = '/data/local/tmp/agx_metadata_'+uuid4().hex+'.xml'
            try:
                query('uiautomator dump '+path, timeout=20)
                return query('cat '+path)
            finally:
                try:
                    query('rm -f '+path)
                except (RuntimeError, OSError, subprocess.SubprocessError):
                    pass
        identity()
        result = {'status': 'read', 'accounts': [], 'facts': None,
                  'parts': {'tiktok': {'status': 'not_read'}, 'x': {'status': 'not_read'}}}
        try:
            emails = google_accounts(query('dumpsys account'))
            result['accounts'] += [{'app': 'google', 'identifier': email, 'state': 'device_account',
                                    'source': 'android_account_manager'} for email in emails]
            result['parts']['google'] = {'status': 'read', 'count': len(emails)}
        except Exception as exc:
            result['parts']['google'] = {'status': 'failed', 'error_type': type(exc).__name__}
        try:
            raw = query('getprop')
            props = dict(re.findall(r'^\[([^\]]+)\]: \[(.*)\]$', raw, re.M))
            result['facts'] = {key: props[key][:300] for key in PROPERTIES if key in props}
            if not result['facts']:
                raise ValueError('unrecognized_properties')
            result['facts']['observed_config_sha256'] = hashlib.sha256(
                json.dumps(result['facts'], sort_keys=True).encode()).hexdigest()
            result['parts']['fingerprint'] = {'status': 'read'}
        except Exception as exc:
            result['facts'] = None
            result['parts']['fingerprint'] = {'status': 'failed', 'error_type': type(exc).__name__}
        navigation_ok = not navigate_profile
        if navigate_profile:
            from core.profile_navigation import profile_target
            try:
                for step in range(3):
                    activity = query('dumpsys activity activities')
                    match = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', activity)
                    app = next((name for name, packages in PACKAGES.items() if match and match[1] in packages), None)
                    if not app:
                        break
                    raw = hierarchy()
                    start, end = raw.find('<?xml'), raw.rfind('</hierarchy>')
                    if start < 0 or end < 0:
                        break
                    xml = raw[start:end+len('</hierarchy>')]
                    if visible_profile(xml, app):
                        navigation_ok = True
                        break
                    if step == 2:
                        break
                    target = profile_target(xml, app, menu_opened=step > 0)
                    if target is None:
                        break
                    identity()
                    # Recheck foreground immediately before a bounded, known UI target.
                    current = query('dumpsys activity activities')
                    check = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', current)
                    if not check or check[1] != match[1]:
                        raise ValueError('foreground_changed')
                    query('input tap '+str(target[0])+' '+str(target[1]))
                    time.sleep(0.6)
                result['parts']['profile_navigation'] = {'status': 'read' if navigation_ok else 'unverified',
                    'reason': 'own_profile_verified' if navigation_ok else 'profile_not_confirmed'}
            except Exception as exc:
                result['parts']['profile_navigation'] = {'status': 'failed', 'error_type': type(exc).__name__}
        if visible and navigation_ok:
            try:
                activities = query('dumpsys activity activities')
                match = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', activities)
                app = next((app for app, packages in PACKAGES.items() if match and match[1] in packages), None)
                if app:
                    xml = hierarchy()
                    start, end = xml.find('<?xml'), xml.rfind('</hierarchy>')
                    if start < 0 or end < 0:
                        raise ValueError('profile_unreadable')
                    handle = visible_profile(xml[start:end+len('</hierarchy>')], app)
                    # Reject a foreground switch during inspection.
                    after = query('dumpsys activity activities')
                    current = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', after)
                    if not current or current[1] != match[1]:
                        raise ValueError('foreground_changed')
                    result['parts'][app] = {'status': 'read' if handle else 'unverified'}
                    if handle:
                        result['accounts'].append({'app': app, 'identifier': handle, 'state': 'profile_observed',
                                                   'source': 'visible_own_profile_v1'})
            except Exception as exc:
                result['parts']['visible_profile'] = {'status': 'failed', 'error_type': type(exc).__name__}
        if screen and navigation_ok:
            from core.screen_text import local_ocr, candidates
            try:
                def foreground():
                    match = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', query('dumpsys activity activities'))
                    return match[1] if match else None
                package = foreground()
                app = next((name for name, packages in PACKAGES.items() if package in packages), None)
                if package == 'com.google.android.gm':
                    app = 'gmail'
                if not app:
                    result['parts']['screen_text'] = {'status': 'unverified', 'reason': 'open_supported_app'}
                else:
                    capture = self.runner(base[:-1]+['exec-out', 'screencap', '-p'], capture_output=True,
                        timeout=15, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                    if capture.returncode:
                        raise RuntimeError('screen_capture_failed')
                    recognized = local_ocr(capture.stdout)
                    if foreground() != package:
                        raise ValueError('foreground_changed')
                    text = recognized['text']
                    result['screen'] = {'text': text, 'package': package, 'app': app,
                        'engine': 'windows_ocr', 'language': recognized.get('language'),
                        'state': 'unverified', 'confidence': None, 'candidates': candidates(text, app)}
                    result['parts']['screen_text'] = {'status': 'read' if text.strip() else 'unverified',
                        'characters': len(text), 'reason': 'candidates_only' if text.strip() else 'no_text_detected'}
            except Exception as exc:
                result['parts']['screen_text'] = {'status': 'failed', 'error_type': type(exc).__name__}
        identity()
        if any(part['status'] == 'failed' for part in result['parts'].values()):
            result['status'] = 'partial'
        return result
