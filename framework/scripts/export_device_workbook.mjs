// Local, dated snapshot; no external requests or phone operations.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const requireRuntime = createRequire(path.join(process.argv[2], '..', 'report-anchor.cjs'));
const {Workbook, SpreadsheetFile} = await import(pathToFileURL(requireRuntime.resolve('@oai/artifact-tool')).href);
let input = '';
for await (const chunk of process.stdin) input += chunk;
const data = JSON.parse(input);
const workbook = Workbook.create({defaultFont:'Helvetica Neue'});
workbook.calculationSettings = {...workbook.calculationSettings, mode:'autoNoTable', iterate:true, iterateCount:100, iterateDelta:0.001};
const summary = [
    ['Medida','Total al generar'], ['Placas',data.summary.devices], ['Con ficha tecnica',data.summary.with_facts],
    ['Registros Google en Android',data.summary.google_records], ['Con TikTok observado',data.summary.tiktok_devices],
    ['Con X observado',data.summary.x_devices], ['Grupos de correo compartido',data.summary.shared_email_groups],
    ['Grupos de perfil compartido',data.summary.shared_profile_groups], ['Telefonos leidos',data.summary.phone_accounts||0], ['Cruces de telefono',data.summary.shared_phone_groups||0], ['Sin lecturas',data.summary.unread], ['Lecturas antiguas',data.summary.stale]
];
const tables = [['Resumen',summary],...data.tables];
const safe = value => typeof value === 'string' && value.startsWith('=') ? "'"+value : value ?? null;
for (const [index,[name,rows]] of tables.entries()) {
    const sheet = workbook.worksheets.add(name);
    sheet.showGridLines = false;
    const cols = rows[0].length, last = rows.length+5;
    const all = sheet.getRangeByIndexes(0,0,last,cols+1);
    all.format.font = {name:'Helvetica Neue',size:10};
    all.format.verticalAlignment = 'center';
    sheet.getRange('A:A').format.columnWidth = 2.83203125;
    sheet.getRange('B2').values = [[name === 'Resumen' ? 'Inventario de cuentas de la flota' : name+' de la flota']];
    sheet.getRange('B2').format.font.size = 14;
    sheet.getRangeByIndexes(1,1,1,cols).format.borders = {bottom:{style:'thin',color:'#BBBBBB'}};
    sheet.getRange('B3').values = [[name]];
    sheet.getRange('B5').values = [['Corte: '+data.generated_at]];
    const values = rows.map((row,i) => row.map((value,c) => {
        if (i && value && typeof value === 'string' && /observa|verifica/i.test(rows[0][c]) && /^\d{4}-\d\d-\d\dT/.test(value)) return new Date(value);
        return safe(value);
    }));
    const range = sheet.getRangeByIndexes(5,1,rows.length,cols);
    range.values = values;
    range.format.wrapText = true;
    range.format.columnWidth = 24;
    range.format.rowHeight = 40;
    const header = sheet.getRangeByIndexes(5,1,1,cols);
    header.format.fill = '#F2F2F2';
    header.format.font.bold = true;
    header.format.horizontalAlignment = 'center';
    header.format.rowHeight = 30;
    for (let c=0;c<cols;c++) {
        const h = rows[0][c];
        if (/Placa|App|Android|SDK/.test(h)) sheet.getRangeByIndexes(5,c+1,rows.length,1).format.columnWidth = 14;
        if (/Telefono TikTok|Telefono X|Telefono observado/.test(h)) sheet.getRangeByIndexes(5,c+1,rows.length,1).format.columnWidth = 38;
        if (/Correo|Google|URL|Compilacion|Huella|Coincidencia|Interpretacion/.test(h)) sheet.getRangeByIndexes(5,c+1,rows.length,1).format.columnWidth = 44;
        if (/observa|verifica/i.test(h)) sheet.getRangeByIndexes(6,c+1,Math.max(1,rows.length-1),1).setNumberFormat('yyyy-mm-dd hh:mm');
    }
    if (rows.length>1) {
        const table=sheet.tables.add('B6:'+String.fromCharCode(65+cols)+last,true,'FleetTable'+index);
        table.style='TableStyleLight1';
        table.showFilterButton=true;
    }
    header.format.font.color='#20202A';
    if (name !== 'Resumen') {sheet.freezePanes.freezeRows(6);sheet.freezePanes.freezeColumns(3);}
    for(let r=1;r<rows.length;r++) for(let c=0;c<cols;c++) {
        const label=rows[0][c],value=String(rows[r][c]??'');
        const contact=/^(Google en Android|TikTok observado|X observado|Identificador|URL|Coincidencia|Correo vinculado|Telefono observado|Telefono TikTok|Telefono X|Telefono internacional normalizado)$/.test(label);
        if(contact && value){
            const missing=/^(Sin verificar|Sin leer|Correo sin verificar|No fue posible leer)/.test(value);
            const contactCell=sheet.getRangeByIndexes(r+5,c+1,1,1);
            contactCell.format.font.color=missing?'#B42318':'#16713E';
            contactCell.format.wrapText=true;
        }
    }
    if(rows.length>1)sheet.getRangeByIndexes(6,1,rows.length-1,cols).format.autofitRows();
    sheet.printLayout={...sheet.printLayout,orientation:'landscape',fitToPage:true,fitToWidth:1,fitToHeight:0,
        margins:{left:0.25,right:0.25,top:0.25,bottom:0.25,header:0.1,footer:0.1}};
    if (name==='Resumen') {
        sheet.getRange('B:B').format.columnWidth=45;
        sheet.getRange('C:C').format.columnWidth=24;
        sheet.getRange('B19').values=[[data.method]];
        sheet.getRange('B19:F22').merge();
        sheet.getRange('B19:F22').format.wrapText=true;
        sheet.getRange('B19:F22').format.verticalAlignment='center';
        sheet.getRange('B19:F22').format.font={name:'Helvetica Neue',size:10};
    }
}
workbook.recalculate();
const output=await SpreadsheetFile.exportXlsx(workbook);
await output.save(process.argv[3]);
if (process.env.FLEET_REPORT_PREVIEW) {
    for (const name of ['Resumen','Inventario','Cruces','Dispositivos','Cuentas']) {
        const preview=await workbook.render({sheetName:name,range:name==='Resumen'?'B2:F22':'B2:G11',scale:1.5,format:'png'});
        await fs.writeFile(path.join(path.dirname(process.argv[3]),name+'.png'),new Uint8Array(await preview.arrayBuffer()));
    }
}
