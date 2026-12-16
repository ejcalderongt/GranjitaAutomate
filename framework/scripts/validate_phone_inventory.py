"""Reconcile a completed private phone census with SQLite and export reports."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.account_phone import validate_observation
from core.device_report import build_report, saved_data
from core.device_report_export import export_report


def validate(root, results, roster, baseline):
    if not results.get('completed_at'):
        raise ValueError('census_not_complete')
    jobs=results['results']
    if len(jobs)!=results['devices']*2 or len({(j['ref'],j['app']) for j in jobs})!=len(jobs):
        raise ValueError('incomplete_or_duplicate_jobs')
    data=saved_data(root/'data/device_metadata.sqlite')
    with closing(sqlite3.connect((root/'data/device_metadata.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise ValueError('database_integrity_failed')
        ids={r[0] for r in db.execute('SELECT id FROM metadata_runs')}
    attempts=results.get('initial_results',jobs)+results.get('retry_results',[])
    attempt_ids=[j.get('run_id') for j in attempts]
    if len(set(attempt_ids))!=len(attempt_ids) or not set(attempt_ids)<=ids:
        raise ValueError('physical_attempts_not_reconciled')
    with closing(sqlite3.connect(baseline.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        before=set(db.execute('SELECT device_ref,app,identifier FROM metadata_accounts'))
        facts_before={r[0] for r in db.execute('SELECT device_ref FROM metadata_facts')}
    after={(a['device_ref'],a['app'],a['identifier']) for a in data['accounts']}
    if not before<=after or not facts_before<={f['device_ref'] for f in data['facts']}:
        raise ValueError('historical_data_loss')
    details=[]
    names={d['ref']:d for d in roster['devices']}
    for job in jobs:
        if job.get('run_id') not in ids:
            raise ValueError('missing_saved_run')
        parts=job.get('parts',{})
        part=parts.get('account_phone',{})
        state=part.get('state') or ('failed' if job.get('error_type') else 'unverified')
        reason=part.get('reason','')
        if reason=='profile_not_confirmed':
            reason=parts.get('profile_navigation',{}).get('reason',reason)
        observed=[p for p in data.get('phones',[]) if p['run_id']==job['run_id'] and p['app']==job['app']]
        if part.get('status')=='read' and len(observed)!=1:
            raise ValueError('phone_result_not_persisted')
        for phone in observed:
            validate_observation(phone['observation'])
            if phone['device_ref']!=job['ref'] or phone['observation']['state']!=state:
                raise ValueError('phone_attribution_mismatch')
        name=names[job['ref']]
        phone=observed[0] if observed else {}
        value=phone.get('observation',{})
        details.append({'plate':name['plate'],'name':name['name'],'app':job['app'],
            'phone_state':state,'reason':reason or job.get('error_type',''),
            'account':phone.get('identifier',''),'phone':value.get('value') or '',
            'source':value.get('source',''),'observed_at':phone.get('observed_at',''),
            'profile_confirmed':parts.get(job['app'],{}).get('status')=='read','run_id':job['run_id']})
    metrics={}
    for app in ('tiktok','x'):
        rows=[d for d in details if d['app']==app]
        states=Counter(d['phone_state'] for d in rows)
        captured=states['full']+states['masked']
        metrics[app]={'attempts':len(rows),'states':dict(states),'phone_obtained':captured,
            'phone_obtained_percent':round(100*captured/len(rows),1),
            'profile_confirmed':sum(d['profile_confirmed'] for d in rows),
            'pending_reasons':dict(Counter(d['reason'] for d in rows if d['phone_state'] not in ('full','masked','not_linked')))}
    report=build_report(data,[{'id':d['ref'],'tile':d['plate'],'panda_name':d['name']} for d in roster['devices']])
    summary={'started_at':results['started_at'],'completed_at':results['completed_at'],
        'elapsed_minutes':round((datetime.fromisoformat(results['completed_at'])-datetime.fromisoformat(results['started_at'])).total_seconds()/60,1),
        'roster_devices':len(roster['devices']),'attempted_devices':results['devices'],
        'not_attempted_devices':len(roster['devices'])-results['devices'],
        'saved_runs':len(attempts),'device_app_results':len(jobs),'historical_accounts_preserved':len(before),
        'integrity':'ok','metrics':metrics,'shared_phone_groups':report['summary']['shared_phone_groups']}
    summary['physical_reads']=len(attempts)
    report['collection_effectiveness']=summary
    return summary,details,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('results','roster','baseline','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    summary,details,report=validate(ROOT,json.loads(args.results.read_text()),json.loads(args.roster.read_text()),args.baseline)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'efectividad.json').write_text(json.dumps(summary,ensure_ascii=True,indent=2),encoding='ascii')
    with (args.output/'detalle-recoleccion.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(details[0]));writer.writeheader()
        for row in details:
            writer.writerow({k:("'"+v if k!='phone' and isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for k,v in row.items()})
    for kind in ('pdf','xlsx'):
        (args.output/('cuentas-y-telefonos-flota.'+kind)).write_bytes(export_report(ROOT,report,kind))
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':
    main()
