import hashlib
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core.device_metadata_reader import AndroidMetadataReader
from core.profile_navigation import profile_target, screen_gate, ocr_profile_target


class ProfileNavigationTests(unittest.TestCase):
    def test_terms_gate_blocks_ocr_and_xml_navigation(self):
        observed = {'text': 'Actualizaciones de los t\u00e9rminos Aceptar Perfil', 'image_width': 1000, 'image_height': 2000,
            'words': [{'text': 'Perfil', 'x': 850, 'y': 1900, 'width': 60, 'height': 30}]}
        self.assertEqual(screen_gate(observed['text']), 'terms_review_required')
        self.assertIsNone(ocr_profile_target(observed))
        xml = '<hierarchy><node package="com.zhiliaoapp.musically" text="T\u00e9rminos del servicio"/><node package="com.zhiliaoapp.musically" text="Perfil" clickable="true" bounds="[850,1900][950,1950]"/></hierarchy>'
        self.assertIsNone(profile_target(xml, 'tiktok'))
        self.assertEqual(screen_gate('Iniciar sesi\u00f3n en cuenta existente'), 'login_required')
        self.assertEqual(screen_gate('\u00bfProporcionar acceso a TikTok a la lista de tus amigos?'), 'permission_decision_required')

    def test_ocr_profile_requires_unique_bottom_navigation_label(self):
        word = {'text': 'Perfil', 'x': 850, 'y': 1900, 'width': 60, 'height': 30}
        observed = {'text': 'Perfil', 'image_width': 1000, 'image_height': 2000, 'words': [word]}
        self.assertEqual(ocr_profile_target(observed), (880, 1915))
        observed['words'] = [{**word, 'y': 500}]
        self.assertIsNone(ocr_profile_target(observed))
        observed['words'] = [word, {**word, 'x': 920}]
        self.assertIsNone(ocr_profile_target(observed))
    def node(self, label, x=0):
        return '<node package="com.twitter.android" text="'+label+'" clickable="true" bounds="['+str(x)+',0]['+str(x+100)+',100]"/>'

    def test_x_profile_only_after_opening_navigation_menu(self):
        xml = '<hierarchy>'+self.node('Perfil')+'</hierarchy>'
        self.assertIsNone(profile_target(xml, 'x'))
        self.assertEqual(profile_target(xml, 'x', menu_opened=True), (50, 50))

    def test_ambiguous_or_unrecognized_controls_are_not_tapped(self):
        xml = '<hierarchy>'+self.node('Show navigation drawer')+self.node('Show navigation drawer', 100)+'</hierarchy>'
        self.assertIsNone(profile_target(xml, 'x'))
        self.assertIsNone(profile_target('<hierarchy>'+self.node('Follow')+'</hierarchy>', 'x'))
        self.assertEqual(profile_target('<hierarchy>'+self.node('Mostrar panel de navegaci\u00f3n')+'</hierarchy>', 'x'), (50, 50))

    def test_cached_route_is_unavailable_until_fresh_inventory(self):
        import json
        from pathlib import Path
        import tempfile
        from core.device_health import DeviceHealth
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'runs').mkdir()
            (root/'runs/device_health.json').write_text(json.dumps({'devices': [{'id': 'a'*16, 'metadata_readable': True}]}))
            health = DeviceHealth(root)
            self.assertFalse(health.snapshot()['devices'][0]['metadata_readable'])
            self.assertFalse(health.metadata_routes)
            self.assertIsNone(health.checked)

    def test_missing_app_never_navigates_another_foreground_app(self):
        serial, salt = 'QA_SERIAL', 'qa-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        commands = []
        def runner(args, **kwargs):
            cmd = args[-1]
            commands.append(cmd)
            output = serial if cmd == 'getprop ro.serialno' else 'Accounts: 0' if cmd == 'dumpsys account' else '[ro.product.model]: [QA]' if cmd == 'getprop' else 'No activity found'
            return SimpleNamespace(returncode=0, stdout=output)
        result = AndroidMetadataReader('adb', salt, runner).collect(ref=ref, serial=serial,
            transport='192.168.1.9:5555', open_app='x', navigate_profile=True, screen=True)
        self.assertEqual(result['parts']['app_launch']['reason'], 'app_not_installed')
        self.assertFalse(any(c.startswith(('input ', 'am start', 'uiautomator')) for c in commands))
        self.assertNotIn('screen', result)

    def test_launch_accepts_only_resolved_component_of_requested_package(self):
        serial, salt = 'QA_SERIAL', 'qa-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        commands = []
        def runner(args, **kwargs):
            cmd = args[-1]
            commands.append(cmd)
            output = serial if cmd == 'getprop ro.serialno' else 'Accounts: 0' if cmd == 'dumpsys account' else '[ro.product.model]: [QA]' if cmd == 'getprop' else 'other.package/.Home'
            return SimpleNamespace(returncode=0, stdout=output)
        result = AndroidMetadataReader('adb', salt, runner).collect(ref=ref, serial=serial,
            transport='192.168.1.9:5555', open_app='x')
        self.assertEqual(result['parts']['app_launch']['reason'], 'app_not_installed')
        self.assertFalse(any(c.startswith('am start') for c in commands))

    def test_bounded_navigation_then_capture_and_structured_account(self):
        serial, salt = 'QA_SERIAL', 'qa-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        screens = iter(['<hierarchy>'+self.node('Reclamar oferta de tiempo limitado')+'</hierarchy>',
                        '<hierarchy>'+self.node('Show navigation drawer')+'</hierarchy>',
                        '<hierarchy>'+self.node('Perfil')+'</hierarchy>',
                        '<hierarchy>'+self.node('Edit profile')+self.node('@qa_user')+'</hierarchy>',
                        '<hierarchy>'+self.node('Edit profile')+self.node('@qa_user')+'</hierarchy>'])
        commands = []
        def runner(args, **kwargs):
            command = args[-1]
            commands.append(command)
            if args[-3:] == ['exec-out', 'screencap', '-p']:
                return SimpleNamespace(returncode=0, stdout=b'fake-png')
            if command.startswith('input '):
                return SimpleNamespace(returncode=0, stdout='')
            if command.startswith(('uiautomator dump ', 'rm -f ')):
                return SimpleNamespace(returncode=0, stdout='')
            if command.startswith('cmd package resolve-activity '):
                return SimpleNamespace(returncode=0, stdout='com.twitter.android/.Home')
            if command.startswith('am start '):
                return SimpleNamespace(returncode=0, stdout='')
            values = {'getprop ro.serialno': serial, 'getprop': '[ro.product.model]: [QA]',
                      'dumpsys account': 'Accounts: 0',
                      'dumpsys activity activities': 'mResumedActivity: a com.twitter.android/Home'}
            output = '<?xml version="1.0"?>'+next(screens) if command.startswith('cat /data/local/tmp/agx_metadata_') else values[command]
            return SimpleNamespace(returncode=0, stdout=output)
        with patch('core.screen_text.local_ocr', return_value={'text': '@qa_user', 'language': 'es-MX'}), patch('core.device_metadata_reader.time.sleep'):
            result = AndroidMetadataReader('adb', salt, runner).collect(ref=ref, serial=serial,
                transport='192.168.1.9:5555', navigate_profile=True, visible=True, screen=True, open_app='x')
        self.assertEqual(sum(c.startswith('input tap ') for c in commands), 2)
        self.assertEqual(result['parts']['profile_navigation']['status'], 'read')
        self.assertEqual(result['accounts'][0]['identifier'], '@qa_user')
        self.assertEqual(result['screen']['text'], '@qa_user')
        self.assertIn('am start -W -n com.twitter.android/.Home', commands)
        self.assertEqual(commands.count('input keyevent KEYCODE_BACK'), 1)
        self.assertEqual(sum(c.startswith('rm -f /data/local/tmp/agx_metadata_') for c in commands), 5)
