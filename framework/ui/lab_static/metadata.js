/* Persisted metadata panel. No timer and no implicit device queries. */
(() => {
    const el = id => document.getElementById(id);
    const selector = el('metadata-device');
    if (!selector) return;
    let inventory = [], busy = false, initialized = false;
    const appNames = {google: 'Google / Gmail', tiktok: 'TikTok', x: 'X'};
    const labels = {read: 'Leido', partial: 'Parcial', failed: 'Fallo', not_read: 'Sin leer', unverified: 'Sin verificar'};
    const sources = {android_account_manager: 'Android', visible_own_profile_v1: 'Perfil propio visible'};
    const factNames = {'ro.product.manufacturer': 'Fabricante', 'ro.product.model': 'Modelo',
        'ro.product.device': 'Dispositivo', 'ro.product.cpu.abi': 'Arquitectura',
        'ro.build.version.release': 'Android', 'ro.build.version.sdk': 'SDK de Android',
        'ro.build.version.security_patch': 'Parche de seguridad', 'ro.build.fingerprint': 'Compilacion de Android',
        'persist.sys.locale': 'Idioma', 'persist.sys.timezone': 'Zona horaria',
        observed_config_sha256: 'Huella de configuracion observada'};
    const date = value => value ? new Date(value).toLocaleString('es-GT') : 'Sin verificar';
    const cell = value => { const td = document.createElement('td'); td.textContent = value; return td; };
    const displayName = ref => { const d = inventory.find(d => d.id === ref); return d?.panda_name || d?.alias || ref; };
    function controls() {
        const device = inventory.find(d => d.id === selector.value);
        const available = device && (device.metadata_readable || (device.association === 'ASOCIADA' && device.connection === 'CONECTADA'));
        el('metadata-read').disabled = busy || !available;
        el('metadata-connection').textContent = !device ? '' : available
            ? 'ADB disponible para lectura. ' + (device.association === 'ASOCIADA' ? 'Placa asociada en Panda.' : 'Sin asociacion Panda; se comprobara la identidad fisica por ADB.')
            : 'Lectura no disponible: no hay una ruta ADB verificada. Comprueba que la placa este encendida y conectada; usa Reintentar ahora en el listado. Consultar guardado sigue disponible.';
        el('metadata-load').disabled = busy || !selector.value;
        selector.disabled = busy;
    }
    function render(data) {
        const google = data.accounts.filter(a => a.app === 'google' && a.present).map(a => a.identifier).join(', ') || 'Sin verificar';
        const shown = [...data.accounts];
        for (const app of ['tiktok', 'x']) {
            if (!shown.some(a => a.app === app)) shown.push({device_ref: selector.value, app,
                identifier: 'Sin verificar', present: true, source: 'Sin lectura de perfil', last_seen: null, placeholder: true});
        }
        const rows = shown.map(a => {
            const tr = document.createElement('tr');
            tr.append(cell(displayName(a.device_ref)), cell(appNames[a.app] || a.app), cell(a.identifier));
            const linkCell = cell(a.app === 'google' ? 'No aplica' : 'Sin verificar');
            if (a.profile_url) {
                const link = document.createElement('a');
                const allowed = a.app === 'x' ? /^https:\/\/x\.com\/[A-Za-z0-9_]+$/ : /^https:\/\/www\.tiktok\.com\/@[A-Za-z0-9._]+$/;
                if (allowed.test(a.profile_url)) {
                    link.href = a.profile_url; link.textContent = a.profile_url;
                    link.target = '_blank'; link.rel = 'noopener noreferrer'; linkCell.replaceChildren(link);
                }
            }
            const old = Date.now() - Date.parse(a.last_seen) > 86400000;
            const state = a.placeholder ? 'Sin verificar' : !a.present ? 'No presente en la ultima lectura' : a.app === 'google' ? 'Cuenta en Android' : 'Perfil observado';
            tr.append(linkCell, cell(google), cell(a.linked_email || 'Sin verificar'),
                cell(state + (old ? ' - lectura antigua' : '') + ' / ' + (sources[a.source] || a.source)), cell(date(a.last_seen)));
            return tr;
        });
        el('metadata-accounts').replaceChildren(...rows);
        el('metadata-empty').hidden = data.accounts.length !== 0;
        el('metadata-empty').textContent = data.runs.length ? 'No se confirmaron cuentas en las lecturas guardadas. Revisa el historial para ver que partes se pudieron leer.' : 'Esta placa aun no tiene una lectura guardada. No es un fallo del fingerprint: todavia no se ha recopilado su ficha.';
        const fact = data.facts[0];
        el('metadata-facts-date').textContent = fact ? 'Observado: ' + date(fact.observed_at) : 'Sin ficha tecnica guardada.';
        const facts = [];
        for (const [key, value] of Object.entries(fact?.facts || {})) {
            const dt = document.createElement('dt'), dd = document.createElement('dd');
            dt.textContent = factNames[key] || key; dd.textContent = value; facts.push(dt, dd);
        }
        el('metadata-facts').replaceChildren(...facts);
        el('metadata-history').replaceChildren(...data.runs.map(run => {
            const tr = document.createElement('tr');
            const detail = cell('');
            const summary = document.createElement('span');
            summary.textContent = Object.entries(run.parts).map(([key, part]) => (appNames[key] || key) + ': ' + (labels[part.status] || part.status)).join(' / ');
            detail.append(summary);
            if (run.observed_accounts?.length || run.observed_facts) {
                const details = document.createElement('details'), title = document.createElement('summary'), content = document.createElement('pre');
                title.textContent = 'Ver lo observado en esta lectura';
                content.textContent = [
                    ...(run.observed_accounts || []).map(a => (appNames[a.app] || a.app) + ': ' + a.identifier),
                    ...Object.entries(run.observed_facts || {}).map(([key, value]) => (factNames[key] || key) + ': ' + value)
                ].join('\n');
                details.append(title, content); detail.append(details);
            }
            tr.append(cell(date(run.read_at)), cell(labels[run.status] || run.status), detail);
            return tr;
        }));
        const latest = data.runs[0];
        el('metadata-status').textContent = latest ? 'Ultima lectura: ' + date(latest.read_at) + ' - ' + (labels[latest.status] || latest.status) + '. ' + Object.entries(latest.parts).map(([key, part]) => (key === 'fingerprint' ? 'Ficha tecnica' : appNames[key] || key) + ': ' + (labels[part.status] || part.status)).join(' / ') : 'Aun no se ha leido esta placa.';
    }
    async function load(readDevice = false) {
        if (!selector.value || busy) return;
        busy = true; controls();
        el('metadata-status').textContent = readDevice ? 'Leyendo la placa seleccionada...' : 'Consultando la base de datos...';
        try {
            const url = readDevice ? '/api/device-metadata/' + selector.value + '/read' : '/api/device-metadata?ref=' + selector.value;
            const options = readDevice ? {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Lab-Action': 'device-metadata'},
                body: JSON.stringify({include_visible_profile: el('metadata-visible').checked})} : {};
            const response = await fetch(url, {...options, signal: AbortSignal.timeout(130000)});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || 'No se pudo consultar la placa.');
            render(data);
        } catch (error) {
            el('metadata-status').textContent = error.name === 'TimeoutError' ? 'La lectura excedio el tiempo disponible. Consulta lo guardado.' : error.message;
        } finally { busy = false; controls(); }
    }
    document.addEventListener('device-inventory', event => {
        inventory = event.detail || [];
        if (busy) return;
        const selected = selector.value;
        const keys = inventory.map(d => d.id + ':' + displayName(d.id)).join('|');
        if (selector.dataset.inventory !== keys) {
            selector.replaceChildren(...inventory.map(d => {
                const option = document.createElement('option'); option.value = d.id; option.textContent = displayName(d.id); return option;
            }));
            if (inventory.some(d => d.id === selected)) selector.value = selected;
            selector.dataset.inventory = keys;
        }
        controls();
        if (!initialized && selector.value) { initialized = true; load(); }
    });
    document.addEventListener('device-metadata-select', event => {
        if (!busy && inventory.some(d => d.id === event.detail)) { selector.value = event.detail; load(); }
        el('device-metadata-panel').scrollIntoView({block: 'start'});
    });
    el('metadata-jump').addEventListener('click', () => el('device-metadata-panel').scrollIntoView({block: 'start'}));
    selector.addEventListener('change', () => load());
    el('metadata-load').addEventListener('click', () => load());
    el('metadata-read').addEventListener('click', () => load(true));
    controls();
})();
