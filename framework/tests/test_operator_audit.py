"""Regression checks for private audit and fail-closed operator navigation."""
import importlib.util
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch, Mock
from core.operator_audit import record, history, summarize

ROOT = Path(__file__).resolve().parents[1]

class OperatorAuditTests(unittest.TestCase):
    def test_persistence_and_date_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'audit.sqlite'
            record(path, 'test-plate', 'like', 'input_finished_unconfirmed', '@test', 'test-run')
            result = history(path, '2000-01-01', '2000-01-02')
            self.assertEqual(result['events'], [])
            from core.operator_audit import ZONE, datetime
            day = datetime.now(ZONE).date().isoformat()
            result = history(path, day, day)
            self.assertEqual(result['events'][0]['target'], '@test')
            self.assertEqual(summarize(result['events'])['test-plate']['total_likes_hoy'], 1)
            with self.assertRaises(ValueError):
                history(path, '2026-12-02', '2026-12-01')

    def test_cleanup_requires_response_and_matching_image_hash(self):
        from scripts.cleanup_vision_assets import clean
        import hashlib, json
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'runs').mkdir()
            (root/'screenshots').mkdir()
            image = root/'screenshots/test.png'
            image.write_bytes(b'test image')
            evidence = dict(image='screenshots/test.png', image_sha256='wrong', state='completed', raw_response={'id':'synthetic'})
            record_path = root/'runs/test.json'
            record_path.write_text(json.dumps(evidence))
            self.assertEqual(clean(root, True)['matched'], 0)
            evidence['image_sha256'] = hashlib.sha256(image.read_bytes()).hexdigest()
            record_path.write_text(json.dumps(evidence))
            self.assertEqual(clean(root)['matched'], 1)
            self.assertTrue(image.exists())
            self.assertEqual(len(clean(root, True)['deleted']), 1)
            self.assertFalse(image.exists())
            self.assertTrue(record_path.exists())

    def worker(self):
        spec = importlib.util.spec_from_file_location('operator_worker_test', ROOT/'scripts/operator_worker.py')
        module = importlib.util.module_from_spec(spec)
        import sys
        with patch('sys.path', sys.path.copy()), patch.dict('sys.modules', {'telemetria_local':types.SimpleNamespace(registrar_evento=Mock())}):
            spec.loader.exec_module(module)
        module.begin_interaction = Mock(return_value='test-attempt')
        module.finish_interaction = Mock()
        return module

    def test_profile_cannot_pass_as_feed(self):
        worker = self.worker()
        for text, selected, expected in [('Para ti','true',True), ('Para ti','false',False), ('Perfil','true',False)]:
            xml = f'<?xml version="1.0"?><hierarchy><node text="{text}" selected="{selected}" /></hierarchy>'
            worker.ejecutar_adb = Mock(return_value=types.SimpleNamespace(stdout=xml.encode(),check_returncode=lambda:None))
            self.assertEqual(worker.screen_state('test', 'test')['feed'], expected)

    def test_proxy_launch_uses_installed_package_and_stops_on_failure(self):
        worker = self.worker()
        worker.ejecutar_adb = Mock()
        with patch.object(worker.time, 'sleep'):
            worker.preparar_proxy_app('5037', 'test-plate')
        args = worker.ejecutar_adb.call_args.args[1]
        self.assertEqual(args[args.index('-p') + 1], 'com.scheler.superproxy')
        worker.ejecutar_adb.side_effect = worker.AdbCommandError('ADB_APP_NOT_FOUND')
        worker.abrir_tiktok = Mock()
        worker.record = Mock()
        result = worker.procesar_placa('5037', 'test-plate', 1)
        self.assertEqual(result['errores'], 1)
        worker.abrir_tiktok.assert_not_called()
        self.assertEqual(worker.record.call_args.args[3], 'ADB_APP_NOT_FOUND')

    def test_adb_failure_reports_safe_reason_without_raw_output(self):
        worker = self.worker()
        for output, reason in [(b'No activities found to run. secret', 'ADB_APP_NOT_FOUND'),
                               (b"device 'private-serial' not found secret", 'ADB_DEVICE_UNAVAILABLE'),
                               (b'private device output secret', 'ADB_COMMAND_FAILED')]:
            with patch.object(worker.subprocess, 'run', return_value=types.SimpleNamespace(
                    returncode=1, stdout=b'', stderr=output)):
                with self.assertRaises(worker.AdbCommandError) as caught:
                    worker.ejecutar_adb('5037', ['devices'])
                self.assertIn(reason, str(caught.exception))
                self.assertNotIn('secret', str(caught.exception))

    def test_adb_timeout_is_safe_and_success_returns_output(self):
        worker = self.worker()
        with patch.object(worker.subprocess, 'run', side_effect=worker.subprocess.TimeoutExpired('private', 10)):
            with self.assertRaisesRegex(worker.AdbCommandError, 'ADB_TIMEOUT'):
                worker.ejecutar_adb('5037', ['devices'])
        response = types.SimpleNamespace(returncode=0, stdout=b'OK', stderr=b'')
        with patch.object(worker.subprocess, 'run', return_value=response):
            self.assertIs(worker.ejecutar_adb('5037', ['devices']), response)

    def test_navigation_after_like_stops_before_comment_or_next_cycle(self):
        worker = self.worker()
        worker.preparar_proxy_app = Mock()
        worker.abrir_tiktok = Mock()
        worker.capturar_pantalla = Mock(return_value=b'0'*16 + (1080).to_bytes(4,'big') + (2280).to_bytes(4,'big'))
        worker.evaluar_con_vision = Mock(return_value='PASS')
        worker.screen_state = Mock(side_effect=[dict(feed=True,target='@test',reason='FEED_SELECTED'),dict(feed=True,target='@test',reason='FEED_SELECTED'),dict(feed=False,target='@test',reason='FEED_NOT_PROVEN')])
        worker.hacer_like = Mock()
        worker.hacer_comentario = Mock()
        worker.hacer_scroll = Mock()
        worker.random = types.SimpleNamespace(random=Mock(return_value=0))
        worker.record = Mock()
        result = worker.procesar_placa('test','test',5)
        self.assertEqual(result['errores'],1)
        worker.hacer_like.assert_called_once()
        worker.hacer_comentario.assert_not_called()
        worker.hacer_scroll.assert_not_called()
        worker.evaluar_con_vision.assert_called_once()

    def test_comment_ledger_preserves_exact_planned_text(self):
        worker = self.worker()
        worker.preparar_proxy_app = Mock()
        worker.abrir_tiktok = Mock()
        worker.capturar_pantalla = Mock(return_value=b'0'*16 + (1080).to_bytes(4,'big') + (2280).to_bytes(4,'big'))
        worker.evaluar_con_vision = Mock(return_value='PASS')
        worker.require_feed = Mock(return_value=dict(feed=True,target=None,context=dict(description='Test post')))
        worker.hacer_like = Mock()
        worker.hacer_comentario = Mock()
        worker.hacer_scroll = Mock()
        worker.random = types.SimpleNamespace(random=Mock(return_value=0),choice=Mock(return_value='Exact planned text'))
        worker.record = Mock()
        result = worker.procesar_placa('test','test',1)
        self.assertEqual(result['errores'], 0)
        worker.hacer_comentario.assert_called_once_with('test','test',texto='Exact planned text')
        self.assertEqual(worker.begin_interaction.call_args.args[5], 'Exact planned text')
        self.assertEqual(worker.begin_interaction.call_args.args[4], dict(description='Test post'))

if __name__ == '__main__':
    unittest.main()
