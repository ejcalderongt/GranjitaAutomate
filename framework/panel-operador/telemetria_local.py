"""Local event history. No device or API access."""
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent
LOCK = Lock()
GUATEMALA = timezone(timedelta(hours=-6))
ACTIONS = {
    'PASS_SCROLL': ('PASS', True, 'OK'),
    'PASS_LIKE_SCROLL': ('PASS', True, 'OK'),
    'PASS_COMMENT_SCROLL': ('PASS', True, 'OK'), # NUEVA ACCIÓN
    'PASS_LIKE_COMMENT_SCROLL': ('PASS', True, 'OK'), # NUEVA ACCIÓN
    'FRENO_BLOQUEO': ('BLOQUEO', False, 'BLOQUEADA'),
    'ERROR_APP': (None, False, 'ERROR'),
    'ERROR_RED': (None, False, 'ERROR'),
}


def paths(root):
    root = Path(root)
    for folder in ('logs', 'data', 'reports'):
        (root / folder).mkdir(parents=True, exist_ok=True)
    return root


def registrar_evento(serial, accion, veredicto, scroll_ejecutado, *, costo_estimado_usd=None, root=ROOT):
    if accion not in ACTIONS:
        raise ValueError("Accion desconocida")
    if costo_estimado_usd is not None and (type(costo_estimado_usd) not in (int, float)
            or not math.isfinite(costo_estimado_usd) or costo_estimado_usd < 0):
        raise ValueError("Costo estimado invalido")
    expected_verdict, expected_scroll, _ = ACTIONS[accion]
    if (not isinstance(serial, str) or not serial.strip()
            or any(char in serial for char in '|\r\n')
            or veredicto != expected_verdict or scroll_ejecutado is not expected_scroll):
        raise ValueError('Evento incoherente')
    with LOCK:
        root = paths(root)
        now = datetime.now(GUATEMALA)
        day = now.date()
        log = root / 'logs/actividad.log'
        if log.is_file() and log.stat().st_size:
            with log.open(encoding='utf-8') as stream:
                old_day = datetime.fromisoformat(json.loads(stream.readline())['timestamp']).date()
            if old_day != day:
                log.replace(log.with_name(f'actividad.{old_day}.log'))
        event = dict(timestamp=now.isoformat(timespec='seconds'), serial=serial,
                     accion=accion, veredicto=veredicto, scroll_ejecutado=scroll_ejecutado,
                     costo_estimado_usd=costo_estimado_usd)
        with log.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(event, ensure_ascii=True) + '\n')
        rebuild(root)


def rebuild(root):
    """Rebuild the snapshot from the current day and retain last known state."""
    target = root / 'data/estado_placas.json'
    state = json.loads(target.read_text(encoding='utf-8')) if target.exists() else {}
    for row in state.values():
        row.update(total_scrolls_hoy=0, total_frenos_hoy=0, total_likes_hoy=0, total_comentarios_hoy=0)
    for event in read_events(root / 'logs/actividad.log'):
        serial, action = event['serial'], event['accion']
        row = state.setdefault(serial, dict(serial=serial, ultimo_scroll=None,
                                            total_scrolls_hoy=0, total_frenos_hoy=0, total_likes_hoy=0, total_comentarios_hoy=0))
        row.update(ultima_vez_visto=event['timestamp'], estado_actual=ACTIONS[action][2])

        if event['scroll_ejecutado']:
            row['ultimo_scroll'] = event['timestamp']
            row['total_scrolls_hoy'] += 1

        if action in ('PASS_LIKE_SCROLL', 'PASS_LIKE_COMMENT_SCROLL'):
            row['total_likes_hoy'] += 1

        if action in ('PASS_COMMENT_SCROLL', 'PASS_LIKE_COMMENT_SCROLL'):
            row['total_comentarios_hoy'] += 1

        if action == 'FRENO_BLOQUEO':
            row['total_frenos_hoy'] += 1

    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, indent=2), encoding='utf-8')
    temporary.replace(target)


def read_events(path):
    if path.exists():
        with path.open(encoding='utf-8') as stream:
            for line in stream:
                yield json.loads(line)


def generar_resumen(dia=None, *, root=ROOT):
    day = dia or datetime.now(GUATEMALA).date()
    with LOCK:
        root = paths(root)
        logs = root / 'logs'
        counts = dict.fromkeys(ACTIONS, 0)
        costs = []
        unknown_costs = 0
        for path in (logs / 'actividad.log', logs / f'actividad.{day}.log'):
            for event in read_events(path):
                if event['timestamp'][:10] == day.isoformat():
                    counts[event['accion']] += 1
                    cost = event['costo_estimado_usd']
                    if cost is not None:
                        costs.append(cost)
                    elif event['veredicto'] is not None:
                        unknown_costs += 1
        report = root / 'reports' / f'resumen_{day:%Y_%m_%d}.md'
        rows = [f'# Resumen {day}', '', '| Evento | Total |', '| --- | ---: |']
        rows.extend(f'| {key} | {value} |' for key, value in counts.items())
        rows.extend(['', f'Costo estimado registrado: USD {math.fsum(costs):.8f}.',
                     f'Evaluaciones sin costo informado: {unknown_costs}.'])
        report.write_text('\n'.join(rows) + '\n', encoding='utf-8')
        return report


if __name__ == '__main__':
    print(generar_resumen())