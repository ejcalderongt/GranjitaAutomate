/* Read-only fleet report. Refresh/export never query Android. */
(() => {
    const el=id=>document.getElementById(id);
    if (!el('device-report-panel')) return;
    let report=null, selectedRefs=null, busy=false;
    const kindNames={email_shared:'Correo compartido en Android',profile_shared:'Perfil compartido',linked_email_shared:'Correo vinculado verificado',fingerprint_shared:'Configuracion tecnica similar',phone_shared:'Telefono compartido'};
    const levelNames={observed_presence:'Presencia observada. Registro social sin verificar',observed_profile:'Mismo perfil observado',verified_link:'Vinculo verificado',technical_similarity:'Similitud tecnica',observed_phone:'Numero completo observado en ajustes'};
    const phoneStates={full:'Completo observado',masked:'Parcial / oculto',not_linked:'Sin telefono indicado',blocked:'Lectura bloqueada',unverified:'Sin verificar'};
    const make=(tag,text,className)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;};
    const date=v=>v?new Date(v).toLocaleString('es-GT'):'Sin lectura';
    function controls(value) {busy=value; for(const id of ['report-refresh','report-pdf','report-xlsx']) el(id).disabled=value || id!=='report-refresh'&&!report;}
    function profiles(device,app) {
        const cell=make('td');
        const values=device.social[app];
        if (!values.length) cell.append(make('span','Sin verificar','report-muted'));
        for (const a of values) {
            const pattern=app==='x'?/^https:\/\/x\.com\/[A-Za-z0-9_]+$/:/^https:\/\/www\.tiktok\.com\/@[A-Za-z0-9._]+$/;
            const name=make(pattern.test(a.profile_url||'')?'a':'span',a.identifier);
            if(name.tagName==='A'){name.href=a.profile_url;name.target='_blank';name.rel='noopener noreferrer';}
            cell.append(name,make('small',date(a.last_seen),'report-muted'));
            const p=a.phone,obs=p?.observation;
            cell.append(make('small','Telefono: '+(obs?(obs.value?obs.value+' / ':'')+phoneStates[obs.state]:'Sin leer'),obs?.state==='full'?'report-muted':'report-pending'));
            if(p)cell.append(make('small',date(p.observed_at)+' / '+obs.source,'report-muted'));
            if(a.previous_phone && ['blocked','unverified'].includes(obs?.state)){const prev=a.previous_phone;cell.append(make('small','Anterior: '+(prev.observation.value||phoneStates[prev.observation.state])+' / '+date(prev.observed_at),'report-muted'));}
        }
        const pending=device.pending[app];
        if(pending?.reason) cell.append(make('small','Ultimo intento: '+pending.reason,'report-pending'));
        return cell;
    }
    function showRows() {
        if (!report) return;
        const query=el('report-search').value.toLocaleLowerCase(), filter=el('report-filter').value;
        const accountFinding=new Set(report.findings.filter(f=>f.kind!=='fingerprint_shared').flatMap(f=>f.refs));
        const rows=report.devices.filter(d=>{
            const text=[d.plate,d.name,...d.google.map(a=>a.identifier),...Object.values(d.social).flat().flatMap(a=>[a.identifier,a.phone?.observation?.value||'']),...Object.values(d.facts)].join(' ').toLocaleLowerCase();
            return (!query||text.includes(query))&&(!selectedRefs||selectedRefs.has(d.ref))&&
                (filter==='all'||filter==='cross'&&accountFinding.has(d.ref)||filter==='unread'&&d.unread||filter==='stale'&&d.stale);
        });
        el('report-count').textContent=rows.length+' de '+report.devices.length+' placas'+(selectedRefs?' en el grupo seleccionado. Pulsa Actualizar informe guardado para quitar la seleccion.':'.');
        el('report-rows').replaceChildren(...rows.map(d=>{
            const tr=make('tr');
            if(accountFinding.has(d.ref))tr.className='report-cross-row';
            const name=make('td');name.append(make('strong',(d.plate||'Sin placa')+' / '+d.name));tr.append(name);
            const emails=make('td');for(const a of d.google)emails.append(make('span',a.identifier),make('small',date(a.last_seen),'report-muted'));
            if(!d.google.length)emails.append(make('span','Sin verificar','report-muted'));
            tr.append(emails,profiles(d,'tiktok'),profiles(d,'x'));
            tr.append(make('td',[d.facts['ro.product.manufacturer'],d.facts['ro.product.model'],d.facts['ro.build.version.release']?'Android '+d.facts['ro.build.version.release']:null].filter(Boolean).join('\n')||'Sin ficha'));
            const fingerprint=make('td');
            const hash=d.facts.observed_config_sha256;
            fingerprint.append(make('code',hash?hash.slice(0,12)+'...':'Sin ficha'),make('small',date(d.fact_at),'report-muted'));
            const details=make('details'),summary=make('summary','Ver todos los campos'),dl=make('dl');
            for(const [key,label] of Object.entries(report.facts_labels))dl.append(make('dt',label),make('dd',d.facts[key]||'Sin dato'));
            details.append(summary,dl);fingerprint.append(details);tr.append(fingerprint);
            const status=make('td');for(const id of d.findings){const b=make('button',id,'secondary report-chip');b.type='button';b.onclick=()=>{el('report-finding-'+id)?.scrollIntoView({block:'center'});};status.append(b);}
            status.append(make('small',d.unread?'Sin lectura':d.stale?'Lectura antigua (>24 h)':'Datos guardados',d.unread||d.stale?'report-pending':'report-muted'));
            tr.append(status);
            const action=make('td'),button=make('button','Ver ficha','secondary');button.type='button';button.onclick=()=>document.dispatchEvent(new CustomEvent('device-metadata-select',{detail:d.ref}));action.append(button);tr.append(action);
            return tr;
        }));
    }
    function render() {
        const s=report.summary;
        el('report-kpis').replaceChildren(...[['Placas',s.devices],['Con ficha tecnica',s.with_facts],['Correos compartidos',s.shared_email_groups],['Perfiles compartidos',s.shared_profile_groups],['Telefonos leidos',s.phone_accounts||0],['Cruces de telefono',s.shared_phone_groups||0],['Sin lectura',s.unread],['Lecturas antiguas',s.stale]].map(([label,value])=>{
            const card=make('div',undefined,'report-kpi');card.append(make('strong',String(value)),make('span',label));return card;
        }));
        const names=new Map(report.devices.map(d=>[d.ref,d]));
        el('report-findings').replaceChildren(...report.findings.map(f=>{
            const card=make('article',undefined,'report-finding '+(f.kind==='fingerprint_shared'?'report-technical':''));card.id='report-finding-'+f.id;
            card.append(make('h4',f.id+' - '+kindNames[f.kind]),make('p',f.value,'report-match-value'),make('p',levelNames[f.level],'report-evidence'),make('p',f.explanation));
            const chips=make('div',undefined,'report-links');
            for(const ref of f.refs){const d=names.get(ref);const b=make('button',(d.plate||'?')+' / '+d.name,'secondary report-chip');b.type='button';b.onclick=()=>{selectedRefs=new Set([ref]);showRows();el('report-count').scrollIntoView({block:'start'});};chips.append(b);}
            const group=make('button','Comparar las '+f.refs.length+' placas','secondary');group.type='button';group.onclick=()=>{selectedRefs=new Set(f.refs);showRows();el('report-count').scrollIntoView({block:'start'});};card.append(chips,group);return card;
        }));
        if(!report.findings.length)el('report-findings').append(make('p','Sin coincidencias en los datos disponibles. Revisa la cobertura de lecturas.'));
        showRows();
    }
    async function refresh(){
        if(busy)return;controls(true);el('report-status').textContent='Analizando datos guardados...';
        try {const response=await fetch('/api/device-report',{cache:'no-store'});if(!response.ok)throw new Error('No se pudo cargar el informe.');report=await response.json();selectedRefs=null;render();el('report-status').textContent='Corte: '+date(report.generated_at)+'. Fuente: lecturas guardadas. Exportaciones de toda la flota.';}
        catch(e){el('report-status').textContent=e.message;}
        finally{controls(false);}
    }
    async function download(kind){
        if(!report||busy)return;controls(true);el('report-status').textContent='Generando '+kind.toUpperCase()+' del corte guardado...';
        try{const response=await fetch('/api/device-report/'+report.snapshot_id+'/'+kind,{cache:'no-store'});if(!response.ok){const data=await response.json();throw new Error(data.detail||'No se pudo exportar el informe.');}
            const blob=await response.blob(),url=URL.createObjectURL(blob),a=make('a');a.href=url;a.download='cuentas-y-huellas-flota.'+kind;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);el('report-status').textContent='Descarga lista. Corte: '+date(report.generated_at)+'.';
        }catch(e){el('report-status').textContent=e.message;}finally{controls(false);}
    }
    el('report-refresh').onclick=refresh;el('report-search').oninput=showRows;el('report-filter').onchange=showRows;
    el('report-pdf').onclick=()=>download('pdf');el('report-xlsx').onclick=()=>download('xlsx');
    document.addEventListener('device-metadata-updated',()=>{if(!busy)refresh();});
    refresh();
})();
