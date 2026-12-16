import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core.device_metadata import MetadataStore
from scripts.inventory_device_accounts import inventory_one


class AccountInventoryTests(unittest.TestCase):
    def test_phone_census_does_not_count_profile_only_as_success(self):
        serial,salt='QA_SERIAL','fake-salt'
        ref=hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        with tempfile.TemporaryDirectory() as folder, patch('scripts.inventory_device_accounts.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=serial)), patch('scripts.inventory_device_accounts.AndroidMetadataReader') as reader:
            reader.return_value.collect.return_value={'status':'partial','facts':None,
                'parts':{'account_phone':{'status':'unverified','state':'unverified'}},
                'accounts':[{'app':'x','identifier':'@qa','state':'profile_observed','source':'visible_own_profile_v1'}]}
            result=inventory_one({'ref':ref,'adb':'192.0.2.1:5555','port':5037},['x'],'adb',salt,MetadataStore(folder),True)
            self.assertNotEqual(result[0]['outcome'],'verified')
            self.assertTrue(reader.return_value.collect.call_args.kwargs['read_phone'])
            self.assertFalse(reader.return_value.collect.call_args.kwargs['screen'])

    def test_each_app_persists_and_does_not_confuse_pending_with_verified(self):
        serial, salt = 'QA_SERIAL', 'fake-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        with tempfile.TemporaryDirectory() as folder, patch('scripts.inventory_device_accounts.subprocess.run',
                return_value=SimpleNamespace(returncode=0, stdout=serial)), patch('scripts.inventory_device_accounts.AndroidMetadataReader') as reader:
            store = MetadataStore(folder)
            reader.return_value.collect.side_effect = [
                {'status': 'read', 'facts': {}, 'parts': {'profile_navigation': {'status': 'unverified', 'reason': 'login_required'}}, 'accounts': []},
                {'status': 'read', 'facts': {}, 'parts': {'x': {'status': 'read'}}, 'accounts': [
                    {'app': 'x', 'identifier': '@qa_user', 'state': 'profile_observed', 'source': 'visible_own_profile_v1'}]}]
            result = inventory_one({'ref': ref, 'adb': '192.168.1.9:5555', 'port': 5037}, ['tiktok', 'x'], 'adb', salt, store)
            self.assertEqual([r['outcome'] for r in result], ['pending', 'verified'])
            self.assertEqual(len(store.read(ref)['runs']), 2)
            self.assertEqual(reader.return_value.collect.call_args.kwargs['open_app'], 'x')

    def test_identity_mismatch_records_failed_attempt_without_account_data(self):
        with tempfile.TemporaryDirectory() as folder, patch('scripts.inventory_device_accounts.subprocess.run',
                return_value=SimpleNamespace(returncode=0, stdout='OTHER_SERIAL')), patch('scripts.inventory_device_accounts.AndroidMetadataReader') as reader:
            store = MetadataStore(folder)
            result = inventory_one({'ref': 'a'*16, 'adb': '192.168.1.9:5555', 'port': 5037}, ['x'], 'adb', 'fake-salt', store)
            self.assertEqual(result[0]['outcome'], 'failed')
            self.assertEqual(store.read('a'*16)['runs'][0]['status'], 'failed')
            self.assertFalse(store.read('a'*16)['accounts'])
            reader.assert_not_called()
