import base64
import csv
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from core.interaction_capture import VISION_AUDIT_PROMPT, audit_attempt, vision_metadata
from core.interaction_history import begin, finish
from core.operator_audit import ZONE, record
from core.step_traces import record as record_trace
from ui import lab_api


PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+kMioAAAAASUVORK5CYII=')


def seed(root, actions=None):
    logs = root / 'logs'
    if actions is None:
        actions = [('tiktok', 'like'), ('tiktok', 'comment'), ('x', 'like'), ('x', 'comment'), ('x', 'retweet')]
    for index, (app, action) in enumerate(actions):
        with audit_attempt(app, 'SIM-' + str(index + 1), action, lambda: PNG,
                           comment='=synthetic' if action == 'comment' else None,
                           context={'author': '@demo', 'description': 'Publicacion de ejemplo'},
                           db_path=root / 'data/operator_audit.sqlite', logs=logs, simulated=True):
            pass
    return logs


class InteractionEvidenceTests(unittest.TestCase):
    def test_five_attempts_jsonl_api_screenshot_and_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch('core.interaction_capture.vision_metadata') as vision:
                logs = seed(root)
                vision.assert_not_called()
            journal = [json.loads(line) for line in (logs / 'interacciones_auditoria.jsonl').read_text().splitlines()]
            self.assertEqual([item['app'] for item in journal], ['tiktok', 'tiktok', 'x', 'x', 'x'])
            self.assertTrue(all((logs / item['url_evidencia']).is_file() for item in journal))
            day = datetime.now(ZONE).date().isoformat()
            with patch.object(lab_api, 'RUTA_AUDITORIA', logs), TestClient(lab_api.create_app(root), base_url='http://localhost') as client:
                results = client.get('/api/interacciones', params=dict(since=day, until=day, app='x', action='retweet')).json()
                self.assertEqual(len(results['items']), 1)
                identifier = results['items'][0]['id']
                for phase in ('before', 'after'):
                    response = client.get(f'/api/interacciones/captura/{identifier}/{phase}')
                    self.assertEqual(response.headers['content-type'], 'image/png')
                    self.assertEqual(response.content, PNG)
                self.assertEqual(client.get('/api/interacciones/captura/' + 'a' * 32 + '/after').status_code, 404)
                self.assertEqual(client.get('/api/interacciones/captura/log.txt/before').status_code, 404)
                report = client.get('/api/interacciones/exportar', params={'dia': day})
                rows = list(csv.DictReader(io.StringIO(report.content.decode('utf-8-sig'))))
                self.assertEqual(len(rows), 5)
                self.assertTrue(all(row['Captura posterior'].startswith('http://localhost/api/interacciones/captura/') for row in rows))
                self.assertTrue(all((logs / row['Archivo posterior']).is_file() for row in rows))
                self.assertTrue(all(row['Texto intentado'] == "'=synthetic" for row in rows if row['Accion'] == 'comment'))
                self.assertIn('attachment', report.headers['Content-Disposition'])
                real = client.get('/api/interacciones/exportar', params={'dia': day, 'simulado': 'false'})
                self.assertEqual(list(csv.DictReader(io.StringIO(real.content.decode('utf-8-sig')))), [])
                simulated = client.get('/api/interacciones', params={'since': day, 'until': day, 'simulado': 'true'})
                self.assertEqual(len(simulated.json()['items']), 5)

    def test_vision_normalizes_invalid_or_unavailable_fields(self):
        client = Mock()
        message = SimpleNamespace(content='{"autor":"@demo","descripcion_video":null,"es_contenido_objetivo":null}')
        client.chat.completions.create.return_value.choices = [SimpleNamespace(finish_reason='stop', message=message)]
        self.assertEqual(vision_metadata(PNG, 'x', client=client),
                         dict(author='@demo', description=None, is_target=None, vision_context=True))
        request = client.chat.completions.create.call_args.kwargs
        self.assertEqual(request['messages'][1]['content'][0]['text'], VISION_AUDIT_PROMPT)
        message.content = '{"autor":"a mention @demo","descripcion_video":"  Visible  ","es_contenido_objetivo":true}'
        result = vision_metadata(PNG, 'tiktok', client=client)
        self.assertEqual(result['description'], 'Visible')
        self.assertIsNone(result['author'])
        self.assertIsNone(result['is_target'])

    def test_x_accepts_standard_field_and_legacy_name(self):
        for name in ('serial_especifico', 'serial'):
            for value in ('192.168.1.150:5555', 'DEMO-USB'):
                self.assertEqual(lab_api.LanzarXRequest.model_validate({name: value}).serial_especifico, value)

    def test_dashboard_aggregates_networks_and_excludes_simulation_and_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            logs = seed(root)
            db = root / 'data/operator_audit.sqlite'
            now = datetime.now(ZONE)
            today = now.date().isoformat()
            yesterday = (now - timedelta(days=1)).date().isoformat()
            attempt = begin(db, 'plate-one', 'tt-run', 'like', {})
            record(db, 'plate-one', 'like', 'input_finished_unconfirmed', run_id='tt-run')
            finish(db, attempt)
            finish(db, begin(db, 'plate-one', 'tt-run', 'comment', {}), failed=True)
            finish(db, begin(db, 'plate-two', 'x-run', 'retweet', {}, app='x'))
            finish(db, begin(db, 'plate-two', 'x-run', 'like', {}, app='x', timestamp=now - timedelta(days=1)))
            for app, simulated in [('x', False), ('x', True), ('tiktok', False)]:
                record_trace('test-plate', app, 'scroll', 'exito', simulado=simulated, folder=logs)
            with patch.object(lab_api, 'RUTA_TRAZAS', logs), TestClient(lab_api.create_app(root), base_url='http://localhost') as client:
                body = client.get('/api/resumen-operativo').json()
                self.assertEqual(body['executions'], {'tiktok': 'idle', 'x': 'idle'})
                self.assertEqual(len(body['activity']), 7)
                self.assertEqual(body['activity'][today]['tiktok'],
                                 dict(total=2, likes=1, comments=1, retweets=0, completed=1, failed=1, open=0, devices=1))
                self.assertEqual(body['activity'][today]['x']['retweets'], 1)
                self.assertEqual(body['activity'][yesterday]['x']['likes'], 1)
                self.assertEqual(body['scrolls'], {'tiktok': 1, 'x': 1})
                self.assertEqual(client.get('/api/resumen-operativo?days=1').status_code, 422)
                self.assertEqual(len(client.get('/api/resumen-operativo?days=14').json()['activity']), 14)
