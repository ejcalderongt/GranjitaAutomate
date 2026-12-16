import hashlib
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core.device_metadata import MetadataStore
from core.device_metadata_reader import AndroidMetadataReader
from core.screen_text import candidates, local_ocr


class ScreenTextTests(unittest.TestCase):
    def collect(self, foregrounds):
        serial, salt = 'QA_SERIAL', 'qa-salt'
        ref = hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        observed = iter(foregrounds)
        def runner(args, **kwargs):
            if args[-3:] == ['exec-out', 'screencap', '-p']:
                return SimpleNamespace(returncode=0, stdout=b'fake-png')
            output = {'getprop ro.serialno': serial, 'dumpsys account': 'Accounts: 0',
                      'getprop': '[ro.product.model]: [QA]'}
            if args[-1] == 'dumpsys activity activities':
                return SimpleNamespace(returncode=0, stdout='mResumedActivity: a '+next(observed)+'/Profile')
            return SimpleNamespace(returncode=0, stdout=output[args[-1]])
        with patch('core.screen_text.local_ocr', return_value={'text': 'Hello @qa_user qa@example.com', 'language': 'es-MX'}) as ocr:
            result = AndroidMetadataReader('adb', salt, runner).collect(ref=ref, serial=serial,
                transport='192.168.1.9:5555', screen=True)
        return ref, result, ocr.call_count

    def test_ocr_candidates_never_become_confirmed_accounts(self):
        ref, result, calls = self.collect(['com.twitter.android']*2)
        self.assertEqual(calls, 1)
        self.assertEqual(result['accounts'], [])
        self.assertEqual(result['screen']['state'], 'unverified')
        self.assertIsNone(result['screen']['confidence'])
        self.assertEqual(result['screen']['candidates'], candidates(result['screen']['text'], 'x'))
        with tempfile.TemporaryDirectory() as folder:
            store = MetadataStore(folder)
            store.save(ref, result)
            stored = store.read(ref)
            self.assertEqual(stored['screens'][0]['observation']['text'], result['screen']['text'])
            self.assertFalse(stored['accounts'])
            self.assertEqual([p.suffix for p in Path(folder).rglob('*') if p.is_file()], ['.sqlite'])

    def test_foreground_switch_discards_text(self):
        _, result, _ = self.collect(['com.twitter.android', 'com.google.android.gm'])
        self.assertNotIn('screen', result)
        self.assertEqual(result['parts']['screen_text']['status'], 'failed')

    def test_unsupported_app_is_not_captured(self):
        _, result, calls = self.collect(['com.android.settings'])
        self.assertEqual(calls, 0)
        self.assertNotIn('screen', result)
        self.assertEqual(result['parts']['screen_text']['reason'], 'open_supported_app')

    def test_schema_one_migrates_with_backup_and_preserves_old_records(self):
        with tempfile.TemporaryDirectory() as folder:
            store = MetadataStore(folder)
            result = {'status': 'read', 'parts': {}, 'accounts': [], 'facts': {'model': 'QA'}}
            store.save('a'*16, result)
            with closing(sqlite3.connect(store.path)) as db, db:
                db.execute('DROP TABLE metadata_screens')
                db.execute('PRAGMA user_version=1')
            self.assertEqual(store.read('a'*16)['screens'], [])
            store.save('a'*16, result)
            self.assertEqual(len(store.read('a'*16)['runs']), 2)
            self.assertTrue(list(store.path.parent.glob('*.before-v2-*.bak')))

    def test_bad_image_rejected_before_external_process(self):
        with patch('core.screen_text.subprocess.run') as run:
            with self.assertRaises(Exception):
                local_ocr(b'not-a-png')
            run.assert_not_called()

    def test_email_domain_is_not_a_social_handle(self):
        found = candidates('qa@example.com @qa_user @other_user', 'x')
        self.assertEqual([c['value'] for c in found if c['kind'] == 'handle'], ['@other_user', '@qa_user'])
