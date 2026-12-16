import unittest
import hashlib
from types import SimpleNamespace
from unittest.mock import Mock
from scripts.reset_sfa_profiles import reset_one, profile_artifact


class ResetSfaTests(unittest.TestCase):
    def test_missing_client_is_installed_without_retaining_a_profile(self):
        serial, salt = 'QA_SERIAL', 'fake-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        commands = []
        def runner(args, **kwargs):
            commands.append(args)
            cmd = args[-1]
            if cmd == 'getprop ro.serialno': text = serial
            elif cmd == 'settings get secure always_on_vpn_app': text = 'null'
            elif cmd == 'pm path io.nekohasekai.sfa': text = 'package:/data/app/base.apk'
            elif cmd == 'pm clear io.nekohasekai.sfa' or 'install' in args: text = 'Success'
            else: text = ''
            return SimpleNamespace(returncode=0, stdout=text)
        result = reset_one({'ref': ref, 'adb': '192.168.1.9:5555', 'port': 5037}, 'b'*16, 'adb', salt, 'qa.apk', runner)
        self.assertEqual(result['status'], 'cleared')
        self.assertTrue(result['client_installed_now'])
        self.assertTrue(result['client_installed'])
        self.assertFalse(any('uninstall' in args for args in commands))

    def test_wrong_identity_never_mutates_device(self):
        runner = Mock(return_value=SimpleNamespace(returncode=0, stdout='OTHER_SERIAL'))
        result = reset_one({'ref': 'a'*16, 'adb': '192.168.1.9:5555', 'port': 5037}, 'b'*16, 'adb', 'fake-salt', 'qa.apk', runner)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(runner.call_count, 1)
        self.assertEqual(runner.call_args.args[0][-1], 'getprop ro.serialno')
    def test_protected_device_receives_no_command(self):
        runner = Mock()
        result = reset_one({'ref': 'a'*16}, 'a'*16, 'adb', 'fake', 'fake.apk', runner)
        self.assertEqual(result['status'], 'preserved')
        runner.assert_not_called()

    def test_cleanup_namespace_excludes_other_files(self):
        self.assertTrue(profile_artifact('/sdcard/Download/AGX-ES.json'))
        self.assertTrue(profile_artifact('/data/local/tmp/agx-profile/config.json'))
        for path in ('/sdcard/Download/account.json', '/data/local/tmp/other.json',
                     '/data/local/tmp/agx/../../other.json', '/sdcard/Download/AGX-ES.json;reboot'):
            self.assertFalse(profile_artifact(path))
