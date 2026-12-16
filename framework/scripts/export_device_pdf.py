"""Local PDF renderer. Data is supplied over stdin; no device/network reads."""
from io import BytesIO
from datetime import datetime,timezone,timedelta
import json
import os
from pathlib import Path
import sys
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle, PageBreak


def render(report, output):
    fonts = Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts'
    pdfmetrics.registerFont(TTFont('Fleet', str(fonts/'arial.ttf')))
    pdfmetrics.registerFont(TTFont('FleetBold', str(fonts/'arialbd.ttf')))
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle('FleetBody',fontName='Fleet',fontSize=8.5,leading=11,spaceAfter=4))
    styles.add(ParagraphStyle('FleetTitle',fontName='FleetBold',fontSize=22,leading=27,spaceAfter=14,textColor=colors.HexColor('#302B55')))
    styles.add(ParagraphStyle('FleetH2',fontName='FleetBold',fontSize=13,leading=17,spaceAfter=10))
    def p(value):
        text = ''.join(c if c in '\n\t' or 32<=ord(c)<=0xFFFF else '?' for c in str(value if value is not None else 'Sin datos'))
        return Paragraph(escape(text).replace('\n','<br/>'),styles['FleetBody'])
    def date(value):
        if not value:return 'Sin lectura'
        return datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=-6))).strftime('%d/%m/%Y %H:%M')+' GT'
    story=[]
    width=landscape(A4)[0]-56
    def table(rows,widths):
        result=LongTable([[p(v) for v in row] for row in rows],colWidths=widths,repeatRows=1,hAlign='LEFT')
        result.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EDEAF7')),
            ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F7F7FA')]),
            ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),
            ('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),
            ('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),0.6,colors.HexColor('#BDB8D0'))]))
        return result
    story += [Paragraph('Cuentas y huellas de la flota',styles['FleetTitle']),p('Corte de datos: '+date(report['generated_at'])+' (UTC-6)'),p(report['method']),Spacer(1,15)]
    s=report['summary']
    story.append(table([['Placas','Con ficha tecnica','Google en Android','TikTok observado','X observado','Sin lectura'],
        [s['devices'],s['with_facts'],str(s['google_records'])+' registros',s['tiktok_devices'],s['x_devices'],s['unread']]], [width/6]*6))
    if report.get('collection_effectiveness'):
        collection=report['collection_effectiveness']
        story += [Spacer(1,14),Paragraph('Efectividad de la recoleccion de telefonos',styles['FleetH2'])]
        metrics=[['App','Intentos','Completos','Parciales de origen','Sin numero obtenido','Con numero observado']]
        for app,m in collection['metrics'].items():
            metrics.append([app.upper(),m['attempts'],m['states'].get('full',0),m['states'].get('masked',0),
                m['attempts']-m['phone_obtained'],str(m['phone_obtained_percent'])+'%'])
        story += [table(metrics,[width/6]*6),p(str(collection['attempted_devices'])+' de '+str(collection['roster_devices'])+' placas; '+str(collection['physical_reads'])+' lecturas fisicas. Los numeros se muestran tal como los entrega cada app. Los parciales no acreditan coincidencias exactas.')]
    story += [Spacer(1,18),Paragraph('Coincidencias y relaciones por verificar',styles['FleetH2'])]
    by_ref={d['ref']:d for d in report['devices']}
    labels={'email_shared':'Correo compartido en Android','profile_shared':'Perfil compartido',
            'fingerprint_shared':'Configuracion tecnica similar','linked_email_shared':'Correo vinculado verificado','phone_shared':'Telefono compartido'}
    cross=[['ID / tipo','Dato compartido','Placas','Interpretacion']]
    for f in report['findings']:
        cross.append([f['id']+' / '+labels[f['kind']],f['value'],', '.join(by_ref[r]['plate'] or r for r in f['refs']),f['explanation']])
    if len(cross)==1: cross.append(['Sin coincidencias','','','La cobertura disponible puede ser incompleta.'])
    story += [table(cross,[width*.19,width*.25,width*.18,width*.38]),PageBreak(),Paragraph('Inventario de cuentas por placa',styles['FleetH2'])]
    inventory=[['Placa / nombre','Google presente en Android','Ultimo TikTok observado','Ultimo X observado','Cruces / datos']]
    for d in report['devices']:
        def phone_label(a):
            record=a.get('phone')
            if not record:return 'Telefono: Sin leer'
            observation=record['observation']
            states={'full':'Completo observado','masked':'Parcial / oculto','blocked':'Lectura bloqueada','unverified':'Sin verificar','not_linked':'Sin telefono indicado'}
            text='Telefono: '+str(observation.get('value') or '')+' / '+states.get(observation['state'],'Sin verificar')+'\n'+date(record['observed_at'])+' / '+observation['source']
            previous=a.get('previous_phone')
            if previous and observation['state'] in ('blocked','unverified'):
                text+='\nAnterior: '+str(previous['observation'].get('value') or previous['observation']['state'])+' / '+date(previous['observed_at'])
            return text
        social=lambda app:'\n'.join(a['identifier']+'\n'+str(a.get('profile_url') or '')+'\n'+date(a['last_seen'])+'\n'+phone_label(a) for a in d['social'][app]) or 'Sin verificar'+('\n'+d['pending'].get(app,{}).get('reason',''))
        inventory.append([d['plate']+' / '+d['name'],'\n'.join(a['identifier'] for a in d['google']) or 'Sin verificar',
            social('tiktok'),social('x'),', '.join(d['findings'])+'\n'+('Sin lectura' if d['unread'] else 'Lectura antigua' if d['stale'] else 'Datos guardados')])
    story += [table(inventory,[width*.18,width*.23,width*.22,width*.22,width*.15]),PageBreak(),Paragraph('Ficha tecnica de todos los dispositivos',styles['FleetH2'])]
    technical=[['Placa / nombre','Equipo / arquitectura','Android / parche','Idioma / zona','Compilacion y huella de configuracion']]
    for d in report['devices']:
        f=d['facts']
        technical.append([d['plate']+' / '+d['name'], '\n'.join(f.get(k,'') for k in ('ro.product.manufacturer','ro.product.model','ro.product.device','ro.product.cpu.abi')),
            '\n'.join(f.get(k,'') for k in ('ro.build.version.release','ro.build.version.sdk','ro.build.version.security_patch')),
            '\n'.join(f.get(k,'') for k in ('persist.sys.locale','persist.sys.timezone')),
            f.get('ro.build.fingerprint','Sin ficha')+'\nSHA256: '+f.get('observed_config_sha256','Sin verificar')+'\nObservado: '+date(d['fact_at'])])
    story.append(table(technical,[width*.16,width*.16,width*.12,width*.15,width*.41]))
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('Fleet',8);canvas.setFillColor(colors.HexColor('#555555'))
        canvas.drawString(28,18,'Granjita Automate - datos guardados - correos de registro sin inferir')
        canvas.drawRightString(landscape(A4)[0]-28,18,str(doc.page));canvas.restoreState()
    SimpleDocTemplate(str(output),pagesize=landscape(A4),leftMargin=28,rightMargin=28,topMargin=28,bottomMargin=32,
        title='Cuentas y huellas de la flota',author='Granjita Automate').build(story,onFirstPage=footer,onLaterPages=footer)


if __name__=='__main__':
    render(json.load(sys.stdin),Path(sys.argv[1]))
