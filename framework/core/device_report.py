"""Read-only device/account associations. Co-presence never proves registration."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from core.account_phone import phone_text

FACTS = {'ro.product.manufacturer': 'Fabricante', 'ro.product.model': 'Modelo',
    'ro.product.device': 'Dispositivo', 'ro.product.cpu.abi': 'Arquitectura',
    'ro.build.version.release': 'Android', 'ro.build.version.sdk': 'SDK',
    'ro.build.version.security_patch': 'Parche de seguridad', 'ro.build.fingerprint': 'Compilacion',
    'persist.sys.locale': 'Idioma', 'persist.sys.timezone': 'Zona horaria',
    'observed_config_sha256': 'Huella de configuracion'}
REASONS = {'terms_review_required': 'Revisar terminos', 'login_required': 'Iniciar sesion',
    'permission_decision_required': 'Decidir permiso', 'foreground_not_confirmed': 'App sin confirmar',
    'profile_not_confirmed': 'Perfil sin confirmar', 'human_verification_required': 'Verificacion humana',
    'live_information_prompt': 'Aviso LIVE', 'subscription_offer': 'Oferta de suscripcion',
    'app_not_installed': 'App no instalada'}
METHOD = 'Un correo Google presente en Android no acredita el correo de registro de TikTok o X. Los perfiles son observaciones fechadas, no una lista exhaustiva de cuentas. Los telefonos ocultos no se reconstruyen ni se consideran cruces confirmados. No se consultan dispositivos al generar este informe.'


def saved_data(path):
    """One consistent SQLite transaction; no raw OCR, credentials or device IO."""
    if not path.is_file():
        return {'accounts': [], 'facts': [], 'runs': []}
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        accounts = [dict(r) for r in db.execute('SELECT * FROM metadata_accounts ORDER BY last_seen DESC')]
        has_phones = db.execute("SELECT 1 FROM sqlite_master WHERE name='metadata_phones'").fetchone()
        phones = [dict(r) for r in db.execute('SELECT * FROM metadata_phones ORDER BY observed_at DESC,run_id DESC')] if has_phones else []
        facts = [dict(r) for r in db.execute('SELECT * FROM metadata_facts')]
        runs = [dict(r) for r in db.execute('''SELECT * FROM (
            SELECT *, ROW_NUMBER() OVER(PARTITION BY device_ref ORDER BY read_at DESC,id) AS rn
            FROM metadata_runs) WHERE rn<=100 ORDER BY read_at DESC,id''')]
    for f in facts:
        f['facts'] = json.loads(f.pop('facts_json'))
    for r in runs:
        payload = json.loads(r.pop('results_json'))
        r['parts'] = payload.get('parts', payload)
    for row in phones:
        row['observation'] = json.loads(row.pop('observation_json'))
    return {'accounts': accounts, 'facts': facts, 'runs': runs, 'phones': phones}


def build_report(data, roster, stamp=None):
    stamp = stamp or datetime.now(timezone.utc).isoformat()
    now = datetime.fromisoformat(stamp)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    rows = {r['id']: {'ref': r['id'], 'plate': str(r.get('tile') or ''),
        'name': r.get('panda_name') or r.get('alias') or 'Sin nombre guardado'} for r in roster}
    for item in data['accounts']+data['facts']:
        ref = item['device_ref']
        rows.setdefault(ref, {'ref': ref, 'plate': '', 'name': 'Sin nombre guardado'})
    email_groups, profile_groups, fingerprint_groups, linked_groups = (defaultdict(set) for _ in range(4))
    phone_groups = defaultdict(set)
    histories = []
    for account in data['accounts']:
        observations = [p for p in data.get('phones',[]) if p['device_ref']==account['device_ref'] and p['app']==account['app'] and p['identifier'].casefold()==account['identifier'].casefold()]
        account['phone'] = observations[0] if observations else None
        account['previous_phone'] = next((p for p in observations[1:] if p['observation']['state'] in ('full','masked','not_linked')),None)
    for ref, device in rows.items():
        accounts = sorted([a for a in data['accounts'] if a['device_ref'] == ref], key=lambda a: a['last_seen'], reverse=True)
        google = [a for a in accounts if a['app'] == 'google' and a.get('present', 1)]
        device.update(google=google, social={}, pending={}, facts={}, fact_at=None, findings=[])
        for account in google:
            email_groups[account['identifier'].strip().casefold()].add(ref)
        for app in ('tiktok', 'x'):
            observed = [a for a in accounts if a['app'] == app]
            device['social'][app] = observed[:1]
            for index, account in enumerate(observed):
                histories.append({**account, 'latest_observation': index == 0})
                if index == 0:
                    profile_groups[app, account['identifier'].strip().casefold()].add(ref)
                    phone = account.get('phone')
                    if phone and phone['observation']['state']=='full' and phone['observation'].get('normalized'):
                        phone_groups[phone['observation']['normalized']].add((ref,app,account['identifier'].casefold()))
                if account.get('linked_email') and account.get('link_state') == 'verified':
                    linked_groups[account['linked_email'].strip().casefold()].add((ref, app, account['identifier'].casefold()))
            for run in data['runs']:
                if run['device_ref'] != ref:
                    continue
                parts = run['parts']
                if parts.get('app_launch', {}).get('app') == app or parts.get(app, {}).get('status') in ('read', 'failed', 'unverified'):
                    part = parts.get('profile_navigation', parts.get('app_launch', parts.get(app, {})))
                    device['pending'][app] = {'at': run['read_at'], 'status': run['status'],
                        'reason': REASONS.get(part.get('reason'), ''), 'profile_status': parts.get(app, {}).get('status', 'not_read')}
                    break
        fact = next((f for f in data['facts'] if f['device_ref'] == ref), None)
        if fact:
            device['facts'] = {k: str(v) for k, v in fact['facts'].items() if k in FACTS}
            device['fact_at'] = fact['observed_at']
            if device['facts'].get('observed_config_sha256'):
                fingerprint_groups[device['facts']['observed_config_sha256']].add(ref)
        observations = [a['last_seen'] for a in accounts]+([device['fact_at']] if device['fact_at'] else [])
        device['last_observed'] = max(observations) if observations else None
        device['stale'] = False
        if device['last_observed']:
            try:
                seen = datetime.fromisoformat(device['last_observed'])
                if seen.tzinfo is None: seen = seen.replace(tzinfo=timezone.utc)
                device['stale'] = (now-seen).total_seconds() > 86400
            except ValueError:
                device['stale'] = True
        device['unread'] = not observations
    findings = []
    def add(kind, value, refs, explanation, level, min_refs=2):
        refs = sorted(refs, key=lambda ref: (not rows[ref]['plate'].isdigit(), int(rows[ref]['plate']) if rows[ref]['plate'].isdigit() else 999999, rows[ref]['name']))
        if len(refs) < min_refs:
            return
        item = {'id': 'C'+str(len(findings)+1).zfill(2), 'kind': kind, 'value': value,
            'refs': refs, 'level': level, 'explanation': explanation}
        findings.append(item)
        for ref in refs: rows[ref]['findings'].append(item['id'])
    for email, refs in sorted(email_groups.items()):
        profiles = {(app, a['identifier'].casefold()) for ref in refs for app, values in rows[ref]['social'].items() for a in values}
        add('email_shared', email, refs,
            'Correo observado en Android de varias placas. '+str(len(profiles))+' perfiles sociales distintos coexisten en esas placas; su correo de registro no esta verificado.', 'observed_presence')
    for (app, handle), refs in sorted(profile_groups.items()):
        add('profile_shared', app.upper()+' '+handle, refs,
            'El mismo perfil propio fue observado en varias placas. Revisar si su uso compartido es intencional.', 'observed_profile')
    for email, values in sorted(linked_groups.items()):
        if len({(app, handle) for ref, app, handle in values}) > 1:
            add('linked_email_shared', email, {r[0] for r in values},
                'Correo vinculado verificado de varias cuentas sociales; revisar las fuentes de vinculacion.', 'verified_link', min_refs=1)
    for number, values in sorted(phone_groups.items()):
        if len({(app,handle) for ref,app,handle in values}) > 1:
            add('phone_shared',number,{r[0] for r in values},
                'Numero completo con prefijo internacional observado en la informacion de varias cuentas. No acredita control actual del numero.', 'observed_phone',min_refs=1)
    for digest, refs in sorted(fingerprint_groups.items()):
        add('fingerprint_shared', digest, refs,
            'Misma huella de configuracion observada. Compartir modelo, compilacion, idioma y zona horaria es habitual; no prueba que sean el mismo dispositivo.', 'technical_similarity')
    devices = sorted(rows.values(), key=lambda d: (not d['plate'].isdigit(), int(d['plate']) if d['plate'].isdigit() else 999999, d['name']))
    attention = {ref for f in findings if f['kind'] != 'fingerprint_shared' for ref in f['refs']}
    return {'generated_at': stamp, 'method': METHOD, 'facts_labels': FACTS, 'devices': devices,
        'findings': findings, 'account_history': histories,
        'summary': {'devices': len(devices), 'with_facts': sum(bool(d['facts']) for d in devices),
            'unread': sum(d['unread'] for d in devices), 'stale': sum(d['stale'] for d in devices),
            'google_records': sum(len(d['google']) for d in devices),
            'tiktok_devices': sum(bool(d['social']['tiktok']) for d in devices),
            'x_devices': sum(bool(d['social']['x']) for d in devices), 'attention_devices': len(attention),
            'shared_email_groups': sum(f['kind']=='email_shared' for f in findings),
            'phone_accounts':sum(bool(a.get('phone')) and a['phone']['observation']['state'] in ('full','masked','not_linked') for a in histories if a['latest_observation']),
            'shared_phone_groups':sum(f['kind']=='phone_shared' for f in findings),
            'shared_profile_groups': sum(f['kind']=='profile_shared' for f in findings)}}


PHONE_UNREAD = 'No fue posible leer tel\u00e9fono asociado'
DISPLAY_FACTS = {k:v for k,v in FACTS.items() if k not in ('ro.build.fingerprint','observed_config_sha256','ro.product.device','ro.product.cpu.abi','ro.build.version.sdk')}


def report_phone_text(record):
    observation=(record or {}).get('observation',{})
    if observation.get('state') not in ('full','masked') or not observation.get('value'):
        return PHONE_UNREAD
    return observation['value']+(' - Parcial observado' if observation['state']=='masked' else '')


def workbook_tables(report):
    rows = report['devices']
    def handles(d, app): return '\n'.join(a['identifier'] for a in d['social'][app]) or 'Sin verificar'
    inventory = [['Placa', 'Nombre', 'Google en Android', 'TikTok observado', 'Telefono TikTok', 'X observado', 'Telefono X', 'Modelo', 'Android', 'Ultima observacion (UTC)', 'Cruces', 'Estado de datos']]
    facts = [['Placa', 'Nombre']+list(DISPLAY_FACTS.values())+['Observado (UTC)']]
    accounts = [['Placa', 'Nombre', 'App', 'Identificador', 'URL', 'Fuente', 'Primera observacion (UTC)', 'Ultima verificacion (UTC)', 'Ultimo perfil observado', 'Correo vinculado', 'Vinculo', 'Telefono observado', 'Observacion telefono (UTC)', 'Fuente telefono', 'Lectura anterior de telefono', 'Estado telefono', 'Telefono internacional normalizado']]
    by_ref = {d['ref']: d for d in rows}
    for d in rows:
        inventory.append([d['plate'], d['name'], '\n'.join(a['identifier'] for a in d['google']) or 'Correo sin verificar', handles(d,'tiktok'), report_phone_text((d['social']['tiktok'] or [{}])[0].get('phone')), handles(d,'x'), report_phone_text((d['social']['x'] or [{}])[0].get('phone')),
            d['facts'].get('ro.product.model',''),d['facts'].get('ro.build.version.release',''),d['last_observed'], ', '.join(i for i in d['findings'] if any(f['id']==i and f['kind']!='fingerprint_shared' for f in report['findings'])),
            'Sin lectura' if d['unread'] else 'Lectura antigua' if d['stale'] else 'Datos guardados'])
        facts.append([d['plate'],d['name']]+[d['facts'].get(k,'') for k in DISPLAY_FACTS]+[d['fact_at']])
        for a in d['google']:
            accounts.append([d['plate'],d['name'],'Google',a['identifier'],'',a['source'],a['first_seen'],a['last_seen'],'Cuenta presente en Android','','No acredita registro social','','','','','',''])
    for a in report['account_history']:
        d = by_ref[a['device_ref']]
        accounts.append([d['plate'],d['name'],a['app'],a['identifier'],a.get('profile_url'),a['source'],a['first_seen'],a['last_seen'],
            'Si' if a['latest_observation'] else 'Historico',a.get('linked_email') or 'Sin verificar',a.get('link_state') or 'unverified',report_phone_text(a.get('phone')), (a.get('phone') or {}).get('observed_at'),
            ((a.get('phone') or {}).get('observation') or {}).get('source',''), phone_text(a['previous_phone'])+' / '+a['previous_phone']['observed_at']+' / '+a['previous_phone']['observation']['source'] if a.get('previous_phone') else '',
            ((a.get('phone') or {}).get('observation') or {}).get('state','not_read'),
            ((a.get('phone') or {}).get('observation') or {}).get('normalized')])
    cross = [['ID','Tipo','Coincidencia','Placas','Nivel de evidencia','Interpretacion']]
    for f in report['findings']:
        if f['kind']=='fingerprint_shared':continue
        cross.append([f['id'],f['kind'],f['value'],', '.join(by_ref[r]['plate'] or r for r in f['refs']),f['level'],f['explanation']])
    tables=[('Inventario',inventory),('Cruces',cross),('Dispositivos',facts),('Cuentas',accounts)]
    if report.get('collection_effectiveness'):
        collection=report['collection_effectiveness']
        metrics=[['App','Intentos por cuenta','Numero completo','Numero parcial de origen','Sin numero obtenido','Porcentaje con numero observado']]
        for app,m in collection['metrics'].items():
            metrics.append([app,m['attempts'],m['states'].get('full',0),m['states'].get('masked',0),
                m['attempts']-m['phone_obtained'],m['phone_obtained_percent']])
        metrics.append(['Flota: '+str(collection['attempted_devices'])+' de '+str(collection['roster_devices'])+' placas; '+str(collection['physical_reads'])+' lecturas fisicas. Un numero parcial no permite confirmar cruces exactos.',None,None,None,None,None])
        tables.append(('Efectividad',metrics))
    return tables
