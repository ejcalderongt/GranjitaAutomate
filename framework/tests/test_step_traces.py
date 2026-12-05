import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'panel-operador'
if not (SOURCE / 'operator_traces.py').is_file():
    SOURCE = ROOT / 'scripts'
sys.path.insert(0, str(SOURCE))
if os.environ.get('TRACE_BACKEND_WORKER') == '1':
    sys.path.insert(0, r'C:\dev\Framwork\framework')
import operator_traces as traces
from consumo_qa import buscar_y_consumir


class StepTraceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.environment = patch.dict(os.environ, {'OPERATOR_TRACE_DIR': self.temp.name})
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.temp.cleanup()

    def test_ten_fixtures_filters_and_private_jsonl(self):
        run_id = traces.simulate_ten(self.folder)
        rows = traces.recent(self.folder)['trazas']
        self.assertEqual(len(rows), 10)
        self.assertEqual(sum(row['resultado'] == 'exito' for row in rows), 5)
        self.assertEqual(len(traces.recent(self.folder, solo_errores=True)['trazas']), 5)
        self.assertEqual(len(traces.recent(self.folder, app='x')['trazas']), 5)
        self.assertEqual(traces.recent(self.folder, simulado=False)['trazas'], [])
        self.assertTrue(all(row['run_id'] == run_id and row['simulado'] for row in rows))
        self.assertEqual(len(next(self.folder.glob('trazas_*.jsonl')).read_text().splitlines()), 10)

    def test_concurrent_writers_and_partial_line(self):
        def write(index):
            traces.record('SIM-'+str(index), 'x', 'scroll', 'exito', folder=self.folder)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(write, range(120)))
        result = traces.recent(self.folder)
        self.assertEqual(len(result['trazas']), 100)
        path = next(self.folder.glob('trazas_*.jsonl'))
        self.assertEqual(len({json.loads(line)['event_id'] for line in path.read_text().splitlines()}), 120)
        with path.open('ab') as stream:
            stream.write(b'{partial')
        self.assertEqual(traces.recent(self.folder)['invalidas'], 1)

    def test_vision_schema_fail_closed_and_safe_raw(self):
        raw = json.dumps(dict(es_feed=True, es_perfil_objetivo=False, hay_bloqueo=False, confianza=.95))
        self.assertTrue(traces.inspect_vision(raw, 'x', serial='SIM'))
        self.assertEqual(traces.recent(self.folder)['trazas'][0]['vision_raw'], raw)
        self.assertFalse(traces.inspect_vision(raw.replace('0.95', '0.5'), 'x', serial='SIM'))
        for bad in ['PASS', '{"token":"private-test-token"}', raw.replace('0.95', 'NaN'), raw.replace('0.95', 'true')]:
            with self.assertRaises(ValueError):
                traces.inspect_vision(bad, 'tiktok', serial='SIM')
        text = next(self.folder.glob('trazas_*.jsonl')).read_text()
        self.assertNotIn('private-test-token', text)
        self.assertTrue(any(row.get('vision_invalida') for row in traces.recent(self.folder)['trazas']))

    def test_wrapper_records_duration_error_type_and_no_false_confirmation(self):
        @traces.step('tiktok', 'like')
        def action(port, serial):
            raise RuntimeError('secret-must-not-be-logged')
        with self.assertRaises(RuntimeError):
            action('SIM', 'SIM-ONE')
        event = traces.recent(self.folder)['trazas'][0]
        self.assertEqual(event['resultado'], 'fallo')
        self.assertEqual(event['detalle'], 'RuntimeError')
        self.assertEqual(event['serial'], 'SIM-ONE')
        self.assertEqual(event['evidencia'], 'sin_confirmar')
        self.assertGreaterEqual(event['tiempo_ms'], 0)

    def test_consumption_is_explicit_simulation_and_never_social(self):
        result = buscar_y_consumir('SIM', 'SIM', 'Cocina', app='tiktok', folder=self.folder)
        self.assertTrue(result['simulado'])
        events = traces.recent(self.folder)['trazas']
        self.assertEqual(len(events), 8)
        self.assertTrue(all(row['simulado'] for row in events))
        self.assertFalse({'like', 'comentario', 'retweet'} & {row['accion'] for row in events})
        with self.assertRaises(ValueError):
            buscar_y_consumir('SIM', 'SIM', 'Cocina', app='x', simulado=False)

    def test_api_reads_only_selected_directory(self):
        if os.environ.get('TRACE_BACKEND_WORKER') != '1':
            if not Path(r'C:\dev\Framwork\framework\core\device_map.py').exists():
                self.skipTest('Backend integration requires deployed panel')
            child = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                'StepTraceTests.test_api_reads_only_selected_directory'],
                env={**os.environ, 'TRACE_BACKEND_WORKER': '1'}, capture_output=True, text=True, timeout=20)
            self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
            return
        from fastapi.testclient import TestClient
        import ui.lab_api as api
        with patch.object(api, 'RUTA_TRAZAS', self.folder):
            traces.simulate_ten(self.folder)
            client = TestClient(api.create_app(root=self.folder), base_url='http://localhost')
            self.assertEqual(len(client.get('/api/trazas').json()['trazas']), 10)
            self.assertEqual(len(client.get('/api/trazas?solo_errores=true').json()['trazas']), 5)
            self.assertEqual(client.get('/api/trazas?app=bad').status_code, 422)
            self.assertEqual(client.post('/api/actions/consumo-qa', json={'app':'x','palabra_clave':'Cocina'}).status_code, 200)
            self.assertEqual(client.post('/api/actions/consumo-qa', json={'app':'x','palabra_clave':'   '}).status_code, 422)
            self.assertEqual(client.post('/api/actions/consumo-qa', json={'app':'x','palabra_clave':'x','simulado':False}).status_code, 422)


if __name__ == '__main__':
    unittest.main()
