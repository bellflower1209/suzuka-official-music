// Delegate so the same handlers survive palace-to-world page swaps.
(() => {
  'use strict';
  function recoverArt(img) {
    const path = img.dataset?.szFallback;
    if (!path) return;
    delete img.dataset.szFallback;
    img.classList.add('sz-world-art');
    img.alt = '';
    img.src = path;
  }
  document.addEventListener('error', e => recoverArt(e.target), true);
  function updateSchedule() {
    for (const img of document.querySelectorAll('img[data-sz-fallback]')) {
      if (img.complete && !img.naturalWidth) recoverArt(img);
    }
    for (const row of document.querySelectorAll('[data-sz-until]')) {
      row.hidden = !(Date.parse(row.dataset.szUntil) > Date.now());
    }
  }
  function revealAnchor() {
    const node = document.getElementById(location.hash.slice(1));
    const archive = node?.closest('.sz-archive');
    if (archive && !archive.open) {
      archive.open = true;
      node.scrollIntoView();
    }
  }
  document.addEventListener('click', event => {
    const menu = document.querySelector('.sz-menu[open]');
    if (menu && (!menu.contains(event.target) || event.target.closest('a'))) menu.open = false;
    const action = event.target.closest('.sz-actions a[href^="https://"], .sz-next .sz-track');
    if (!action) return;
    const sound = document.querySelector('.experience-controls [data-audio][aria-pressed="true"]');
    if (sound) sound.click();
    if (action.closest('.sz-actions') && !action.matches(':first-child')) return;
    if (typeof window.gtag === 'function') {
      window.gtag('event', action.closest('.sz-next') ? 'sz_next_track' : 'sz_listen_click',
        {destination: action.href, page_path: location.pathname});
    }
  });
  document.addEventListener('keydown', event => {
    const menu = document.querySelector('.sz-menu[open]');
    if (event.key === 'Escape' && menu) {
      menu.open = false;
      menu.querySelector('summary').focus();
    }
  });
  window.addEventListener('hashchange', revealAnchor);
  window.addEventListener('pageshow', updateSchedule);
  new MutationObserver(updateSchedule).observe(document.documentElement, {childList: true});
  updateSchedule();
  revealAnchor();
})();
