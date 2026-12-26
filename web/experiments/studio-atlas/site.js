'use strict';

(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const caseRoot = '../../../engineering/parametric-tank-generator/';
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const formatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 });
  const number = value => formatter.format(value).replace('-', '−');
  const signed = value => value > 0 ? `+${number(value)}` : number(value);
  const variants = {
    tall: { label: 'Высокий', code: 'T — 01', dimensions: [740, 345, 470], wall: 3.2, radius: 55, x: -22.2, y: 0, top: 10, solids: 102, flange: [-0.0222, 0.499, 0.05015], target: [-0.0222, 0.49625, 0], wallPoint: [0, 0.257, 0.1725] },
    wide: { label: 'Широкий', code: 'W — 02', dimensions: [880, 500, 245], wall: 4.5, radius: 67, x: -220, y: 70, top: 6, solids: 97, flange: [-0.220, 0.274, -0.0207], target: [-0.220, 0.27125, -0.070], wallPoint: [0, 0.1445, 0.25] }
  };
  const projects = {
    nutrifit: { number: '02', title: 'NutriFit', path: 'NutriFit/', description: 'Лендинг о питании: содержание и визуальная подача на одной странице.' },
    chelphoto: { number: '03', title: 'Chelphoto', path: 'chelphoto/', description: 'Портфолио свадебного фотографа. Главный материал — фотографии.' },
    graffiti: { number: '04', title: 'Стенография', path: 'graffiti/', description: 'Веб-проект фестиваля уличного искусства.' },
    pretzel: { number: '05', title: 'Крендель', path: 'pretzel-bakery/', description: 'Сайт пекарни с демонстрационной корзиной.' },
    steelfox: { number: '06', title: 'Стальной Лис', path: 'steel-fox/', description: 'Сайт клуба единоборств.' }
  };
  const baseConfigs = {
    tall: { length: 740, width: 345, height: 470, corner_radius: 55, wall: 3.2, trim_rings: true, mounts: true, top: [{ kind: 'lid', u: .18, y: 5, size: 78 }, { kind: 'port', u: .29, y: -63, size: 15 }, { kind: 'port', u: .32, y: 65, size: 10 }, { kind: 'tower', u: .47, y: 0, size: 51 }, { kind: 'port', u: .54, y: -91, size: 9 }, { kind: 'port', u: .59, y: 91, size: 9 }, { kind: 'cap', u: .68, y: 0, size: 31 }, { kind: 'port', u: .73, y: -80, size: 9 }, { kind: 'port', u: .77, y: 81, size: 9 }, { kind: 'lid', u: .86, y: 0, size: 47 }], side_cap: false, end_plug: true },
    wide: { length: 880, width: 500, height: 245, corner_radius: 67, wall: 4.5, trim_rings: true, mounts: true, top: [{ kind: 'tower', u: .25, y: 70, size: 50 }, { kind: 'lid', u: .50, y: -95, size: 82 }, { kind: 'flange', u: .68, y: 78, size: 48 }, { kind: 'cap', u: .72, y: -95, size: 34 }, { kind: 'port', u: .86, y: 82, size: 12 }, { kind: 'port', u: .13, y: -102, size: 16 }], side_cap: false, end_plug: false }
  };
  const sectionNames = { studio: 'Студия', engineering: 'Инженерия', web: 'Веб-проекты', about: 'О проекте' };
  const initialParams = new URLSearchParams(location.search);
  const initialSection = location.hash.slice(1);
  const state = {
    view: initialParams.get('view') === 'atlas' ? 'atlas' : 'studio',
    section: Object.hasOwn(sectionNames, initialSection) ? initialSection : 'studio',
    variant: initialParams.get('variant') === 'wide' ? 'wide' : 'tall',
    webProject: Object.hasOwn(projects, initialParams.get('project')) ? initialParams.get('project') : 'nutrifit',
    wants3D: false,
    loadedVariant: null,
    loading: false,
    explode: 0,
    camera: 'overview',
    previewSize: 'desktop',
    editorBase: 'tall'
  };
  const model = $('#tank-model');
  const render = $('#tank-render');
  const modelContainer = $('#model-container');
  const visual = $('#visual-frame');
  const progressBar = $('#model-progress');
  const progressFill = $('#model-progress > span');
  const modelMessage = $('#model-message');
  const toggle3D = $('#toggle-3d');
  const explodeSlider = $('#explode-slider');
  const webPreview = $('#web-preview');
  const form = $('#config-form');
  let modulePromise;
  let loadingTimeout;
  let pendingVariant;
  let frameProject;

  function announce(message) {
    $('#announcement').textContent = message;
  }

  function syncURL() {
    const url = new URL(location.href);
    url.searchParams.set('view', state.view);
    if (state.variant === 'wide') url.searchParams.set('variant', 'wide');
    else url.searchParams.delete('variant');
    if (state.section === 'web') url.searchParams.set('project', state.webProject);
    else url.searchParams.delete('project');
    url.hash = state.section;
    history.replaceState(null, '', url);
  }

  function setHeading() {
    const isSheet = state.view === 'atlas' || state.section === 'engineering';
    const first = $('#tank-title > span');
    const second = $('#tank-title > em');
    first.textContent = isSheet ? 'Параметрический' : 'Одна логика.';
    second.textContent = isSheet ? 'бак.' : 'Две формы.';
    const intro = $('.stage-intro');
    if (state.section === 'engineering') {
      intro.textContent = 'Два проверенных варианта. Геометрия, параметры и исходники.';
    } else {
      intro.replaceChildren(document.createTextNode('Один Python-скрипт.'), document.createElement('br'), document.createTextNode(' Два JSON. Две проверенные сборки.'));
    }
  }

  function updatePoster() {
    const look = state.view === 'atlas' ? 'light' : 'studio';
    render.dataset.fallback = '';
    render.src = `../../../assets/${state.variant}-${look}.webp`;
    render.alt = `${state.view === 'atlas' ? 'Светлый' : 'Студийный'} рендер ${state.variant === 'tall' ? 'высокого' : 'широкого'} бака из точной CAD-геометрии`;
  }

  function setView(view, options = {}) {
    state.view = view === 'atlas' ? 'atlas' : 'studio';
    document.documentElement.dataset.view = state.view;
    $('meta[name="theme-color"]').content = state.view === 'atlas' ? '#eeece3' : '#171d20';
    $$('[data-view-button]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.viewButton === state.view)));
    setHeading();
    updatePoster();
    if (!options.silent) announce(`Оформление: ${state.view === 'atlas' ? 'Атлас' : 'Предметная студия'}.`);
    if (options.sync !== false) syncURL();
  }

  function setSection(section, options = {}) {
    if (!Object.hasOwn(sectionNames, section)) return;
    state.section = section;
    document.body.dataset.section = section;
    document.body.dataset.project = section === 'web' ? state.webProject : 'tank';
    const showTank = section === 'studio' || section === 'engineering';
    $('#tank-stage').hidden = !showTank;
    $('#web-stage').hidden = section !== 'web';
    $('#about-stage').hidden = section !== 'about';
    $$('[data-section-link]').forEach(link => {
      if (link.dataset.sectionLink === section) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    $$('[data-project-link]').forEach(button => {
      const active = showTank ? button.dataset.projectLink === 'tank' : section === 'web' && button.dataset.projectLink === state.webProject;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    });
    setHeading();
    if (section === 'web') updateWebProject();
    if (!showTank && typeof model.pause === 'function') model.pause();
    document.title = section === 'web' ? `${projects[state.webProject].title} — Молдованов` : section === 'engineering' ? 'Генератор баков — Молдованов' : 'Молдованов — инженерия и веб';
    if (!options.silent) announce(`Раздел: ${sectionNames[section]}${section === 'web' ? `. ${projects[state.webProject].title}` : ''}.`);
    if (options.sync !== false) syncURL();
  }

  function setVariant(variant, options = {}) {
    if (!Object.hasOwn(variants, variant)) return;
    const didChange = state.variant !== variant;
    state.variant = variant;
    document.body.dataset.variant = variant;
    const data = variants[variant];
    $$('[data-variant-button]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.variantButton === variant)));
    $('#variant-code').textContent = data.code;
    const dimensions = $('#body-dimensions');
    dimensions.replaceChildren();
    data.dimensions.forEach((value, index) => {
      if (index) {
        const times = document.createElement('span');
        times.textContent = '×';
        dimensions.append(times);
      }
      dimensions.append(document.createTextNode(number(value)));
    });
    $('#wall-value').textContent = number(data.wall);
    $('#radius-value').textContent = number(data.radius);
    $('#flange-value').replaceChildren(document.createTextNode(`${signed(data.x)} / ${signed(data.y)} `));
    const unit = document.createElement('small');
    unit.textContent = 'мм';
    $('#flange-value').append(unit);
    $('#top-value').textContent = data.top;
    $('#scene-body-count').textContent = `${data.solids} CAD-ТЕЛА`;
    $('#dimension-length').textContent = `L ${data.dimensions[0]} мм`;
    $('#dimension-height').textContent = `H ${data.dimensions[2]} мм`;
    $('#step-link').href = `${caseRoot}examples/step/${variant}.step`;
    $('#dialog-step-link').href = `${caseRoot}examples/step/${variant}.step`;
    $('#json-link').href = `${caseRoot}examples/${variant}.json`;
    model.alt = `Интерактивная модель: ${data.label.toLowerCase()} бак, корпус ${data.dimensions.join(' на ')} мм. Перетаскивайте для вращения, используйте кнопки ракурсов.`;
    updatePoster();
    if (didChange) {
      state.explode = 0;
      state.camera = 'overview';
      explodeSlider.value = '0';
      $('#explode-value').textContent = '0%';
      if (state.wants3D) start3D();
      else showRender();
    }
    updateHotspots();
    if (!options.silent) announce(`${data.label} вариант: корпус ${data.dimensions.join(' на ')} миллиметров, стенка ${number(data.wall)} миллиметра.`);
    if (options.sync !== false) syncURL();
  }

  function setProgress(value) {
    const percent = Math.max(0, Math.min(100, Math.round(value * 100)));
    progressBar.setAttribute('aria-valuenow', String(percent));
    progressFill.style.width = `${percent}%`;
  }

  function showRender() {
    clearTimeout(loadingTimeout);
    state.wants3D = false;
    state.loading = false;
    visual.classList.remove('is-interactive');
    modelContainer.hidden = true;
    progressBar.hidden = true;
    $('#camera-presets').hidden = true;
    $('#scene-medium').textContent = state.view === 'atlas' ? 'РЕНДЕР CAD-МОДЕЛИ' : 'СТУДИЙНЫЙ РЕНДЕР';
    $('#scene-hint').textContent = 'Точная геометрия из STEP';
    $('#toggle-3d > span').textContent = 'Вращать модель';
    toggle3D.setAttribute('aria-pressed', 'false');
    explodeSlider.disabled = true;
    $('#explode-caption').textContent = 'Доступна во вращаемом 3D';
    if (typeof model.pause === 'function') model.pause();
  }

  function fail3D(message) {
    showRender();
    modelMessage.textContent = message;
  }

  async function loadModelViewer() {
    if (customElements.get('model-viewer')) return;
    if (!modulePromise) {
      modulePromise = import('../../../assets/vendor/model-viewer.min.js').catch(error => {
        modulePromise = undefined;
        throw error;
      });
    }
    await modulePromise;
    await customElements.whenDefined('model-viewer');
  }

  function supportsWebGL2() {
    try {
      const gl = document.createElement('canvas').getContext('webgl2');
      if (!gl) return false;
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      return true;
    } catch { return false; }
  }

  async function start3D() {
    if (!supportsWebGL2()) {
      fail3D('WebGL 2 недоступен. Рендер, JSON и исходный STEP доступны.');
      return;
    }
    state.wants3D = true;
    modelMessage.textContent = '';
    $('#toggle-3d > span').textContent = 'Вернуть рендер';
    toggle3D.setAttribute('aria-pressed', 'true');
    if (state.loadedVariant === state.variant && model.loaded) {
      reveal3D();
      return;
    }
    state.loading = true;
    visual.classList.remove('is-interactive');
    modelContainer.hidden = true;
    $('#camera-presets').hidden = true;
    explodeSlider.disabled = true;
    $('#scene-medium').textContent = 'ЗАГРУЗКА ГЕОМЕТРИИ';
    $('#scene-hint').textContent = 'Рендер остаётся доступен';
    progressBar.hidden = false;
    setProgress(0);
    clearTimeout(loadingTimeout);
    loadingTimeout = setTimeout(() => {
      if (state.wants3D && state.loading) fail3D('3D загружается слишком долго. Рендер и исходный STEP доступны; можно попробовать ещё раз.');
    }, 25000);
    try {
      await loadModelViewer();
      if (!state.wants3D) return;
      pendingVariant = state.variant;
      modelContainer.hidden = false;
      model.style.visibility = 'hidden';
      model.src = `../../../assets/${state.variant}.glb`;
      updateHotspots();
      setCamera('overview', { silent: true });
    } catch (error) {
      fail3D('Не удалось открыть 3D в этом браузере. Рендер, JSON и исходный STEP доступны.');
    }
  }

  function reveal3D() {
    if (!state.wants3D || state.loadedVariant !== state.variant) return;
    clearTimeout(loadingTimeout);
    state.loading = false;
    modelContainer.hidden = false;
    model.style.visibility = 'visible';
    visual.classList.add('is-interactive');
    progressBar.hidden = true;
    $('#camera-presets').hidden = false;
    $('#scene-medium').textContent = '3D-МОДЕЛЬ';
    $('#scene-hint').textContent = 'Перетаскивайте для вращения';
    $('#toggle-3d > span').textContent = 'Вернуть рендер';
    toggle3D.setAttribute('aria-pressed', 'true');
    modelMessage.textContent = '';
    const hasExplode = (model.availableAnimations || []).includes('Explode');
    explodeSlider.disabled = !hasExplode;
    $('#explode-caption').textContent = hasExplode ? 'Иллюстрация состава, не порядок сборки' : 'Разнесённая схема недоступна для этой модели';
    if (hasExplode) {
      model.animationName = 'Explode';
      model.pause();
      setExplode(Number(explodeSlider.value));
    }
    updateHotspots();
    announce(`3D загружено: ${variants[state.variant].label.toLowerCase()} вариант, ${variants[state.variant].solids} CAD-тела.`);
  }

  function vectorText(vector) {
    return vector.map(value => `${Number(value.toFixed(7))}m`).join(' ');
  }

  function updateHotspots() {
    const data = variants[state.variant];
    const flange = [...data.flange];
    flange[1] += .14 * state.explode;
    const hotspot = $('#flange-hotspot');
    hotspot.dataset.position = vectorText(flange);
    hotspot.setAttribute('aria-label', `Центр фланца: X ${signed(data.x)}, Y ${signed(data.y)} миллиметров. Открыть проверку.`);
    $('#wall-hotspot').dataset.position = vectorText(data.wallPoint);
    $('#wall-hotspot').setAttribute('aria-label', `Корпус: стенка ${number(data.wall)} миллиметра. Открыть описание.`);
    if (typeof model.updateHotspot === 'function') {
      model.updateHotspot({ name: 'hotspot-flange', position: vectorText(flange), normal: '0 1 0' });
      model.updateHotspot({ name: 'hotspot-wall', position: vectorText(data.wallPoint), normal: '0 0 1' });
    }
  }

  function setCamera(camera, options = {}) {
    if (!['overview', 'top', 'flange', 'end'].includes(camera)) return;
    state.camera = camera;
    $$('[data-camera]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.camera === camera)));
    const expanded = state.explode > 0;
    model.cameraTarget = 'auto auto auto';
    if (camera === 'overview') model.cameraOrbit = `35deg 65deg ${expanded ? '140%' : '105%'}`;
    if (camera === 'top') model.cameraOrbit = `0deg 5deg ${expanded ? '145%' : '110%'}`;
    if (camera === 'end') model.cameraOrbit = `90deg 80deg ${expanded ? '145%' : '105%'}`;
    if (camera === 'flange') {
      const point = [...variants[state.variant].target];
      point[1] += .14 * state.explode;
      model.cameraTarget = vectorText(point);
      model.cameraOrbit = '35deg 48deg 36%';
    }
    if (reducedMotion.matches && typeof model.jumpCameraToGoal === 'function') model.jumpCameraToGoal();
    if (!options.silent) announce(`Ракурс: ${$(`[data-camera="${camera}"]`).textContent}.`);
  }

  function setExplode(percent) {
    const safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
    const wasExpanded = state.explode > 0;
    state.explode = safePercent / 100;
    explodeSlider.value = String(safePercent);
    explodeSlider.setAttribute('aria-valuetext', `${safePercent} процентов разнесения деталей`);
    $('#explode-value').textContent = `${safePercent}%`;
    if (state.loadedVariant === state.variant && typeof model.pause === 'function') {
      model.pause();
      const duration = Number.isFinite(model.duration) && model.duration > 0 ? model.duration : 2;
      // Avoid wrapping a repeating clip at exactly duration while paused.
      model.currentTime = Math.min(duration * state.explode, Math.max(0, duration - .000001));
    }
    updateHotspots();
    if (state.camera === 'flange') setCamera('flange', { silent: true });
    else if (wasExpanded !== (state.explode > 0)) setCamera(state.camera, { silent: true });
  }

  function updateWebProject() {
    const project = projects[state.webProject];
    $('#web-eyebrow').textContent = `${project.number} / ВЕБ-ПРОЕКТ`;
    $('#web-title').textContent = project.title;
    $('#web-description').textContent = project.description;
    $('#web-address').textContent = project.path;
    $('#web-open').href = '../../../' + project.path;
    $('#web-source').href = `https://github.com/m0ves/portfolio/tree/main/${project.path.slice(0, -1)}`;
    webPreview.title = `Живой предпросмотр проекта ${project.title}`;
    if (frameProject !== state.webProject) {
      $('#web-preview-status').textContent = 'Загружается живой предпросмотр';
      webPreview.src = '../../../' + project.path;
      frameProject = state.webProject;
    }
  }

  function setPreviewSize(size) {
    state.previewSize = size === 'mobile' ? 'mobile' : 'desktop';
    $('#browser-frame').dataset.size = state.previewSize;
    $$('[data-preview-size]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.previewSize === state.previewSize)));
    announce(`Предпросмотр: ${state.previewSize === 'mobile' ? 'телефон' : 'десктоп'}.`);
  }

  function openDialog(id) {
    const dialog = $(`#${id}`);
    if (dialog.open) return;
    dialog.showModal();
  }

  function openEditor() {
    state.editorBase = state.variant;
    const config = baseConfigs[state.editorBase];
    const tower = config.top.find(part => part.kind === 'tower');
    ['length', 'width', 'height', 'wall', 'corner_radius'].forEach(key => { form.elements.namedItem(key).value = String(config[key]); });
    form.elements.namedItem('tower_u').value = String(tower.u);
    form.elements.namedItem('tower_y').value = String(tower.y);
    $('#editor-errors').hidden = true;
    $('#editor-errors').replaceChildren();
    $('#editor-success').textContent = '';
    updateEditorCoordinate();
    openDialog('editor-dialog');
  }

  function updateEditorCoordinate() {
    const length = form.elements.namedItem('length').valueAsNumber;
    const u = form.elements.namedItem('tower_u').valueAsNumber;
    $('#editor-x').textContent = Number.isFinite(length) && Number.isFinite(u) ? `${signed((u - .5) * length)} мм` : '—';
    $('#editor-success').textContent = '';
  }

  function buildEditedConfig() {
    const config = JSON.parse(JSON.stringify(baseConfigs[state.editorBase]));
    ['length', 'width', 'height', 'wall', 'corner_radius'].forEach(key => { config[key] = form.elements.namedItem(key).valueAsNumber; });
    const tower = config.top.find(part => part.kind === 'tower');
    tower.u = form.elements.namedItem('tower_u').valueAsNumber;
    tower.y = form.elements.namedItem('tower_y').valueAsNumber;
    return config;
  }

  function validateConfig(config) {
    const errors = [];
    const fields = [['length', 'Длина'], ['width', 'Ширина'], ['height', 'Высота'], ['wall', 'Стенка'], ['corner_radius', 'Радиус']];
    for (const [key, label] of fields) if (!Number.isFinite(config[key]) || config[key] <= 0) errors.push(`${label}: введите положительное число.`);
    const tower = config.top.find(part => part.kind === 'tower');
    if (!Number.isFinite(tower.u) || tower.u < 0 || tower.u > 1) errors.push('Позиция u должна быть числом от 0 до 1.');
    if (!Number.isFinite(tower.y)) errors.push('Положение Y должно быть числом.');
    if (errors.length) return errors;
    if (config.length < 420) errors.push('Минимальная длина — 420 мм.');
    if (config.width < 200) errors.push('Минимальная ширина — 200 мм.');
    if (config.height < 150) errors.push('Минимальная высота — 150 мм.');
    if (config.wall < 1 || config.wall > 10) errors.push('Толщина стенки — от 1 до 10 мм.');
    const upperRadius = Math.min(config.width, config.height) / 2 - 12;
    if (!(config.corner_radius > config.wall + 5 && config.corner_radius < upperRadius)) errors.push(`Радиус должен быть больше ${number(config.wall + 5)} и меньше ${number(upperRadius)} мм.`);
    if (config.corner_radius <= 10.5) errors.push('Для торцевых элементов этого шаблона нужен радиус больше 10,5 мм.');
    if (errors.length) return errors;
    const zones = [];
    config.top.forEach((part, index) => {
      const x = (part.u - .5) * config.length;
      const radius = ['tower', 'cap'].includes(part.kind) ? part.size + 8 : part.size;
      const a = part.kind === 'lid' ? part.size / 2 : radius;
      const b = part.kind === 'lid' ? part.size * .46 : radius;
      if (Math.abs(x) + a > config.length / 2 - (config.trim_rings ? 46 : 8) || Math.abs(part.y) + b > config.width / 2 - config.corner_radius - 2) errors.push(`Верхний узел №${index + 1} (${part.kind}) не помещается на плоской части корпуса.`);
      for (const other of zones) if (Math.abs(x - other.x) < a + other.a + 2 && Math.abs(part.y - other.y) < b + other.b + 2) errors.push(`Верхние узлы №${other.index + 1} и №${index + 1} слишком близко.`);
      zones.push({ x, y: part.y, a, b, index });
    });
    return errors;
  }

  function downloadConfig(config) {
    const blob = new Blob([`${JSON.stringify(config, null, 2)}\n`], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'tank-custom.json';
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  $$('[data-view-button]').forEach(button => button.addEventListener('click', () => setView(button.dataset.viewButton)));
  $('#about-switch-view').addEventListener('click', () => setView(state.view === 'studio' ? 'atlas' : 'studio'));
  $$('a[href^="#"]').forEach(link => {
    const section = link.getAttribute('href').slice(1);
    if (!Object.hasOwn(sectionNames, section)) return;
    link.addEventListener('click', event => { event.preventDefault(); setSection(section); });
  });
  $$('[data-project-link]').forEach(button => button.addEventListener('click', () => {
    const project = button.dataset.projectLink;
    if (project === 'tank') setSection('engineering');
    else if (Object.hasOwn(projects, project)) { state.webProject = project; setSection('web'); }
  }));
  $$('[data-variant-button]').forEach(button => button.addEventListener('click', () => setVariant(button.dataset.variantButton)));
  toggle3D.addEventListener('click', () => {
    if (state.wants3D) { showRender(); modelMessage.textContent = ''; }
    else start3D();
  });
  $$('[data-camera]').forEach(button => button.addEventListener('click', () => setCamera(button.dataset.camera)));
  explodeSlider.addEventListener('input', () => setExplode(explodeSlider.value));
  $$('[data-preview-size]').forEach(button => button.addEventListener('click', () => setPreviewSize(button.dataset.previewSize)));
  $$('[data-open-details]').forEach(button => button.addEventListener('click', () => openDialog('case-dialog')));
  $('#flange-hotspot').addEventListener('click', () => openDialog('case-dialog'));
  $('#wall-hotspot').addEventListener('click', () => openDialog('case-dialog'));
  $('#open-editor').addEventListener('click', openEditor);
  $$('[data-close-dialog]').forEach(button => button.addEventListener('click', () => $(`#${button.dataset.closeDialog}`).close()));
  $$('dialog').forEach(dialog => dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const bounds = dialog.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
  }));
  model.addEventListener('progress', event => {
    if (state.loading && Number.isFinite(event.detail?.totalProgress)) setProgress(event.detail.totalProgress);
  });
  model.addEventListener('load', () => {
    state.loadedVariant = pendingVariant || state.variant;
    if (state.loadedVariant !== state.variant) return;
    state.loading = false;
    reveal3D();
  });
  model.addEventListener('error', () => {
    state.loadedVariant = null;
    if (state.wants3D) fail3D('Не удалось загрузить модель. Рендер и исходный STEP доступны.');
  });
  webPreview.addEventListener('load', () => {
    if (frameProject) $('#web-preview-status').textContent = 'Живой предпросмотр';
  });
  render.addEventListener('error', () => {
    if (!render.dataset.fallback && state.view === 'atlas') {
      render.dataset.fallback = 'studio';
      render.src = `../../../assets/${state.variant}-studio.webp`;
      return;
    }
    if (render.dataset.fallback !== 'comparison') {
      render.dataset.fallback = 'comparison';
      render.src = `${caseRoot}assets/comparison.jpg`;
      render.alt = 'Сравнение двух вариантов бака из исходного проекта';
    }
  });
  form.addEventListener('input', updateEditorCoordinate);
  form.addEventListener('submit', event => {
    event.preventDefault();
    const config = buildEditedConfig();
    const errors = validateConfig(config);
    const errorBox = $('#editor-errors');
    errorBox.replaceChildren();
    errorBox.hidden = errors.length === 0;
    if (errors.length) {
      const list = document.createElement('ul');
      errors.forEach(message => { const item = document.createElement('li'); item.textContent = message; list.append(item); });
      errorBox.append(list);
      $('#editor-success').textContent = '';
      return;
    }
    downloadConfig(config);
    $('#editor-success').textContent = 'JSON подготовлен. Следующий шаг — запуск генератора и проверка нового STEP.';
  });
  window.addEventListener('hashchange', () => {
    const section = location.hash.slice(1);
    if (Object.hasOwn(sectionNames, section)) setSection(section);
  });
  window.addEventListener('popstate', () => {
    const params = new URLSearchParams(location.search);
    setView(params.get('view') === 'atlas' ? 'atlas' : 'studio', { silent: true, sync: false });
    setVariant(params.get('variant') === 'wide' ? 'wide' : 'tall', { silent: true, sync: false });
    if (Object.hasOwn(projects, params.get('project'))) state.webProject = params.get('project');
    const section = location.hash.slice(1);
    if (Object.hasOwn(sectionNames, section)) setSection(section, { silent: true, sync: false });
  });

  setView(state.view, { silent: true, sync: false });
  setVariant(state.variant, { silent: true, sync: false });
  setSection(state.section, { silent: true, sync: false });
  showRender();
  syncURL();
})();
