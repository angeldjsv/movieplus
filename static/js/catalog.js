(() => {
  const form = document.querySelector('[data-live-catalog]');
  if (!form || !window.fetch || !window.AbortController) return;
  let controller, timer;
  const status = document.getElementById('catalog-status');
  const initial = form.action;
  const sync = url => {
    const params = new URL(url).searchParams;
    for (const element of form.elements) if (element.name) element.value = params.get(element.name) || (element.name === 'orden' ? 'titulo_asc' : '');
  };
  async function load(url, record = true, replace = false) {
    clearTimeout(timer);
    if (controller) controller.abort();
    controller = new AbortController();
    const request = controller;
    status.textContent = 'Buscando películas…';
    document.getElementById('catalog-results').setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(url, {signal: request.signal});
      if (!response.ok) throw new Error('Search failed');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      const results = page.getElementById('catalog-results');
      if (!results) throw new Error('Missing results');
      if (request.signal.aborted) return;
      document.getElementById('catalog-results').replaceWith(results);
      if (record) history[replace ? 'replaceState' : 'pushState'](null, '', url);
      status.textContent = results.querySelector('.result-count').textContent;
    } catch (error) {
      if (error.name !== 'AbortError') status.textContent = 'No se pudo actualizar. Pulsa Buscar para intentarlo de nuevo.';
    } finally {
      if (!request.signal.aborted) document.getElementById('catalog-results').removeAttribute('aria-busy');
    }
  }
  function search(replace = false) {
    const params = new URLSearchParams(new FormData(form));
    for (const [key, value] of [...params]) if (!value) params.delete(key);
    load(initial + (params.size ? '?' + params : ''), true, replace);
  }
  form.addEventListener('submit', event => { event.preventDefault(); search(); });
  form.querySelector('[name=q]').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => search(true), 450); });
  form.addEventListener('change', event => { if (event.target.matches('select')) search(); });
  document.addEventListener('click', event => {
    const link = event.target.closest('[data-catalog-link]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
    event.preventDefault(); sync(link.href); load(link.href);
  });
  window.addEventListener('popstate', () => { sync(location.href); load(location.href, false); });
})();
