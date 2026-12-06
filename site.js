(() => {
  'use strict';
  const worlds = [...document.querySelectorAll('.world')];
  const fine = matchMedia('(hover: hover) and (pointer: fine)');
  let active = worlds[0];
  function select(world, remember = true) {
    if (!world || world === active) return;
    for (const item of worlds) {
      const chosen = item === world;
      item.classList.toggle('is-active', chosen);
      item.querySelector('.world-trigger').setAttribute('aria-expanded', String(chosen));
      item.querySelector('.world-detail').inert = !chosen;
    }
    active = world;
    if (remember) history.replaceState(null, '', '#' + world.dataset.world);
  }
  for (const world of worlds) {
    const trigger = world.querySelector('.world-trigger');
    world.addEventListener('pointerenter', () => { if (fine.matches) select(world); });
    trigger.addEventListener('click', () => select(world));
    trigger.addEventListener('focus', () => { if (fine.matches) select(world); });
    trigger.addEventListener('keydown', event => {
      const index = worlds.indexOf(world);
      let next;
      if (event.key === 'ArrowDown') next = (index + 1) % worlds.length;
      if (event.key === 'ArrowUp') next = (index - 1 + worlds.length) % worlds.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = worlds.length - 1;
      if (next !== undefined) { event.preventDefault(); select(worlds[next]); worlds[next].querySelector('.world-trigger').focus({preventScroll:true}); }
    });
  }
  const initial = location.hash.slice(1);
  const view = new URLSearchParams(location.search).get('view');
  if (view === 'studio' || view === 'atlas' || initial === 'studio') {
    location.replace(new URL('engineering/', location.href).href);
  } else select(worlds.find(world => world.dataset.world === initial), false);
  window.addEventListener('hashchange', () => select(worlds.find(world => world.dataset.world === location.hash.slice(1)), false));
})();
