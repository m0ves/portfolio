'use strict';
(() => {
  const initialURL = new URL(location.href);
  const legacyView = initialURL.searchParams.get('view');
  if(legacyView === 'studio' || legacyView === 'atlas') {
    const destination = new URL('web/experiments/studio-atlas/',location.href);
    destination.search = initialURL.search;
    destination.hash = initialURL.hash;
    location.replace(destination.href);
    return;
  }
  const legacyRoutes = {space:'engineering/cubesat/',robotics:'robotics/',media:'media/'};
  const initialHash = location.hash.slice(1);
  if(Object.hasOwn(legacyRoutes,initialHash)) {
    location.replace(new URL(legacyRoutes[initialHash],location.href).href);
    return;
  }
  const $ = selector => document.querySelector(selector);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const services = {
    web: {
      brief:'Веб-дизайн',label:'сайт',overline:'Дизайн + разработка',title:'Сайт, который удобно\nпоказать клиенту.',
      description:'Лендинг, интерактивный каталог, 3D-конфигуратор или прототип внутреннего веб-инструмента. Начнём со сценария и структуры, затем соберём адаптивный интерфейс.',
      result:'Адаптивный интерфейс, согласованные сценарии и исходный код.',input:'Расскажите о задаче, покажите материалы и пару сайтов, которые вам нравятся.',
      image:'web/forma-configurator/preview.webp',alt:'Демонстрационный 3D-конфигуратор FORMA',width:1000,height:799,
      work:'FORMA / System 01',status:'Демонстрационный 3D-конфигуратор',workURL:'web/?project=forma',section:'web/',sectionLabel:'Смотреть веб-портфолио',contact:'Обсудить сайт',
      proof:'В галерее — девять веб-демо: сайты, конфигураторы и веб-инструменты; ещё три авторских эксперимента.'
    },
    visual: {
      brief:'3D-графика',label:'3D-модель / рендер',overline:'Предметная 3D-графика',title:'Показать предмет.\nПередать характер.',
      description:'Создам 3D-модель и изображения для сайта, презентации или визуальной истории. Подберём ракурс, материалы и свет под вашу задачу.',
      result:'Модель, согласованные ракурсы и готовые рендеры.',input:'Фото, эскиз или референсы. Расскажите, где будут использоваться изображения.',
      image:'assets/camera-studio.webp',alt:'FORM 01, авторская предметная 3D-сцена кинокамеры',width:2400,height:1700,
      work:'FORM 01 / Optical study',status:'Авторский 3D-этюд',workURL:'visual/',section:'visual/',sectionLabel:'Смотреть 3D-портфолио',contact:'Обсудить 3D-сцену',
      proof:'Модель, материалы и свет собраны в Blender. В проекте доступны рендер, GLB и сценарий сцены.'
    },
    engineering: {
      brief:'Инженерный инструмент',label:'CAD-инструмент',overline:'Python / параметрический CAD',title:'Модель строится\nпо вашим параметрам.',
      description:'Когда одно изделие нужно повторять в разных вариантах, геометрию можно описать в коде. Настроим параметры, построение и выгрузку модели.',
      result:'Скрипт генератора, набор параметров, модели и описание геометрических проверок.',input:'Чертёж или пример модели. Какие размеры и элементы должны изменяться?',
      image:'assets/tall-light.webp',alt:'Высокий бак, построенный параметрическим Python-генератором',width:1600,height:1000,
      work:'Параметрический генератор баков',status:'Кейс с исходниками и проверками',workURL:'engineering/',section:'engineering/',sectionLabel:'Открыть инженерный кейс',contact:'Обсудить инструмент',
      proof:'740 × 345 × 470 мм → 880 × 500 × 245 мм. Меняются также стенка и положение фланца.'
    },
    automation: {
      brief:'Автоматизация',label:'автоматизация',overline:'Telegram / сценарии / инструменты',title:'От запроса —\nк следующему действию.',
      description:'Разберём повторяющийся процесс: откуда приходят данные, что нужно с ними сделать и кому передать результат. Затем соберём и проверим сценарий.',
      result:'Понятный маршрут задачи и согласованный прототип автоматизации.',input:'Опишите один повторяющийся процесс и сервисы, которые в нём участвуют.',
      image:'',alt:'',width:1,height:1,
      work:'Из диалога в действие',status:'Интерактивный прототип',workURL:'automation/',section:'automation/',sectionLabel:'Попробовать другие сценарии',contact:'Обсудить автоматизацию',
      proof:'В примере используются подготовленные данные. Карточка JSON создаётся в браузере.'
    }
  };
  const tabs = [...document.querySelectorAll('[data-service]')];
  const defaultService = Object.hasOwn(services,initialHash) ? initialHash : Object.hasOwn(services,initialURL.searchParams.get('service')) ? initialURL.searchParams.get('service') : 'web';
  let selected = defaultService;
  let variant = 'tall';

  function setLinkLabel(link,text) {
    const arrow = document.createElement('span');arrow.setAttribute('aria-hidden','true');arrow.textContent = '↗';
    link.replaceChildren(document.createTextNode(text+' '),arrow);
  }
  function updateURL() {
    const url = new URL(location.href);
    if(selected === 'web') url.searchParams.delete('service');else url.searchParams.set('service',selected);
    history.replaceState(null,'',url);
  }
  function setServiceImage(image, path, alt, width, height) {
    if (['assets/camera-studio.webp','assets/tall-light.webp','assets/wide-light.webp'].includes(path)) {
      const stem = path.slice(0,-5);
      image.sizes = '(max-width:760px) 95vw, (max-width:1400px) 48vw, 800px';
      image.srcset = [480,960,1440].map(w=>stem+'-'+w+'.webp '+w+'w').join(', ');
      image.src = stem+'-960.webp';
    } else {
      image.removeAttribute('srcset'); image.removeAttribute('sizes');
      image.src = path;
    }
    image.alt=alt;image.width=width;image.height=height;
  }
  function setVariant(next) {
    variant = next === 'wide' ? 'wide' : 'tall';
    document.querySelectorAll('[data-cad-variant]').forEach(button => button.setAttribute('aria-pressed',String(button.dataset.cadVariant === variant)));
    if(selected !== 'engineering') return;
    setServiceImage($('#service-image'),'assets/'+variant+'-light.webp', variant === 'wide' ? 'Широкий бак 880 × 500 × 245 мм, стенка 4,5 мм' : 'Высокий бак 740 × 345 × 470 мм, стенка 3,2 мм',1600,1000);

    $('#service-work-link').href = variant === 'wide' ? 'engineering/?variant=wide' : 'engineering/';
  }
  function selectService(key,{sync=true,announce=true} = {}) {
    if(!Object.hasOwn(services,key)) return;
    selected = key;
    const data = services[key];
    tabs.forEach(tab => {const active = tab.dataset.service === key;tab.setAttribute('aria-selected',String(active));tab.tabIndex = active ? 0 : -1;});
    $('#service-panel').setAttribute('aria-labelledby','tab-'+key);
    $('#service-media').dataset.kind = key;
    const automated = key === 'automation';
    $('#work-browser').hidden = key !== 'web';
    $('.service-image-window').hidden = automated;
    $('#automation-example').hidden = !automated;
    $('#cad-variants').hidden = key !== 'engineering';
    if(!automated) {
      setServiceImage($('#service-image'),data.image,data.alt,data.width,data.height);
    }
    for(const [id,value] of Object.entries({
      'service-overline':data.overline,'service-title':data.title,'service-description':data.description,
      'service-result':data.result,'service-input':data.input,'service-work-title':data.work,
      'service-work-status':data.status,'service-proof':data.proof,'contact-direction':'Направление: '+data.label
    })) $('#'+id).textContent = value;
    $('#service-work-link').href = data.workURL;
    $('#service-section-link').href = data.section;
    setLinkLabel($('#service-section-link'),data.sectionLabel);
    setLinkLabel($('#service-contact'),data.contact);
    $('#service-brief').dataset.brief = data.brief;
    $('#contact-brief').dataset.brief = data.brief;
    if(key === 'engineering') setVariant(variant);
    if(sync) updateURL();
    if(announce) $('#service-announcement').textContent = `Выбрано направление: ${data.label}. ${data.result}`;
  }
  tabs.forEach((tab,index) => {
    tab.addEventListener('click',() => selectService(tab.dataset.service));
    tab.addEventListener('keydown',event => {
      let next;
      if(event.key === 'ArrowRight') next = (index+1)%tabs.length;
      if(event.key === 'ArrowLeft') next = (index+tabs.length-1)%tabs.length;
      if(event.key === 'Home') next = 0;
      if(event.key === 'End') next = tabs.length-1;
      if(next === undefined) return;
      event.preventDefault();selectService(tabs[next].dataset.service);tabs[next].focus();
      tabs[next].scrollIntoView({block:'nearest',inline:'nearest',behavior:reduced.matches?'auto':'smooth'});
    });
  });
  document.querySelectorAll('[data-cad-variant]').forEach(button => button.addEventListener('click',() => setVariant(button.dataset.cadVariant)));
  window.addEventListener('popstate',() => {
    const key = new URLSearchParams(location.search).get('service');
    selectService(Object.hasOwn(services,key)?key:'web',{sync:false});
  });
  function handleHash() {
    const key = location.hash.slice(1);
    if(Object.hasOwn(services,key)) {
      selectService(key,{sync:false});
      $('#services').scrollIntoView({block:'start',behavior:reduced.matches?'auto':'smooth'});
    } else if(Object.hasOwn(legacyRoutes,key)) location.href = new URL(legacyRoutes[key],location.href).href;
    else if(key === 'about') $('#process').scrollIntoView({block:'start',behavior:reduced.matches?'auto':'smooth'});
    else if(key === 'studio') $('#works').scrollIntoView({block:'start',behavior:reduced.matches?'auto':'smooth'});
  }
  window.addEventListener('hashchange',handleHash);
  selectService(defaultService,{sync:false,announce:false});
  if(Object.hasOwn(services,initialHash) || ['about','studio'].includes(initialHash)) requestAnimationFrame(handleHash);

  const strip = $('#proof-strip');
  function updateStripControls() {
    $('#proof-previous').disabled = strip.scrollLeft < 5;
    $('#proof-next').disabled = strip.scrollLeft+strip.clientWidth >= strip.scrollWidth-5;
  }
  function moveStrip(direction) {strip.scrollBy({left:direction*strip.clientWidth*.76,behavior:reduced.matches?'auto':'smooth'});}
  $('#proof-previous').addEventListener('click',() => moveStrip(-1));
  $('#proof-next').addEventListener('click',() => moveStrip(1));
  strip.addEventListener('scroll',updateStripControls,{passive:true});
  new ResizeObserver(updateStripControls).observe(strip);
  updateStripControls();

  const flows = {
    web:{input:'Нужен сайт',title:'Собрать структуру сайта',copy:'Назначение, страницы, материалы и примеры.',questions:['Для кого нужен сайт?','Какие страницы и материалы уже есть?'],next:'Подготовить бриф сайта'},
    document:{input:'Нужно разобрать документ',title:'Подготовить план сводки',copy:'Назначение документа, ключевые разделы и вопросы к источнику.',questions:['Для кого готовится сводка?','Какая глубина разбора нужна?'],next:'Уточнить исходный документ и формат сводки'},
    cad:{input:'Нужна параметрическая модель',title:'Зафиксировать изменяемые параметры',copy:'Размеры, варианты геометрии и нужный формат модели.',questions:['Что должно меняться между вариантами?','Есть ли чертёж или исходная модель?'],next:'Согласовать параметры генератора'}
  };
  function updateFlow() {
    const data = flows[$('#flow-task').value];
    $('#flow-result-title').textContent = data.title;$('#flow-result-copy').textContent = data.copy;
  }
  $('#flow-task').addEventListener('change',updateFlow);
  $('#flow-download').addEventListener('click',() => {
    const data = flows[$('#flow-task').value];
    const result = {type:'portfolio_demo',status:'Подготовленный пример маршрута',input:data.input,questions:data.questions,next_step:data.next,sent:false};
    const url = URL.createObjectURL(new Blob([JSON.stringify(result,null,2)+'\n'],{type:'application/json;charset=utf-8'}));
    const anchor = document.createElement('a');anchor.href = url;anchor.download = 'task-route-example.json';document.body.append(anchor);anchor.click();anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url),2000);
    $('#service-announcement').textContent = 'Пример маршрута подготовлен в JSON.';
  });
})();
