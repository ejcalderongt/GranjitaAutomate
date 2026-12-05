/* Bounded pages, stale-response protection, text-only DOM. */
(() => {
  const el = id => document.getElementById(id);
  const states = {attempt_started_unconfirmed:'Intento iniciado; sin confirmar', input_finished_unconfirmed:'Entrada ejecutada; sin confirmar', failed_unconfirmed:'Fallo; resultado sin confirmar'};
  const qualities = {post_identified:'Publicacion identificada por enlace', partial:'Contexto parcial; publicacion sin identificar', unidentified:'Publicacion no identificada', legacy_unidentified:'Registro anterior; publicacion no identificada'};
  const actions = {like:'Like', comment:'Comentario', retweet:'Retweet'};
  const network = item => item.app === 'x' ? 'X' : 'TikTok';
  let cursor = '', next = null, previous = [], generation = 0, controller, timer, loading = false;
  const visible = () => !el('interacciones').hidden && !document.hidden;
  const day = d => d.toLocaleDateString('en-CA', {timeZone:'America/Guatemala'});
  const date = value => new Date(value).toLocaleString('es-GT', {timeZone:'America/Guatemala'});
  const text = (tag, value, className) => {
    const node = document.createElement(tag); node.textContent = value;
    if (className) node.className = className;
    return node;
  };
  function postLink(url) {
    if (!/^https:\/\/(www\.)?tiktok\.com\/@[A-Za-z0-9_.]+\/video\/\d+$/.test(url || '')) return null;
    const link = text('a', 'Abrir publicacion'); link.href = url; link.target = '_blank'; link.rel = 'noopener noreferrer'; return link;
  }
  function detail(item) {
    const fields = [['Fecha',date(item.timestamp)],['Red',network(item)],['Placa',item.serial],['Accion',actions[item.action]],
      ['Estado',states[item.outcome] || item.outcome],['Contexto',qualities[item.context_quality] || 'Sin identificar'],
      ['Autor observado',item.author || 'No identificado'],['Descripcion observada',item.description || 'No disponible'],
      ['Comentario intentado',item.comment_text || 'No registrado'],['ID de publicacion',item.post_id || 'No identificado'],
      ['Publicidad',item.advertising == null ? 'Sin determinar' : item.advertising ? 'Si' : 'No'],
      ['Lectura de Vision',item.vision_context ? 'Contexto observado por el modelo' : 'No disponible'],
      ['Corrida',item.run_id || 'Sin registro'],['ID del intento',item.id],['Origen',item.source === 'legacy' ? 'Historial anterior' : 'Registro estructurado']];
    el('ix-fields').replaceChildren(...fields.map(([label,value]) => { const row = document.createElement('div'); row.append(text('dt',label),text('dd',value)); return row; }));
    const link = postLink(item.post_url); if (link) el('ix-fields').append(link);
    el('ix-detail').hidden = false; el('ix-detail').scrollIntoView({behavior:'smooth',block:'nearest'});
  }
  function showCapture(item) {
    if (!/^[a-f0-9]{32}$/.test(item.id)) return;
    const dialog = el('ix-capture-dialog');
    const image = el('ix-capture-image');
    const download = el('ix-capture-download');
    const status = el('ix-capture-status');
    const phases = ['before', 'after'];
    function select(phase) {
      for (const key of phases) el('ix-capture-' + key).setAttribute('aria-pressed', String(key === phase));
      image.hidden = true;
      download.hidden = true;
      status.textContent = 'Cargando captura...';
      image.src = '/api/interacciones/captura/' + item.id + '/' + phase;
      download.href = image.src;
      download.download = item.app + '_' + item.id + '_' + phase + '.png';
    }
    el('ix-capture-context').textContent = network(item) + ' / ' + item.serial + ' / ' + actions[item.action] +
      (item.simulated ? ' / Simulacion' : '') + ' / ' + (states[item.outcome] || item.outcome);
    image.onload = () => { image.hidden = false; download.hidden = false; status.textContent = ''; };
    image.onerror = () => { image.hidden = true; status.textContent = 'Captura no disponible.'; };
    for (const key of phases) {
      const button = el('ix-capture-' + key);
      button.disabled = !item[key + '_png'];
      button.onclick = () => select(key);
    }
    dialog.showModal();
    select(item.after_png ? 'after' : 'before');
  }
  function render(items) {
    el('ix-rows').replaceChildren(...items.map(item => {
      const row = document.createElement('tr');
      const when = text('td', date(item.timestamp));
      const net = document.createElement('td');
      net.append(text('span', network(item), 'network-pill'));
      if (item.simulated) net.append(text('small','Simulado'));
      const post = document.createElement('td'); post.append(text('strong',item.author || 'Desconocido'),text('small',qualities[item.context_quality] || 'Sin identificar'));
      const description = document.createElement('td');
      description.append(text('p', item.description || 'Sin descripci\u00f3n', 'interaction-excerpt'));
      const link = postLink(item.post_url); if (link) post.append(link);
      const comment = text('td',item.comment_text || (item.action === 'comment' ? 'Texto no registrado' : '--'),'interaction-comment');
      const action = document.createElement('td'); action.append(text('strong',actions[item.action]),text('small',states[item.outcome] || item.outcome));
      const more = document.createElement('td');
      if (item.before_png || item.after_png) {
        const capture = text('button','Ver prueba','capture-button');
        capture.type = 'button'; capture.onclick = () => showCapture(item); more.append(capture);
      } else {
        more.append(text('small', 'Sin captura'));
      }
      const button = text('button','Ver detalle','secondary'); button.type = 'button'; button.onclick = () => detail(item); more.append(button);
      row.append(when,net,text('td',item.serial),action,post,description,comment,more); return row;
    }));
    el('ix-empty').hidden = items.length !== 0;
  }
  async function load(reset = false) {
    if (reset) { cursor = ''; previous = []; }
    const current = ++generation;
    controller?.abort(); controller = new AbortController();
    const requestController = controller;
    const timeout = setTimeout(() => requestController.abort(),10000);
    loading = true; el('ix-status').textContent = 'Consultando...';
    el('ix-prev').disabled = el('ix-next').disabled = true;
    try {
      const query = new URLSearchParams({since:el('ix-from').value,until:el('ix-to').value,action:el('ix-action').value,app:el('ix-app').value,
        outcome:el('ix-outcome').value,context:el('ix-context').value,serial:el('ix-serial').value.trim(),q:el('ix-query').value.trim(),cursor,limit:'50'});
      if (el('ix-origin').value) query.set('simulado', el('ix-origin').value);
      const response = await fetch('/api/interacciones?' + query,{signal:requestController.signal});
      if (!response.ok) throw new Error(String(response.status));
      const data = await response.json(); if (current !== generation) return;
      next = data.next_cursor; render(data.items);
      for (const [id,key] of [['total','total'],['likes','likes'],['comments','comments'],['identified','identified']]) el('ix-'+id).textContent = data.summary[key];
      el('ix-coverage').textContent = data.summary.publications + ' publicaciones identificadas; ' + (data.summary.total-data.summary.identified) + ' intentos sin enlace; ' + data.summary.failed + ' con fallo. ' + data.summary.repeated_comments + ' repeticiones del mismo comentario en la misma publicacion. Los destinos ausentes no se reconstruyen por suposicion.';
      el('ix-status').textContent = 'Actualizado ' + new Date().toLocaleTimeString('es-GT',{timeZone:'America/Guatemala'}) + ' (Guatemala). Hasta 50 filas por pagina.';
      el('ix-page').textContent = 'Pagina ' + (previous.length+1);
      el('ix-prev').disabled = previous.length === 0; el('ix-next').disabled = !next;
    } catch {
      if (current === generation) { next = null; el('ix-status').textContent = 'No se pudo actualizar. Revisa las fechas (hasta 366 dias) y la conexion. Los datos visibles pueden estar desactualizados.'; el('ix-prev').disabled = previous.length === 0; }
    } finally { clearTimeout(timeout); if (current === generation) loading = false; }
  }
  function period(days) { const now = new Date(); el('ix-to').value = day(now); el('ix-from').value = day(new Date(now.getTime()-(days-1)*86400000)); load(true); }
  el('ix-origin').addEventListener('change', () => {
    const simulated = el('ix-origin').value === 'true';
    el('ix-export').href = '/api/interacciones/exportar?simulado=' + simulated;
    el('ix-export-scope').textContent = simulated
      ? 'El CSV incluye solo los intentos simulados de hoy (fecha de Guatemala).'
      : 'El CSV incluye los intentos de origen real de hoy, seg\u00fan la fecha de Guatemala.';
    clearTimeout(timer);
    load(true);
  });
  ['ix-from','ix-to','ix-action','ix-app','ix-outcome','ix-context'].forEach(id => el(id).addEventListener('change',() => { clearTimeout(timer); load(true); }));
  ['ix-query','ix-serial'].forEach(id => el(id).addEventListener('input',() => { clearTimeout(timer); ++generation; controller?.abort(); loading=false; el('ix-prev').disabled=el('ix-next').disabled=true; timer=setTimeout(() => load(true),300); }));
  el('ix-next').onclick = () => { if (!next || loading) return; previous.push(cursor); cursor=next; load(); };
  el('ix-prev').onclick = () => { if (!previous.length || loading) return; cursor=previous.pop(); load(); };
  el('ix-today').onclick = () => period(1); el('ix-week').onclick = () => period(7); el('ix-refresh').onclick = () => load(true);
  el('ix-close').onclick = () => { el('ix-detail').hidden = true; };
  el('ix-capture-dialog').addEventListener('close', () => {
    const image = el('ix-capture-image');
    image.onload = image.onerror = null;
    image.removeAttribute('src');
    image.hidden = true;
  });
  const now = new Date(); el('ix-from').value = el('ix-to').value = day(now);
  window.addEventListener('hashchange',() => { if (location.hash === '#interacciones') load(true); });
  setInterval(() => { if (visible() && !cursor && !loading) load(); },5000);
  if (location.hash === '#interacciones') load(true);
})();
