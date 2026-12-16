from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from core.device_metadata import MetadataStore
from scripts.validate_phone_inventory import validate


class PhoneInventoryValidationTests(unittest.TestCase):
    def test_reconciles_saved_numbers_and_refuses_missing_phone_record(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);store=MetadataStore(root);store.migrate()
            baseline=root/'before.sqlite'
            with closing(sqlite3.connect(store.path)) as db,closing(sqlite3.connect(baseline)) as backup:
                db.backup(backup)
            ref='a'*16
            result={'status':'read','facts':None,
                'parts':{'account_phone':{'status':'read','state':'masked','app':'tiktok'}},
                'accounts':[{'app':'tiktok','identifier':'@qa','state':'profile_observed','source':'visible_own_profile_v1'}],
                'phones':[{'app':'tiktok','identifier':'@qa','state':'masked','value':'+502 ****0101','normalized':None,'source':'android_ui_account_settings_v1'}]}
            one=store.save(ref,result)
            pending={'status':'partial','facts':None,'accounts':[],
                'parts':{'app_launch':{'app':'x'},'account_phone':{'status':'unverified','reason':'profile_not_confirmed'},
                    'profile_navigation':{'reason':'login_required'}}}
            two=store.save(ref,pending)
            jobs={'started_at':'2026-12-16T00:00:00+00:00','completed_at':'2026-12-16T00:01:00+00:00','devices':1,
                'results':[{'ref':ref,'app':'tiktok','run_id':one,'parts':result['parts']},{'ref':ref,'app':'x','run_id':two,'parts':pending['parts']}]}
            roster={'devices':[{'ref':ref,'plate':'01','name':'QA'}]}
            summary,details,report=validate(root,jobs,roster,baseline)
            self.assertEqual(summary['metrics']['tiktok']['phone_obtained_percent'],100)
            self.assertEqual(summary['metrics']['x']['pending_reasons'],{'login_required':1})
            self.assertEqual(summary['saved_runs'],2)
            with closing(sqlite3.connect(store.path)) as db,db:
                db.execute('DELETE FROM metadata_phones')
            with self.assertRaisesRegex(ValueError,'phone_result_not_persisted'):
                validate(root,jobs,roster,baseline)
