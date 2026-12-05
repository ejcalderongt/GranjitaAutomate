"""Operador X independiente. Por defecto no usa ADB ni red."""
import argparse
import base64
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from operator_traces import step, record as trace_record, inspect_vision, VISION_PROMPT
from consumo_qa import buscar_y_consumir
from uuid import uuid4
from operator_traces import trace_dir, CONTEXT

DOCUMENTOS = Path.home() / 'OneDrive' / 'Documents'
PACKAGE = 'com.twitter.android'
ADB = os.environ.get('X_ADB', r'C:\Program Files (x86)\panda_android\tools\adb.exe')
PORTS = ('5037', '5038')
LOGGER = logging.getLogger('calentador_x')
# Base tentativa para 1080x2280: requiere calibración local explícita.
POINTS = {'like': (650, 1450), 'retweet': (390, 1450),
          'confirmar_retweet': (300, 1800), 'respuesta': (150, 1450),
          'texto': (300, 500), 'enviar': (960, 130)}


def adb(port, serial, *args):
    command = [ADB, '-H', '127.0.0.1', '-P', port]
    if serial:
        command += ['-s', serial]
    return subprocess.run(command + list(args), capture_output=True, check=True, timeout=20).stdout


def dispositivos():
    found = {}
    for port in PORTS:
        for line in adb(port, None, 'devices').decode().splitlines()[1:]:
            parts = line.split()
            if len(parts) == 2 and parts[1] == 'device':
                found.setdefault(parts[0], port)
    return list(found.items())


@step('x', 'apertura')
def abrir_x(port, serial):
    adb(port, serial, 'shell', 'monkey', '-p', PACKAGE,
        '-c', 'android.intent.category.LAUNCHER', '1')
    time.sleep(5)


@step('x', 'scroll')
def scroll(port, serial):
    adb(port, serial, 'shell', 'input', 'swipe', '540', '1800', '540', '700', '500')
    time.sleep(2)


@step('x', 'vision', success=False)
def vision(port, serial):
    started = time.monotonic()
    from openai import OpenAI
    png = adb(port, serial, 'exec-out', 'screencap', '-p')
    if not png.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('SCREENSHOT_INVALID')
    if png[16:24] != (1080).to_bytes(4, 'big') + (2280).to_bytes(4, 'big'):
        raise ValueError('RESOLUTION_UNSUPPORTED')
    with OpenAI(timeout=25, max_retries=0) as client:
        result = client.chat.completions.create(
            model=os.environ.get('X_VISION_MODEL', 'gpt-4o-mini'),
            messages=[{'role': 'user', 'content': [
                {'type': 'text', 'text': VISION_PROMPT},
                {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(png).decode()}}
            ]}], max_tokens=180, response_format={'type': 'json_object'})
    choice = result.choices[0]
    if choice.finish_reason != 'stop' or getattr(choice.message, 'refusal', None):
        raise ValueError('VISION_RESPONSE_INCOMPLETE')
    return inspect_vision(choice.message.content, 'x', serial=serial,
                          elapsed_ms=int((time.monotonic()-started)*1000))


def tap(port, serial, point):
    adb(port, serial, 'shell', 'input', 'tap', *map(str, POINTS[point]))
    time.sleep(1)


@step('x', 'like')
def like(port, serial):
    tap(port, serial, 'like')


@step('x', 'retweet')
def retweet(port, serial):
    tap(port, serial, 'retweet')
    tap(port, serial, 'confirmar_retweet')


@step('x', 'comentario')
def comentar(port, serial, texto):
    # ADB input text no soporta Unicode arbitrario; no interpolar comandos shell.
    if not re.fullmatch(r'[A-Za-z0-9 .,!?]{1,200}', texto):
        raise ValueError('Comentario: usa 1–200 caracteres ASCII simples')
    tap(port, serial, 'respuesta')
    tap(port, serial, 'texto')
    adb(port, serial, 'shell', 'input', 'text', texto.replace(' ', '%s'))
    tap(port, serial, 'enviar')


def guardar(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=True, indent=2), encoding='utf-8')
    for attempt in range(10):
        try:
            temporary.replace(path)
            break
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--real', action='store_true')
    parser.add_argument('--modo', choices=['tanda', 'dirigida', 'campana'], default='tanda')
    parser.add_argument('--limite', type=int, choices=range(1, 33), default=2)
    parser.add_argument('--tweets', type=int, choices=range(1, 101), default=1)
    parser.add_argument('--serial')
    parser.add_argument('--acciones', nargs='+', choices=['like', 'retweet', 'comentar'], default=[])
    parser.add_argument('--comentario', default='')
    parser.add_argument('--coordenadas-calibradas', action='store_true')
    parser.add_argument('--telemetria', type=Path, default=DOCUMENTOS / 'data/estado_placas_x.json')
    parser.add_argument('--logs', type=Path, default=DOCUMENTOS / 'logs/x')
    parser.add_argument('--trazas', type=Path)
    args = parser.parse_args(argv)
    if args.real:
        sys.path.append(r'C:\dev\Framwork\framework')
        from core.interaction_capture import audit_attempt
        from core.operator_limits import DailyLimitReached, verificar_limites_diarios
    if args.modo == 'dirigida' and not args.serial:
        parser.error('Prueba dirigida requiere --serial')
    if args.real and args.acciones and not args.coordenadas_calibradas:
        parser.error('Calibra POINTS y confirma con --coordenadas-calibradas')
    if 'comentar' in args.acciones and not re.fullmatch(r'[A-Za-z0-9 .,!?]{1,200}', args.comentario):
        parser.error('Comentario ASCII simple requerido')
    args.logs.mkdir(parents=True, exist_ok=True)
    # Bloqueo exclusivo también entre lanzamientos CLI. Nunca toca archivos TikTok.
    lock = args.telemetria.with_suffix('.lock')
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = lock.open('x')
    except FileExistsError:
        parser.error('Ya existe una ejecución X o un bloqueo pendiente de revisar')
    handler = logging.FileHandler(args.logs / 'calentador_x.log', encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False
    LOGGER.addHandler(handler)
    previous_trace_dir = os.environ.get('OPERATOR_TRACE_DIR')
    selected_trace_dir = args.trazas or (args.logs / 'trazas' if args.logs != DOCUMENTOS / 'logs/x' else trace_dir())
    os.environ['OPERATOR_TRACE_DIR'] = str(selected_trace_dir)
    run_id = uuid4().hex
    trace_token = CONTEXT.set({'run_id': run_id})
    def simulated_step(serial, action):
        trace_record(serial, 'x', action, 'exito', detalle='SYNTHETIC_STEP',
                     simulado=True, evidencia='simulada', run_id=run_id)
    try:
        devices = dispositivos() if args.real else [(f'SIM-X-{i+1:02}', 'SIM') for i in range(args.limite)]
        if args.serial and args.real:
            devices = [device for device in devices if device[0] == args.serial]
        devices = devices[:args.limite]
        if not devices:
            raise RuntimeError('DESCONECTADA: ninguna placa seleccionada disponible en ADB')
        permits = {serial: verificar_limites_diarios(serial, 'x', telemetry=args.telemetria)
                   for serial, _ in devices} if args.real else {}
        data = {}
        guardar(args.telemetria, data)
        failed = False
        for serial, port in devices:
            row = dict(estado='EN_CURSO', scrolls=0, likes=0, retweets=0, comentarios=0,
                       simulado=not args.real, modo=args.modo, contadores='intentos' if args.real else 'simulados')
            data[serial] = row
            row['ultimo_evento'] = datetime.now(timezone.utc).isoformat()
            if args.real and not permits[serial]:
                row['estado'] = 'LIMITE_DIARIO'
                trace_record(serial, 'x', 'ciclo', 'fallo', detalle='LIMITE_DIARIO', run_id=run_id)
                guardar(args.telemetria, data)
                continue
            guardar(args.telemetria, data)
            try:
                if args.real:
                    abrir_x(port, serial)
                else:
                    simulated_step(serial, 'apertura')
                for _ in range(args.tweets):
                    if args.real and not vision(port, serial):
                        row['estado'] = 'BLOQUEADO_REVISION_MANUAL'
                        failed = True
                        break
                    if args.real:
                        scroll(port, serial)
                        if not vision(port, serial):
                            row['estado'] = 'BLOQUEADO_REVISION_MANUAL'
                            failed = True
                            break
                    row['scrolls'] += 1
                    if not args.real:
                        simulated_step(serial, 'scroll')
                    for action in args.acciones:
                        if args.real:
                            if not vision(port, serial):
                                raise RuntimeError('Revisión manual requerida')
                            audit_action = 'comment' if action == 'comentar' else action
                            with audit_attempt('x', serial, audit_action,
                                               lambda: adb(port, serial, 'exec-out', 'screencap', '-p'),
                                               comment=args.comentario if audit_action == 'comment' else None,
                                               run_id=run_id, limits_telemetry=args.telemetria):
                                if action == 'like':
                                    like(port, serial)
                                elif action == 'retweet':
                                    retweet(port, serial)
                                else:
                                    comentar(port, serial, args.comentario)
                        else:
                            simulated_step(serial, {'comentar': 'comentario'}.get(action, action))
                        row[{'like': 'likes', 'retweet': 'retweets', 'comentar': 'comentarios'}[action]] += 1
                        if args.real and not verificar_limites_diarios(serial, 'x', telemetry=args.telemetria):
                            raise DailyLimitReached('LIMITE_DIARIO')
                    guardar(args.telemetria, data)
                if row['estado'] == 'EN_CURSO':
                    row['estado'] = 'SIMULADO' if not args.real else 'FINALIZADO_INTENTOS'
            except Exception as exc:
                if args.real and isinstance(exc, DailyLimitReached):
                    row['estado'] = 'LIMITE_DIARIO'
                    trace_record(serial, 'x', 'ciclo', 'fallo', detalle='LIMITE_DIARIO', run_id=run_id)
                else:
                    row['estado'] = 'ERROR'
                    LOGGER.error('placa_error tipo=%s', type(exc).__name__)
                    failed = True
            row['ultimo_evento'] = datetime.now(timezone.utc).isoformat()
            guardar(args.telemetria, data)
            LOGGER.info('placa_finalizada estado=%s simulado=%s', row['estado'], row['simulado'])
        return 1 if failed else 0
    finally:
        handle.close()
        lock.unlink()
        LOGGER.removeHandler(handler)
        handler.close()
        CONTEXT.reset(trace_token)
        if previous_trace_dir is None:
            os.environ.pop('OPERATOR_TRACE_DIR', None)
        else:
            os.environ['OPERATOR_TRACE_DIR'] = previous_trace_dir


if __name__ == '__main__':
    raise SystemExit(main())
