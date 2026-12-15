const $ = id => document.getElementById(id);
$('panel-help')?.addEventListener('click', () => $('help-dialog').showModal());
document.querySelector('.skip-link')?.addEventListener('click', event => {
    event.preventDefault();
    $('contenido').focus();
});
// Step audit is isolated from existing telemetry and interaction history.
(() => {
    let generation = 0;
    let loading = false;
    let rendered = '';
    const evidenceLabels = {comando: 'Comando ADB', contexto_modelo: 'Lectura del modelo',
        sin_confirmar: 'Sin confirmar', simulada: 'Simulada'};
    const actionLabels = {apertura: 'Apertura', busqueda: 'Búsqueda', captura: 'Captura',
        vision: 'Visión', scroll: 'Scroll', like: 'Like', retweet: 'Retweet',
        comentario: 'Comentario', espera: 'Espera', ciclo: 'Ciclo'};
    const traceDate = new Intl.DateTimeFormat('es-GT', {
        timeZone: 'America/Guatemala', year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
    });
    function cell(row, label, value, className = '') {
        const element = row.insertCell();
        element.dataset.label = label;
        if (className) {
            const badge = document.createElement('span');
            badge.className = className;
            badge.textContent = value;
            element.append(badge);
        } else if (value != null) {
            element.textContent = value;
        }
        return element;
    }
    async function refreshTraces(manual = false) {
        if (!$('trazas') || location.hash !== '#trazas' || (loading && !manual)) return;
        loading = true;
        const current = ++generation;
        const filters = new URLSearchParams();
        if ($('trace-app').value) filters.set('app', $('trace-app').value);
        if ($('trace-errors').checked) filters.set('solo_errores', 'true');
        if ($('trace-source').value) filters.set('simulado', $('trace-source').value);
        try {
            const data = await api('/api/trazas?' + filters);
            if (current !== generation) return;
            $('trace-error').textContent = '';
            const stamp = JSON.stringify(data);
            if (stamp === rendered && !manual) return;
            rendered = stamp;
            const events = data.trazas;
            const open = new Set([...$('trace-rows').querySelectorAll('details[open]')].map(item => item.dataset.event));
            $('trace-count').textContent = events.length;
            $('trace-success').textContent = events.filter(event => event.resultado === 'exito').length;
            $('trace-failures').textContent = events.filter(event => event.resultado === 'fallo').length;
            $('trace-simulated').textContent = events.filter(event => event.simulado).length;
            $('trace-empty').hidden = events.length > 0;
            $('trace-rows').replaceChildren(...events.map(event => {
                const row = document.createElement('tr');
                row.dataset.resultado = event.resultado;
                const moment = new Date(event.timestamp);
                cell(row, 'Fecha y hora', Number.isNaN(moment.valueOf()) ? '—' : traceDate.format(moment));
                cell(row, 'Placa', event.serial);
                cell(row, 'App', event.app === 'tiktok' ? 'TikTok' : 'X', 'data-tag');
                cell(row, 'Acción', actionLabels[event.accion] || event.accion);
                cell(row, 'Resultado', event.resultado === 'fallo' ? 'Fallo' : 'Completado', 'data-tag result-tag');
                cell(row, 'Evidencia', event.simulado ? 'Simulada' : (evidenceLabels[event.evidencia] || event.evidencia));
                const detail = cell(row, 'Detalle', event.detalle === 'SYNTHETIC_FIXTURE' ? 'Evento de prueba' : event.detalle, 'trace-code');
                detail.title = event.detalle || '';
                cell(row, 'Duración', Number.isFinite(event.tiempo_ms) ? event.tiempo_ms + ' ms' : '—');
                const vision = cell(row, 'Visión');
                if (event.vision_raw || event.vision_invalida) {
                    const details = document.createElement('details');
                    details.dataset.event = event.event_id;
                    details.open = open.has(details.dataset.event);
                    const summary = document.createElement('summary'); summary.textContent = 'Ver contexto';
                    const body = document.createElement('pre');
                    body.textContent = JSON.stringify({respuesta: event.vision_raw || 'Esquema rechazado; texto omitido',
                        sha256: event.vision_sha256, run_id: event.run_id}, null, 2);
                    details.append(summary, body);
                    vision.append(details);
                } else {
                    vision.textContent = '—';
                }
                return row;
            }));
            $('trace-status').textContent = 'Hasta 100 eventos recientes · Actualización automática' +
                (data.invalidas ? ' · Líneas inválidas: ' + data.invalidas : '');
        } catch (error) {
            if (current === generation) $('trace-error').textContent = error.message;
        } finally {
            if (current === generation) loading = false;
        }
    }
    for (const id of ['trace-app', 'trace-errors', 'trace-source']) {
        if ($(id)) $(id).addEventListener('change', () => refreshTraces(true));
    }
    if ($('trace-refresh')) $('trace-refresh').addEventListener('click', () => refreshTraces(true));
    window.addEventListener('hashchange', () => refreshTraces());
    window.addEventListener('DOMContentLoaded', () => refreshTraces());
    setInterval(refreshTraces, 5000);
    for (const [prefix, app] of [['tt', 'tiktok'], ['x', 'x']]) {
        if (!$(prefix + '-consumo-qa')) continue;
        $(prefix + '-consumo-qa').addEventListener('click', async () => {
            const button = $(prefix + '-consumo-qa');
            button.disabled = true;
            try {
                const response = await fetch('/api/actions/consumo-qa', {method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({app, palabra_clave: $(prefix + '-palabra-clave').value.trim()})});
                const result = await response.json();
                if (!response.ok) throw Error('Usa una palabra clave ASCII de 1 a 80 caracteres.');
                $(prefix + '-consumo-status').textContent = 'Ensayo simulado registrado: ' + result.eventos + ' pasos. Consulta Trazas.';
            } catch (error) { $(prefix + '-consumo-status').textContent = error.message; }
            finally { button.disabled = false; }
        });
    }
    if ($('x-modo')) $('x-modo').addEventListener('change', () => {
        $('x-campana-qa').hidden = $('x-modo').value !== 'campana';
    });
})();
let xPending = false;
async function refreshX() {
    if (!$('operador-x') || location.hash !== '#operador-x') return;
    try {
        const data = await api('/api/telemetria_x');
        $('x-status').textContent = 'X: ' + data.execution_status;
        $('x-iniciar').disabled = xPending || data.execution_status === 'running';
        $('x-resumen').textContent = Object.entries(data.resumen).map(([key, value]) => key + ': ' + value).join(' · ');
        $('x-rows').replaceChildren(...data.placas.map(plate => {
            const row = document.createElement('tr');
            for (const value of [plate.serial, plate.estado, plate.simulado ? 'SIMULACIÓN' : 'Intentos reales', plate.scrolls, plate.likes, plate.retweets, plate.comentarios]) {
                const cell = document.createElement('td');
                cell.textContent = value;
                row.appendChild(cell);
            }
            return row;
        }));
        $('x-error').textContent = '';
    } catch (error) { $('x-error').textContent = error.message; }
}
if ($('x-form')) {
    $('x-form').addEventListener('submit', async event => {
        event.preventDefault();
        if (xPending) return;
        xPending = true;
        $('x-iniciar').disabled = true;
        try {
            const body = {modo: $('x-modo').value, limite: Number($('x-limite').value),
                tweets: Number($('x-tweets').value), simulado: $('x-simulado').checked,
                acciones: ['like', 'retweet', 'comentar'].filter(key => $('x-' + key).checked),
                comentario: $('x-comentario').value, coordenadas_calibradas: $('x-calibrado').checked};
            if ($('x-serial').value.trim()) body.serial_especifico = $('x-serial').value.trim();
            const response = await fetch('/api/actions/x/lanzar', {method: 'POST',
                headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
            const result = await response.json();
            if (!response.ok) throw Error(typeof result.detail === 'string' ? result.detail : 'Revisa los campos de X.');
            $('x-status').textContent = body.simulado ? 'X: simulación iniciada' : 'X: ejecución real iniciada';
            $('x-error').textContent = '';
        } catch (error) { $('x-error').textContent = error.message; }
        finally { xPending = false; $('x-iniciar').disabled = false; }
        await refreshX();
    });
    window.addEventListener('hashchange', refreshX);
    setInterval(refreshX, 5000);
    window.addEventListener('DOMContentLoaded', refreshX);
}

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
    let response;
    try {
        response = await fetch(path, {method, headers, signal: AbortSignal.timeout(6000)});
    } catch (error) {
        console.warn('Panel: fallo de conexión', method, path, error.name);
        throw Error('Sin respuesta de ' + path + '.');
    }
    if (!response.ok) throw Error('Solicitud no disponible (' + response.status + ')');
    return response.json();
}

(() => {
    if (!$('network-diagnosis')) return;
    const states = {
        https: 'HTTPS comprobado',
        ping: 'Solo ping comprobado',
        no_internet: 'Sin internet',
        no_adb: 'Sin ADB',
        unverified: 'Sin comprobar'
    };
    const healthy = state => state === 'https' || state === 'ping';
    const failed = state => state === 'no_adb' || state === 'no_internet';
    const duration = 900_000;
    let observation = null;
    let timer = null;
    let pending = false;

    function renderDiagnosis(data) {
        const recent = data.inventory === 'vigente';
        $('diagnosis-status').textContent = recent
            ? 'Inventario del monitor: ' + date(data.checked_at)
            : 'Inventario reciente no disponible.';
        $('diagnosis-proxy').textContent = (data.proxy_configuration === 'valida'
            ? 'Configuraci\u00f3n local del proxy v\u00e1lida.'
            : 'Configuraci\u00f3n local del proxy sin validar.') + ' Salida por proxy de Android: sin acreditar.';
        for (const key of Object.keys(states)) {
            $('diagnosis-' + key).textContent = recent ? data.counts[key] : '\u2014';
        }
        $('diagnosis-rows').replaceChildren(...data.plates.map(plate => {
            const row = document.createElement('tr');
            row.insertCell().textContent = plate.label;
            row.insertCell().textContent = states[plate.state];
            return row;
        }));
    }

    function addSample(session, data) {
        const stamp = Date.parse(data.checked_at);
        if (data.inventory !== 'vigente' || !Number.isFinite(stamp) || stamp <= session.lastStamp) return;
        const current = new Map(data.plates.map(plate => [plate.id, plate.state]));
        const changes = [];
        for (const plate of data.plates) {
            const previous = session.states.get(plate.id);
            if (healthy(previous) && failed(plate.state)) {
                session.losses += 1;
                changes.push([plate.label, 'P\u00e9rdida: ' + states[plate.state]]);
            } else if (failed(previous) && healthy(plate.state)) {
                session.recoveries += 1;
                changes.push([plate.label, 'Recuperaci\u00f3n: ' + states[plate.state]]);
            }
        }
        session.states = current;
        session.lastStamp = stamp;
        session.samples += 1;
        $('observation-samples').textContent = session.samples;
        $('observation-losses').textContent = session.losses;
        $('observation-recoveries').textContent = session.recoveries;
        const rows = $('observation-rows');
        for (const [plate, message] of changes) {
            const row = rows.insertRow(0);
            for (const value of [date(data.checked_at), plate, message]) row.insertCell().textContent = value;
        }
        while (rows.rows.length > 40) rows.deleteRow(-1);
        $('observation-table').hidden = rows.rows.length === 0;
        $('observation-empty').hidden = rows.rows.length > 0;
    }

    async function readDiagnosis() {
        if (pending) return;
        pending = true;
        $('diagnosis-check').disabled = true;
        try {
            const data = await api('/api/red/diagnostico');
            $('diagnosis-error').textContent = '';
            renderDiagnosis(data);
            if (observation && performance.now() < observation.deadline) addSample(observation, data);
        } catch {
            $('diagnosis-error').textContent = 'Lectura no disponible. Los datos anteriores pueden estar desactualizados.';
        } finally {
            pending = false;
            $('diagnosis-check').disabled = false;
        }
    }

    function stopObservation(complete) {
        const samples = observation?.samples || 0;
        observation = null;
        clearInterval(timer);
        $('observation-start').disabled = false;
        $('observation-stop').disabled = true;
        $('observation-status').textContent = (complete ? 'Observaci\u00f3n completada.' : 'Observaci\u00f3n detenida.') +
            (samples < 2 ? ' Lecturas insuficientes para comparar la conectividad.' : '');
    }

    function tick() {
        const now = performance.now();
        const left = Math.max(0, Math.ceil((observation.deadline - now) / 1000));
        $('observation-progress').value = 900 - left;
        $('observation-time').textContent = Math.floor(left / 60) + ':' + String(left % 60).padStart(2, '0');
        if (!left) {
            stopObservation(true);
        } else if (now >= observation.nextRead) {
            observation.nextRead = now + 10_000;
            readDiagnosis();
        }
    }

    $('diagnosis-check').addEventListener('click', readDiagnosis);
    $('observation-start').addEventListener('click', () => {
        observation = {deadline: performance.now() + duration, nextRead: 0, lastStamp: -Infinity,
            states: new Map(), samples: 0, losses: 0, recoveries: 0};
        $('observation-results').hidden = false;
        $('observation-start').disabled = true;
        $('observation-stop').disabled = false;
        $('observation-status').textContent = 'Observaci\u00f3n activa. Conserva abierta esta pesta\u00f1a.';
        $('observation-rows').replaceChildren();
        $('observation-table').hidden = true;
        $('observation-empty').hidden = false;
        for (const id of ['observation-samples', 'observation-losses', 'observation-recoveries']) $(id).textContent = 0;
        timer = setInterval(tick, 1000);
        tick();
    });
    $('observation-stop').addEventListener('click', () => stopObservation(false));
    const enter = () => { if (location.hash === '#red') readDiagnosis(); };
    window.addEventListener('DOMContentLoaded', enter);
    window.addEventListener('hashchange', enter);
})();

(() => {
    if (!$('farm-period')) return;
    const platforms = ['tiktok', 'x'];
    const fields = ['total', 'likes', 'comments', 'retweets', 'devices', 'failed'];
    const runLabels = {idle: 'Sin tanda activa', running: 'Tanda en curso', completed: 'Tanda terminada', error: 'Tanda con error'};
    const dayFormat = new Intl.DateTimeFormat('es-GT', {day: 'numeric', month: 'short', timeZone: 'UTC'});
    const formatDay = day => dayFormat.format(new Date(day + 'T12:00:00Z'));
    let generation = 0;
    let busy = false;
    let signature = '';

    function drawTrend(activity, recorded) {
        const entries = Object.entries(activity);
        const max = Math.max(0, ...entries.flatMap(([, counts]) => platforms.map(app => counts[app].total)));
        $('farm-chart').hidden = max === 0;
        $('farm-chart-empty').hidden = max !== 0;
        $('farm-chart-details').hidden = max === 0;
        $('farm-trend-scale').hidden = max === 0;
        $('farm-trend-scale').textContent = 'Máximo diario: ' + max;
        if (!max) {
            $('farm-chart-empty').textContent = recorded
                ? 'No hay intentos reales registrados en este periodo.'
                : 'Aun no hay un historial de interacciones disponible.';
            $('farm-chart').replaceChildren();
            $('farm-days').replaceChildren();
            return;
        }
        const columns = [];
        const tableRows = [];
        for (const [day, counts] of entries) {
            const label = formatDay(day);
            const column = document.createElement('div');
            column.className = 'farm-day';
            const bars = document.createElement('div');
            bars.className = 'farm-bars';
            const row = document.createElement('tr');
            row.insertCell().textContent = label;
            for (const app of platforms) {
                const value = counts[app].total;
                const bar = document.createElement('div');
                bar.className = 'farm-bar farm-' + app;
                const meter = document.createElement('progress');
                const description = label + ' · ' + (app === 'tiktok' ? 'TikTok' : 'X') + ': ' + value;
                meter.max = max;
                meter.value = value;
                meter.setAttribute('aria-label', description);
                bar.title = description;
                bar.append(meter);
                bars.append(bar);
                row.insertCell().textContent = value;
            }
            const caption = document.createElement('span');
            caption.textContent = label;
            column.append(bars, caption);
            columns.push(column);
            tableRows.push(row);
        }
        $('farm-chart').replaceChildren(...columns);
        $('farm-days').replaceChildren(...tableRows);
    }

    async function refreshFarm(manual = false) {
        if ($('resumen').hidden || (busy && !manual)) return;
        const current = ++generation;
        busy = true;
        try {
            const data = await api('/api/resumen-operativo?days=' + $('farm-period').value);
            if (current !== generation) return;
            $('farm-work-status').textContent = data.recorded
                ? formatDay(data.today) + ' · Guatemala · Intentos registrados, sin simulaciones.'
                : 'El historial detallado aun no tiene registros disponibles.';
            for (const app of platforms) {
                const run = $('farm-' + app + '-run');
                const status = data.executions[app];
                const label = runLabels[status] || 'Estado sin confirmar';
                run.textContent = app === 'x' && data.x_simulated ? label + ' · simulada' : label;
                run.dataset.tone = status;
                $('farm-' + app + '-scrolls').textContent = data.scrolls?.[app] ?? '—';
                for (const field of fields) {
                    const target = $('farm-' + app + '-' + field);
                    if (target) target.textContent = data.recorded ? data.activity[data.today][app][field] : '—';
                }
            }
            const panel = $('farm-tiktok-progress');
            const progress = data.tiktok_progress;
            panel.hidden = !progress?.total || data.executions.tiktok !== 'running';
            if (!panel.hidden) {
                const bar = panel.querySelector('progress');
                bar.max = progress.total;
                bar.value = progress.terminadas;
                panel.querySelector('p').textContent = progress.terminadas + ' de ' + progress.total + ' placas terminadas';
            }
            const upcoming = JSON.stringify([data.recorded, data.activity]);
            if (upcoming !== signature) {
                drawTrend(data.activity, data.recorded);
                signature = upcoming;
            }
        } catch {
            if (current === generation) {
                $('farm-work-status').textContent = 'Historial no disponible. Los datos visibles pueden estar desactualizados.';
            }
        } finally {
            if (current === generation) busy = false;
        }
    }
    $('farm-period').addEventListener('change', () => refreshFarm(true));
    window.addEventListener('DOMContentLoaded', () => refreshFarm());
    window.addEventListener('hashchange', () => setTimeout(refreshFarm, 0));
    setInterval(refreshFarm, 12000);
})();

function renderDashboard(state) {
    if(!$('overall')) return;
    $('overall').textContent = labels[state.state] || '--';
    if ($('history-explanation')) $('history-explanation').textContent = state.state === 'cancelled' ? 'Registro historico: la corrida termino cancelada. No describe la conexion actual. El informe disponible no acredita quien la detuvo ni el motivo.' : 'Resultado historico independiente del inventario en vivo.';
    for (const name of ['online', 'ready', 'alerts']) {
        $(name).textContent = state[name] ?? '--';
    }
    $('cost').textContent = state.estimated_usd == null ? '--' : 'USD ' + state.estimated_usd.toFixed(4);
    $('checked-at').textContent = state.checked_at ? 'Fecha del registro: ' + date(state.checked_at) : 'Sin registro de corrida.';

    if($('inventory')) {
        $('inventory').replaceChildren(...state.devices.map(device => {
            const row = document.createElement('tr');
            const [network, status] = networkLabels[device.network];
            row.dataset.network = device.network;
            const profile = [device.app, device.locale, device.timezone];
            const pending = profile.includes('manual');
            const details = profile.map(value => value === 'ok' ? 'OK' : value === 'manual' ? 'Ajustar' : '--');
            row.dataset.pending = pending;
            const observed = health.devices.find(plate => plate.id === device.device_ref);
            for (const value of [observed?.panda_name || device.alias, device.plate, network, ...details, date(device.last_run),
                                pending ? 'Requiere ajuste' : status]) {
                const cell = document.createElement('td');
                cell.textContent = value;
                row.appendChild(cell);
            }
            return row;
        }));
        $('inventory-status').textContent = state.devices.length ? '' : 'Aun no hay placas registradas.';
    }
}

async function refresh() {
    try {
        const state = await api('/api/status');
        if ($('error')) $('error').textContent = '';
        renderDashboard(state.dashboard);
        if($('status')) $('status').textContent = labels[state.status];
        if($('reason')) $('reason').textContent = state.status === 'idle' ? 'Comprueba la politica con datos sinteticos.' : 'Estado de la verificacion sintetica.';
        if($('verify')) $('verify').disabled = state.status === 'running';
        if($('stop')) $('stop').disabled = state.status !== 'running';

        if ($('auditoria') && $('auditoria').hidden) return;
        const files = await api('/api/evidence');
        if($('files')) {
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
        }
    } catch (error) {
        if($('error')) $('error').textContent = error.message;
    }
}

for (const action of ['verify', 'stop']) {
    if($(action)) {
        $(action).onclick = async () => {
            try {
                await api('/api/actions/' + action, 'POST');
                await refresh();
            } catch (error) {
                $('error').textContent = error.message;
            }
        };
    }
}

const steps = [...document.querySelectorAll('.step')];
const navigation = [...document.querySelectorAll('.steps a')];
function toggleNavigation(open) {
    $('nav-toggle')?.setAttribute('aria-expanded', String(open));
    if ($('workspace-nav')) $('workspace-nav').dataset.open = String(open);
}
$('nav-toggle')?.addEventListener('click', () => toggleNavigation($('nav-toggle').getAttribute('aria-expanded') !== 'true'));
for (const link of navigation) {
    link.addEventListener('click', () => toggleNavigation(false));
}
function showStep() {
    const requested = location.hash.slice(1);
    const active = steps.some(step => step.id === requested) ? requested : 'resumen';
    for (const step of steps) step.hidden = step.id !== active;
    for (const link of navigation) {
        if (link.hash === '#' + active) {
            link.setAttribute('aria-current', 'step');
            const group = link.closest('.advanced-menu');
            if (group) group.open = true;
        } else {
            link.removeAttribute('aria-current');
        }
    }
    if (active === 'auditoria') refresh();
}
window.addEventListener('hashchange', () => {
    showStep();
    toggleNavigation(false);
    window.scrollTo(0, 0);
});
showStep();
setInterval(refresh, 3000);

let health = {devices: [], limit: 5};
let selectedPlate = null;
const reconnectionActive = d => d.connection === 'RECONECTANDO' || (d.network === 'SIN_INTERNET' && d.attempts > 0 && !d.persistent);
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
const pendingVpnChanges = new Map();
let vpnCatalogAvailable = false;

function renderVpnControl(device) {
    const label = document.createElement('label');
    label.append('VPN configurada ');
    const field = document.createElement('select');
    for (const [value, text] of [['no', 'No'], ['yes', 'Sí']]) {
        const option = document.createElement('option');
        option.value = value;
        option.textContent = text;
        field.append(option);
    }
    const vpnValue = value => value === true ? 'yes' : 'no';
    field.value = pendingVpnChanges.get(device.id) ?? vpnValue(device.vpn_configured);
    field.disabled = !vpnCatalogAvailable || pendingVpnChanges.has(device.id);
    field.addEventListener('change', async () => {
        const value = field.value;
        pendingVpnChanges.set(device.id, value);
        field.disabled = true;
        try {
            const response = await fetch('/api/device-health/' + encodeURIComponent(device.id) + '/vpn', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json', 'X-Lab-Action': 'device-vpn' },
                body: JSON.stringify({ configured: value === 'yes' }),
                signal: AbortSignal.timeout(4500),
            });
            if (!response.ok) throw new Error('No se pudo guardar el estado VPN.');
            const saved = (await response.json()).vpn_configured;
            device.vpn_configured = saved;
            const latest = health.devices.find(plate => plate.id === device.id);
            if (latest) latest.vpn_configured = saved;
            field.value = vpnValue(saved);
        } catch (error) {
            field.value = vpnValue(device.vpn_configured);
            window.alert(error.message);
        } finally {
            pendingVpnChanges.delete(device.id);
            const current = $('health-rows').contains(field);
            if (current) field.disabled = !vpnCatalogAvailable;
            else renderHealth();
        }
    });
    label.append(field);
    return label;
}

function deviceDisplayName(device) {
    return device.panda_name || device.alias || device.id;
}

function renderHealth() {
    if(!$('health-rows')) return;
    document.dispatchEvent(new CustomEvent('device-inventory', {detail: health.devices}));
    const rows = health.devices;
    const count = predicate => rows.filter(predicate).length;
    const current = health.checked_at && !health.error && Date.now() - Date.parse(health.checked_at) <= 150000;
    const connected = count(d => d.connection === 'CONECTADA');
    if($('live-online')) $('live-online').textContent = current ? connected : '—';
    const coverage = $('live-coverage');
    if (coverage) {
        coverage.hidden = !current || rows.length === 0;
        if (!coverage.hidden) {
            const progress = coverage.querySelector('progress');
            progress.max = rows.length;
            progress.value = connected;
            coverage.querySelector('small').textContent = 'de ' + rows.length + ' placas en el inventario reciente';
        }
    }
    if($('live-network')) $('live-network').textContent = current ? count(d => d.connection === 'CONECTADA' && d.probe === 'https_ok') : '—';
    if($('live-absent')) $('live-absent').textContent = current ? count(d => d.association === 'PLACA_AUSENTE') : '—';
    if($('live-recovery')) $('live-recovery').textContent = current ? count(reconnectionActive) : '—';
    if($('live-at')) $('live-at').textContent = current ? 'Último inventario: ' + date(health.checked_at) : 'Inventario en vivo sin confirmar.';
    if($('network-evidence')) $('network-evidence').textContent = current ? count(d => d.connection === 'CONECTADA' && d.probe === 'https_ok') + ' con HTTPS confirmado · ' + count(d => d.connection === 'CONECTADA' && d.probe === 'ping_ok') + ' con ping confirmado · ' + count(d => d.network === 'SIN_INTERNET') + ' sin internet' : 'Comprobaciones recientes desde Android no disponibles.';
    if($('recovery-limit')) $('recovery-limit').textContent = health.limit + ' intentos como máximo por serie.';
    if($('health-summary')) $('health-summary').textContent = health.error ? 'Inventario temporalmente sin confirmar: ' + health.error.replaceAll('_', ' ').toLowerCase() : !current ? 'Inventario sin una lectura reciente. Consulta la última conexión por placa.' : count(d => d.connection === 'CONECTADA') + ' conectadas · ' + count(d => d.network === 'SIN_INTERNET') + ' sin internet · ' + count(d => d.association === 'PLACA_AUSENTE') + ' ausentes · ' + count(reconnectionActive) + ' en recuperación';

    const filter = $('health-filter').value;
    const visible = rows.filter(d => filter === 'all' || filter === 'issues' && (healthPriority(d) < 2 || d.association === 'PLACA_AUSENTE') || filter === 'internet' && d.network === 'SIN_INTERNET' || filter === 'absent' && d.association === 'PLACA_AUSENTE');
    visible.sort((a, b) => healthPriority(a) - healthPriority(b) || deviceDisplayName(a).localeCompare(deviceDisplayName(b), 'es'));

    $('health-rows').replaceChildren(...visible.map(d => {
        const tr = document.createElement('tr');
        tr.dataset.health = healthPriority(d);
        for (const value of [deviceDisplayName(d) + ' · ' + (d.tile || d.id), '🔌 ' + healthLabels[d.connection] + (d.persistent ? ' · Fallo persistente' : ''), '🌐 ' + (d.slow ? 'Internet lento' : d.probe === 'ping_ok' && d.network === 'CON_INTERNET' ? 'Con internet (ping)' : healthLabels[d.network]), healthLabels[d.association], connectionAge(d.last_adb_connection), connectionAge(d.last_seen), d.attempts + '/' + health.limit]) {
            const td = tr.insertCell();
            td.textContent = value;
        }
        {
            const copyAddress = document.createElement('button');
            copyAddress.type = 'button';
            copyAddress.className = 'secondary';
            copyAddress.textContent = 'Copiar IP:puerto';
            copyAddress.setAttribute('aria-label', 'Copiar IP y puerto de ' + deviceDisplayName(d));
            copyAddress.disabled = !d.adb_address;
            copyAddress.title = d.adb_address || 'El panel aún no tiene una dirección TCP confirmada para esta placa.';
            copyAddress.addEventListener('click', async () => {
                try {
                    await navigator.clipboard.writeText(d.adb_address);
                    copyAddress.textContent = 'Copiado';
                } catch {
                    window.prompt('Copia la IP y el puerto de la placa:', d.adb_address);
                }
            });
            tr.cells[1].append(' ', copyAddress);
        }
        if (d.panda_name && d.alias && d.alias !== d.panda_name) {
            tr.cells[0].title = 'Alias local: ' + d.alias;
        }
        tr.cells[0].append(document.createElement('br'), renderVpnControl(d));
        const controls = tr.insertCell();
        const retry = document.createElement('button');
        retry.textContent = 'Reintentar ahora';
        retry.disabled = !d.registered || d.connection === 'CONECTADA' && d.network === 'CON_INTERNET';
        retry.onclick = async () => {
            retry.disabled = true;
            try {
                const res = await fetch('/api/device-health/' + encodeURIComponent(d.id) + '/retry', {method: 'POST', headers: {'X-Lab-Action': 'reconnect'}});
                if (!res.ok) throw Error('No se pudo programar el reintento.');
                $('health-detail').hidden = false;
                $('health-detail').textContent = 'Reintento solicitado para ' + deviceDisplayName(d);
            } catch (err) { $('error').textContent = err.message; }
            finally { retry.disabled = false; }
        };
        const detail = document.createElement('button');
        detail.className = 'secondary';
        detail.textContent = 'Ver detalle';
        detail.onclick = () => { selectedPlate = d.id; renderHealthDetail(); document.dispatchEvent(new CustomEvent('device-metadata-select', {detail: d.id})); };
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
        deviceDisplayName(d) + ' · ' + d.id,
        'Motivo: ' + d.reason,
        ...(recoverySteps[d.recovery] ? [recoverySteps[d.recovery], 'Después de escanear, pulsa Reintentar ahora para comprobar la identidad en vivo.'] : []),
        ...d.history.slice().reverse().map(h => date(h.timestamp) + ' | ' + h.attempt + '/' + health.limit + ' | ' + h.result + ' | ' + h.reason + ' | ' + h.duration_ms + ' ms')
    ].join('\n');
}
async function refreshHealth() {
    try {
        const status = await api('/api/estado-global');
        health = status.panda;
        vpnCatalogAvailable = status.vpn_catalog_available === true;
        if($('proxy-audit')) $('proxy-audit').textContent = status.proxy.configuration === 'valida' ? 'Proxy: configuración válida · salida desde Android sin acreditar' : 'Proxy: configuración sin validar';
        if ($('proxy-plates')) {
            const table = document.createElement('table');
            for (const d of health.devices) {
                const row = document.createElement('tr');
                for (const value of [deviceDisplayName(d), 'Proxy vigente: sin lectura acreditada', d.vpn_configured ? 'VPN declarada por operador' : 'VPN no declarada']) {
                    const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
                }
                table.append(row);
            }
            $('proxy-plates').replaceChildren(table);
        }
        const counts = status.telemetry.counts;
        if($('telemetry-summary')) $('telemetry-summary').textContent = counts ? 'Último estado registrado: ' + counts.OK + ' OK · ' + counts.BLOQUEADA + ' bloqueadas · ' + counts.ERROR + ' con error. Hoy: ' + status.telemetry.daily.scrolls + ' scrolls · ' + status.telemetry.daily.frenos + ' frenos' : 'Historial local sin datos disponibles';
        renderHealth();
    } catch {
        vpnCatalogAvailable = false;
        for (const id of ['live-online', 'live-network', 'live-absent', 'live-recovery']) if($(id)) $(id).textContent = '—';
        if($('live-coverage')) $('live-coverage').hidden = true;
        if($('live-at')) $('live-at').textContent = 'Inventario en vivo no disponible.';
        if($('proxy-audit')) $('proxy-audit').textContent = 'Proxy: lectura no disponible';
        if($('network-evidence')) $('network-evidence').textContent = 'Comprobaciones desde Android no disponibles.';
        if($('telemetry-summary')) $('telemetry-summary').textContent = 'Historial local: lectura no disponible';
        if($('health-summary')) $('health-summary').textContent = 'Sin respuesta del panel. Los datos visibles pueden estar desactualizados.';
    } finally {
        setTimeout(refreshHealth, 3000);
    }
}
if($('health-filter')) $('health-filter').addEventListener('change', renderHealth);
refreshHealth();
refresh();

// ==========================================
// LÓGICA DE OPERADOR Y TELEMETRÍA
// ==========================================

function toggleModo() {
    const modo = document.querySelector('input[name="modo"]:checked').value;
    if($('modo-tanda')) $('modo-tanda').hidden = modo !== 'tanda';
    if($('modo-dirigida')) $('modo-dirigida').hidden = modo !== 'dirigida';
}

let consoleTimer = null;
let consoleLoading = false;
let consoleGeneration = 0;
let consoleRequest = null;

function renderBatchProgress(progress, running = false) {
    const panel = $('tanda-progreso');
    if (!panel) return;
    panel.hidden = !progress;
    if (!progress) return;
    const bar = $('tanda-barra');
    bar.max = progress.total || 1;
    bar.value = progress.terminadas;
    let text = progress.terminadas + ' de ' + progress.total + ' placas terminadas · ' +
        progress.exitos + ' exitosas';
    if (progress.reporte) text += ' · Reporte: ' + progress.reporte;
    else if (!running) text += ' · La ejecución terminó sin reporte final.';
    const label = $('tanda-estado');
    if (label.textContent !== text) label.textContent = text;
}

function startExecutionConsole(requestId = null) {
    clearTimeout(consoleTimer);
    consoleRequest = requestId;
    const generation = ++consoleGeneration;
    if (requestId) {
        $('consola-output').replaceChildren();
        renderBatchProgress(null);
        $('consola-estado').textContent = 'Esperando la salida del calentador…';
    }
    pollExecutionConsole(generation);
}

async function pollExecutionConsole(generation) {
    if (generation !== consoleGeneration || !$('consola-output')) return;
    if (consoleLoading) {
        consoleTimer = setTimeout(() => pollExecutionConsole(generation), 1500);
        return;
    }
    consoleLoading = true;
    let keepPolling = true;
    try {
        const result = await api('/api/actions/consola');
        if (generation !== consoleGeneration) return;
        if (consoleRequest && consoleRequest !== result.request_id) {
            if (!sendingLaunch && Date.now() >= launchConfirmationDeadline) {
                $('consola-estado').textContent = 'El servidor no tiene registrada esta orden.';
                keepPolling = false;
            }
            return;
        }
        renderBatchProgress(result.progreso, result.running);
        const output = $('consola-output');
        const errors = new Set(result.errores);
        const lines = result.lineas.map((text, index) => {
            const line = document.createElement('span');
            if (errors.has(index)) line.className = 'consola-error';
            line.textContent = text + '\n';
            return line;
        });
        output.replaceChildren(...lines);
        output.scrollTop = output.scrollHeight;
        $('consola-estado').textContent = result.request_id ? result.mensaje : 'Esperando una ejecución.';
        keepPolling = result.running;
    } catch {
        if (generation === consoleGeneration) {
            $('consola-estado').textContent = 'Conexión interrumpida. Reintentando…';
        }
    } finally {
        consoleLoading = false;
        if (generation === consoleGeneration && keepPolling) {
            consoleTimer = setTimeout(() => pollExecutionConsole(generation), 1500);
        }
    }
}

let launchRequest = null;
let sendingLaunch = false;
let checkingLaunch = false;
let launchConfirmationDeadline = 0;

function showLaunchStatus(message, color) {
    const indicator = $('status-calentador');
    if (!indicator) return;
    indicator.textContent = message;
    indicator.style.color = color;
}

async function checkLaunchStatus() {
    const id = launchRequest;
    if (!id || sendingLaunch || checkingLaunch) return;
    checkingLaunch = true;
    try {
        const status = await api('/api/calentamiento');
        if (launchRequest !== id) return;
        if (status.request_id !== id) {
            if (Date.now() >= launchConfirmationDeadline) {
                showLaunchStatus(status.status === 'running' ?
                    'El servidor reporta otra ejecución. Esta orden sigue sin confirmarse.' :
                    'El servidor responde, pero no tiene registrada esta orden.', '#8a4b08');
            }
            return;
        }
        showLaunchStatus(status.mensaje, {running: '#1660a7', completed: 'green', error: 'red'}[status.status]);
        if (status.status !== 'running') {
            launchRequest = null;
            cargarTelemetria();
        }
    } catch {
        if (launchRequest === id && Date.now() >= launchConfirmationDeadline) {
            showLaunchStatus('El servidor no responde. No se puede confirmar esta orden.', '#8a4b08');
        }
    } finally {
        checkingLaunch = false;
    }
}

async function postLaunch(payload) {
    const response = await fetch('/api/actions/lanzar-calentador', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(8000),
    });
    const text = await response.text();
    let data;
    try {
        data = JSON.parse(text);
    } catch (error) {
        if (response.ok) throw error;
        data = {};
    }
    return { response, data };
}

async function iniciarCalentamientoReal() {
    const modo = document.querySelector('input[name="modo"]:checked').value;
    if (sendingLaunch) return;

    let payload = {};
    let mensajeConfirm = "";

    if (modo === 'dirigida') {
        const serial = document.getElementById('serial-especifico').value.trim();
        if (!serial) {
            alert("Por favor, introduce el serial de la placa.");
            return;
        }
        payload.serial_especifico = serial;
        mensajeConfirm = `¿Iniciar prueba dirigida en la placa ${serial}?`;
    } else {
        const limite = parseInt(document.getElementById('limite-placas').value, 10);
        if (isNaN(limite) || limite < 1) {
            alert("Por favor, introduce un número válido de placas.");
            return;
        }
        payload.limite = limite;
        mensajeConfirm = `¿Iniciar calentamiento en ${limite} placas al azar?`;
    }

    const videos = $(modo === 'dirigida' ? 'videos-placa-dirigida' : 'videos-placa').valueAsNumber;
    if (!Number.isInteger(videos) || videos < 1 || videos > 100) {
        showLaunchStatus('Introduce una cantidad de videos entre 1 y 100.', 'red');
        return;
    }
    payload.videos = videos;
    if (!confirm(mensajeConfirm + ' Máximo de videos por placa: ' + videos + '.')) return;

    sendingLaunch = true;
    showLaunchStatus('Comprobando el servidor…', '#1660a7');
    try {
        const initial = await api('/api/calentamiento');
        if (initial.status === 'running') {
            showLaunchStatus('Ya hay un calentamiento en ejecución.', '#8a4b08');
            return;
        }
        if (!initial.launch_token) {
            showLaunchStatus('El servidor necesita la actualización del panel antes de lanzar.', 'red');
            return;
        }
        launchRequest = crypto.randomUUID();
        launchConfirmationDeadline = Date.now() + 25000;
        payload.request_id = launchRequest;
        payload.launch_token = initial.launch_token;
        startExecutionConsole(launchRequest);
        showLaunchStatus('Enviando orden…', '#1660a7');

        let result;
        try {
            result = await postLaunch(payload);
        } catch (error) {
            console.warn('Panel: sin respuesta del lanzamiento', payload.request_id, error.name);
            showLaunchStatus('Sin respuesta. Recuperando la misma orden…', '#8a4b08');
            result = await postLaunch(payload);
        }
        const { response, data } = result;
        if (response.ok) {
            showLaunchStatus(data.mensaje || 'Orden recibida.', '#1660a7');
        } else {
            launchRequest = null;
            ++consoleGeneration;
            clearTimeout(consoleTimer);
            $('consola-estado').textContent = 'El servidor rechazó la orden.';
            showLaunchStatus(typeof data.detail === 'string' ? data.detail :
                data.mensaje || 'Solicitud rechazada (HTTP ' + response.status + ').', 'red');
        }
    } catch (error) {
        if (payload.request_id) {
            console.warn('Panel: lanzamiento sin respuesta', payload.request_id, error.name);
            showLaunchStatus('Sin confirmación del lanzamiento. Consultando el estado…', '#8a4b08');
        } else {
            showLaunchStatus('El servidor no respondió a la comprobación. No se envió la orden.', 'red');
        }
    } finally {
        sendingLaunch = false;
        checkLaunchStatus();
    }
}

setInterval(checkLaunchStatus, 3000);

async function cargarTelemetria() {
    try {
        const query = $('history-from')?.value ? '?' + new URLSearchParams({since:$('history-from').value, until:$('history-to').value}) : '';
        const response = await fetch('/api/telemetria' + query);
        if (!response.ok) throw Error('Telemetria no disponible');
        const result = await response.json();
        const tbody = document.getElementById('telemetria-rows');

        if (!tbody) return;

        if (result.status !== 'ok' || !result.data || Object.keys(result.data).length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px; color: #94a3b8;">Sin datos de telemetría aún.</td></tr>';
            if(document.getElementById('total-scrolls')) document.getElementById('total-scrolls').textContent = '0';
            if(document.getElementById('total-likes')) document.getElementById('total-likes').textContent = '0';
            if(document.getElementById('total-comentarios')) document.getElementById('total-comentarios').textContent = '0';
            if(document.getElementById('total-frenos')) document.getElementById('total-frenos').textContent = '0';
            return;
        }

        let sumScrolls=0, sumLikes=0, sumComentarios=0, sumFrenos=0;
        const rows = Object.entries(result.data).map(([serial, info]) => {
            const scrolls=info.total_scrolls_hoy || 0, likes=info.total_likes_hoy || 0;
            const comentarios=info.total_comentarios_hoy || 0, frenos=info.total_frenos_hoy || 0;
            sumScrolls+=scrolls; sumLikes+=likes; sumComentarios+=comentarios; sumFrenos+=frenos;
            const row=document.createElement('tr');
            for (const value of [serial, info.estado_actual || '--', scrolls, likes, comentarios, frenos]) {
                const cell=document.createElement('td'); cell.textContent=value; row.append(cell);
            }
            return row;
        });
        tbody.replaceChildren(...rows);

        if(document.getElementById('total-scrolls')) document.getElementById('total-scrolls').textContent = sumScrolls;
        if(document.getElementById('total-likes')) document.getElementById('total-likes').textContent = sumLikes;
        if(document.getElementById('total-comentarios')) document.getElementById('total-comentarios').textContent = sumComentarios;
        if(document.getElementById('total-frenos')) document.getElementById('total-frenos').textContent = sumFrenos;

    } catch (error) {
        $('history-status').textContent = 'Telemetria no disponible; los contadores visibles pueden estar desactualizados.';
    }
}

async function reiniciarPanelReal() {
    if (!confirm("¿Seguro que quieres reiniciar el servidor del panel? Se desconectará por unos segundos.")) return;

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
            setTimeout(() => window.location.reload(), 5000);
        } else {
            statusText.textContent = "❌ Error: " + (data.detail || data.mensaje);
            statusText.style.color = "red";
        }
    } catch (error) {
        statusText.textContent = "❌ Error de red: " + error.message;
        statusText.style.color = "red";
    }
}

// Iniciar la carga automática de telemetría cada 5 segundos
document.addEventListener('DOMContentLoaded', () => {
    $('iniciar-calentamiento')?.addEventListener('click', iniciarCalentamientoReal);
    $('reiniciar-panel')?.addEventListener('click', reiniciarPanelReal);
    document.querySelectorAll('input[name="modo"]').forEach(input =>
        input.addEventListener('change', toggleModo));
    if (location.hash === '#operador') startExecutionConsole();
    window.addEventListener('hashchange', () => {
        if (location.hash === '#operador' && !consoleRequest) startExecutionConsole();
    });

    cargarTelemetria();
    setInterval(() => {
        const operadorTab = document.getElementById('operador');
        if (operadorTab) {
            cargarTelemetria();
        }
    }, 5000);
});
// Persistent historical audit. Never interpret action attempts as confirmations.
let historyGeneration = 0;
async function loadHistory() {
    const generation = ++historyGeneration;
    try {
        const query = new URLSearchParams({since: $('history-from').value, until: $('history-to').value});
        const result = await api('/api/operator-history?' + query);
        cargarTelemetria();
        if (generation !== historyGeneration) return;
        $('event-rows').replaceChildren(...result.events.map(event => {
            const row = document.createElement('tr');
            for (const value of [date(event.timestamp), event.serial, event.action, event.target || 'No identificado', ({attempt_started_unconfirmed:'Intento iniciado; sin confirmar',input_finished_unconfirmed:'Entrada ejecutada; sin confirmar',FEED_SELECTED:'Feed seleccionado',FEED_NOT_PROVEN:'Feed no acreditado',UI_UNREADABLE:'Pantalla no legible'})[event.outcome] || event.outcome]) {
                const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
            }
            return row;
        }));
        $('history-status').textContent = result.events.length + ' eventos recientes (maximo 500). Zona horaria Guatemala. ' + (result.truncated ? 'Acota las fechas para ver mas.' : '');
    } catch { $('history-status').textContent = 'Historial no disponible; los datos visibles pueden estar desactualizados.'; }
}
function setHistoryDays(days) {
    const now = new Date();
    const localDay = d => d.toLocaleDateString('en-CA', {timeZone:'America/Guatemala'});
    $('history-to').value = localDay(now);
    $('history-from').value = localDay(new Date(now.getTime() - (days-1)*86400000));
    loadHistory();
}
$('history-from').onchange = loadHistory; $('history-to').onchange = loadHistory;
$('history-today').onclick = () => setHistoryDays(1);
$('history-week').onclick = () => setHistoryDays(7);
setHistoryDays(1); setInterval(loadHistory, 5000);
