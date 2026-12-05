(() => {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  for (const carousel of document.querySelectorAll('[data-cinema-carousel]')) {
    const track = carousel.querySelector('[data-carousel-track]');
    const button = carousel.querySelector('[data-carousel-pause]');
    let paused = reduced.matches;
    const sync = () => {
      button.setAttribute('aria-pressed', String(paused));
      button.querySelector('[data-carousel-pause-label]').textContent = paused ? 'Reanudar' : 'Pausar';
      button.querySelector('[data-carousel-pause-icon]').className = 'bi ' + (paused ? 'bi-play-fill' : 'bi-pause-fill');
      button.classList.toggle('is-paused', paused);
      button.title = paused ? 'Reanudar movimiento automático' : 'Pausar movimiento automático';
      button.setAttribute('aria-label', button.title);
    };
    const move = direction => {
      const item = track.querySelector('.cinema-carousel-movie');
      if (!item || track.scrollWidth <= track.clientWidth + 2) return;
      const distance = item.getBoundingClientRect().width + 16;
      const end = track.scrollWidth - track.clientWidth;
      let next = track.scrollLeft + distance * direction;
      if (direction > 0 && track.scrollLeft >= end - 3) next = 0;
      if (direction < 0 && track.scrollLeft <= 2) next = end;
      track.scrollTo({left: Math.min(end, Math.max(0, next)), behavior: reduced.matches ? 'auto' : 'smooth'});
    };
    carousel.querySelector('[data-carousel-prev]').addEventListener('click', () => move(-1));
    carousel.querySelector('[data-carousel-next]').addEventListener('click', () => move(1));
    button.addEventListener('click', () => { paused = !paused; sync(); });
    const changed = () => { if (reduced.matches) paused = true; sync(); };
    if (reduced.addEventListener) reduced.addEventListener('change', changed);
    sync();
    const timer = setInterval(() => {
      if (!paused && !document.hidden && !carousel.matches(':hover') && !carousel.contains(document.activeElement)) move(1);
    }, 5000);
    window.addEventListener('pagehide', () => clearInterval(timer), {once: true});
  }
})();
