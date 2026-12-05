from datetime import datetime, timedelta, timezone
import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from scripts.auditoria_integrada import network_readiness
from ui import lab_api


class NetworkObservationTests(unittest.TestCase):
    def test_readiness_distinguishes_https_ping_and_unverified(self):
        now = datetime.now(timezone.utc)
        devices = [
            dict(id='https', alias='Placa 1', connection='CONECTADA', probe='https_ok'),
            dict(id='ping', connection='CONECTADA', probe='ping_ok'),
            dict(id='offline', connection='RECONECTANDO', probe='https_ok'),
            dict(id='unreachable', connection='CONECTADA', network='SIN_INTERNET'),
            dict(id='uncertain', connection='CONECTADA', probe='network_failed'),
        ]
        result = network_readiness(dict(checked_at=now.isoformat(), devices=devices),
                                   dict(configuration='valida'), now=now)
        self.assertEqual(result['inventory'], 'vigente')
        self.assertEqual(result['counts'], dict(https=1, ping=1, no_internet=1, no_adb=1, unverified=1))
        self.assertEqual(result['android_egress'], 'no_acreditada')
        self.assertEqual(result['plates'][0], dict(id='https', label='Placa 1', state='https'))

    def test_stale_future_naive_and_failed_reads_cannot_mark_readiness(self):
        now = datetime.now(timezone.utc)
        for stamp, error in [
            (now - timedelta(seconds=151), None),
            (now + timedelta(seconds=1), None),
            (now.replace(tzinfo=None), None),
            (now, 'MONITOR_UNAVAILABLE'),
        ]:
            with self.subTest(stamp=stamp, error=error):
                result = network_readiness(dict(checked_at=stamp.isoformat(), error=error),
                                           dict(configuration='valida'), now=now)
                self.assertEqual(result['inventory'], 'no_vigente')
                self.assertIsNone(result['counts'])
                self.assertEqual(result['plates'], [])

    def test_endpoint_reads_snapshot_without_scanning_or_retrying(self):
        device_health = Mock()
        device_health.snapshot.return_value = dict(checked_at=datetime.now(timezone.utc).isoformat(), devices=[])
        with tempfile.TemporaryDirectory() as root, patch.object(lab_api, 'proxy_status', return_value={'configuration': 'valida'}):
            client = TestClient(lab_api.create_app(root, device_health=device_health), base_url='http://localhost')
            result = client.get('/api/red/diagnostico')
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()['inventory'], 'vigente')
            device_health.snapshot.assert_called_once_with()
            device_health.scan.assert_not_called()
            device_health.retry.assert_not_called()
