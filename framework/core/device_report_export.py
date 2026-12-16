"""Local report exporters using the configured existing document runtime."""
import json
from pathlib import Path
import subprocess
from io import BytesIO
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory
from core.device_report import workbook_tables


def profile_links(blob, tables):
    """Finish native links and default alignment without interpreting formulas."""
    main='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    office='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    package='http://schemas.openxmlformats.org/package/2006/relationships'
    with ZipFile(BytesIO(blob)) as source:
        files={name:source.read(name) for name in source.namelist()}
    styles=ET.fromstring(files['xl/styles.xml'])
    for group in ('cellXfs','cellStyleXfs'):
        for xf in styles.findall('{'+main+'}'+group+'/{'+main+'}xf'):
            alignment=xf.find('{'+main+'}alignment')
            if alignment is None:
                alignment=ET.Element('{'+main+'}alignment')
                position=next((i for i,n in enumerate(xf) if n.tag.split('}')[-1] in ('protection','extLst')),len(xf))
                xf.insert(position,alignment)
            alignment.set('vertical','center')
            xf.set('applyAlignment','1')
    files['xl/styles.xml']=ET.tostring(styles,encoding='utf-8',xml_declaration=True)
    index=next(i for i,(name,_) in enumerate(tables,2) if name=='Cuentas')
    sheet_path='xl/worksheets/sheet'+str(index)+'.xml'
    rel_path='xl/worksheets/_rels/sheet'+str(index)+'.xml.rels'
    sheet=ET.fromstring(files[sheet_path])
    rels=ET.fromstring(files[rel_path]) if rel_path in files else ET.Element('{'+package+'}Relationships')
    links=ET.Element('{'+main+'}hyperlinks')
    rows=next(rows for name,rows in tables if name=='Cuentas')
    for row_index,row in enumerate(rows[1:],7):
        url=row[4]
        if not isinstance(url,str) or not re.fullmatch(r'https://(?:x\.com/[A-Za-z0-9_]+|www\.tiktok\.com/@[A-Za-z0-9._]+)',url):
            continue
        key='profileLink'+str(row_index)
        ET.SubElement(links,'{'+main+'}hyperlink',{'ref':'F'+str(row_index),'{'+office+'}id':key})
        ET.SubElement(rels,'{'+package+'}Relationship',{'Id':key,'Type':office+'/hyperlink','Target':url,'TargetMode':'External'})
    if len(links):
        after={'printOptions','pageMargins','pageSetup','headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','smartTags','drawing','legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst'}
        position=next((i for i,n in enumerate(sheet) if n.tag.split('}')[-1] in after),len(sheet))
        sheet.insert(position,links)
        files[sheet_path]=ET.tostring(sheet,encoding='utf-8',xml_declaration=True)
        files[rel_path]=ET.tostring(rels,encoding='utf-8',xml_declaration=True)
    output=BytesIO()
    with ZipFile(output,'w',ZIP_DEFLATED) as target:
        for name,body in files.items():target.writestr(name,body)
    return output.getvalue()


def export_report(root, report, kind):
    root = Path(root)
    config = json.loads((root/'config/report_runtime.local.json').read_text())
    parent = root/'runs/device-reports'
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as folder:
        output = Path(folder)/('informe.'+kind)
        payload = {**report, 'tables': workbook_tables(report)}
        if kind == 'xlsx':
            command = [config['node'], str(root/'scripts/export_device_workbook.mjs'), config['node_modules'], str(output)]
        elif kind == 'pdf':
            command = [config['python'], str(root/'scripts/export_device_pdf.py'), str(output)]
        else:
            raise ValueError('unsupported_report_format')
        result = subprocess.run(command, input=json.dumps(payload, ensure_ascii=True),
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), cwd=root)
        if result.returncode or not output.is_file():
            raise RuntimeError('report_export_failed')
        body=output.read_bytes()
        return profile_links(body,payload['tables']) if kind=='xlsx' else body
