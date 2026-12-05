from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from core.device_map import _derive_ref
from core.interaction_history import begin
from core.operator_audit import ZONE
from core.operator_limits import DailyLimitReached, telemetry_counts, verificar_limites_diarios
from ui.lab_api import create_app


class OperatorLimitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / 'audit.sqlite'
        self.telemetry = self.root / 'state.json'
        self.now = datetime.now(ZONE)
        env = patch.dict('os.environ', {'OPERATOR_DAILY_LIKES': '2', 'OPERATOR_DAILY_COMMENTS': '1'})
        env.start()
        self.addCleanup(env.stop)

    def check(self, app='tiktok'):
        return verificar_limites_diarios('fixture', app, db_path=self.db, telemetry=self.telemetry, day=self.now.date())

    def reserve(self, app='tiktok', action='like', simulated=False):
        return begin(self.db, 'fixture', 'test', action, {}, app=app, simulated=simulated,
                     timestamp=self.now, limits_telemetry=self.telemetry)

    def test_floor_persists_when_snapshot_is_replaced(self):
        self.telemetry.write_text(json.dumps({'fixture': {'ultima_vez_visto': self.now.isoformat(),
                                                         'total_likes_hoy': 1}}))
        self.assertTrue(self.check())
        self.telemetry.write_text('{}')
        self.reserve()
        self.assertFalse(self.check())
        with self.assertRaises(DailyLimitReached):
            self.reserve()

    def test_parallel_attempts_reserve_at_most_the_available_slots(self):
        def attempt(_):
            try:
                self.reserve()
            except DailyLimitReached:
                return False
            return True
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(pool.map(attempt, range(6))), 2)

    def test_simulation_and_app_keep_separate_budgets(self):
        self.reserve('x', 'comment', simulated=True)
        self.assertTrue(self.check('x'))
        self.reserve('x', 'comment')
        self.assertFalse(self.check('x'))
        self.assertTrue(self.check('tiktok'))

    def test_old_or_simulated_telemetry_and_invalid_counts(self):
        self.telemetry.write_text(json.dumps({'fixture': {'likes': 12, 'ultimo_evento': (self.now - timedelta(days=1)).isoformat()}}))
        self.assertEqual(telemetry_counts(self.telemetry, 'fixture', 'x', self.now.date()), (0, 0))
        self.telemetry.write_text(json.dumps({'fixture': {'simulado': True, 'likes': 12}}))
        self.assertTrue(self.check('x'))
        self.telemetry.write_text(json.dumps({'fixture': {'likes': 12}}))
        with self.assertRaisesRegex(ValueError, 'DAILY_TELEMETRY_MISSING_DATE'):
            self.check('x')

    def test_disconnected_directed_submissions_never_start_a_child(self):
        salt = 'fixture-salt'
        device_health = Mock()
        device_health.snapshot.return_value = {
            'checked_at': self.now.isoformat(),
            'devices': [{'id': _derive_ref('fixture', salt), 'connection': 'DESCONECTADA'}],
        }
        client = TestClient(create_app(self.root, device_health=device_health), base_url='http://localhost')
        with patch.dict('os.environ', {'PANDA_DEVICE_SALT': salt}), patch('ui.lab_api.subprocess.Popen') as launch:
            for route, payload in [
                ('/api/actions/lanzar-calentador', {'serial_especifico': 'fixture'}),
                ('/api/actions/x/lanzar', {'modo': 'dirigida', 'serial_especifico': 'fixture', 'simulado': False}),
            ]:
                result = client.post(route, json=payload)
                self.assertEqual(result.status_code, 409)
                self.assertIn('DESCONECTADA', result.json()['detail'])
            launch.assert_not_called()

    def test_tiktok_panel_keeps_worker_and_passes_directed_or_batch_arguments(self):
        for payload, expected in [
            ({'serial_especifico': 'fixture', 'videos': 3}, ['--serial', 'fixture', '--videos', '3']),
            ({'limite': 2, 'videos': 4}, ['--limite', '2', '--videos', '4']),
        ]:
            process = Mock(stdout=io.StringIO(), pid=123)
            process.poll.return_value = None
            with patch('ui.lab_api.subprocess.Popen', return_value=process) as launch:
                client = TestClient(create_app(self.root), base_url='http://localhost')
                self.assertEqual(client.post('/api/actions/lanzar-calentador', json=payload).status_code, 200)
                command = launch.call_args.args[0]
                self.assertEqual(Path(command[2]).as_posix().rsplit('/', 2)[-2:], ['scripts', 'operator_worker.py'])
                self.assertEqual(command[3:], expected)
