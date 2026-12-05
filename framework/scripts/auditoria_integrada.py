"""Consolidate local lab observations without controlling devices."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from config.proxies import ProxyManager

TELEMETRY = Path(__file__).resolve().parents[1] / 'data/estado_placas.json'
HEALTH = 'http://127.0.0.1:8765/api/device-health'
FRESH_SECONDS = 150


def panda_status():
    try:
        opener = build_opener(ProxyHandler({}))
        with opener.open(HEALTH, timeout=4) as response:
            snapshot = json.load(response)
        checked = datetime.fromisoformat(snapshot['checked_at'])
        age = (datetime.now(timezone.utc) - checked).total_seconds()
        if snapshot.get('error') or not 0 <= age <= FRESH_SECONDS:
            return {'status': 'no_vigente', 'checked_at': checked.isoformat(), 'plates': []}
        fields = ('tile', 'connection', 'association', 'probe', 'last_adb_connection', 'recovery')
        return {'status': 'observado', 'checked_at': checked.isoformat(), 'plates': [
            {key: row.get(key) for key in fields} for row in snapshot['devices']
        ]}
    except (OSError, ValueError, TypeError, KeyError):
        return {'status': 'no_disponible', 'plates': []}


def proxy_status():
    try:
        ProxyManager.desde_panda()
    except (OSError, ValueError):
        return {'configuration': 'no_validada', 'scope': 'configuracion_local'}
    return {'configuration': 'valida', 'scope': 'configuracion_local',
            'android_egress': 'no_acreditada'}


def network_readiness(snapshot, proxy, *, now=None):
    """Interpret a monitor snapshot without waking or retrying devices."""
    checked = snapshot.get('checked_at')
    age = None
    try:
        stamp = datetime.fromisoformat(checked)
        age = ((now or datetime.now(timezone.utc)) - stamp).total_seconds()
    except (TypeError, ValueError):
        checked = None
    output = dict(checked_at=checked, inventory='no_vigente', counts=None, plates=[],
                  proxy_configuration=proxy['configuration'], android_egress='no_acreditada')
    if snapshot.get('error') or age is None or not 0 <= age <= FRESH_SECONDS:
        return output
    counts = dict.fromkeys(('https', 'ping', 'no_internet', 'no_adb', 'unverified'), 0)
    plates = []
    for device in snapshot.get('devices', []):
        connection = device.get('connection')
        probe = device.get('probe')
        if connection in ('DESCONECTADA', 'RECONECTANDO'):
            state = 'no_adb'
        elif connection != 'CONECTADA':
            state = 'unverified'
        elif probe == 'https_ok':
            state = 'https'
        elif probe == 'ping_ok':
            state = 'ping'
        elif device.get('network') == 'SIN_INTERNET':
            state = 'no_internet'
        else:
            state = 'unverified'
        counts[state] += 1
        plates.append({'id': device['id'], 'label': device.get('alias') or device['id'], 'state': state})
    output.update(inventory='vigente', counts=counts, plates=plates)
    return output


def telemetry_status(path):
    try:
        state = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(state, dict) or any(
                not isinstance(row, dict) or row.get('estado_actual') not in ('OK', 'BLOQUEADA', 'ERROR')
                for row in state.values()):
            raise ValueError('Invalid telemetry snapshot')
        counts = dict.fromkeys(('OK', 'BLOQUEADA', 'ERROR'), 0)
        today = datetime.now(timezone(timedelta(hours=-6))).date().isoformat()
        daily = {'scrolls': 0, 'frenos': 0}
        for row in state.values():
            counts[row['estado_actual']] += 1
            if str(row.get('ultima_vez_visto', ''))[:10] != today:
                continue
            for metric in daily:
                value = row.get(f'total_{metric}_hoy', 0)
                if type(value) is not int or value < 0:
                    raise ValueError('Invalid telemetry counter')
                daily[metric] += value
        return {'status': 'historial_local', 'counts': counts, 'daily': daily, 'date': today}
    except (OSError, ValueError):
        return {'status': 'no_disponible'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--telemetry', type=Path,
                        default=TELEMETRY)
    args = parser.parse_args()
    print(json.dumps({'panda': panda_status(), 'proxy': proxy_status(),
                      'telemetry': telemetry_status(args.telemetry)}, indent=2))


if __name__ == '__main__':
    main()
