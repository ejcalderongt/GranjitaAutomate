import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from core.account_phone import collect_phone, parse_phone, validate_observation, xml_items, select_target, SETTINGS
from core.device_metadata import MetadataStore
from core.device_report import build_report, saved_data, workbook_tables


def xml(*labels):
    return '<hierarchy>'+''.join('<node package="com.twitter.android" text="'+s+'" clickable="true" bounds="[0,100][300,200]"/>' for s in labels)+'</hierarchy>'


class PhoneTests(unittest.TestCase):
    def test_tiktok_bidi_wrapped_mask_and_accessibility_caption_keep_visible_digits(self):
        value='\u200e\u2068+502 ****0101\u2069'
        phone=parse_phone(['Datos de la cuenta','N\u00famero de tel\u00e9fono, '+value,'N\u00famero de tel\u00e9fono',value])
        self.assertEqual(phone,{'state':'masked','value':'+502 ****0101','normalized':None})

    def test_icon_and_caption_in_one_settings_row_are_not_ambiguous(self):
        raw='<hierarchy><node package="com.twitter.android" clickable="true" bounds="[0,100][1080,300]"><node package="com.twitter.android" content-desc="Settings" bounds="[20,120][100,200]"/><node package="com.twitter.android" text="Settings and privacy" bounds="[120,120][600,200]"/></node></hierarchy>'
        items,_=xml_items(raw,('com.twitter.android',))
        self.assertEqual(select_target(items,SETTINGS,{}),(360,160))
        duplicate=items+[{**items[0],'target':'[0,400][1080,500]','point':(50,450)}]
        self.assertIsNone(select_target(duplicate,SETTINGS,{}))

    def test_nested_label_targets_label_not_large_clickable_section_center(self):
        raw='<hierarchy><node package="com.twitter.android" clickable="true" bounds="[0,0][1080,1800]"><node package="com.twitter.android" text="Account" bounds="[30,300][100,340]"/></node></hierarchy>'
        items,protected=xml_items(raw,('com.twitter.android',))
        self.assertFalse(protected)
        self.assertEqual(items[0]['point'],(65,320))

    def test_api_phone_read_is_explicit_and_saved_get_never_runs_reader(self):
        import hashlib
        from datetime import datetime,timezone
        from threading import Lock
        from types import SimpleNamespace
        from fastapi.testclient import TestClient
        from ui.lab_api import create_app
        serial,salt='QA_PHONE','fake-salt'
        ref=hashlib.sha256((serial+salt).encode()).hexdigest()[:16]
        monitor=SimpleNamespace(lock=Lock(),error=None,checked=datetime.now(timezone.utc).isoformat(),
            snapshot=lambda:{'devices':[]},
            known={serial:{'transporte':'192.0.2.1:5555','adb_port':5037}},
            rows={ref:{'association':'ASOCIADA','connection':'CONECTADA'}})
        with tempfile.TemporaryDirectory() as folder, patch.dict('os.environ',{'PANDA_DEVICE_SALT':salt}), patch('ui.lab_api.AndroidMetadataReader') as reader:
            root=Path(folder);(root/'config').mkdir()
            (root/'config/native_dependencies.local.json').write_text(json.dumps({'adb_path':'fake'}))
            reader.return_value.collect.return_value={'status':'read','parts':{},'facts':None,
                'accounts':[{'app':'x','identifier':'@qa','state':'profile_observed','source':'visible_own_profile_v1'}],
                'phones':[{'app':'x','identifier':'@qa','state':'masked','value':'+502 ****0101','normalized':None,'source':'android_ui_account_settings_v1'}]}
            client=TestClient(create_app(root=root,device_health=monitor),base_url='http://127.0.0.1')
            self.assertEqual(client.post('/api/device-metadata/'+ref+'/read',json={'read_account_phone':True}).status_code,403)
            response=client.post('/api/device-metadata/'+ref+'/read',json={'read_account_phone':True,'phone_app':'x'},headers={'X-Lab-Action':'device-metadata'})
            self.assertEqual(response.status_code,200)
            self.assertTrue(reader.return_value.collect.call_args.kwargs['read_phone'])
            self.assertEqual(reader.return_value.collect.call_args.kwargs['open_app'],'x')
            reader.reset_mock()
            data=client.get('/api/device-report').json()
            self.assertEqual(data['devices'][0]['social']['x'][0]['phone']['observation']['state'],'masked')
            reader.assert_not_called()

    def test_phone_parser_requires_context_and_explicit_field_and_never_unmasks(self):
        self.assertIsNone(parse_phone(['Call me +502 5555 0101']))
        masked=parse_phone(['Account information','Phone','+502 ****0101'])
        self.assertEqual(masked,{'state':'masked','value':'+502 ****0101','normalized':None})
        full=parse_phone(['Account information','Phone','+502 (5555) 0101'])
        self.assertEqual(full['normalized'],'+50255550101')
        self.assertIsNone(parse_phone(['Account information','Phone','unknown']))
        self.assertIsNone(parse_phone(['Account information','Phone','+50255550101','Phone','+50255550102']))
        self.assertIsNone(parse_phone(['Account information','Email','qa@example.com']))
        self.assertEqual(parse_phone(['Account information','Phone','Not linked'])['state'],'not_linked')
        self.assertIsNone(parse_phone(['Account information','Phone','55550101'])['normalized'])
        self.assertEqual(parse_phone(['Account information','Phone','Enter your password'])['state'],'blocked')

    def test_store_migrates_v2_with_backup_preserves_history_and_rejects_forgery(self):
        with tempfile.TemporaryDirectory() as folder:
            store=MetadataStore(folder);store.migrate()
            with closing(sqlite3.connect(store.path)) as db, db:
                db.execute('DROP TABLE metadata_phones');db.execute('PRAGMA user_version=2')
            good={'app':'x','identifier':'@qa','state':'masked','value':'+502 ****0101','normalized':None,'source':'android_ui_account_settings_v1'}
            result={'status':'read','parts':{},'facts':None,'accounts':[], 'phones':[good]}
            store.save('a'*16,result)
            self.assertTrue(list(store.path.parent.glob('*.before-v3-*.bak')))
            bad={**good,'normalized':'+50255550101'}
            with self.assertRaises(ValueError):store.save('a'*16,{**result,'phones':[bad]})
            store.save('a'*16,{**result,'phones':[{**good,'state':'blocked','value':None,'reason':'authentication_required'}]})
            read=store.read('a'*16)
            self.assertEqual(len(read['phones']),2)
            self.assertEqual(len(read['runs']),2)
            self.assertEqual(read['phones'][1]['observation']['value'],'+502 ****0101')

    @patch('core.account_phone.time.sleep')
    def test_bounded_navigation_stops_before_phone_edit_and_checks_owner_on_return(self,_):
        screens=iter([xml('Show navigation drawer'),xml('Settings and privacy'),xml('Account information'),xml('Account information','Phone','+50255550101'),xml('Account information'),xml('Settings and privacy'),xml('OWNER')])
        query=[]
        phone=collect_phone(app='x',handle='@qa',packages=('com.twitter.android',),query=query.append,
            hierarchy=lambda:next(screens),identity=lambda:None,capture=lambda:{'text':'','words':[]},
            owner=lambda raw,app:'@qa' if 'OWNER' in raw else None)
        self.assertEqual(phone['state'],'full')
        self.assertEqual(len([q for q in query if q.startswith('input tap')]),3)
        validate_observation(phone)

    @patch('core.account_phone.time.sleep')
    def test_specific_information_entry_wins_over_clickable_account_title(self,_):
        account='<hierarchy><node package="com.twitter.android" text="Account" clickable="true" bounds="[0,0][300,80]"/><node package="com.twitter.android" text="Account information" clickable="true" bounds="[0,100][300,200]"/></hierarchy>'
        screens=iter([account,xml('Account information','Phone','+502 ****0101'),xml('OWNER')])
        calls=[]
        phone=collect_phone(app='x',handle='@qa',packages=('com.twitter.android',),query=calls.append,
            hierarchy=lambda:next(screens),identity=lambda:None,capture=lambda:{'text':'','words':[]},
            owner=lambda raw,app:'@qa' if 'OWNER' in raw else None)
        self.assertEqual(phone['state'],'masked')
        self.assertEqual(calls[0],'input tap 150 150')

    @patch('core.account_phone.time.sleep')
    def test_account_change_discards_number_and_auth_never_taps_continue(self,_):
        for label in ('Enter your password','Account information'):
            calls=[]
            phone=collect_phone(app='x',handle='@qa',packages=('com.twitter.android',),query=calls.append,
                hierarchy=lambda:xml(label,'Phone','+50255550101'),identity=lambda:None,
                capture=lambda:{'text':'','words':[]},owner=lambda raw,app:'@other')
            self.assertIsNone(phone['value'])
            self.assertEqual(phone['reason'],'account_attribution_not_confirmed')
            if 'password' in label:
                self.assertFalse(any(q.startswith('input tap') for q in calls))

    def test_crosses_require_full_international_number_and_two_distinct_accounts(self):
        with tempfile.TemporaryDirectory() as folder:
            store=MetadataStore(folder)
            for ref,app,handle,state in [('a'*16,'x','@one','full'),('b'*16,'tiktok','@two','full'),('c'*16,'x','@three','masked')]:
                value='+50255550101' if state=='full' else '+502 ****0101'
                store.save(ref,{'status':'read','parts':{},'facts':None,'accounts':[{'app':app,'identifier':handle,'state':'profile_observed','source':'visible_own_profile_v1'}],
                    'phones':[{'app':app,'identifier':handle,'state':state,'value':value,'normalized':value if state=='full' else None,'source':'android_ui_account_settings_v1'}]})
            report=build_report(saved_data(store.path),[])
            groups=[f for f in report['findings'] if f['kind']=='phone_shared']
            self.assertEqual(len(groups),1)
            self.assertEqual(set(groups[0]['refs']),{'a'*16,'b'*16})
            tables=dict(workbook_tables(report))
            self.assertIn('Telefono observado',tables['Cuentas'][0])
            self.assertEqual(report['summary']['phone_accounts'],3)
