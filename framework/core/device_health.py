"""Live inventory and bounded recovery for the local dashboard."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
from threading import Lock
from time import monotonic

from config.proxies import adb
from core.adb_pool import cargar_objetivos
from core.database import Database
from core.device_map import _derive_ref
from core.mass_orchestrator import bloquear_granja
from core.panda_inventory import obtener_inventario
from core.panda_identity import leer_identidad_fisica
from core.panda_network import ADB_FAILURES, plate_route, probe_plate

BACKOFF = (10, 30, 60, 120, 300)
SCAN_SECONDS = 60
LOGGER = logging.getLogger(__name__)


def utc():
    return datetime.now(timezone.utc).isoformat()


class DeviceHealth:
    def __init__(self, root, limit=None):
        self.root = Path(root)
        self.path = self.root / 'runs/device_health.json'
        self.limit = int(os.getenv('AGX_RECONNECT_ATTEMPTS', '5') if limit is None else limit)
        if not 3 <= self.limit <= 5:
            raise ValueError('AGX_RECONNECT_ATTEMPTS must be between 3 and 5')
        self.lock = Lock()
        self.rows = {}
        self.due = {}
        self.manual = set()
        self.error = None
        self.checked = None
        self.known = {}
        self.metadata_routes = {}
        try:
            old = json.loads(self.path.read_text(encoding='ascii'))
            self.known = old.get('known', {})
            self.rows = {row['id']: {**row, 'connection': 'DESCONOCIDA',
                                     'network': 'DESCONOCIDO', 'association': 'DESCONOCIDA', 'metadata_readable': False}
                         for row in old['devices']}
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def snapshot(self):
        with self.lock:
            return dict(devices=[dict(r) for r in self.rows.values()], error=self.error,
                        checked_at=self.checked, limit=self.limit)

    def retry(self, ref):
        with self.lock:
            if ref not in self.rows or not self.rows[ref].get('registered'):
                return False
            self.manual.add(ref)
            return True

    def next_delay(self):
        with self.lock:
            return min([SCAN_SECONDS, *(max(1, due-monotonic()) for due in self.due.values())])

    def scan(self):
        try:
            with bloquear_granja(self.root / 'sessions/farm.lock'):
                self._observe()
        except Exception as exc:
            LOGGER.info('Inventario: %s', type(exc).__name__)
            with self.lock:
                self.error = 'LABORATORIO_OCUPADO' if 'orquestador de granja' in str(exc) else 'INVENTARIO_NO_DISPONIBLE'
                for row in self.rows.values():
                    row.update(connection='DESCONOCIDA',network='DESCONOCIDO',association='DESCONOCIDA')

    def _observe(self):
        db = Database()
        known = dict(self.known)
        with db.conexion() as con:
            adb_last_seen = dict(con.execute(
                'SELECT id_adb, ultima_conexion FROM dispositivos WHERE ultima_conexion IS NOT NULL'))
            if con.execute("SELECT 1 FROM sqlite_master WHERE name='panda_inventario_observaciones'").fetchone():
                for item in con.execute("""SELECT a.* FROM panda_inventario_observaciones a
                        WHERE a.estado='vinculado' AND a.rowid IN (
                            SELECT max(rowid) FROM panda_inventario_observaciones
                            WHERE estado='vinculado' GROUP BY serial_fisico)
                        ORDER BY observado_utc"""):
                    known[item['serial_fisico']] = dict(item)
        pool, live, _ = asyncio.run(obtener_inventario(db))
        current = {row['serial_panda']: row for row in live if row['serial_panda']}
        salt = os.environ['PANDA_DEVICE_SALT']
        targets = cargar_objetivos(db.servidores_configurados())
        with self.lock:
            previous = {ref: dict(row) for ref,row in self.rows.items()}
            manual, self.manual = self.manual, set()
        stamp = utc()
        owners = {route.serial: serial for serial, route in pool.devices.items()}

        def inspect(serial):
            row = current.get(serial)
            historic = known.get(serial,{})
            ref = _derive_ref(serial,salt)
            old = previous.get(ref,{})
            bound = bool(row and row['estado']=='vinculado')
            start = monotonic()
            result = 'unchecked'
            if bound:
                host = row['adb_host']
                host = f'[{host}]' if ':' in host else host
                result = probe_plate(dict(serial=serial, transporte=row['transporte'],
                                         server=f'{host}:{row["adb_port"]}'))
            latency = round((monotonic()-start)*1000) if bound else None
            if bound and result=='network_failed':
                try:
                    equal = leer_identidad_fisica(plate_route(dict(
                        transporte=row['transporte'], server=f'{host}:{row["adb_port"]}'))) == serial
                except ADB_FAILURES:
                    equal = False
                if not equal:
                    result = 'identity_unverified'
            connected = bound and result!='identity_unverified'
            if serial not in known and not connected and not old.get('last_seen'):
                registered = False
            else:
                registered = True
            association = ('ASOCIADA' if connected else 'NO_ASOCIADA' if row
                           else 'PLACA_AUSENTE' if registered else 'DESCONOCIDA')
            failure = (not connected and registered) or (result=='network_failed' and old.get('probe')=='network_failed')
            attempts = 0 if ref in manual or not failure else old.get('attempts',0)
            due = self.due.get(ref,0)
            history = list(old.get('history',[]))
            if (history and history[-1]['result']=='pendiente_verificacion'
                    and (not failure or due <= monotonic())):
                history[-1] = {**history[-1], 'result': 'recuperada' if connected and result in ('https_ok','ping_ok') else 'fallo',
                               'verified_at': stamp}
            if connected and result=='network_failed' and not failure:
                network = 'DESCONOCIDO'
            else:
                network = {'https_ok':'CON_INTERNET','ping_ok':'CON_INTERNET','network_failed':'SIN_INTERNET'}.get(result,'DESCONOCIDO')
            reason = ('ADB_SERVIDOR_NO_DISPONIBLE' if not connected and pool.errors else
                      'PANDA_AUSENTE' if not row else 'IDENTIDAD_NO_VERIFICADA' if bound and not connected
                      else row['estado'] if not connected else result)
            address = (row or {}).get('transporte') or historic.get('transporte')
            route = pool.devices.get(serial)
            recovery = None
            if not connected and registered:
                if route and ':' not in route.serial:
                    recovery = 'USB_VERIFICADO'
                elif route:
                    recovery = 'ADB_VERIFICADO_SIN_PANDA'
                elif address in owners and owners[address] != serial:
                    recovery = 'DIRECCION_OCUPADA'
                else:
                    recovery = 'CONECTAR_USB'
            rec = dict(id=ref, recovery=recovery, alias=(row or {}).get('alias_agx') or historic.get('alias_agx')
                       or (row or {}).get('nombre_panda') or historic.get('nombre_panda') or ref,
                       tile=(row or {}).get('numero_panda') or historic.get('numero_panda'),
                       association=association, connection='CONECTADA' if connected else 'DESCONECTADA',
                       network=network, probe=result, registered=registered, slow=result=='https_ok' and latency>=2500,
                       latency_ms=latency, last_seen=stamp if connected else old.get('last_seen') or historic.get('observado_utc'),
                       last_adb_connection=(stamp if serial in pool.devices else
                                            adb_last_seen.get(serial) or old.get('last_adb_connection')),
                       attempts=attempts, persistent=failure and attempts>=self.limit and due<=monotonic(),
                       reason=reason, history=history)
            rec['metadata_readable'] = bool(route and route.status == 'device')
            return rec, failure, due, row, historic

        with ThreadPoolExecutor(max_workers=4) as workers:
            observations = list(workers.map(inspect, sorted(set(known)|set(current))))
        for rec, failure, due, row, historic in observations:
            if rec['association']=='ASOCIADA':
                known[row['serial_fisico']] = {**row, 'observado_utc': stamp}
            ref = rec['id']
            if rec['probe']=='network_failed' and not failure:
                self.due[ref] = monotonic()+BACKOFF[0]
                continue
            if not failure:
                self.due.pop(ref,None)
                continue
            if rec['attempts'] >= self.limit:
                if rec['persistent']:
                    self.due.pop(ref,None)
                elif rec['connection']=='DESCONECTADA':
                    rec['connection']='RECONECTANDO'
                continue
            if rec['attempts'] or ref in manual:
                rec['connection'] = 'RECONECTANDO' if rec['connection']=='DESCONECTADA' else rec['connection']
            if due > monotonic() and ref not in manual:
                continue
            start = monotonic()
            reason = rec['reason']
            if rec['connection'] in ('DESCONECTADA','RECONECTANDO') and reason not in ('ambiguo','conflicto_identidad','offline_panda','IDENTIDAD_NO_VERIFICADA'):
                address = (row or {}).get('transporte') or historic.get('transporte')
                servers = [server for server in pool.successful if address in targets.get(server,[])]
                if rec['recovery']=='DIRECCION_OCUPADA':
                    reason = 'DIRECCION_TCP_DE_OTRO_EQUIPO'
                elif rec['recovery'] in ('USB_VERIFICADO', 'ADB_VERIFICADO_SIN_PANDA'):
                    reason = rec['recovery']
                elif len(servers)==1:
                    server = servers[0]
                    try:
                        adb('-H',server.host,'-P',str(server.port),'connect',address,timeout=3)
                        reason = 'CONNECT_ENVIADO_PENDIENTE_DE_VERIFICACION'
                    except (OSError,RuntimeError):
                        reason = 'CONNECT_FALLIDO'
            if rec['connection']=='DESCONECTADA':
                rec['connection']='RECONECTANDO'
            rec['attempts'] += 1
            # Keep the final attempt provisional until a new inventory confirms it.
            rec['persistent'] = False
            record = dict(timestamp=utc(), attempt=rec['attempts'], result='pendiente_verificacion',
                          reason=reason, duration_ms=round((monotonic()-start)*1000))
            LOGGER.info('Reconexion placa=%s intento=%d motivo=%s duracion_ms=%d',
                        ref, rec['attempts'], reason, record['duration_ms'])
            rec['history'] = (rec['history']+[record])[-20:]
            self.due[ref] = monotonic()+BACKOFF[rec['attempts']-1]
        with self.lock:
            self.metadata_routes = {_derive_ref(serial, salt): dict(transporte=route.serial,
                adb_host=route.server.host, adb_port=route.server.port)
                for serial, route in pool.devices.items()
                if route.status == 'device' and serial in known}
            self.known = known
            self.rows = {rec['id']:rec for rec,*_ in observations}
            self.error = None
            self.checked = stamp
        self.path.parent.mkdir(exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps({**self.snapshot(), 'known':known},ensure_ascii=True),encoding='ascii')
        temp.replace(self.path)
