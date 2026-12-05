(() => {
  const panel = document.querySelector('[data-tmdb-job]');
  if (!panel) return;
  let state = JSON.parse(document.getElementById('tmdb-job-state').textContent);
  const start = panel.querySelector('[data-job-start]');
  const pause = panel.querySelector('[data-job-pause]');
  const status = panel.querySelector('[data-job-status]');
  let running = false, pauseRequested = false;
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const paint = data => {
    for (const key of ['count', 'added', 'skipped', 'failed', 'completed']) {
      if (typeof data[key] === 'number') panel.querySelector('[data-job-' + key + ']').textContent = data[key];
    }
    if (typeof data.completed === 'number') panel.querySelector('progress').value = data.completed;
  };
  start.addEventListener('click', async () => {
    if (running || state.done) return;
    running = true; pauseRequested = false; start.disabled = true; pause.disabled = false;
    status.textContent = 'Importando fichas y portadas…';
    try {
      while (!pauseRequested) {
        const response = await fetch(panel.dataset.stepUrl, {
          method: 'POST', credentials: 'same-origin',
          headers: {'X-CSRFToken': panel.querySelector('[name=csrfmiddlewaretoken]').value, 'Accept': 'application/json'}
        });
        if (!response.ok && response.headers.get('content-type')?.includes('text/html')) throw new Error('No se pudo continuar. Revisa la sesión o la conexión y reanuda.');
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'No se pudo continuar. Puedes reanudar.');
        state = data; paint(data);
        if (data.busy) { status.textContent = 'Hay otra petición en curso. Esperando…'; await wait(1200); continue; }
        if (data.done) { status.textContent = data.reached ? (data.quantity != null ? 'Importación completada. Se añadieron ' + data.added + ' películas nuevas.' : 'Objetivo alcanzado. Tu catálogo está listo.') : 'Selección terminada. Prepara otra para añadir las películas que faltan.'; break; }
        if (data.paused) { status.textContent = data.error || 'Importación pausada. Puedes reanudar.'; break; }
        status.textContent = data.title ? ('Procesada: ' + data.title + (data.error ? ' · ' + data.error : '')) : 'Importando…';
        await wait(350);
      }
      if (pauseRequested && !state.done) status.textContent = 'Pausada. El progreso está guardado; puedes reanudar cuando quieras.';
    } catch (error) { status.textContent = error.message || 'La conexión se interrumpió. Puedes reanudar sin repetir las películas añadidas.'; }
    finally { running = false; start.disabled = Boolean(state.done); start.textContent = 'Reanudar importación'; pause.disabled = true; }
  });
  pause.addEventListener('click', () => { pauseRequested = true; pause.disabled = true; status.textContent = 'Pausando al terminar la película actual…'; });
})();
