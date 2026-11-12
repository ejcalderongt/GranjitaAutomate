"""Start the local lab dashboard and recover configured Android transports."""
import logging
from pathlib import Path
import socket
from threading import Thread
from time import sleep

import uvicorn

from core.adb_pool import cargar_objetivos, cargar_servidores, descubrir_pool

ROOT = Path(__file__).resolve().parents[1]
LOGGER = logging.getLogger(__name__)


def panda_ready():
    try:
        with socket.create_connection(('127.0.0.1', 22222), timeout=1):
            return True
    except OSError:
        return False


def recover_devices():
    try:
        servers = cargar_servidores()
        targets = cargar_objetivos(servers)
        for attempt in range(1, 7):
            try:
                snapshot = descubrir_pool(servers, reconnect=True, targets=targets)
                ready = sum(route.status == 'device' for route in snapshot.devices.values())
                LOGGER.info('ADB intento %d: disponibles=%d servidores=%d/%d fallos_tcp=%d',
                            attempt, ready, len(snapshot.successful), len(servers),
                            len(snapshot.reconnect_errors))
                if (ready and panda_ready() and len(snapshot.successful) == len(servers)
                        and not snapshot.reconnect_errors
                        and all(route.status == 'device' for route in snapshot.devices.values())):
                    return
            except Exception as exc:
                LOGGER.warning('ADB intento %d: %s', attempt, type(exc).__name__)
            if attempt < 6:
                sleep(10)
        LOGGER.warning('ADB recuperacion terminada con dispositivos o servicios pendientes')
    except Exception as exc:
        LOGGER.error('ADB configuracion no disponible: %s', type(exc).__name__)


def main():
    log_dir = ROOT / 'runs'
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(filename=log_dir / 'granjita_startup.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    Thread(target=recover_devices, daemon=True, name='adb-recovery').start()
    uvicorn.run('ui.lab_api:app', host='127.0.0.1', port=8765, access_log=False,
                log_config=None)


if __name__ == '__main__':
    main()
