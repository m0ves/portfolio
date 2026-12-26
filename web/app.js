'use strict';
(() => {
  const projects = {
    forma: {name:'FORMA',path:'web/forma-configurator',description:'Интерактивная витрина мебели: параметры, отделки, 3D и расчёт конфигурации.',note:'Вымышленная марка, демонстрационный расчёт; без реального заказа.'},
    strata: {name:'STRATA ATLAS',path:'web/strata-atlas',description:'Архитектурная витрина: пространственная модель, планы и интерактивный подбор.',note:'Авторский архитектурный концепт, не реальные объявления.'},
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
  const deviceButtons = [...document.querySelectorAll('button[data-device]')];
  const frame = $('#project-frame');
  const windowElement = $('#browser-window');
  const params = new URLSearchParams(location.search);
  let project = Object.hasOwn(projects,params.get('project')) ? params.get('project') : 'forma';
  let device = params.get('device') === 'mobile' ? 'mobile' : 'desktop';
  let currentPath = 'web/forma-configurator';
  let loadingTimer;

  function syncURL() {
    const url = new URL(location.href);
    url.searchParams.set('project',project);
    url.searchParams.set('device',device);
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
  function setProject(next,shouldSync = true) {
    if(!Object.hasOwn(projects,next)) return;
    project = next;
    const data = projects[project];
    buttons.forEach(button => button.setAttribute('aria-pressed',String(button.dataset.project === project)));
    $('#project-name').textContent = data.name;
    $('#project-description').textContent = data.description;
    $('#project-kind').textContent = data.kind === 'experiment' ? 'Авторский веб-эксперимент.' : 'Демонстрационный сайт.';
    $('#project-note').textContent = data.note || 'Формы и корзины без обработки реальных заявок.';
    $('#project-address').textContent = `${data.path}/`;
    $('#project-open').href = `../${data.path}/`;
    $('#project-open').textContent = data.kind === 'experiment' ? 'Открыть эксперимент' : 'Открыть сайт';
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
    if(shouldSync) syncURL();
  }
  buttons.forEach((button,index) => {
    button.addEventListener('click',() => setProject(button.dataset.project));
    button.addEventListener('keydown',event => {
      let next;
      if(event.key === 'ArrowDown' || event.key === 'ArrowRight') next = (index+1)%buttons.length;
      if(event.key === 'ArrowUp' || event.key === 'ArrowLeft') next = (index+buttons.length-1)%buttons.length;
      if(event.key === 'Home') next = 0;
      if(event.key === 'End') next = buttons.length-1;
      if(next === undefined) return;
      event.preventDefault();
      buttons[next].focus();
      setProject(buttons[next].dataset.project);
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
    setDevice(next.get('device'),false);
  });
  setProject(project,false);
  setDevice(device,false);
})();
