import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from scripts import reanudar_vision_d as d0


@pytest.mark.parametrize(('focus', 'launches', 'ready'), [
    (['launcher', d0.PACKAGE, d0.PACKAGE], 1, True),
    ([d0.PACKAGE] * 3, 0, True),
    (['launcher'] * 6, 3, False),
], ids=['T1-launcher', 'T2-already-open', 'T3-launch-failure'])
def test_app_gate(focus, launches, ready):
    with (patch.object(d0, 'leer_identidad_fisica', return_value='test-serial'),
          patch.object(d0, 'focus_package', side_effect=focus),
          patch.object(d0, 'open_tiktok') as launch,
          patch.object(d0.asyncio, 'sleep', AsyncMock()) as wait):
        result, events = asyncio.run(d0.ensure_app_ready(None, 'test-serial'))
    assert result is ready
    assert launch.call_count == launches
    assert wait.await_args_list[0].args == (4,)
    assert len(events) == (1 if ready else 3)


def test_t4_failed_gate_prevents_capture_and_vision(tmp_path):
    panda = AsyncMock()
    with (patch.object(d0, 'ensure_app_ready', AsyncMock(return_value=(False, []))),
          patch.object(d0, 'inspect', AsyncMock()) as vision):
        result = asyncio.run(d0.prepare(None, tmp_path, panda, {'plate': 'p01'},
                                  {'numero_panda': '01', 'serial_fisico': 'test-serial',
                                   'adb_host': 'localhost', 'adb_port': 5037,
                                   'transporte': 'test-serial'}, 'test', 'run'))
    assert result is None
    assert d0.read(tmp_path / 'run_p01_preparation.json')['terminal_status'] == 'NO_VERIFICABLE_APP'
    panda.capturar_pantalla_dispositivo_async.assert_not_awaited()
    panda.ejecutar_swipe_masivo_async.assert_not_awaited()
    vision.assert_not_awaited()
