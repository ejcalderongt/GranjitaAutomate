"""Loopback laboratory panel: sanitized evidence and synthetic checks only."""
import asyncio
from collections import deque
from collections import OrderedDict
from time import monotonic
from contextlib import asynccontextmanager, closing
from datetime import date, datetime
from ipaddress import ip_address
import json
import logging
import os
import sys
from pathlib import Path
import re
import sqlite3
import subprocess
from threading import Event, Lock, Thread
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from typing import Literal
from pydantic import AliasChoices, BaseModel, Field, StrictBool
from core.device_map import _derive_ref
from config.farm_policy import FarmPolicy
from config.farm_preflight import load_synthetic_fixture, run_farm_preflight, write_evidence
from core.device_aliases import ALIAS_DB, read_aliases
from core.device_metadata import MetadataStore
from core.device_metadata_reader import AndroidMetadataReader
from core.device_report import saved_data as saved_report_data, build_report
from core.device_report_export import export_report
from core.panda_lab_status import read_dashboard
from scripts.auditoria_integrada import FRESH_SECONDS, network_readiness, proxy_status, telemetry_status
from core.step_traces import recent as recent_traces, scroll_counts_for_day, trace_dir
from scripts.consumo_qa import buscar_y_consumir
from core.interaction_capture import LOGS as RUTA_AUDITORIA, csv_rows, read_evidence
from core.operator_audit import ZONE
from core.interaction_history import activity_by_day

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
RUTA_TRAZAS = trace_dir()
SAFE_NAME = re.compile(r'farm_preflight_[A-Za-z0-9_-]{1,100}\.json')

# ==========================================
# CONFIGURACIÓN DEL OPERADOR
# ==========================================
RUTA_SCRIPT_CALENTADOR = str(Path(__file__).resolve().parents[1] / "scripts/operator_worker.py")
RUTA_SCRIPT_REINICIO = r"C:\dev\Framwork\framework\scripts\reiniciar_panel.ps1"
RUTA_TELEMETRIA = Path(r"C:\Users\labor\OneDrive\Documents\data\estado_placas.json")

RUTA_SCRIPT_X = Path(r"C:\Users\labor\OneDrive\Documents\calentador_x.py")
RUTA_TELEMETRIA_X = Path(r"C:\Users\labor\OneDrive\Documents\data\estado_placas_x.json")
RUTA_LOGS_X = Path(r"C:\Users\labor\OneDrive\Documents\logs\x")


class LanzarXRequest(BaseModel):
    modo: Literal['tanda', 'dirigida', 'campana'] = 'tanda'
    limite: int = Field(default=2, ge=1, le=32, strict=True)
    tweets: int = Field(default=1, ge=1, le=100, strict=True)
    serial_especifico: str | None = Field(default=None, pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$',
                                          validation_alias=AliasChoices('serial_especifico', 'serial'))
    simulado: StrictBool = True
    acciones: list[Literal['like', 'retweet', 'comentar']] = Field(default_factory=list, max_length=3)
    comentario: str = Field(default='', max_length=200)
    coordenadas_calibradas: StrictBool = False

class LanzarRequest(BaseModel):
    videos: int = Field(default=1, ge=1, le=100, strict=True)
    request_id: str | None = Field(default=None, pattern=r"^[a-f0-9-]{36}$")
    launch_token: str | None = Field(default=None, pattern=r"^[a-f0-9-]{36}$")
    limite: int | None = Field(default=None, ge=1)
    serial_especifico: str | None = None

class DeviceVpnRequest(BaseModel):
    configured: StrictBool | None


class MetadataReadRequest(BaseModel):
    model_config = {'extra': 'forbid'}
    include_visible_profile: StrictBool = False
    extract_screen_text: StrictBool = False
    navigate_own_profile: StrictBool = False
    read_account_phone: StrictBool = False
    phone_app: Literal['tiktok', 'x'] | None = None


class ConsumoQARequest(BaseModel):
    model_config = {'extra': 'forbid'}
    app: Literal['tiktok', 'x']
    palabra_clave: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9][A-Za-z0-9 .,!?-]*$')
    ciclos: int = Field(default=2, ge=1, le=10, strict=True)


def read_device_vpn(path):
    if not path.is_file():
        return {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='device_vpn'").fetchone():
            return {}
        return {ref: bool(value) for ref, value in db.execute(
            "SELECT device_ref, configured FROM device_vpn"
        )}


def save_device_vpn(path, ref, configured):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS device_vpn (
            device_ref TEXT PRIMARY KEY NOT NULL,
            configured INTEGER NOT NULL CHECK (configured IN (0, 1))
        )""")
        if configured is None:
            db.execute("DELETE FROM device_vpn WHERE device_ref = ?", (ref,))
        else:
            db.execute("""INSERT INTO device_vpn (device_ref, configured) VALUES (?, ?)
                ON CONFLICT (device_ref) DO UPDATE SET configured = excluded.configured""", (ref, configured))


def device_tcp_address(transport):
    if not isinstance(transport, str):
        return None
    host, separator, port = transport.rpartition(":")
    if not separator or not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
        return None
    try:
        address = ip_address(host[1:-1] if host.startswith("[") and host.endswith("]") else host)
    except ValueError:
        return None
    if address.version == 6:
        return f"[{address}]:{port}"
    return f"{address}:{port}"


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
    process = None
    process_x = None
    process_x_simulated = None
    launch_token = str(uuid4())
    console_lines = deque(maxlen=100)
    console_lock = Lock()
    batch_progress = {}
    console_drained = Event()
    console_drained.set()
    metadata_store = MetadataStore(root)
    metadata_read_lock = asyncio.Lock()
    report_cache = OrderedDict()
    report_export_lock = asyncio.Lock()

    def capture_console(stream, drained):
        in_traceback = False
        try:
            with stream:
                for raw in iter(lambda: stream.readline(8192), ""):
                    line = raw.rstrip("\r\n")
                    if not line:
                        continue
                    if line.startswith("TANDA_PROGRESO "):
                        try:
                            progress = json.loads(line.removeprefix("TANDA_PROGRESO "))
                            counts = (progress["exitos"], progress["terminadas"], progress["total"])
                            if (all(type(value) is int for value in counts)
                                    and 0 <= counts[0] <= counts[1] <= counts[2]
                                    and progress["estado"] in ("en_curso", "finalizada")):
                                report = progress.get("reporte")
                                with console_lock:
                                    batch_progress.update(
                                        exitos=counts[0], terminadas=counts[1], total=counts[2],
                                        estado=progress["estado"],
                                        reporte=report if isinstance(report, str) and
                                        re.fullmatch(r"tanda-[a-f0-9]{32}\.json", report) else None,
                                    )
                        except (ValueError, TypeError, KeyError):
                            pass
                        continue
                    line = re.sub(r"\bsk-[A-Za-z0-9_-]{8,}", "[credencial oculta]", line)
                    if line.startswith("Traceback (most recent call last):"):
                        in_traceback = True
                    error = in_traceback or bool(re.search(
                        r"\berror\b|\bfall[óo]\b|\bexception\b", line, re.IGNORECASE
                    ))
                    with console_lock:
                        console_lines.append((line, error))
                    if in_traceback and re.match(r"^[A-Za-z_][\w.]*:", line):
                        in_traceback = False
        except (OSError, ValueError):
            with console_lock:
                console_lines.append(("No se pudo leer la salida completa del proceso.", True))
        finally:
            drained.set()

    heating = {"status": "idle", "mensaje": "Listo"}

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
            LOGGER.warning("panel_http denied method=%s path=%s reason=origin",
                           request.method, request.url.path)
            return JSONResponse({'detail': 'El origen de la solicitud no está autorizado.'}, status_code=403)
        try:
            response = await call_next(request)
        except Exception as exc:
            LOGGER.error("panel_http exception method=%s path=%s type=%s",
                         request.method, request.url.path, type(exc).__name__)
            raise
        if request.url.path.startswith('/api/') and (response.status_code >= 400 or request.method != 'GET'):
            LOGGER.info("panel_http method=%s path=%s status=%s",
                        request.method, request.url.path, response.status_code)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'sha256-q1lCRuYzQ9TwMdxyf0j8911Xc2755jb0WsdeBNQj3qc='; frame-ancestors 'none'"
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

    @app.get('/api/device-metadata')
    async def saved_metadata(ref: str | None = None):
        try:
            data = await asyncio.to_thread(metadata_store.read, ref)
            return JSONResponse(data, headers={'Cache-Control': 'no-store'})
        except ValueError:
            raise HTTPException(422, 'Referencia de placa invalida.') from None
        except (OSError, sqlite3.Error):
            raise HTTPException(503, 'No se pudo leer el inventario guardado.') from None

    @app.get('/api/device-report')
    async def device_report():
        try:
            snapshot = await health()
            names = device_panda_metadata(snapshot)
            roster = [{**d, 'panda_name': names.get(d['id'], {}).get('panda_name')} for d in snapshot['devices']]
            data = await asyncio.to_thread(saved_report_data, metadata_store.path)
            report = await asyncio.to_thread(build_report, data, roster)
            report['snapshot_id'] = uuid4().hex
            report_cache[report['snapshot_id']] = (monotonic(), report)
            while len(report_cache)>6:
                report_cache.popitem(last=False)
            return JSONResponse(report, headers={'Cache-Control':'no-store'})
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            raise HTTPException(503, 'No se pudo construir el informe guardado.') from None

    @app.get('/api/device-report/{snapshot_id}/{kind}')
    async def download_device_report(snapshot_id: str, kind: str):
        if kind not in ('xlsx', 'pdf') or not re.fullmatch('[a-f0-9]{32}', snapshot_id):
            raise HTTPException(404)
        saved = report_cache.get(snapshot_id)
        if not saved or monotonic()-saved[0]>3600:
            raise HTTPException(410, 'El corte del informe ha caducado. Actualiza el informe y vuelve a descargar.')
        async with report_export_lock:
            try:
                body = await asyncio.to_thread(export_report, root, saved[1], kind)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                raise HTTPException(503, 'La exportacion local no esta disponible. Revisa el motor de informes.') from None
        mime = 'application/pdf' if kind=='pdf' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        return Response(body, media_type=mime, headers={'Cache-Control':'no-store',
            'Content-Disposition':'attachment; filename="informe-flota-'+snapshot_id[:8]+'.'+kind+'"',
            'X-Content-Type-Options':'nosniff'})

    @app.post('/api/device-metadata/{ref}/read')
    async def read_metadata(ref: str, body: MetadataReadRequest, request: Request):
        if request.headers.get('X-Lab-Action') != 'device-metadata':
            raise HTTPException(403)
        if body.phone_app and not body.read_account_phone:
            raise HTTPException(400, 'Selecciona lectura de telefono para abrir la app.')
        if not re.fullmatch('[a-f0-9]{16}', ref) or device_health is None:
            raise HTTPException(404, 'Placa desconocida.')
        if metadata_read_lock.locked():
            raise HTTPException(409, 'Ya hay una lectura de metadatos en curso.')
        if any(worker is not None and worker.poll() is None for worker in (process, process_x)):
            raise HTTPException(409, 'Espera a que termine la operacion activa.')
        salt = os.environ.get('PANDA_DEVICE_SALT')
        target = None
        with device_health.lock:
            checked = device_health.checked
            try:
                fresh = bool(checked) and 0 <= datetime.now().timestamp() - datetime.fromisoformat(checked.replace('Z', '+00:00')).timestamp() <= 150
            except (AttributeError, ValueError):
                fresh = False
            if salt and not device_health.error and fresh:
                for serial, record in device_health.known.items():
                    if _derive_ref(serial, salt) == ref:
                        row = device_health.rows.get(ref, {})
                        if row.get('association') == 'ASOCIADA' and row.get('connection') == 'CONECTADA':
                            target = (serial, dict(record))
                        elif row.get('metadata_readable'):
                            route = getattr(device_health, 'metadata_routes', {}).get(ref)
                            if route:
                                target = (serial, dict(route))
                        break
        if target is None:
            raise HTTPException(409, 'No hay una ruta ADB con identidad fisica verificada para esta placa. Comprueba que este encendida y conectada, y usa Reintentar ahora en el listado.')
        serial, record = target
        async with metadata_read_lock:
            try:
                native = json.loads((root/'config/native_dependencies.local.json').read_text())
                reader = AndroidMetadataReader(native['adb_path'], salt)
                result = await asyncio.to_thread(reader.collect, ref=ref, serial=serial,
                    transport=record['transporte'], host=record.get('adb_host', '127.0.0.1'),
                    port=int(record['adb_port']), visible=body.include_visible_profile or body.navigate_own_profile,
                    screen=body.extract_screen_text or body.navigate_own_profile, navigate_profile=body.navigate_own_profile,
                    read_phone=body.read_account_phone, open_app=body.phone_app if body.read_account_phone else None)
                await asyncio.to_thread(metadata_store.save, ref, result)
                data = await asyncio.to_thread(metadata_store.read, ref)
                return JSONResponse(data, headers={'Cache-Control': 'no-store'})
            except (KeyError, ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, RuntimeError) as exc:
                try:
                    await asyncio.to_thread(metadata_store.save, ref, {'status': 'failed', 'facts': None,
                        'accounts': [], 'parts': {'reader': {'status': 'failed', 'error_type': type(exc).__name__}}})
                except (ValueError, OSError, sqlite3.Error):
                    pass
                raise HTTPException(503, 'Lectura no confirmada. Se conserva el inventario anterior.') from None

    @app.get('/api/red/diagnostico')
    async def network_diagnosis():
        proxy = await asyncio.to_thread(proxy_status)
        return network_readiness(await health(), proxy)

    def device_panda_metadata(snapshot):
        salt = os.environ.get("PANDA_DEVICE_SALT")
        if not salt or device_health is None or snapshot.get("error") or not snapshot.get("checked_at"):
            return {}
        with device_health.lock:
            if device_health.error or device_health.checked != snapshot["checked_at"]:
                return {}
            metadata = {}
            for serial, record in device_health.known.items():
                try:
                    ref = _derive_ref(serial, salt)
                except ValueError:
                    continue
                current = device_health.rows.get(ref)
                if current is None:
                    continue
                name = record.get("nombre_panda")
                name = " ".join(name.split()) if isinstance(name, str) else ""
                address = (device_tcp_address(record.get("transporte"))
                           if current.get("association") == "ASOCIADA" else None)
                metadata[ref] = {"panda_name": name or None, "adb_address": address}
            return metadata

    @app.get('/api/estado-global')
    async def global_status():
        proxy, telemetry = await asyncio.gather(
            asyncio.to_thread(proxy_status),
            asyncio.to_thread(telemetry_status, RUTA_TELEMETRIA),
        )
        snapshot = await health()
        metadata = device_panda_metadata(snapshot)
        try:
            vpn_flags = await asyncio.to_thread(read_device_vpn, root / ALIAS_DB)
        except (OSError, sqlite3.Error):
            vpn_flags = None
        for device in snapshot["devices"]:
            device["vpn_configured"] = vpn_flags.get(device["id"], False) if vpn_flags is not None else None
            panda = metadata.get(device["id"], {})
            device["adb_address"] = panda.get("adb_address")
            device["panda_name"] = panda.get("panda_name")
        return {'panda': snapshot, 'proxy': proxy, 'telemetry': telemetry,
                'vpn_catalog_available': vpn_flags is not None}

    @app.put('/api/device-health/{ref}/vpn')
    async def update_device_vpn(ref: str, body: DeviceVpnRequest, request: Request):
        if request.headers.get('X-Lab-Action') != 'device-vpn':
            raise HTTPException(403)
        if not re.fullmatch(r"[0-9a-f]{16}", ref):
            raise HTTPException(404, "Placa desconocida.")
        snapshot = await health()
        if not any(device["id"] == ref for device in snapshot["devices"]):
            raise HTTPException(404, "Placa desconocida.")
        try:
            await asyncio.to_thread(save_device_vpn, root / ALIAS_DB, ref, body.configured)
        except (OSError, sqlite3.Error):
            raise HTTPException(503, "No se pudo guardar el catálogo VPN.") from None
        return {"vpn_configured": body.configured is True}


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

    def heating_status():
        if process is not None and heating["status"] == "running":
            code = process.poll()
            if code is not None:
                LOGGER.info("heating_finished request=%s exit_code=%s", heating.get("request_id"), code)
            if code == 0:
                heating.update(status="completed", mensaje="Calentamiento completado")
            elif code is not None:
                heating.update(status="error", mensaje=f"El calentador terminó con código {code}.")
        return dict(heating)

    def reject_known_disconnected(serial):
        salt = os.environ.get('PANDA_DEVICE_SALT')
        if device_health is None or not salt or not serial:
            return
        snapshot = device_health.snapshot()
        if snapshot.get('error'):
            return
        try:
            checked = datetime.fromisoformat(snapshot.get('checked_at'))
            age = (datetime.now(ZONE) - checked).total_seconds()
            ref = _derive_ref(serial, salt)
        except (TypeError, ValueError):
            return
        if not 0 <= age <= FRESH_SECONDS:
            return
        if any(row.get('id') == ref and row.get('connection') in ('DESCONECTADA', 'RECONECTANDO')
               for row in snapshot.get('devices', [])):
            raise HTTPException(409, 'DESCONECTADA: el inventario actual no muestra una conexion ADB para esa placa.')

    @app.get('/api/calentamiento')
    async def calentamiento():
        return {**heating_status(), "launch_token": launch_token}

    @app.get('/api/resumen-operativo')
    async def operational_summary(days: int = 7):
        if days not in (7, 14):
            raise HTTPException(422, 'Usa un periodo de 7 o 14 dias')
        today = datetime.now(ZONE).date()
        try:
            activity, recorded = await asyncio.to_thread(
                activity_by_day, root / 'data/operator_audit.sqlite', today, days,
            )
        except (OSError, sqlite3.Error):
            raise HTTPException(503, 'No se pudo leer el historial de actividad') from None
        try:
            scrolls = await asyncio.to_thread(scroll_counts_for_day, today, RUTA_TRAZAS)
        except OSError:
            scrolls = None
        code = process_x.poll() if process_x is not None else None
        x_status = 'idle' if process_x is None else 'running' if code is None else 'completed' if code == 0 else 'error'
        with console_lock:
            progress = {key: batch_progress[key] for key in ('exitos', 'terminadas', 'total')
                        if key in batch_progress} or None
        return {'today': today.isoformat(), 'activity': activity, 'recorded': recorded,
                'executions': {'tiktok': heating_status()['status'], 'x': x_status},
                'x_simulated': process_x_simulated, 'tiktok_progress': progress, 'scrolls': scrolls}

    @app.post('/api/actions/lanzar-calentador')
    async def lanzar_calentador(req: LanzarRequest):
        nonlocal process, console_drained, launch_token
        previous = heating_status()
        if req.request_id and previous.get("request_id") == req.request_id:
            return {"status": "ok", "execution_status": previous["status"], "mensaje": previous["mensaje"]}
        if req.launch_token is not None and req.launch_token != launch_token:
            raise HTTPException(409, "El estado del servidor cambió. Revisa el panel antes de enviar otra orden.")
        if previous["status"] == "running" or not console_drained.is_set():
            raise HTTPException(409, "Ya hay un calentamiento en ejecución.")
        serial = (req.serial_especifico or "").strip()
        if req.serial_especifico is not None:
            if req.limite is not None or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", serial):
                raise HTTPException(422, "Introduce un serial válido para la prueba dirigida.")
            reject_known_disconnected(serial)
            options = ["--serial", serial]
        elif req.limite is not None:
            options = ["--limite", str(req.limite)]
        else:
            raise HTTPException(422, "Indica el límite de placas o el serial.")
        options.extend(["--videos", str(req.videos)])
        request_id = req.request_id or str(uuid4())
        launch_token = str(uuid4())
        LOGGER.info("heating_requested request=%s mode=%s", request_id, options[0])
        with console_lock:
            console_lines.clear()
            batch_progress.clear()
        try:
            process = subprocess.Popen(
                [sys.executable, "-u", RUTA_SCRIPT_CALENTADOR, *options],
                cwd=str(Path(RUTA_SCRIPT_CALENTADOR).parent),
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            LOGGER.error("heating_start_failed request=%s errno=%s", request_id, exc.errno)
            heating.update(status="error", mensaje="No se pudo iniciar el calentador.", request_id=request_id)
            with console_lock:
                console_lines.append((heating["mensaje"], True))
            raise HTTPException(500, heating["mensaje"]) from None
        console_drained = Event()
        Thread(target=capture_console, args=(process.stdout, console_drained), daemon=True).start()
        heating.update(status="running", mensaje="Calentamiento en ejecución", request_id=request_id)
        LOGGER.info("heating_started request=%s pid=%s", request_id, process.pid)
        return {"status": "ok", "execution_status": "running", "mensaje": heating["mensaje"]}

    @app.get('/api/actions/consola')
    async def consola():
        status = heating_status()
        running = status["status"] == "running" or not console_drained.is_set()
        with console_lock:
            entries = list(console_lines)
            progress = dict(batch_progress) if batch_progress else None
        return {
            "lineas": [line for line, _ in entries],
            "progreso": progress,
            "errores": [index for index, (_, error) in enumerate(entries) if error],
            "running": running,
            **status,
        }

    @app.get('/api/placas-conectadas')
    async def placas_conectadas():
        salt = os.environ.get("PANDA_DEVICE_SALT")
        if device_health is None or not salt:
            return {"seriales": [], "disponible": False}
        # El monitor publica la asociación por referencia y conserva los seriales en known.
        with device_health.lock:
            if device_health.error or not device_health.checked:
                return {"seriales": [], "disponible": False}
            seriales = [
                serial for serial in device_health.known
                if device_health.rows.get(_derive_ref(serial, salt), {}).get("association") == "ASOCIADA"
            ]
        return {"seriales": sorted(seriales), "disponible": True}

    @app.post('/api/actions/reiniciar-panel')
    async def reiniciar_panel(request: Request):
        if request.url.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise HTTPException(403, 'Solo localhost')
        if heating_status()["status"] == "running":
            raise HTTPException(409, "Espera a que termine el calentamiento.")
        try:
            subprocess.Popen(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", RUTA_SCRIPT_REINICIO],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            return JSONResponse(status_code=200, content={
                "status": "ok", 
                "mensaje": "Rutina de reinicio lanzada. El servidor se reiniciará en unos segundos."
            })
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "mensaje": str(e)})

    @app.get('/api/interacciones')
    @app.get('/api/interactions')
    async def interaction_history(since: str, until: str, action: str = '', serial: str = '',
                                  q: str = '', outcome: str = '', context: str = '', cursor: str = '',
                                  limit: int = 50, app: str = '', simulado: bool | None = None):
        from core.interaction_history import listing
        try:
            if len(cursor) > 512:
                raise ValueError('Cursor invalido')
            return await asyncio.to_thread(listing, root / 'data/operator_audit.sqlite', since, until,
                                           action=action, serial=serial, q=q, outcome=outcome, app=app,
                                           context=context, cursor=cursor, limit=limit, simulated=simulado)
        except ValueError:
            raise HTTPException(400, 'Filtros invalidos; usa fechas de hasta 366 dias y paginas de 1 a 100')
        except (OSError, sqlite3.Error):
            raise HTTPException(503, 'Historial de interacciones no disponible')

    @app.get('/api/interacciones/captura/{identifier}/{phase}')
    async def interaction_screenshot(identifier: str, phase: Literal['before', 'after']):
        try:
            content = await asyncio.to_thread(read_evidence, root / 'data/operator_audit.sqlite',
                                              RUTA_AUDITORIA, identifier, phase)
        except (OSError, ValueError, sqlite3.Error):
            content = None
        if content is None:
            raise HTTPException(404, 'Captura no disponible')
        return Response(content, media_type='image/png')

    @app.get('/api/interacciones/exportar')
    async def export_interactions(request: Request, dia: date | None = None, simulado: bool | None = None):
        selected = dia or datetime.now(ZONE).date()
        if selected == date.max:
            raise HTTPException(400, 'Fecha fuera de rango')
        day = selected.isoformat()
        label = '_simuladas' if simulado is True else '_reales' if simulado is False else ''
        rows = csv_rows(root / 'data/operator_audit.sqlite', day, str(request.base_url).rstrip('/'), simulated=simulado)
        return StreamingResponse(rows, media_type='text/csv',
                                 headers={'Content-Disposition': f'attachment; filename="interacciones_{day}{label}.csv"'})

    @app.get('/api/operator-history')
    async def operator_history(since: str, until: str):
        from core.operator_audit import history, legacy_history
        def read_history():
            current = history(root / 'data/operator_audit.sqlite', since, until)
            old = legacy_history(RUTA_TELEMETRIA.parent.parent / 'logs', since, until)
            rows = sorted(current['events'] + old, key=lambda r:r['timestamp'], reverse=True)
            return {'events': rows[:500], 'truncated': current['truncated'] or len(rows)>500}
        try:
            return await asyncio.to_thread(read_history)
        except ValueError:
            raise HTTPException(400, 'Fechas invalidas; usa un rango de hasta 366 dias')
        except (OSError, sqlite3.Error):
            raise HTTPException(503, 'Historial no disponible')

    @app.post('/api/actions/x/lanzar')
    async def lanzar_x(req: LanzarXRequest):
        nonlocal process_x, process_x_simulated
        if process_x is not None and process_x.poll() is None:
            raise HTTPException(409, 'Ya hay una ejecución X activa.')
        if req.modo == 'dirigida' and not req.serial_especifico:
            raise HTTPException(422, 'Indica el serial de la prueba dirigida.')
        if not req.simulado:
            reject_known_disconnected(req.serial_especifico)
        if not req.simulado and req.acciones and not req.coordenadas_calibradas:
            raise HTTPException(422, 'Calibra las coordenadas de X antes de publicar.')
        if 'comentar' in req.acciones and not re.fullmatch(r'[A-Za-z0-9 .,!?]{1,200}', req.comentario):
            raise HTTPException(422, 'Comentario ASCII simple requerido.')
        options = ['--modo', req.modo, '--limite', str(req.limite), '--tweets', str(req.tweets),
                   '--telemetria', str(RUTA_TELEMETRIA_X), '--logs', str(RUTA_LOGS_X),
                   '--trazas', str(RUTA_TRAZAS)]
        if req.serial_especifico:
            options += ['--serial', req.serial_especifico]
        if not req.simulado:
            options += ['--real']
        if req.coordenadas_calibradas:
            options += ['--coordenadas-calibradas']
        if req.acciones:
            options += ['--acciones', *req.acciones]
        if req.comentario:
            options += ['--comentario', req.comentario]
        try:
            if not RUTA_SCRIPT_X.is_file():
                raise OSError('X script missing')
            RUTA_LOGS_X.mkdir(parents=True, exist_ok=True)
            with (RUTA_LOGS_X / 'proceso_x.log').open('a', encoding='utf-8') as output:
                process_x = subprocess.Popen([sys.executable, '-u', str(RUTA_SCRIPT_X), *options],
                    cwd=str(RUTA_SCRIPT_X.parent), stdin=subprocess.DEVNULL,
                    stdout=output, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError:
            raise HTTPException(503, 'No se pudo iniciar X; revisa instalación y permisos.') from None
        process_x_simulated = req.simulado
        return {'status': 'running', 'simulado': req.simulado}

    @app.get('/api/telemetria_x')
    async def telemetria_x():
        code = process_x.poll() if process_x is not None else None
        execution = ('idle' if process_x is None else 'running' if code is None
                     else 'completed' if code == 0 else 'error')
        try:
            data = await asyncio.to_thread(RUTA_TELEMETRIA_X.read_text, encoding='utf-8-sig')
            data = json.loads(data)
            if not isinstance(data, dict):
                raise ValueError()
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError):
            raise HTTPException(503, 'No se pudo leer la telemetría X.') from None
        placas = []
        for serial, row in sorted(data.items()):
            if not isinstance(row, dict):
                continue
            counts = {key: value if type(value) is int and value >= 0 else 0
                      for key in ('scrolls', 'likes', 'retweets', 'comentarios')
                      for value in [row.get(key)]}
            placas.append({'serial': serial, 'estado': row.get('estado', 'DESCONOCIDO'),
                           'simulado': row.get('simulado') is True, **counts})
        return {'status': 'ok' if placas else 'vacio', 'execution_status': execution,
                'placas': placas, 'resumen': {key: sum(row[key] for row in placas)
                for key in ('scrolls', 'likes', 'retweets', 'comentarios')}}

    @app.get('/api/trazas')
    async def trazas(app: Literal['tiktok', 'x'] | None = None,
                     solo_errores: bool = False, simulado: bool | None = None):
        try:
            return await asyncio.to_thread(recent_traces, RUTA_TRAZAS, app=app,
                                           solo_errores=solo_errores, simulado=simulado)
        except OSError:
            raise HTTPException(503, 'No se pudieron leer las trazas.') from None

    @app.post('/api/actions/consumo-qa')
    async def consumo_qa(req: ConsumoQARequest):
        return await asyncio.to_thread(buscar_y_consumir, 'SIM', 'SIM-QA',
            req.palabra_clave, app=req.app, ciclos=req.ciclos, folder=RUTA_TRAZAS)

    @app.get('/api/telemetria')
    async def get_telemetria(since: str | None = None, until: str | None = None):
        if since is not None or until is not None:
            from core.operator_audit import history, legacy_history, summarize
            def filtered():
                current = history(root / "data/operator_audit.sqlite", since or "", until or "", limit=100000)
                if current["truncated"]:
                    raise ValueError("Rango demasiado amplio")
                events = legacy_history(RUTA_TELEMETRIA.parent.parent / "logs", since or "", until or "")
                # New worker records scrolls in the legacy journal too. Exclude duplicate audit scrolls.
                events += [e for e in current["events"] if e["action"] != "scroll"]
                data = summarize(events)
                return {"status":"ok" if data else "vacio", "data":data}
            try:
                return await asyncio.to_thread(filtered)
            except ValueError:
                raise HTTPException(400, "Fechas invalidas o rango demasiado amplio")
            except (OSError, sqlite3.Error):
                raise HTTPException(503, "Historial no disponible")
        def read():
            try:
                return json.loads(RUTA_TELEMETRIA.read_text(encoding="utf-8-sig"))
            except FileNotFoundError:
                return {}

        try:
            data = await asyncio.to_thread(read)
        except (OSError, ValueError):
            return {"status": "error", "mensaje": "No se pudo leer la telemetría."}
        if not isinstance(data, dict):
            return {"status": "error", "mensaje": "Formato de telemetría inválido."}

        def count(value):
            return value if type(value) is int and value >= 0 else 0

        placas = [
            {
                "serial": serial,
                "estado": str(row.get("estado_actual") or "DESCONOCIDO").upper(),
                "scrolls": count(row.get("total_scrolls_hoy")),
                "frenos": count(row.get("total_frenos_hoy")),
                "ultimo_evento": row.get("ultima_vez_visto") or row.get("ultimo_evento") or row.get("ultimo_scroll"),
            }
            for serial, row in sorted(data.items()) if isinstance(row, dict)
        ]
        return {
            "status": "ok" if placas else "vacio",
            "data": data,
            "placas": placas,
            "resumen": {
                "scrolls": sum(row["scrolls"] for row in placas),
                "frenos": sum(row["frenos"] for row in placas),
                "errores": sum(row["estado"] == "ERROR" for row in placas),
            },
        }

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

    @app.get('/favicon.ico', include_in_schema=False)
    async def favicon():
        return Response(status_code=204)

    @app.get('/')
    async def index():
        return FileResponse(Path(__file__).parent / 'lab_static/index.html')

    @app.get('/static/{name}')
    async def static(name: str):
        if name not in ('app.js', 'interactions.js', 'metadata.js', 'device-report.js', 'style.css'):
            raise HTTPException(404)
        return FileResponse(Path(__file__).parent / 'lab_static' / name)

    return app


app = create_app()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8765, access_log=False)
