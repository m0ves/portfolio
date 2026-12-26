'use strict';
(() => {
  const projects = {
    forma: {name:'FORMA',path:'web/forma-configurator',description:'Интерактивная витрина мебели: параметры, отделки, 3D и расчёт конфигурации.',note:'Вымышленная марка, демонстрационный расчёт; без реального заказа.'},
    strata: {name:'STRATA ATLAS',path:'web/strata-atlas',description:'Архитектурная витрина: пространственная модель, планы и интерактивный подбор.',note:'Авторский архитектурный концепт, не реальные объявления.'},
    lumen: {name:'LUMEN',path:'web/lighting-lab',description:'Светотехническая витрина с 3D и подбором конфигурации.',note:'Авторский демонстрационный каталог; без оформления реальной покупки.'},
    ops: {name:'ORBITAL OPS',path:'web/operations-studio',kind:'app',description:'Рабочее место диспетчера: заказы, сроки, зависимости и аналитика.',note:'Интерактивный прототип на локальных демонстрационных данных.'},
    steelfox: {name:'Стальной Лис',path:'steel-fox',description:'Клуб единоборств: крупная типографика, контраст и характер.'},
    graffiti: {name:'Стенография',path:'graffiti',description:'Фестиваль уличного искусства: события, участники и город.'},
    pretzel: {name:'Крендель',path:'pretzel-bakery',description:'Пекарня: ассортимент, атмосфера и демонстрационная корзина.'},
    chelphoto: {name:'Chelphoto',path:'chelphoto',description:'Портфолио фотографа: визуальная история вокруг снимков.'},
    nutrifit: {name:'NutriFit',path:'NutriFit',description:'Лендинг приложения о питании: функции, экраны и ответы.'},
    studioatlas: {name:'Studio / Atlas',path:'web/experiments/studio-atlas',description:'Первая версия портфолио. Предметная студия и светлый атлас: два оформления одной CAD-истории.',kind:'experiment',note:'Архив авторского портфолио: два режима, CAD-сцена и веб-галерея.'},
    multiverse: {name:'Multiverse',path:'web/experiments/multiverse',description:'Вторая версия портфолио. Шесть отдельных миров с собственным стилем и интерактивными сценами.',kind:'experiment',note:'Архив авторского портфолио: шесть направлений и работающие прототипы.'},
    orbital: {name:'Orbital / пространственная выставка',path:'web/experiments/orbital',description:'Третья версия портфолио. Полноэкранная выставка семи объектов: вращение, смена экспонатов и переходы к самостоятельным проектам.',kind:'experiment',note:'Архив авторского портфолио: 3D-объекты, предметные рендеры и пространственная навигация.'}
  };
  const $ = selector => document.querySelector(selector);
  const buttons = [...document.querySelectorAll('[data-project]')];
  const filterButtons = [...document.querySelectorAll('[data-filter]')];
  const groups = {forma:'3d',strata:'3d',lumen:'3d',ops:'apps',nutrifit:'sites',steelfox:'sites',graffiti:'sites',pretzel:'sites',chelphoto:'sites',studioatlas:'archive',multiverse:'archive',orbital:'archive'};
  let filter = 'all';
  const deviceButtons = [...document.querySelectorAll('button[data-device]')];
  const frame = $('#project-frame');
  const windowElement = $('#browser-window');
  const params = new URLSearchParams(location.search);
  let project = Object.hasOwn(projects,params.get('project')) ? params.get('project') : 'forma';
  const defaultDevice = () => matchMedia('(max-width:760px)').matches ? 'mobile' : 'desktop';
  const normalizeDevice = v => ['mobile','desktop'].includes(v) ? v : defaultDevice();
  let device = normalizeDevice(params.get('device'));
  let currentPath = '';
  let loadingTimer;

  function syncURL() {
    const url = new URL(location.href);
    url.searchParams.set('project',project);
    url.searchParams.set('device',device);
    if(filter === 'all') url.searchParams.delete('category'); else url.searchParams.set('category',filter);
    history.replaceState(null,'',url);
  }
  function viewportLabel() {
    const width = Math.round(frame.getBoundingClientRect().width);
    const isScaled = matchMedia('(max-width:760px)').matches && device === 'desktop';
    $('#viewport-size').textContent = isScaled ? 'Десктоп · 980 px, уменьшенный вид' : `${device === 'mobile' ? 'Телефон' : 'Десктоп'} · ${width} px`;
    const availableWidth = $('#iframe-surround').getBoundingClientRect().width;
    windowElement.style.setProperty('--preview-scale',String(Math.max(.2,availableWidth/980)));
    windowElement.style.setProperty('--preview-height',`${545/Math.max(.2,availableWidth/980)}px`);
  }
  function setDevice(next,shouldSync = true) {
    device = next === 'mobile' ? 'mobile' : 'desktop';
    windowElement.dataset.device = device;
    deviceButtons.forEach(button => button.setAttribute('aria-pressed',String(button.dataset.device === device)));
    viewportLabel();
    if(shouldSync) syncURL();
  }
  const visibleButtons = () => buttons.filter(b => !b.hidden);
  function setFilter(next,shouldSync = true,keepProject = false) {
    filter = ['all','3d','apps','sites','archive'].includes(next) ? next : 'all';
    if(keepProject && filter !== 'all' && groups[project] !== filter) filter = 'all';
    filterButtons.forEach(b => b.setAttribute('aria-pressed',String(b.dataset.filter===filter)));
    buttons.forEach(b => b.hidden = filter !== 'all' && groups[b.dataset.project] !== filter);
    const visible = visibleButtons();
    $('#project-count').textContent = 'Показано: '+visible.length+' из '+buttons.length;
    if(!visible.some(b=>b.dataset.project===project)) setProject(visible[0].dataset.project,false);
    if(shouldSync) syncURL();
  }
  function revealSelected() {
    const selected = buttons.find(b => b.dataset.project===project);
    const rail = $('.project-picker');
    if(!selected || !matchMedia('(max-width:760px)').matches) return;
    const a=selected.getBoundingClientRect(), r=rail.getBoundingClientRect();
    if(a.left<r.left || a.right>r.right) rail.scrollLeft += a.left-r.left-12;
  }
  function setProject(next,shouldSync = true) {
    if(!Object.hasOwn(projects,next)) return;
    project = next;
    if(filter !== 'all' && groups[project] !== filter) setFilter('all',false,true);
    const data = projects[project];
    buttons.forEach(button => button.setAttribute('aria-pressed',String(button.dataset.project === project)));
    $('#project-name').textContent = data.name;
    $('#project-description').textContent = data.description;
    $('#project-kind').textContent = data.kind === 'experiment' ? 'Авторский веб-эксперимент.' : data.kind === 'app' ? 'Демонстрационное веб-приложение.' : 'Демонстрационный сайт.';
    $('#project-note').textContent = data.note || 'Формы и корзины без обработки реальных заявок.';
    $('#project-address').textContent = `${data.path}/`;
    $('#project-open').href = `../${data.path}/`;
    $('#project-open').textContent = data.kind === 'experiment' ? 'Открыть эксперимент' : data.kind === 'app' ? 'Открыть приложение' : 'Открыть сайт';
    $('#web-case-brief').dataset.briefReference = data.path + '/';
    $('#web-case-brief').dataset.briefCase = data.name;
    $('#project-source').href = `https://github.com/m0ves/portfolio/tree/main/${data.path}`;
    frame.title = `Живой предпросмотр проекта ${data.name}`;
    document.title = `${data.name} · Веб-дизайн — Молдованов`;
    if(currentPath !== data.path) {
      $('#load-status').textContent = 'Загрузка страницы';
      frame.src = `../${data.path}/`;
      currentPath = data.path;
      clearTimeout(loadingTimer);
      loadingTimer = setTimeout(() => {$('#load-status').textContent = 'Страница загружается · доступна отдельная ссылка';},14000);
    }
    $('#web-announcement').textContent = `Выбран проект ${data.name}.`;
    revealSelected();
    if(shouldSync) syncURL();
  }
  filterButtons.forEach(b => b.addEventListener('click',()=>setFilter(b.dataset.filter)));
  buttons.forEach((button) => {
    button.addEventListener('click',() => setProject(button.dataset.project));
    button.addEventListener('keydown',event => {
      const visible=visibleButtons(), index=visible.indexOf(button);
      let next;
      if(event.key === 'ArrowDown' || event.key === 'ArrowRight') next = (index+1)%visible.length;
      if(event.key === 'ArrowUp' || event.key === 'ArrowLeft') next = (index+visible.length-1)%visible.length;
      if(event.key === 'Home') next = 0;
      if(event.key === 'End') next = visible.length-1;
      if(next === undefined) return;
      event.preventDefault();
      visible[next].focus();
      setProject(visible[next].dataset.project);
    });
  });
  deviceButtons.forEach(button => button.addEventListener('click',() => setDevice(button.dataset.device)));
  frame.addEventListener('load',() => {clearTimeout(loadingTimer);$('#load-status').textContent = 'Живой предпросмотр';viewportLabel();});
  const fullscreenButton = $('#fullscreen-button');
  if(!document.fullscreenEnabled) fullscreenButton.hidden = true;
  fullscreenButton.addEventListener('click',async () => {
    try {if(document.fullscreenElement) await document.exitFullscreen();else await windowElement.requestFullscreen();}
    catch {$('#web-announcement').textContent = 'Полный экран недоступен. Проект можно открыть отдельной ссылкой.';}
  });
  document.addEventListener('fullscreenchange',() => {fullscreenButton.textContent = document.fullscreenElement ? 'Свернуть' : 'Развернуть';viewportLabel();});
  new ResizeObserver(viewportLabel).observe($('#iframe-surround'));
  window.addEventListener('popstate',() => {
    const next = new URLSearchParams(location.search);
    setProject(Object.hasOwn(projects,next.get('project')) ? next.get('project') : 'forma',false);
    setFilter(next.get('category'),false,Object.hasOwn(projects,next.get('project')));
    setDevice(normalizeDevice(next.get('device')),false);
  });
  setProject(project,false);
  setFilter(params.get('category'),false,Object.hasOwn(projects,params.get('project')));
  setDevice(device,false);
  requestAnimationFrame(revealSelected);
})();
