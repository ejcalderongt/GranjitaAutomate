"""Read-only, bounded account-settings phone observations. No cloud vision."""
import re
import time
import unicodedata
from defusedxml import ElementTree as ET


def folded(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c)).strip()


PHONE_LABELS = {'telefono', 'numero de telefono', 'phone', 'phone number', 'numero de movil', 'mobile'}
INFO_LABELS = {'informacion de la cuenta', 'informacion del usuario', 'informacion de usuario', 'datos de la cuenta', 'account information', 'account details', 'user information', 'tu cuenta', 'your account', 'cuenta', 'account', 'administrar cuenta', 'manage account'}
ACCOUNT_LABELS = {'tu cuenta','your account','cuenta','account','administrar cuenta','manage account'}
SETTINGS = {'ajustes y privacidad', 'configuracion y privacidad', 'settings and privacy', 'ajustes', 'configuracion', 'settings'}
MENUS = {'menu del perfil', 'profile menu', 'mostrar panel de navegacion', 'mostrar menu de navegacion', 'show navigation drawer', 'abrir menu de navegacion', 'open navigation drawer'}
STATES = {'full':'Completo observado', 'masked':'Parcial / oculto', 'not_linked':'Sin telefono indicado',
    'blocked':'Lectura bloqueada', 'unverified':'Sin verificar'}


def validate_observation(phone):
    app = phone.get('app')
    pattern = r'@[A-Za-z0-9_]{1,15}' if app == 'x' else r'@[A-Za-z0-9._]{1,64}'
    if app not in ('tiktok','x') or not re.fullmatch(pattern,phone.get('identifier','')) or phone.get('state') not in STATES:
        raise ValueError('invalid_phone_observation')
    if phone.get('source') not in ('android_ui_account_settings_v1','windows_ocr_account_settings_v1'):
        raise ValueError('invalid_phone_source')
    value = phone.get('value')
    if phone['state'] in ('full','masked'):
        parsed = parse_phone(['Account information','Phone',value]) if isinstance(value,str) else None
        if not parsed or parsed['state'] != phone['state'] or parsed['normalized'] != phone.get('normalized'):
            raise ValueError('invalid_phone_value')
    elif value is not None or phone.get('normalized') is not None:
        raise ValueError('unexpected_phone_value')


def phone_text(phone):
    if not phone:
        return 'Sin leer'
    observation = phone.get('observation',phone)
    return (observation.get('value')+' - ' if observation.get('value') else '')+STATES.get(observation.get('state'),'Sin verificar')


def blocked(text):
    from core.profile_navigation import screen_gate
    gate = screen_gate(text)
    if gate:
        return gate
    text = folded(text)
    if any(t in text for t in ('introduce tu contrasena', 'ingresa tu contrasena', 'enter your password',
        'confirma tu contrasena', 'confirm your password', 'verification code', 'codigo de verificacion',
        'recuperar cuenta', 'recover your account', 'iniciar sesion', 'log in', 'sign in')):
        return 'authentication_required'
    return None


def parse_phone(lines):
    """Only parse an explicitly labelled field on an account information page."""
    # Android wraps phone values in invisible bidirectional formatting marks.
    # Remove formatting controls, preserving every visible digit and mask.
    lines = [''.join(c for c in line if unicodedata.category(c) != 'Cf').strip() for line in lines]
    text = '\n'.join(lines)
    if blocked(text):
        return {'state': 'blocked', 'reason': blocked(text)}
    normalized = [folded(s) for s in lines]
    if not any(s in INFO_LABELS or s in {'telefono', 'phone', 'numero de telefono', 'phone number'} for s in normalized):
        return None
    values = []
    for index, line in enumerate(lines):
        label = folded(line)
        match = next((p for p in sorted(PHONE_LABELS, key=len, reverse=True) if label == p or label.startswith(p+':') or label.startswith(p+',') or label.startswith(p+' ')), None)
        if match is None:
            continue
        remainder = line[len(match):].lstrip(':, ').strip()
        candidates = [remainder] if remainder else lines[index+1:index+2]
        for candidate in candidates:
            candidate = candidate.strip()
            plain = folded(candidate)
            if plain in {'sin vincular', 'no vinculado', 'no vinculado aun', 'not linked', 'not added', 'anadir numero de telefono', 'add phone number'}:
                values.append({'state': 'not_linked', 'value': None, 'normalized': None})
                continue
            if not re.fullmatch(r'\+?[0-9*\u2022xX\s().-]{5,40}', candidate):
                continue
            compact = re.sub(r'[\s().-]', '', candidate)
            if re.search(r'[*\u2022xX]', compact) and 2 <= len(re.sub(r'\D', '', compact)) <= 15:
                values.append({'state': 'masked', 'value': candidate, 'normalized': None})
            elif re.fullmatch(r'\+?[0-9]{7,15}', compact):
                values.append({'state': 'full', 'value': candidate,
                    'normalized': compact if re.fullmatch(r'\+[1-9][0-9]{6,14}', compact) else None})
    unique = {str(v): v for v in values}
    return next(iter(unique.values())) if len(unique) == 1 else None


def xml_items(xml, packages):
    root = ET.fromstring(xml)
    parents = {child: parent for parent in root.iter() for child in parent}
    items = []
    for node in root.iter('node'):
        if node.get('package') not in packages:
            continue
        if node.get('password') == 'true':
            return [], True
        text = node.get('text') or node.get('content-desc') or ''
        if not text:
            continue
        target = node
        while target.get('clickable') != 'true' and target in parents:
            target = parents[target]
        bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', target.get('bounds', ''))
        point = None
        if bounds and target.get('clickable') == 'true' and target.get('enabled', 'true') == 'true':
            x1,y1,x2,y2 = map(int,bounds.groups())
            if 0 <= x1 < x2 <= 20000 and 0 <= y1 < y2 <= 20000:
                point = ((x1+x2)//2,(y1+y2)//2)
                own = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]',node.get('bounds',''))
                if own:
                    a,b,c,d = map(int,own.groups())
                    if x1 <= a < c <= x2 and y1 <= b < d <= y2:
                        # A clickable section may contain several separate labels.
                        # Tap the observed label itself, not that section's center.
                        point = ((a+c)//2,(b+d)//2)
        items.append({'text': text, 'point': point, 'target': target.get('bounds') if point else None})
    return items, False


def ocr_items(observed):
    """Group OCR words into lines; never reconstruct hidden number characters."""
    lines = []
    for word in sorted(observed.get('words', []), key=lambda w:(w['y'],w['x'])):
        line = next((line for line in lines if abs(line['y']-word['y']) < max(6,word['height']*.55)), None)
        if line is None:
            line = {'y':word['y'],'words':[]}; lines.append(line)
        line['words'].append(word)
    items = []
    for line in lines:
        words = sorted(line['words'],key=lambda w:w['x'])
        left,top = min(w['x'] for w in words),min(w['y'] for w in words)
        right,bottom = max(w['x']+w['width'] for w in words),max(w['y']+w['height'] for w in words)
        items.append({'text':' '.join(w['text'] for w in words),'point':(int((left+right)/2),int((top+bottom)/2))})
    return items


def select_target(items, labels, visits):
    groups = {}
    for item in items:
        if folded(item['text']) in labels and item['point'] and visits.get(folded(item['text']),0) < 2:
            groups.setdefault(item.get('target') or item['point'],[]).append(item)
    if len(groups) != 1:
        return None
    # An icon description and its text can describe the same clickable row.
    return max(next(iter(groups.values())),key=lambda item:len(item['text']))['point']


def collect_phone(*, app, handle, packages, query, hierarchy, identity, capture, owner, restore=None):
    """Known labels only, stop at auth, then require same own-profile on return."""
    source = 'android_ui_account_settings_v1'
    observation = {'app':app,'identifier':handle,'state':'unverified','reason':'account_settings_not_found', 'value':None,'normalized':None}
    taps, loading_retries = 0, 0
    observation['navigation'] = []
    visits = {}
    deadline = time.monotonic()+120
    try:
        for step in range(9):
            if time.monotonic() > deadline:
                observation['reason']='phone_navigation_timeout';break
            identity()
            items, protected = xml_items(hierarchy(),packages)
            if protected:
                observation.update(state='blocked',reason='authentication_required'); break
            lines = [i['text'] for i in items]
            gate = blocked('\n'.join(lines))
            if gate:
                observation.update(state='blocked',reason=gate); break
            parsed = parse_phone(lines) if taps else None
            if parsed:
                observation.update(parsed); observation['reason']='phone_field_observed'; break
            # Never tap phone/change/add/delete fields: the read stops on information.
            target = None
            allowed = (INFO_LABELS-ACCOUNT_LABELS, ACCOUNT_LABELS, SETTINGS, MENUS, {'configuracion y soporte','settings and support'})
            if app == 'x' and step == 0:
                allowed += ({'inicio','home'},)
            for labels in allowed:
                target = select_target(items,labels,visits)
                if target is not None:
                    break
            if target is None and app == 'x' and step == 0:
                # X's own-profile header has Back instead of the home drawer.
                identity(); query('input keyevent KEYCODE_BACK'); taps += 1; time.sleep(.5)
                observation['navigation'].append('profile_back')
                continue
            if target is None:
                if taps and not lines and loading_retries < 2:
                    loading_retries += 1;time.sleep(1);continue
                observed = capture()
                gate = blocked(observed['text'])
                if gate:
                    observation.update(state='blocked',reason=gate); break
                fallback = ocr_items(observed)
                parsed = parse_phone([i['text'] for i in fallback]) if taps else None
                if parsed:
                    observation.update(parsed); observation['reason']='phone_field_observed'; source='windows_ocr_account_settings_v1'; break
                for labels in allowed:
                    target=select_target(fallback,labels,visits)
                    if target is not None:
                        items=fallback;break
            if target is None:
                if taps and loading_retries < 2:
                    loading_retries += 1;time.sleep(1);continue
                break
            selected = {i.get('target') or i['point'] for i in items if i['point']==target}
            related = [i for i in items if (i.get('target') or i['point']) in selected]
            for label in {folded(i['text']) for i in related}:
                visits[label]=visits.get(label,0)+1
            observation['navigation'].append('/'.join(sorted({folded(i['text']) for i in related if any(folded(i['text']) in labels for labels in allowed)})))
            identity(); query('input tap '+str(target[0])+' '+str(target[1])); taps+=1; time.sleep(.6)
    except Exception as exc:
        observation.update(state='unverified',reason='phone_read_failed',error_type=type(exc).__name__)
    # Account attribution must survive a bounded return through only opened pages.
    confirmed = False
    try:
        for step in range(taps+2):
            identity()
            if owner(hierarchy(),app) == handle:
                confirmed=True;break
            if restore is not None and restore(handle):
                confirmed=True;break
            if step < taps+1:
                query('input keyevent KEYCODE_BACK');time.sleep(.4)
    except Exception:
        pass
    identity()
    if not confirmed:
        observation.update(state='unverified',reason='account_attribution_not_confirmed',value=None,normalized=None)
    observation['source']=source
    return observation
