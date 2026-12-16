"""Bounded Android observations with explicit own-profile navigation; no login."""
import hashlib
import json
import re
import subprocess
import time
from uuid import uuid4
from defusedxml import ElementTree as ET

VERSION = 2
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
    own_button = any(any(node.get(key, '').strip().casefold() in ('editar perfil', 'edit profile') for key in ('text', 'content-desc'))
                     and (node.get('clickable') == 'true' or node.get('class', '').endswith('Button')
                          or parents.get(node) is not None and parents[node].get('clickable') == 'true')
                     for node in nodes)
    handles = {node.get('text', '').strip() for node in nodes
               if re.fullmatch(r'@[A-Za-z0-9_]{1,15}' if app == 'x' else r'@[A-Za-z0-9._]{1,64}', node.get('text', '').strip())}
    if app == 'x' and own_button:
        # Reposts below the profile's Posts tab can contain other valid handles.
        # Restrict attribution to the header, keeping multiple header handles ambiguous.
        def top(node):
            match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
            if not match:
                return None
            x1,y1,x2,y2 = map(int,match.groups())
            return y1 if x2>x1 and y2>y1 else None
        boundaries = [top(n) for n in nodes if any(n.get(k, '').strip().casefold() in
            ('posts', 'publicaciones') for k in ('text', 'content-desc')) and top(n) is not None]
        if boundaries:
            boundary = min(boundaries)
            handles = {n.get('text', '').strip() for n in nodes if top(n) is not None and top(n) < boundary
                and re.fullmatch(r'@[A-Za-z0-9_]{1,15}', n.get('text', '').strip())}
    selected = any((node.get('text', '').casefold() in ('perfil', 'profile')
                    or node.get('content-desc', '').casefold() in ('perfil', 'profile'))
                   and (node.get('selected') == 'true' or node.get('checked') == 'true') for node in nodes)
    if app == 'tiktok' and selected:
        own_menu = any(n.get('clickable') == 'true' and n.get('content-desc', '').casefold() in
            ('men\u00fa del perfil', 'profile menu') for n in nodes)
        own_creation = any(n.get('clickable') == 'true' and n.get('content-desc', '').casefold() in
            ('crear una story', 'create a story', 'a\u00f1adir descripci\u00f3n corta', 'add short bio') for n in nodes)
        own_button = own_button or (own_menu and own_creation)
    if own_button and len(handles) == 1 and (app == 'x' or selected):
        return next(iter(handles))
    return None


class AndroidMetadataReader:
    def __init__(self, adb_path, salt, runner=subprocess.run):
        self.adb, self.salt, self.runner = str(adb_path), salt, runner

    def collect(self, *, ref, serial, transport, host='127.0.0.1', port=5037, visible=False, screen=False, navigate_profile=False, open_app=None, read_phone=False):
        if read_phone:
            visible, navigate_profile = True, True
        if open_app is not None and open_app not in PACKAGES:
            raise ValueError('unsupported_inventory_app')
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
                for attempt in range(2):
                    try:
                        query('uiautomator dump '+('--compressed ' if attempt else '')+path, timeout=20)
                        return query('cat '+path)
                    except (RuntimeError, subprocess.TimeoutExpired):
                        if attempt:
                            raise
                        time.sleep(1)
            finally:
                try:
                    query('rm -f '+path)
                except (RuntimeError, OSError, subprocess.SubprocessError):
                    pass
        identity()
        result = {'status': 'read', 'accounts': [], 'facts': None, 'reader_version': VERSION,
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
        launch_ok = True
        if open_app:
            launch_ok = False
            try:
                for package in PACKAGES[open_app]:
                    resolved = query('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER '+package)
                    components = [line.strip() for line in resolved.splitlines()
                        if re.fullmatch(re.escape(package)+r'/[A-Za-z0-9_.$]+', line.strip())]
                    if len(components) != 1:
                        continue
                    identity()
                    query('am start -W -n '+components[0], timeout=20)
                    activity = query('dumpsys activity activities')
                    current = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', activity)
                    launch_ok = bool(current and current[1] == package)
                    result['parts']['app_launch'] = {'status': 'read' if launch_ok else 'unverified',
                        'reason': 'app_opened' if launch_ok else 'foreground_not_confirmed', 'app': open_app}
                    break
                else:
                    result['parts']['app_launch'] = {'status': 'unverified', 'reason': 'app_not_installed', 'app': open_app}
            except Exception as exc:
                result['parts']['app_launch'] = {'status': 'failed', 'error_type': type(exc).__name__, 'app': open_app}
        navigation_ok = not navigate_profile and launch_ok
        if navigate_profile and launch_ok:
            from core.profile_navigation import profile_target, ocr_profile_target, screen_gate
            navigation_reason = 'profile_not_confirmed'
            menu_opened, taps, dismissed_offer = False, 0, False
            try:
                for step in range(8 if read_phone else 4):
                    activity = query('dumpsys activity activities')
                    match = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', activity)
                    app = next((name for name, packages in PACKAGES.items() if match and match[1] in packages), None)
                    if not app:
                        break
                    try:
                        raw = hierarchy()
                    except (RuntimeError, subprocess.TimeoutExpired):
                        raw = ''
                    start, end = raw.find('<?xml'), raw.rfind('</hierarchy>')
                    xml = raw[start:end+len('</hierarchy>')] if start >= 0 and end >= 0 else None
                    gate = screen_gate(' '.join(n.get('text', '') for n in ET.fromstring(xml).iter('node'))) if xml else None
                    if read_phone and xml:
                        from core.account_phone import blocked, xml_items, folded, INFO_LABELS, SETTINGS
                        items, protected = xml_items(xml, PACKAGES[app])
                        gate = 'authentication_required' if protected else blocked('\n'.join(i['text'] for i in items))
                        if not gate and step < 5 and not visible_profile(xml,app) and any(folded(i['text']) in INFO_LABELS|SETTINGS for i in items[:4]):
                            identity()
                            query('input keyevent KEYCODE_BACK');time.sleep(.5)
                            continue
                    if gate == 'subscription_offer' and app == 'x' and not dismissed_offer:
                        identity()
                        check = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', query('dumpsys activity activities'))
                        if not check or check[1] != match[1]:
                            raise ValueError('foreground_changed')
                        query('input keyevent KEYCODE_BACK')
                        dismissed_offer = True
                        time.sleep(0.6)
                        continue
                    if gate:
                        navigation_reason = gate
                        break
                    if xml and visible_profile(xml, app):
                        navigation_ok = True
                        break
                    if taps >= 2:
                        break
                    target = profile_target(xml, app, menu_opened=menu_opened) if xml else None
                    if target is None and app == 'tiktok':
                        from core.screen_text import local_ocr
                        capture = self.runner(base[:-1]+['exec-out', 'screencap', '-p'], capture_output=True,
                            timeout=15, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                        if capture.returncode:
                            raise RuntimeError('screen_capture_failed')
                        observed = local_ocr(capture.stdout)
                        gate = screen_gate(observed['text'])
                        if gate:
                            navigation_reason = gate
                            break
                        target = ocr_profile_target(observed)
                    if target is None:
                        break
                    identity()
                    # Recheck foreground immediately before a bounded, known UI target.
                    current = query('dumpsys activity activities')
                    check = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', current)
                    if not check or check[1] != match[1]:
                        raise ValueError('foreground_changed')
                    query('input tap '+str(target[0])+' '+str(target[1]))
                    taps += 1
                    if app == 'x':
                        menu_opened = True
                    time.sleep(0.6)
                result['parts']['profile_navigation'] = {'status': 'read' if navigation_ok else 'unverified',
                    'reason': 'own_profile_verified' if navigation_ok else navigation_reason}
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
        if read_phone:
            from core.account_phone import collect_phone
            social = [a for a in result['accounts'] if a['app'] in PACKAGES]
            if len(social) == 1 and navigation_ok:
                account = social[0]
                app = account['app']
                def guarded_identity():
                    identity()
                    active = re.search(r'(?:mResumedActivity|topResumedActivity)[^\n]*? ([A-Za-z0-9_.]+)/', query('dumpsys activity activities'))
                    if not active or active[1] not in PACKAGES[app]:
                        raise ValueError('foreground_changed')
                def phone_hierarchy():
                    guarded_identity()
                    raw = hierarchy()
                    start, end = raw.find('<?xml'), raw.rfind('</hierarchy>')
                    if start < 0 or end < 0:
                        raise ValueError('phone_screen_unreadable')
                    guarded_identity()
                    return raw[start:end+len('</hierarchy>')]
                def phone_capture():
                    from core.screen_text import local_ocr
                    guarded_identity()
                    response = self.runner(base[:-1]+['exec-out','screencap','-p'],capture_output=True,timeout=15)
                    if response.returncode:
                        raise RuntimeError('screen_capture_failed')
                    value = local_ocr(response.stdout)
                    guarded_identity()
                    return value
                def phone_restore(handle):
                    from core.profile_navigation import profile_target
                    raw = phone_hierarchy()
                    # Only invoke drawer navigation on the known X home screen.
                    if app != 'x' or not any(label in raw.casefold() for label in ('show navigation drawer','mostrar panel de navegaci','mostrar men')):
                        return False
                    menu = False
                    for step in range(3):
                        if visible_profile(raw,app) == handle:
                            return True
                        target = profile_target(raw,app,menu_opened=menu)
                        if target is None:
                            return False
                        guarded_identity()
                        query('input tap '+str(target[0])+' '+str(target[1]))
                        menu = True
                        time.sleep(.5)
                        raw = phone_hierarchy()
                    return visible_profile(raw,app) == handle
                result['phones'] = [collect_phone(app=app,handle=account['identifier'],packages=PACKAGES[app],
                    query=query,hierarchy=phone_hierarchy,identity=guarded_identity,capture=phone_capture,owner=visible_profile,restore=phone_restore)]
                phone = result['phones'][0]
                result['parts']['account_phone'] = {'status':'read' if phone['state'] in ('full','masked','not_linked') else 'unverified',
                    'reason':phone['reason'],'app':app,'state':phone['state'],'navigation':phone.get('navigation',[])}
            else:
                result['parts']['account_phone'] = {'status':'unverified','reason':'profile_not_confirmed'}
        if screen and launch_ok and not read_phone:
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
                    from core.profile_navigation import screen_gate
                    gate = screen_gate(text)
                    if gate and navigate_profile and not navigation_ok:
                        result['parts']['profile_navigation'] = {'status': 'unverified', 'reason': gate}
                    result['screen'] = {'text': text, 'package': package, 'app': app,
                        'context': 'own_profile' if navigate_profile and navigation_ok else 'current_screen',
                        'engine': 'windows_ocr', 'language': recognized.get('language'),
                        'state': 'unverified', 'confidence': None, 'candidates': candidates(text, app)}
                    result['parts']['screen_text'] = {'status': 'read' if text.strip() else 'unverified',
                        'characters': len(text), 'reason': 'candidates_only' if text.strip() else 'no_text_detected'}
            except Exception as exc:
                result['parts']['screen_text'] = {'status': 'failed', 'error_type': type(exc).__name__}
        identity()
        if any(part['status'] == 'failed' for part in result['parts'].values()):
            result['status'] = 'partial'
        if read_phone and result['parts']['account_phone']['status'] != 'read':
            result['status'] = 'partial'
        return result
