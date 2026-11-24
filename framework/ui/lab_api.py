"""Loopback laboratory panel: sanitized evidence and synthetic checks only."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from config.farm_policy import FarmPolicy
from config.farm_preflight import load_synthetic_fixture, run_farm_preflight, write_evidence
from core.device_aliases import read_aliases
from core.panda_lab_status import read_dashboard
from scripts.auditoria_integrada import TELEMETRY, proxy_status, telemetry_status

ROOT = Path(__file__).resolve().parents[1]
SAFE_NAME = re.compile(r'farm_preflight_[A-Za-z0-9_-]{1,100}\.json')

# ==========================================
# CONFIGURACIÓN DEL OPERADOR
# ==========================================
RUTA_SCRIPT_CALENTADOR = r"C:\Users\labor\OneDrive\Documents\calentador.py"
RUTA_SCRIPT_REINICIO = r"C:\dev\Framwork\framework\scripts\reiniciar_panel.ps1"

class LanzarRequest(BaseModel):
    limite: int = 2

def safe_evidence(path):
    if path.is_symlink() or not SAFE_NAME.fullmatch(path.name) or path.stat().st_size > 1_000_000:
        raise ValueError('Evidence not available')
    raw = json.loads(path.read_text(encoding='ascii'))
    if not isinstance(raw, dict) or not isinstance(raw.get('verdicts', []), list):
        raise ValueError('Invalid evidence object')
    decision = raw.get('decision')
    if decision not in ('proceed', 'proceed_with_warnings', 'abort', 'cancelled', 'precheck_failed'):
        raise ValueError('Invalid evidence')
    verdicts = []
    for row in raw.get('verdicts', []):
        if not isinstance(row, dict) or not isinstance(row.get('counters', {}), dict):
            raise ValueError('Invalid verdict object')
        if row.get('constraint') not in ('C1', 'C2', 'C3', 'C4', 'C5') or row.get('status') not in ('PASS', 'WARN', 'FAIL'):
            raise ValueError('Invalid verdict')
        counters = {k: v for k, v in row.get('counters', {}).items()
                    if re.fullmatch('[a-z_]+', k) and type(v) in (int, bool) and v >= 0}
        verdicts.append({'constraint': row['constraint'], 'status': row['status'], 'counters': counters})
    return {'id': path.name, 'synthetic': raw.get('synthetic') is True,
            'decision': decision, 'verdicts': verdicts}


def create_app(root=ROOT, checker=None, *, device_health=None):
    root = Path(root).resolve()
    state = {'status': 'idle', 'reason': 'Ready for synthetic checks', 'last_check': None}
    task = None
    health_wake = asyncio.Event()

    async def synthetic_check():
        fixture = load_synthetic_fixture(ROOT / 'tests/fixtures/farm_stage3.json')
        fixture['run_id'] = 'ui-synthetic-' + uuid4().hex
        with sqlite3.connect(':memory:') as db:
            verdicts = await run_farm_preflight(fixture['devices'], FarmPolicy(), fixture, db)
        path = write_evidence(root, fixture['run_id'], FarmPolicy(), verdicts, 0, ctx=fixture)
        return safe_evidence(path)

    async def work():
        try:
            state['last_check'] = await (checker or synthetic_check)()
            state.update(status='completed', reason='Synthetic check completed')
        except asyncio.CancelledError:
            state.update(status='cancelled', reason='Stopped cooperatively')
        except Exception:
            state.update(status='failed', reason='Synthetic check failed')

    async def monitor():
        while True:
            await asyncio.to_thread(device_health.scan)
            try:
                await asyncio.wait_for(health_wake.wait(), device_health.next_delay())
            except asyncio.TimeoutError:
                pass
            health_wake.clear()

    @asynccontextmanager
    async def lifespan(app):
        worker = asyncio.create_task(monitor()) if device_health else None
        try:
            yield
        finally:
            if worker:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
        if task and not task.done():
            task.cancel()
            await task

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        if request.url.hostname not in ('localhost', '127.0.0.1', '::1'):
            return JSONResponse({'detail': 'Loopback host required'}, status_code=403)
        origin = request.headers.get('origin')
        if origin and origin.rstrip('/') != str(request.base_url).rstrip('/'):
            return JSONResponse({'detail': 'Origin not authorized'}, status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'"
        return response

    def evidence_path(name):
        if not SAFE_NAME.fullmatch(name):
            raise HTTPException(404, 'Evidence not found')
        path = root / 'runs' / name
        if not path.is_file() or path.is_symlink():
            raise HTTPException(404, 'Evidence not found')
        return path

    @app.get('/api/status')
    async def status():
        latest = None
        paths = sorted((root / 'runs').glob('farm_preflight_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
        for path in paths:
            try:
                latest = safe_evidence(path)
                break
            except (ValueError, OSError):
                continue
        try:
            inventory = await asyncio.to_thread(read_aliases, root)
            inventory_status = 'registered' if inventory else 'empty'
        except (OSError, ValueError, KeyError, sqlite3.Error):
            inventory, inventory_status = [], 'unavailable'
        dashboard = await asyncio.to_thread(read_dashboard, root, inventory)
        return {**state, 'stages': {'IA': 'prepared', 'UI': 'local_only', 'E2': 'pending_live_validation'},
                'last_preflight': latest, 'last_run': None,
                'inventory': inventory, 'inventory_status': inventory_status,
                'dashboard': dashboard,
                'allowed_actions': ['verify', 'stop'], 'real_execution_authorized': False}

    @app.get('/api/device-health')
    async def health():
        return device_health.snapshot() if device_health else {'devices': [], 'limit': 5}

    @app.get('/api/estado-global')
    async def global_status():
        proxy, telemetry = await asyncio.gather(
            asyncio.to_thread(proxy_status),
            asyncio.to_thread(telemetry_status, TELEMETRY),
        )
        return {'panda': await health(), 'proxy': proxy, 'telemetry': telemetry}

    @app.post('/api/device-health/{ref}/retry')
    async def retry_device(ref: str, request: Request):
        if request.headers.get('X-Lab-Action') != 'reconnect':
            raise HTTPException(403)
        if not device_health or not device_health.retry(ref):
            raise HTTPException(404)
        health_wake.set()
        return {'queued': True}

    @app.get('/api/evidence')
    async def evidence_list():
        result = []
        for path in sorted((root / 'runs').glob('farm_preflight_*.json'), reverse=True):
            try:
                result.append(safe_evidence(path))
            except (ValueError, OSError):
                continue
            if len(result) == 100:
                break
        return result

    @app.get('/api/evidence/{name}')
    async def evidence(name: str):
        try:
            return safe_evidence(evidence_path(name))
        except (ValueError, OSError):
            raise HTTPException(404, 'Evidence not available') from None

    @app.post('/api/actions/{action}')
    async def action(action: str, request: Request):
        nonlocal task
        if request.headers.get('X-Lab-Action') != 'synthetic' or action not in ('verify', 'stop'):
            raise HTTPException(403, 'Action not authorized')
        if action == 'stop':
            if task and not task.done():
                task.cancel()
                await task
            return {'status': state['status']}
        if task and not task.done():
            raise HTTPException(409, 'A check is already running')
        state.update(status='running', reason='Synthetic checks only')
        task = asyncio.create_task(work())
        return {'status': 'running'}

    # ==========================================
    # NUEVOS ENDPOINTS DE OPERADOR
    # ==========================================
    @app.post('/api/actions/lanzar-calentador')
    async def lanzar_calentador(req: LanzarRequest, request: Request):
        if request.url.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise HTTPException(403, 'Solo localhost')
        try:
            subprocess.Popen(
                ["python", RUTA_SCRIPT_CALENTADOR],
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )
            return JSONResponse(status_code=200, content={
                "status": "ok", 
                "mensaje": f"Calentador iniciado en ventana externa para {req.limite} placas."
            })
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "mensaje": str(e)})

    @app.post('/api/actions/reiniciar-panel')
    async def reiniciar_panel(request: Request):
        if request.url.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise HTTPException(403, 'Solo localhost')
        try:
            subprocess.Popen(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", RUTA_SCRIPT_REINICIO],
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )
            return JSONResponse(status_code=200, content={
                "status": "ok", 
                "mensaje": "Rutina de reinicio lanzada. El servidor se reiniciará en unos segundos."
            })
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "mensaje": str(e)})

    @app.get('/')
    async def index():
        return FileResponse(Path(__file__).parent / 'lab_static/index.html')

    @app.get('/static/{name}')
    async def static(name: str):
        if name not in ('app.js', 'style.css'):
            raise HTTPException(404)
        return FileResponse(Path(__file__).parent / 'lab_static' / name)

    return app


app = create_app()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8765, access_log=False)