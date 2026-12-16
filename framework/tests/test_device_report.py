from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.device_report import build_report, saved_data, workbook_tables
from core.device_metadata import MetadataStore

STAMP='2026-12-16T12:00:00+00:00'


def account(ref, app, identifier, stamp=STAMP, **extra):
    return dict(device_ref=ref, app=app, identifier=identifier, present=1, first_seen=stamp,
        last_seen=stamp, source='android_account_manager' if app=='google' else 'visible_own_profile_v1',
        state='observed', profile_url=None, linked_email=None, link_state='unverified', **extra)


class DeviceReportTests(unittest.TestCase):
    def test_presentation_hides_technical_digests_and_keeps_phone_missing_explicit(self):
        from core.device_report import PHONE_UNREAD
        ref='a'*16
        data={'accounts':[account(ref,'x','@qa')],'facts':[{'device_ref':ref,'observed_at':STAMP,
            'facts':{'ro.build.fingerprint':'private-build-sentinel','observed_config_sha256':'f'*64,'ro.product.model':'QA'}}],'runs':[]}
        report=build_report(data,[],STAMP)
        tables=dict(workbook_tables(report))
        self.assertNotIn('private-build-sentinel',str(tables))
        self.assertNotIn('f'*64,str(tables))
        self.assertIn(PHONE_UNREAD,str(tables))
        self.assertEqual(report['devices'][0]['facts']['ro.build.fingerprint'],'private-build-sentinel')
        self.assertIn('Telefono TikTok',tables['Inventario'][0])
        self.assertIn('Telefono X',tables['Inventario'][0])

    def test_shared_google_is_co_presence_not_verified_registration(self):
        data={'accounts':[account('a'*16,'google','Shared@example.com'),account('b'*16,'google','shared@example.com'),
            account('a'*16,'tiktok','@one'),account('b'*16,'tiktok','@two')], 'facts':[], 'runs':[]}
        report=build_report(data,[{'id':'c'*16,'tile':'03','alias':'Unread'}],STAMP)
        self.assertEqual(report['summary']['devices'],3)
        self.assertEqual(report['summary']['unread'],1)
        group=report['findings'][0]
        self.assertEqual(group['kind'],'email_shared')
        self.assertEqual(group['level'],'observed_presence')
        self.assertIn('registro no esta verificado',group['explanation'])
        self.assertFalse(any(f['level']=='verified_link' for f in report['findings']))
        self.assertIsNone(next(d for d in report['devices'] if d['ref']=='a'*16)['social']['tiktok'][0]['linked_email'])

    def test_old_social_profile_and_absent_google_do_not_create_current_crosses(self):
        absent=account('b'*16,'google','same@example.com');absent['present']=0
        data={'accounts':[account('a'*16,'google','same@example.com'),absent,
            account('a'*16,'x','@same','2026-12-01T00:00:00+00:00'),account('a'*16,'x','@new'),account('b'*16,'x','@same')], 'facts':[], 'runs':[]}
        report=build_report(data,[],STAMP)
        self.assertFalse(report['findings'])
        self.assertEqual(len(report['account_history']),3)
        self.assertEqual(sum(not a['latest_observation'] for a in report['account_history']),1)

    def test_profile_scope_and_technical_similarity_are_distinct(self):
        data={'accounts':[account('a'*16,'x','@Same'),account('b'*16,'x','@same'),account('c'*16,'tiktok','@same')],
            'facts':[{'device_ref':r,'observed_at':STAMP,'facts':{'observed_config_sha256':'f'*64,'secret_serial':'omit'}} for r in ('a'*16,'b'*16)],'runs':[]}
        report=build_report(data,[],STAMP)
        self.assertEqual([len(f['refs']) for f in report['findings']],[2,2])
        self.assertEqual(report['summary']['attention_devices'],2)
        self.assertNotIn('secret_serial',str(report))
        self.assertEqual(report['findings'][1]['level'],'technical_similarity')

    def test_verified_email_can_link_two_apps_on_one_plate(self):
        accounts=[account('a'*16,'x','@one'),account('a'*16,'tiktok','@two')]
        for a in accounts:a.update(linked_email='verified@example.com',link_state='verified')
        report=build_report({'accounts':accounts,'facts':[],'runs':[]},[],STAMP)
        self.assertEqual(report['findings'][0]['level'],'verified_link')

    def test_missing_db_never_creates_one_and_tables_include_unread(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'missing.sqlite'
            data=saved_data(path)
            report=build_report(data,[{'id':'a'*16,'tile':'01','alias':'Unread'}],STAMP)
            self.assertFalse(path.exists())
            self.assertEqual(len(workbook_tables(report)[0][1]),2)
            self.assertEqual(report['summary']['unread'],1)

    def test_api_report_and_exports_use_frozen_sql_snapshot_without_android(self):
        from fastapi.testclient import TestClient
        from ui.lab_api import create_app
        with tempfile.TemporaryDirectory() as folder, patch('ui.lab_api.AndroidMetadataReader') as reader, patch('ui.lab_api.export_report',return_value=b'%PDF-qa') as exporter:
            root=Path(folder)
            store=MetadataStore(root)
            fixture={'status':'read','facts':{'ro.product.model':'QA'},'parts':{'google':{'status':'read'}},
                'accounts':[{'app':'google','identifier':'qa@example.com','source':'android_account_manager','state':'device_account'}]}
            store.save('a'*16,fixture)
            client=TestClient(create_app(root=root),base_url='http://127.0.0.1')
            response=client.get('/api/device-report')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers['cache-control'],'no-store')
            snapshot=response.json()
            fixture['accounts'][0]['identifier']='later@example.com';store.save('a'*16,fixture)
            download=client.get('/api/device-report/'+snapshot['snapshot_id']+'/pdf')
            self.assertEqual(download.status_code,200)
            self.assertTrue(download.headers['content-disposition'].startswith('attachment'))
            self.assertEqual(exporter.call_args.args[1]['devices'][0]['google'][0]['identifier'],'qa@example.com')
            self.assertEqual(client.get('/api/device-report/'+'0'*32+'/pdf').status_code,410)
            self.assertEqual(client.get('/api/device-report/'+snapshot['snapshot_id']+'/exe').status_code,404)
            reader.assert_not_called()
