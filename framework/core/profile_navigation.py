"""Bounded navigation targets for own-profile reads, never arbitrary feed taps."""
import re
from defusedxml import ElementTree as ET

PACKAGES = {'tiktok': ('com.zhiliaoapp.musically', 'com.ss.android.ugc.trill', 'com.zhiliaoapp.musically.go'),
            'x': ('com.twitter.android',)}


def screen_gate(text):
    text = text.casefold()
    if any(s in text for s in ('reclamar oferta de tiempo limitado', 'la suscripci\u00f3n definitiva de ia')):
        return 'subscription_offer'
    if any(s in text for s in ('actualizaciones de los t\u00e9rminos', 't\u00e9rminos del servicio', 'terms of service', 'terms update')):
        return 'terms_review_required'
    if any(s in text for s in ('verifica que eres humano', 'verify you are human', 'captcha')):
        return 'human_verification_required'
    if any(s in text for s in ('iniciar sesi\u00f3n con nombre de usuario', 'iniciar sesi\u00f3n en cuenta existente', 'log in to existing account', 'log in to x', 'sign in to x')):
        return 'login_required'
    if 'proporcionar acceso a tiktok' in text or 'vincula un correo electr\u00f3nico' in text:
        return 'permission_decision_required'
    if 'desbloqueaste el' in text and 'acceso live' in text:
        return 'live_information_prompt'
    return None


def ocr_profile_target(observed):
    if screen_gate(observed.get('text', '')):
        return None
    width, height = observed.get('image_width', 0), observed.get('image_height', 0)
    if not (0 < width <= 20000 and 0 < height <= 20000):
        return None
    choices = set()
    for word in observed.get('words', []):
        if word.get('text', '').casefold() not in ('perfil', 'profile'):
            continue
        x, y, w, h = (word.get(k, 0) for k in ('x', 'y', 'width', 'height'))
        if width*.65 <= x < x+w <= width and height*.8 <= y < y+h <= height and w > 0 and h > 0:
            choices.add((int(x+w/2), int(y+h/2)))
    return next(iter(choices)) if len(choices) == 1 else None


def profile_target(xml, app, *, menu_opened=False):
    if app not in PACKAGES or len(xml.encode()) > 2_000_000:
        raise ValueError('invalid_navigation_input')
    root = ET.fromstring(xml)
    if screen_gate(' '.join(n.get('text', '') for n in root.iter('node'))):
        return None
    parents = {child: parent for parent in root.iter() for child in parent}
    choices = set()
    for node in root.iter('node'):
        if node.get('package') not in PACKAGES[app]:
            continue
        labels = {node.get('text', '').strip().casefold(), node.get('content-desc', '').strip().casefold()}
        profile = bool(labels & {'perfil', 'profile'})
        menu = bool(labels & {'show navigation drawer', 'mostrar men\u00fa de navegaci\u00f3n',
                             'mostrar panel de navegaci\u00f3n',
                             'abrir men\u00fa de navegaci\u00f3n', 'open navigation drawer'})
        if not ((app == 'tiktok' and profile) or (app == 'x' and (profile if menu_opened else menu))):
            continue
        target = node
        while target.get('clickable') != 'true' and target in parents:
            target = parents[target]
        if target.get('clickable') != 'true' or target.get('enabled', 'true') != 'true':
            continue
        bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', target.get('bounds', ''))
        if bounds:
            x1, y1, x2, y2 = map(int, bounds.groups())
            if 0 <= x1 < x2 <= 20000 and 0 <= y1 < y2 <= 20000:
                choices.add(((x1+x2)//2, (y1+y2)//2))
    return next(iter(choices)) if len(choices) == 1 else None
