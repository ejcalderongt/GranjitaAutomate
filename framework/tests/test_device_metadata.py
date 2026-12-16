import hashlib
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from core.device_metadata import MetadataStore
from core.device_metadata_reader import AndroidMetadataReader, google_accounts, visible_profile


class MetadataTests(unittest.TestCase):
    def test_hidden_zero_size_posts_tab_does_not_discard_visible_owner_header(self):
        p='com.twitter.android'
        xml='<hierarchy><node package="'+p+'" text="Posts" bounds="[0,0][0,0]"/><node package="'+p+'" text="@qa_owner" bounds="[32,692][364,743]"/><node package="'+p+'" clickable="true"><node package="'+p+'" text="Editar perfil"/></node></hierarchy>'
        self.assertEqual(visible_profile(xml,'x'),'@qa_owner')
        self.assertIsNone(visible_profile(xml.replace('Editar perfil','Follow'),'x'))

    def test_active_accounts_only_not_account_history(self):
        raw = '''User 0:
  Accounts: 2
    Account {name=qa@example.com, type=com.google}
    Account {name=service, type=other}
Account History:
    Account {name=old@example.com, type=com.google}
'''
        self.assertEqual(google_accounts(raw), ['qa@example.com'])
        self.assertEqual(google_accounts('Accounts: 0\n'), [])
        with self.assertRaises(ValueError):
            google_accounts('Permission Denial: service unavailable')

    def test_unknown_account_output_is_not_empty_success(self):
        for raw in ('unrecognized', 'Accounts: 1\n'):
            with self.assertRaises(ValueError):
                google_accounts(raw)

    def test_social_profile_requires_own_profile_not_feed_mentions(self):
        template = '<hierarchy><node package="{package}" text="@qa_user"/><node package="{package}" text="{label}" clickable="true"/>{selected}</hierarchy>'
        self.assertIsNone(visible_profile(template.format(package='com.twitter.android', label='Follow', selected=''), 'x'))
        self.assertEqual(visible_profile(template.format(package='com.twitter.android', label='Edit profile', selected=''), 'x'), '@qa_user')
        selected = '<node package="com.zhiliaoapp.musically" text="Perfil" selected="true"/>'
        self.assertIsNone(visible_profile(template.format(package='com.zhiliaoapp.musically', label='Editar perfil', selected=''), 'tiktok'))
        self.assertEqual(visible_profile(template.format(package='com.zhiliaoapp.musically', label='Editar perfil', selected=selected), 'tiktok'), '@qa_user')
        ambiguous = template.format(package='com.twitter.android', label='Edit profile', selected='<node package="com.twitter.android" text="@another"/>')
        self.assertIsNone(visible_profile(ambiguous, 'x'))

    def test_read_only_lookup_does_not_create_database_or_query_android(self):
        with tempfile.TemporaryDirectory() as folder:
            store = MetadataStore(folder)
            self.assertEqual(store.read()['accounts'], [])
            self.assertFalse(store.path.exists())

    def test_new_tiktok_own_profile_requires_selected_tab_and_both_owner_controls(self):
        package = 'com.zhiliaoapp.musically'
        template = '<hierarchy><node package="'+package+'" text="@qa_user"/><node package="'+package+'" text="Perfil" selected="true"/><node package="'+package+'" content-desc="Men\u00fa del perfil" clickable="true"/>{extra}</hierarchy>'
        self.assertIsNone(visible_profile(template.format(extra=''), 'tiktok'))
        creation = '<node package="'+package+'" content-desc="Crear una Story" clickable="true"/>'
        self.assertEqual(visible_profile(template.format(extra=creation), 'tiktok'), '@qa_user')
        self.assertIsNone(visible_profile(template.format(extra=creation).replace('selected="true"', 'selected="false"'), 'tiktok'))

    def test_x_repost_handles_do_not_replace_owner_header(self):
        p = 'com.twitter.android'
        xml = '<hierarchy><node package="'+p+'" text="Edit profile" clickable="true"/><node package="'+p+'" text="@qa_owner" bounds="[0,100][100,150]"/><node package="'+p+'" text="Posts" bounds="[0,500][100,550]"/><node package="'+p+'" text="@other_user" bounds="[0,700][100,750]"/></hierarchy>'
        self.assertEqual(visible_profile(xml, 'x'), '@qa_owner')
        ambiguous = xml.replace('</hierarchy>', '<node package="'+p+'" text="@bio_mention" bounds="[0,200][100,250]"/></hierarchy>')
        self.assertIsNone(visible_profile(ambiguous, 'x'))
        self.assertIsNone(visible_profile(xml.replace('Edit profile', 'Follow'), 'x'))

    def test_failed_refresh_preserves_last_known_accounts_and_no_email_inference(self):
        with tempfile.TemporaryDirectory() as folder:
            store = MetadataStore(folder)
            ref = 'a'*16
            result = {'status': 'read', 'parts': {'google': {'status': 'read'}},
                      'facts': {'model': 'QA'}, 'accounts': [
                          {'app': 'google', 'identifier': 'qa@example.com', 'state': 'device_account', 'source': 'android_account_manager'},
                          {'app': 'x', 'identifier': '@qa_user', 'state': 'profile_observed', 'source': 'visible_own_profile_v1'}]}
            store.save(ref, result)
            before = store.read(ref)
            store.save(ref, {'status': 'partial', 'parts': {'google': {'status': 'failed'}}, 'facts': None, 'accounts': []})
            after = store.read(ref)
            self.assertEqual(before['accounts'], after['accounts'])
            self.assertEqual(len(after['runs']), 2)
            self.assertTrue(all(a['linked_email'] is None for a in after['accounts']))
            self.assertEqual(next(a for a in after['accounts'] if a['app'] == 'x')['profile_url'], 'https://x.com/qa_user')
            store.save(ref, {'status': 'read', 'parts': {'google': {'status': 'read'}}, 'facts': {}, 'accounts': []})
            self.assertEqual(next(a for a in store.read(ref)['accounts'] if a['app'] == 'google')['present'], 0)

    def test_reader_fixed_commands_identity_guard_and_no_raw_secret_storage(self):
        serial, salt = 'QA_SERIAL', 'fake-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        def runner(args, **kwargs):
            command = args[-1]
            output = {'getprop ro.serialno': serial,
                      'dumpsys account': 'Accounts: 1\n Account {name=qa@example.com, type=com.google}\nsecret_auth_token=must-not-persist',
                      'getprop': '[ro.product.model]: [QA]\n[secret.property]: [must-not-persist]'}[command]
            return SimpleNamespace(returncode=0, stdout=output)
        reader = AndroidMetadataReader('adb', salt, runner=runner)
        result = reader.collect(ref=ref, serial=serial, transport='192.168.1.9:5555')
        self.assertEqual(result['parts']['google']['count'], 1)
        self.assertNotIn('must-not-persist', str(result))
        with self.assertRaises(ValueError):
            reader.collect(ref='b'*16, serial=serial, transport='192.168.1.9:5555')

    def test_api_get_never_uses_reader_and_post_requires_action_header(self):
        from fastapi.testclient import TestClient
        from ui.lab_api import create_app
        with tempfile.TemporaryDirectory() as folder, patch('ui.lab_api.AndroidMetadataReader') as reader:
            client = TestClient(create_app(root=Path(folder)), base_url='http://127.0.0.1')
            self.assertEqual(client.get('/api/device-metadata').json()['accounts'], [])
            self.assertEqual(client.post('/api/device-metadata/'+'a'*16+'/read', json={}).status_code, 403)
            self.assertEqual(client.get('/api/device-metadata?ref=bad').status_code, 422)
            reader.assert_not_called()

    def test_explicit_read_is_persisted_and_failure_keeps_previous_values(self):
        from datetime import datetime, timezone
        from threading import Lock
        from fastapi.testclient import TestClient
        from ui.lab_api import create_app
        import json
        serial, salt = 'QA_SERIAL', 'fake-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        monitor = SimpleNamespace(lock=Lock(), error=None, checked=datetime.now(timezone.utc).isoformat(),
            known={serial: {'transporte': '192.168.1.9:5555', 'adb_port': 5037}},
            rows={ref: {'association': 'ASOCIADA', 'connection': 'CONECTADA'}})
        with tempfile.TemporaryDirectory() as folder, patch.dict('os.environ', {'PANDA_DEVICE_SALT': salt}), \
                patch('ui.lab_api.AndroidMetadataReader') as reader:
            root = Path(folder)
            (root/'config').mkdir()
            (root/'config/native_dependencies.local.json').write_text(json.dumps({'adb_path': 'fake-adb'}))
            result = {'status': 'read', 'parts': {'google': {'status': 'read'}}, 'facts': {},
                      'accounts': [{'app': 'google', 'identifier': 'qa@example.com', 'state': 'device_account', 'source': 'android_account_manager'}]}
            reader.return_value.collect.return_value = result
            client = TestClient(create_app(root=root, device_health=monitor), base_url='http://127.0.0.1')
            headers = {'X-Lab-Action': 'device-metadata'}
            first = client.post('/api/device-metadata/'+ref+'/read', headers=headers, json={})
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()['accounts'][0]['identifier'], 'qa@example.com')
            self.assertEqual(first.headers['cache-control'], 'no-store')
            # A verified current ADB route is enough for metadata even if Panda
            # omits the plate. Historical transport alone is never enough.
            monitor.rows[ref] = {'association': 'PLACA_AUSENTE', 'connection': 'RECONECTANDO', 'metadata_readable': True}
            monitor.metadata_routes = {ref: {'transporte': '192.168.1.10:5555', 'adb_port': 5038}}
            result['screen'] = {'text': 'QA @example', 'app': 'x', 'engine': 'windows_ocr', 'candidates': [], 'state': 'unverified'}
            fallback = client.post('/api/device-metadata/'+ref+'/read', headers=headers, json={'extract_screen_text': True})
            self.assertEqual(fallback.status_code, 200)
            self.assertEqual(reader.return_value.collect.call_args.kwargs['transport'], '192.168.1.10:5555')
            self.assertTrue(reader.return_value.collect.call_args.kwargs['screen'])
            self.assertEqual(fallback.json()['screens'][0]['observation']['text'], 'QA @example')
            monitor.metadata_routes = {}
            self.assertEqual(client.post('/api/device-metadata/'+ref+'/read', headers=headers, json={}).status_code, 409)
            monitor.metadata_routes = {ref: {'transporte': '192.168.1.10:5555', 'adb_port': 5038}}
            monitor.checked = '2000-01-01T00:00:00+00:00'
            self.assertEqual(client.post('/api/device-metadata/'+ref+'/read', headers=headers, json={}).status_code, 409)
            monitor.checked = datetime.now(timezone.utc).isoformat()
            reader.return_value.collect.side_effect = ValueError('secret-exception-not-for-output')
            failure = client.post('/api/device-metadata/'+ref+'/read', headers=headers, json={})
            self.assertEqual(failure.status_code, 503)
            self.assertNotIn('secret-exception', failure.text)
            saved = client.get('/api/device-metadata?ref='+ref).json()
            self.assertEqual(saved['accounts'], fallback.json()['accounts'])
            self.assertEqual(saved['runs'][0]['status'], 'failed')
            self.assertEqual(reader.return_value.collect.call_count, 3)
