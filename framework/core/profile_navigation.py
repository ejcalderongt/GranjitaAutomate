"""Bounded navigation targets for own-profile reads, never arbitrary feed taps."""
import re
from defusedxml import ElementTree as ET

PACKAGES = {'tiktok': ('com.zhiliaoapp.musically', 'com.ss.android.ugc.trill', 'com.zhiliaoapp.musically.go'),
            'x': ('com.twitter.android',)}


def profile_target(xml, app, *, menu_opened=False):
    if app not in PACKAGES or len(xml.encode()) > 2_000_000:
        raise ValueError('invalid_navigation_input')
    root = ET.fromstring(xml)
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
