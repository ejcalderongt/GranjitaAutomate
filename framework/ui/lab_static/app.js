const $ = id => document.getElementById(id);
const labels = {
    idle: 'Listo', running: 'En curso', completed: 'Completado',
    cancelled: 'Cancelado', failed: 'Con fallo', unchecked: 'Sin comprobar',
    preflight: 'Verificando', blocked: 'Lote bloqueado', incident: 'Incidente detectado'
};
const networkLabels = {
    unchecked: ['--', 'Sin comprobar'], identity_unverified: ['--', 'Identidad sin verificar'],
    network_failed: ['Fallo', 'Excluida'], https_ok: ['HTTPS', 'Red verificada'],
    ping_ok: ['Ping', 'Conectividad basica']
};
const date = value => value ? new Date(value).toLocaleString('es-GT', {timeZone: 'America/Guatemala'}) : '--';
function connectionAge(value) {
    const seconds = Math.floor((Date.now() - Date.parse(value)) / 1000);
    if (!value || !Number.isFinite(seconds) || seconds < 0) return '--';
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor(seconds / 60);
    const elapsed = days ? days + ' d' : hours ? hours + ' h' : minutes ? minutes + ' min' : 'menos de 1 min';
    return date(value) + ' (hace ' + elapsed + ')';
}

async function api(path, method = 'GET') {
    const headers = method === 'POST' ? {'X-Lab-Action': 'synthetic'} : {};
    const response = await fetch(path, {method, headers});
    if (!response.ok) throw Error('Solicitud no disponible (' + response.status + ')');
    return response.json();
}

function renderDashboard(state) {
    $('overall').textContent = labels[state.state] || '--';
    for (const name of ['online', 'ready', 'alerts']) {
        $(name).textContent = state[name] ?? '--';
    }
    $('cost').textContent = state.estimated_usd == null
        ? '--' : 'USD ' + state.estimated_usd.toFixed(4);
    $('checked-at').textContent = state.checked_at
        ? 'Fecha del registro: ' + date(state.checked_at) : 'Sin registro de corrida.';
    $('inventory').replaceChildren(...state.devices.map(device => {
        const row = document.createElement('tr');
        const [network, status] = networkLabels[device.network];
        row.dataset.network = device.network;
        const profile = [device.app, device.locale, device.timezone];
        const pending = profile.includes('manual');
        const details = profile.map(value => value === 'ok' ? 'OK' : value === 'manual' ? 'Ajustar' : '--');
        row.dataset.pending = pending;
        for (const value of [device.alias, device.plate, network, ...details, date(device.last_run),
                            pending ? 'Requiere ajuste' : status]) {
            const cell = document.createElement('td');
            cell.textContent = value;
            row.appendChild(cell);
        }
        return row;
    }));
    $('inventory-status').textContent = state.devices.length ? '' : 'Aun no hay placas registradas.';
}

async function refresh() {
    try {
        const state = await api('/api/status');
        renderDashboard(state.dashboard);
        $('status').textContent = labels[state.status];
        $('reason').textContent = state.status === 'idle'
            ? 'Comprueba la politica con datos sinteticos.' : 'Estado de la verificacion sintetica.';
        $('verify').disabled = state.status === 'running';
        $('stop').disabled = state.status !== 'running';
        if ($('auditoria').hidden) return;
        const files = await api('/api/evidence');
        $('files').replaceChildren(...files.map(file => {
            const button = document.createElement('button');
            button.textContent = (file.synthetic ? 'SINTETICO / ' : 'REAL / ') + file.id;
            button.onclick = async () => {
                try {
                    const result = await api('/api/evidence/' + encodeURIComponent(file.id));
                    $('detail').textContent = JSON.stringify(result, null, 2);
                } catch (error) {
                    $('error').textContent = error.message;
                }
            };
            return button;
        }));
        if (!files.length) $('files').textContent = 'Aun no hay evidencia permitida.';
    } catch (error) {
        $('error').textContent = error.message;
    }
}

for (const action of ['verify', 'stop']) {
    $(action).onclick = async () => {
        try {
            await api('/api/actions/' + action, 'POST');
            await refresh();
        } catch (error) {
            $('error').textContent = error.message;
        }
    };
}
const steps = [...document.querySelectorAll('.step')];
const navigation = [...document.querySelectorAll('.steps a')];
function showStep() {
    const requested = location.hash.slice(1);
    const active = steps.some(step => step.id === requested) ? requested : 'resumen';
    for (const step of steps) step.hidden = step.id !== active;
    for (const link of navigation) {
        if (link.hash === '#' + active) link.setAttribute('aria-current', 'step');
        else link.removeAttribute('aria-current');
    }
    if (active === 'auditoria') refresh();
}
window.addEventListener('hashchange', showStep);
showStep();
refresh();
setInterval(refresh, 3000);


let health = {devices: [], limit: 5};
let selectedPlate = null;
const reconnectionActive = d => d.connection === 'RECONECTANDO' ||
    (d.network === 'SIN_INTERNET' && d.attempts > 0 && !d.persistent);
const healthLabels = {
    CONECTADA: 'Conectada', DESCONECTADA: 'Desconectada',
    RECONECTANDO: 'Reconectando', DESCONOCIDA: 'Desconocida',
    CON_INTERNET: 'Con internet', SIN_INTERNET: 'Sin internet',
    DESCONOCIDO: 'Desconocido', ASOCIADA: 'Asociada',
    PLACA_AUSENTE: 'Placa ausente', NO_ASOCIADA: 'Sin verificar'
};
function healthPriority(d) {
    if (d.persistent || d.network === 'SIN_INTERNET') return 0;
    if (d.slow || reconnectionActive(d) || d.connection === 'DESCONECTADA' && d.association !== 'PLACA_AUSENTE') return 1;
    if (d.connection === 'CONECTADA' && d.network === 'CON_INTERNET') return 2;
    return 3;
}
function renderHealth() {
    const rows = health.devices;
    const count = predicate => rows.filter(predicate).length;
    const current = health.checked_at && !health.error &&
        Date.now() - Date.parse(health.checked_at) <= 150000;
    $('live-online').textContent = current ? count(d => d.connection === 'CONECTADA') : '—';
    $('live-absent').textContent = current ? count(d => d.association === 'PLACA_AUSENTE') : '—';
    $('live-recovery').textContent = current ? count(reconnectionActive) : '—';
    $('live-at').textContent = current ? 'Último inventario: ' + date(health.checked_at)
        : 'Inventario en vivo sin confirmar.';
    $('network-evidence').textContent = current
        ? count(d => d.connection === 'CONECTADA' && d.probe === 'https_ok')
          + ' con HTTPS confirmado · '
          + count(d => d.connection === 'CONECTADA' && d.probe === 'ping_ok')
          + ' con ping confirmado · ' + count(d => d.network === 'SIN_INTERNET') + ' sin internet'
        : 'Comprobaciones recientes desde Android no disponibles.';
    $('recovery-limit').textContent = health.limit + ' intentos como máximo por serie.';
    $('health-summary').textContent = health.error
        ? 'Inventario temporalmente sin confirmar: ' + health.error.replaceAll('_', ' ').toLowerCase()
        : !current ? 'Inventario sin una lectura reciente. Consulta la última conexión por placa.'
        : count(d => d.connection === 'CONECTADA') + ' conectadas · '
          + count(d => d.network === 'SIN_INTERNET') + ' sin internet · '
          + count(d => d.association === 'PLACA_AUSENTE') + ' ausentes · '
          + count(reconnectionActive) + ' en recuperación';
    const filter = $('health-filter').value;
    const visible = rows.filter(d => filter === 'all' ||
        filter === 'issues' && (healthPriority(d) < 2 || d.association === 'PLACA_AUSENTE') ||
        filter === 'internet' && d.network === 'SIN_INTERNET' ||
        filter === 'absent' && d.association === 'PLACA_AUSENTE');
    visible.sort((a, b) => healthPriority(a) - healthPriority(b) || a.alias.localeCompare(b.alias));
    $('health-rows').replaceChildren(...visible.map(d => {
        const tr = document.createElement('tr');
        tr.dataset.health = healthPriority(d);
        for (const value of [d.alias + ' · ' + (d.tile || d.id),
            '🔌 ' + healthLabels[d.connection] + (d.persistent ? ' · Fallo persistente' : ''),
            '🌐 ' + (d.slow ? 'Internet lento' : d.probe === 'ping_ok' && d.network === 'CON_INTERNET' ? 'Con internet (ping)' : healthLabels[d.network]),
            healthLabels[d.association], connectionAge(d.last_adb_connection), connectionAge(d.last_seen), d.attempts + '/' + health.limit]) {
            const td = tr.insertCell();
            td.textContent = value;
        }
        const controls = tr.insertCell();
        const retry = document.createElement('button');
        retry.textContent = 'Reintentar ahora';
        retry.disabled = !d.registered || d.connection === 'CONECTADA' && d.network === 'CON_INTERNET';
        retry.onclick = async () => {
            retry.disabled = true;
            try {
                const res = await fetch('/api/device-health/' + encodeURIComponent(d.id) + '/retry',
                    {method: 'POST', headers: {'X-Lab-Action': 'reconnect'}});
                if (!res.ok) throw Error('No se pudo programar el reintento.');
                $('health-detail').hidden = false;
                $('health-detail').textContent = 'Reintento solicitado para ' + d.alias;
            } catch (err) { $('error').textContent = err.message; }
            finally { retry.disabled = false; }
        };
        const detail = document.createElement('button');
        detail.className = 'secondary';
        detail.textContent = 'Ver detalle';
        detail.onclick = () => { selectedPlate = d.id; renderHealthDetail(); };
        controls.append(retry, detail);
        return tr;
    }));
    renderHealthDetail();
}
const recoverySteps = {
    DIRECCION_OCUPADA: 'La dirección anterior responde con otra identidad. Conecta la placa esperada por USB de datos y revisa su IP actual.',
    USB_VERIFICADO: 'ADB reconoce la placa por USB. Selecciona solo esa placa en Panda, pulsa Habilitar en OTG, cambia a OTG y escanea su IP actual.',
    ADB_VERIFICADO_SIN_PANDA: 'ADB reconoce la identidad. En Panda, escanea la IP actual de esa placa.',
    CONECTAR_USB: 'Conecta la placa directamente por USB de datos y comprueba que Panda o ADB la reconozca.'
};
function renderHealthDetail() {
    const d = health.devices.find(row => row.id === selectedPlate);
    if (!d) return;
    $('health-detail').hidden = false;
    $('health-detail').textContent = [
        d.alias + ' · ' + d.id,
        'Motivo: ' + d.reason,
        ...(recoverySteps[d.recovery] ? [recoverySteps[d.recovery],
            'Después de escanear, pulsa Reintentar ahora para comprobar la identidad en vivo.'] : []),
        ...d.history.slice().reverse().map(h =>
            date(h.timestamp) + ' | ' + h.attempt + '/' + health.limit + ' | ' +
            h.result + ' | ' + h.reason + ' | ' + h.duration_ms + ' ms')
    ].join('\n');
}
async function refreshHealth() {
    try {
        const status = await api('/api/estado-global');
        health = status.panda;
        $('proxy-audit').textContent = status.proxy.configuration === 'valida'
            ? 'Proxy: configuración válida · salida desde Android sin acreditar'
            : 'Proxy: configuración sin validar';
        const counts = status.telemetry.counts;
        $('telemetry-summary').textContent = counts
            ? 'Último estado registrado: ' + counts.OK + ' OK · ' + counts.BLOQUEADA
              + ' bloqueadas · ' + counts.ERROR + ' con error. Hoy: '
              + status.telemetry.daily.scrolls + ' scrolls · ' + status.telemetry.daily.frenos + ' frenos'
            : 'Historial local sin datos disponibles';
        renderHealth();
    } catch {
        for (const id of ['live-online', 'live-absent', 'live-recovery']) $(id).textContent = '—';
        $('live-at').textContent = 'Inventario en vivo no disponible.';
        $('proxy-audit').textContent = 'Proxy: lectura no disponible';
        $('network-evidence').textContent = 'Comprobaciones desde Android no disponibles.';
        $('telemetry-summary').textContent = 'Historial local: lectura no disponible';
        $('health-summary').textContent = 'Sin respuesta del panel. Los datos visibles pueden estar desactualizados.';
    } finally {
        setTimeout(refreshHealth, 3000);
    }
}
$('health-filter').addEventListener('change', renderHealth);
refreshHealth();

// ==========================================
// NUEVAS FUNCIONES DE OPERADOR (Añadidas)
// ==========================================

async function iniciarCalentamientoReal() {
    const limiteInput = document.getElementById('limite-placas');
    const limite = parseInt(limiteInput.value, 10);
    const statusText = document.getElementById('status-calentador');

    if (isNaN(limite) || limite < 1) {
        alert("Por favor, introduce un número válido de placas.");
        return;
    }

    if (!confirm(`¿Estás seguro de que quieres iniciar el calentamiento real en ${limite} placas?`)) {
        return;
    }

    statusText.textContent = "Iniciando calentador...";
    statusText.style.color = "#d32f2f";

    try {
        const response = await fetch('/api/actions/lanzar-calentador', {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'X-Lab-Action': 'synthetic'
            },
            body: JSON.stringify({ limite: limite })
        });

        const data = await response.json();

        if (response.ok) {
            statusText.textContent = "✅ " + data.mensaje + " (Revisa la ventana negra de consola).";
            statusText.style.color = "green";
        } else {
            statusText.textContent = "❌ Error: " + (data.detail || data.mensaje || "Desconocido");
            statusText.style.color = "red";
        }
    } catch (error) {
        statusText.textContent = "❌ Error de red: " + error.message;
        statusText.style.color = "red";
    }
}

async function reiniciarPanelReal() {
    if (!confirm("¿Seguro que quieres reiniciar el servidor del panel? Se desconectará por unos segundos.")) {
        return;
    }

    const statusText = document.getElementById('status-reinicio');
    statusText.textContent = "Enviando orden de reinicio...";
    statusText.style.color = "orange";

    try {
        const response = await fetch('/api/actions/reiniciar-panel', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });

        const data = await response.json();

        if (response.ok) {
            statusText.textContent = "✅ " + data.mensaje;
            statusText.style.color = "green";
            
            // Esperamos 5 segundos y recargamos la página
            setTimeout(() => {
                window.location.reload();
            }, 5000);
        } else {
            statusText.textContent = "❌ Error: " + (data.detail || data.mensaje);
            statusText.style.color = "red";
        }
    } catch (error) {
        statusText.textContent = "❌ Error de red: " + error.message;
        statusText.style.color = "red";
    }
}