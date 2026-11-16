"""Prepare and evaluate the remaining plates from an audited D run."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import re
from typing import Literal
from uuid import uuid4

from openai import AsyncOpenAI
from pydantic import Field

from core.database import Database
from core.device_map import _derive_ref
from core.mass_orchestrator import bloquear_granja
from core.panda_api import PandaClient
from core.panda_identity import leer_identidad_fisica
from core.panda_inventory import obtener_inventario
from core.panda_network import ADB_FAILURES, PACKAGE, open_tiktok, plate_route, shell_route
from core.project_env import load_project_environment
from core.vision_contract import VisibleUIReport, configuration_digest
from scripts.validar_vision_v1 import FIELDS, ROOT, digest, inspect, save

THRESHOLD = 0.5
LOAD_WAIT_SECONDS = 5
MAX_ATTEMPTS = 3
SCREEN_INSTRUCTION = (
    'Classify the visible screen as FEED, CARGA (visible loading screen or spinner), INICIO_ANDROID (Android launcher), or OTRO. '
    'Return screen_confidence as your estimated certainty in that classification. '
    'An invitation, blocking modal, keyboard or active challenge is not a usable feed.'
)


class ScreenReport(VisibleUIReport):
    screen_state: Literal['FEED', 'CARGA', 'INICIO_ANDROID', 'OTRO']
    screen_confidence: float = Field(ge=0, le=1)


def read(path):
    return json.loads(path.read_text(encoding='ascii'))


def focus_package(route):
    focus = shell_route(route, 'dumpsys window | grep -E "mCurrentFocus=" || true', timeout=5)
    match = re.search(r'\b([\w.]+)/[\w.$]+', focus)
    return match[1] if match else None


def classify(route, focused, result):
    parsed = result.get('parsed', {})
    confidence = parsed.get('screen_confidence', 0)
    if (focused == PACKAGE and result['verdict'] == 'PASS'
            and parsed.get('screen_state') == 'FEED'
            and result['cost_confirmed'] and confidence > THRESHOLD):
        return 'FEED', confidence
    if (result['contract_valid'] and result['cost_confirmed']
            and all(parsed.get(field) is False for field in FIELDS)
            and parsed.get('screen_state') == 'CARGA'
            and parsed.get('feed_visible') is False and confidence > THRESHOLD):
        return 'CARGA', confidence
    return 'OTRO', confidence


async def ensure_app_ready(route, serial, *, wait_seconds=4):
    """Confirm foreground stability before any screenshot or Vision request."""
    if not 0 < wait_seconds <= 30:
        raise ValueError('App wait must be greater than 0 and at most 30 seconds')
    events = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if await asyncio.to_thread(leer_identidad_fisica, route) != serial:
            raise ValueError('Physical identity changed during preparation')
        before = await asyncio.to_thread(focus_package, route)
        event = {'attempt': attempt, 'focused_before': before, 'launch': False}
        events.append(event)
        if before and before not in (PACKAGE, 'com.android.systemui'):
            event['launch'] = True
            try:
                await asyncio.to_thread(open_tiktok, route)
            except ADB_FAILURES as exc:
                event['error'] = type(exc).__name__
        await asyncio.sleep(wait_seconds)
        after = await asyncio.to_thread(focus_package, route)
        event['focused_after'] = after
        if after == PACKAGE:
            await asyncio.sleep(1)
            if (await asyncio.to_thread(leer_identidad_fisica, route) == serial
                    and await asyncio.to_thread(focus_package, route) == PACKAGE):
                return True, events
    return False, events


async def prepare(client, directory, panda, plate, row, variant, run_id, *, extended_loading=False, app_wait_seconds=4):
    number, serial = row['numero_panda'], row['serial_fisico']
    host = row['adb_host']
    server = f'[{host}]' if ':' in host else host
    route = plate_route({'server': f'{server}:{row["adb_port"]}', 'transporte': row['transporte']})
    events = []
    audit = directory / f'{run_id}_{plate["plate"]}_preparation.json'
    ready, app_events = await ensure_app_ready(route, serial, wait_seconds=app_wait_seconds)
    evidence = {'run_id': run_id, 'plate': plate, 'threshold': THRESHOLD, 'events': events,
                'app_events': app_events, 'app_wait_seconds': app_wait_seconds}
    save(audit, evidence)
    if not ready:
        save(audit, {**evidence, 'terminal_status': 'NO_VERIFICABLE_APP'})
        return None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if extended_loading:
            await asyncio.sleep(10)
        if await asyncio.to_thread(leer_identidad_fisica, route) != serial:
            raise ValueError('Physical identity changed during preparation')
        focused = await asyncio.to_thread(focus_package, route)
        if focused != PACKAGE:
            save(audit, {**evidence, 'terminal_status': 'NO_VERIFICABLE_APP'})
            return None
        # Panda names captures by tile. Use a separate folder for each attempt.
        panda.screenshots = directory / f'{run_id}_screenshots' / plate['plate'] / str(attempt)
        image = await panda.capturar_pantalla_dispositivo_async(number)
        if (await asyncio.to_thread(leer_identidad_fisica, route) != serial
                or await asyncio.to_thread(focus_package, route) != PACKAGE):
            save(audit, {**evidence, 'terminal_status': 'NO_VERIFICABLE_APP'})
            return None
        result = await inspect(client, directory, image, f'{run_id}_{plate["plate"]}_i{attempt}',
                               variant, phase='D', iteration=attempt, screen_schema=ScreenReport,
                               screen_instruction=SCREEN_INSTRUCTION)
        result.update(run_id=run_id, device_ref=plate['device_ref'], threshold=THRESHOLD)
        save(directory / (result['name'] + '.json'), result)
        state, confidence = await asyncio.to_thread(classify, route, focused, result)
        parsed = result.get('parsed', {})
        event = {'attempt': attempt, 'state': state, 'confidence': confidence,
                 'record': result['name'] + '.json', 'action': 'none',
                 'self_check': state == 'FEED', 'identity_verified': True,
                 'wait_before_capture_seconds': 10 if extended_loading else 0}
        events.append(event)
        save(audit, evidence)
        if state == 'FEED':
            return result
        if state == 'CARGA':
            event['action'] = 'wait_and_recapture' if attempt < MAX_ATTEMPTS else 'none'
            event['wait_seconds'] = (10 if extended_loading else LOAD_WAIT_SECONDS) if attempt < MAX_ATTEMPTS else 0
            if attempt == MAX_ATTEMPTS:
                event['terminal_status'] = 'NO_VERIFICABLE_APP'
            save(audit, evidence)
            if attempt == MAX_ATTEMPTS:
                return None
            if not extended_loading:
                await asyncio.sleep(LOAD_WAIT_SECONDS)
            continue
        if result['contract_valid'] and parsed.get('feed_visible') is False:
            save(audit, {**evidence, 'terminal_status': 'NO_VERIFICABLE_APP'})
        return None
    return None


def prior_passes(directory, plates):
    summary = read(directory / 'D_i3_summary.json')
    approved = {}
    for filename in summary['records']:
        record = read(directory / filename)
        plate = record['name'].split('_')[1]
        if record['verdict'] != 'PASS':
            continue
        if (record['device_ref'] != plates[plate]['device_ref']
                or record['contract_sha256'] != configuration_digest()
                or not record['contract_valid'] or not record['cost_confirmed']
                or digest(ROOT / record['image']) != record['image_sha256']):
            raise ValueError('Prior approval could not be verified')
        approved[plate] = filename
    if set(approved) != {f'p{i:02}' for i in range(1, 12)}:
        raise ValueError('Unexpected set of prior approvals')
    for path in sorted(directory.glob('D_resume_*_summary.json'), key=lambda item: item.stat().st_mtime):
        resumed = read(path)
        if resumed['contract_sha256'] != configuration_digest():
            continue
        for plate, filename in resumed['approved'].items():
            if plate in approved:
                continue
            record = read(directory / filename)
            parsed = record.get('parsed', {})
            if (record['device_ref'] != plates[plate]['device_ref']
                    or record['contract_sha256'] != configuration_digest()
                    or record['verdict'] != 'PASS' or not record['contract_valid']
                    or not record['cost_confirmed'] or parsed.get('screen_state') != 'FEED'
                    or parsed.get('screen_confidence', 0) <= THRESHOLD
                    or digest(ROOT / record['image']) != record['image_sha256']):
                raise ValueError('Resumed approval could not be verified')
            approved[plate] = filename
    return approved


async def main(directory, *, finish_pending=False, app_wait_seconds=4):
    directory = directory.resolve()
    if not directory.is_relative_to(ROOT / 'runs') or not directory.is_dir():
        raise ValueError('Private report directory required')
    load_project_environment()
    run_id = 'D_resume_' + uuid4().hex
    stages = {phase: read(directory / f'{phase}_summary.json') for phase in 'ABC'}
    if not all(s['pass'] and s['contract_sha256'] == configuration_digest() for s in stages.values()):
        raise ValueError('A-C must pass with the current contract')
    inventory = read(directory / 'D_inventory.json')['plates']
    plates = {plate['plate']: plate for plate in inventory}
    if len(inventory) != 34 or set(plates) != {f'p{i:02}' for i in range(1, 35)}:
        raise ValueError('Exactly 34 audited identities required')
    approved = prior_passes(directory, plates)
    reused_count = len(approved)
    blocked = []
    resumed = []
    with bloquear_granja(ROOT / 'sessions/farm.lock'):
        _, live, _ = await obtener_inventario(Database())
        rows = { _derive_ref(row['serial_fisico'], os.environ['PANDA_DEVICE_SALT']): row
                 for row in live if row['estado'] == 'vinculado'}
        if len({p['device_ref'] for p in inventory}) != 34:
            raise ValueError('The saved roster contains duplicate identities')
        available = [p for p in inventory if p['device_ref'] in rows]
        bindings = {rows[p['device_ref']]['numero_panda']: rows[p['device_ref']]['serial_fisico'] for p in available}
        panda = PandaClient(expected_identities=bindings)
        if len(bindings) != len(available):
            raise ValueError('Panda bindings are ambiguous')
        failures = await panda.preparar(list(bindings)) if bindings else {}
        verified = {p['device_ref'] for p in available
                    if rows[p['device_ref']]['numero_panda'] not in failures}
        save(directory / f'{run_id}_precheck.json',
             {'run_id': run_id, 'A_B_C_pass': True, 'identities_verified': len(verified),
              'approved_reused': approved, 'first_pending': next(iter(sorted(set(plates) - set(approved))), None), 'swipes': 0})
        async with AsyncOpenAI(timeout=45, max_retries=0) as client:
            for plate in sorted(plates):
                if plate in approved or (finish_pending and plate not in {'p31', 'p32', 'p33', 'p34'}):
                    continue
                resumed.append(plate)
                if plates[plate]['device_ref'] not in verified:
                    save(directory / f'{run_id}_{plate}_error.json', {'error_type': 'identity_unavailable'})
                    blocked.append(plate)
                    continue
                try:
                    result = await prepare(client, directory, panda, plates[plate],
                                           rows[plates[plate]['device_ref']],
                                           stages['A']['details']['selected'], run_id,
                                           extended_loading=finish_pending and plate == 'p31',
                                           app_wait_seconds=app_wait_seconds)
                except Exception as exc:
                    save(directory / f'{run_id}_{plate}_error.json', {'error_type': type(exc).__name__})
                    result = None
                if result is None:
                    blocked.append(plate)
                    if finish_pending:
                        continue
                    break
                approved[plate] = result['name'] + '.json'
    requests = [read(path) for path in directory.glob(f'{run_id}_p*_i*.json')]
    passed = len(approved) == 34 and all(r['cost_confirmed'] for r in requests)
    report = {'run_id': run_id, 'status': 'PASS' if passed else 'BLOQUEO_HUMANO',
              'contract_sha256': configuration_digest(), 'identities_verified': len(verified),
              'reused_approvals': reused_count, 'approved': approved, 'attempted': resumed,
              'blocked': blocked, 'pending': sorted(set(plates) - set(approved)),
              'requests': len(requests), 'cost_confirmed': all(r['cost_confirmed'] for r in requests),
              'estimated_usd': round(sum(r.get('estimated_usd') or 0 for r in requests), 8),
              'swipes': 0, 'E_authorized': False, 'automation_clean': False,
              'plates': [{**p, 'identity_verified': p['device_ref'] in verified, 'swipe': 0,
                          'record': approved.get(p['plate']),
                          'verdict': 'PASS' if p['plate'] in approved
                          else 'BLOQUEO_HUMANO' if p['plate'] in blocked else 'PENDING'}
                         for p in inventory]}
    save(directory / f'{run_id}_summary.json', report)
    print(json.dumps({k: v for k, v in report.items() if k not in ('plates', 'approved')}))
    return 0 if passed else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--finish-pending', action='store_true')
    parser.add_argument('--app-wait-seconds', type=float, default=4)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.report, finish_pending=args.finish_pending,
                                      app_wait_seconds=args.app_wait_seconds)))
