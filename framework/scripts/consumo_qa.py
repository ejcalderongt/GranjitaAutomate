"""Explicit simulation of thematic navigation; no device or network access."""
import hashlib
import re
from uuid import uuid4
try:
    from core.step_traces import record
except ModuleNotFoundError:
    from operator_traces import record


def buscar_y_consumir(puerto, serial, palabra_clave, *, app, ciclos=2, simulado=True, folder=None):
    if not simulado:
        raise ValueError('LIVE_SEARCH_NOT_VALIDATED')
    if not isinstance(palabra_clave, str) or not re.fullmatch(r'[A-Za-z0-9 .,!?-]{1,80}', palabra_clave.strip()):
        raise ValueError('KEYWORD_ASCII_REQUIRED')
    if not 1 <= ciclos <= 10:
        raise ValueError('INVALID_CYCLES')
    run_id = 'qa-' + uuid4().hex
    # Never retain search strings or suggest algorithm training was achieved.
    fingerprint = hashlib.sha256(palabra_clave.strip().encode()).hexdigest()[:16]
    for action, code in [('apertura', 'APP_OPEN_SIMULATED'), ('busqueda', 'SEARCH_SIMULATED_' + fingerprint),
                         ('busqueda', 'RESULT_TAB_SIMULATED'), ('busqueda', 'FIRST_RESULT_SIMULATED')]:
        record(serial, app, action, 'exito', detalle=code, evidencia='simulada',
               simulado=True, run_id=run_id, folder=folder)
    for _ in range(ciclos):
        record(serial, app, 'espera', 'exito', detalle='READING_WAIT_15S_SIMULATED',
               evidencia='simulada', simulado=True, run_id=run_id, folder=folder)
        record(serial, app, 'scroll', 'exito', detalle='SCROLL_SIMULATED',
               evidencia='simulada', simulado=True, run_id=run_id, folder=folder)
    return dict(run_id=run_id, simulado=True, eventos=4+2*ciclos)
