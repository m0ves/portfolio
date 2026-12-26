'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const model = $('#camera-model');
  const render = $('#study-render');
  const stage = $('#study-stage');
  const status = $('#scene-status');
  const modeButtons = [...document.querySelectorAll('button[data-mode]')];
  let mode = 'render', modelReady = false, modulePromise, loadTimer, gpuAvailable;
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  function supports3D() {
    if(gpuAvailable === true) return true;
    try {
      const testCanvas = document.createElement('canvas');
      const gl = testCanvas.getContext('webgl2');
      if(!gl) return false;
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      gpuAvailable = true;
      return true;
    } catch { return false; }
  }
  const defaultOrbit = '35deg 70deg 110%';

  function showMode(next) {
    mode = next;
    stage.dataset.mode = mode;
    modeButtons.forEach(button => button.setAttribute('aria-pressed',String(button.dataset.mode === mode)));
    const active3D = mode === 'model' && modelReady;
    render.hidden = active3D;
    model.hidden = !active3D;
    $('#render-detail').hidden = mode === 'model';
    $('#model-spin').hidden = mode !== 'model' || reducedMotion.matches;
    $('#model-reset').hidden = mode !== 'model';
    $('#model-spin').disabled = !modelReady;
    $('#model-reset').disabled = !modelReady;
    $('#scene-caption').textContent = active3D ? 'Интерактивная 3D-модель' : 'Студийный рендер';
    $('#mode-hint').textContent = mode === 'model' ? 'Потяните для вращения. Приблизьте, чтобы рассмотреть.' : 'Один предмет. Несколько способов увидеть.';
    if(mode === 'render') {
      $('#scene-loading').hidden = true;
      model.autoRotate = false;
      $('#model-spin').setAttribute('aria-pressed','false');
      clearTimeout(loadTimer);
    }
  }

  function modelError(message) {
    clearTimeout(loadTimer);
    if(!modelReady) model.removeAttribute('src');
    showMode('render');
    status.textContent = message;
  }

  async function activate3D() {
    status.textContent = '';
    if(!modelReady && !supports3D()) {modelError('WebGL 2 недоступен. Рендер можно рассмотреть и скачать; 3D-модель доступна в GLB.');return;}
    showMode('model');
    if(modelReady) return;
    $('#scene-loading').hidden = false;
    clearTimeout(loadTimer);
    loadTimer = setTimeout(() => {if(mode === 'model' && !modelReady) modelError('Модель загружается слишком долго. Рендер доступен; открыть 3D можно повторно.');},30000);
    try {
      if(!customElements.get('model-viewer')) {
        if(!modulePromise) modulePromise = import('../assets/vendor/model-viewer.min.js').catch(error => {modulePromise = null; throw error;});
        await modulePromise;
        await customElements.whenDefined('model-viewer');
      }
      if(mode !== 'model') return;
      model.hidden = false;
      model.style.visibility = 'hidden';
      model.src = '../assets/camera.glb';
    } catch {
      modelError('В этом браузере 3D не открылось. Рендер можно рассмотреть и скачать; модель доступна в GLB.');
    }
  }

  modeButtons.forEach(button => button.addEventListener('click',() => {
    if(button.dataset.mode === 'model') activate3D();
    else {status.textContent = '';showMode('render');}
  }));
  model.addEventListener('load',() => {
    modelReady = true;
    clearTimeout(loadTimer);
    model.style.visibility = 'visible';
    $('#scene-loading').hidden = true;
    if(mode === 'model') {showMode('model');status.textContent = 'Модель готова. Управляйте ракурсом перетаскиванием.';}
  });
  model.addEventListener('error',() => {modelReady = false;if(mode === 'model') modelError('Модель не загрузилась. Доступны исходный рендер и отдельная ссылка на GLB.');});
  $('#model-reset').addEventListener('click',() => {
    model.cameraTarget = 'auto auto auto';
    model.cameraOrbit = defaultOrbit;
    model.fieldOfView = '28deg';
    model.autoRotate = false;
    $('#model-spin').setAttribute('aria-pressed','false');
    if(typeof model.resetTurntableRotation === 'function') model.resetTurntableRotation();
    if(typeof model.jumpCameraToGoal === 'function') model.jumpCameraToGoal();
    status.textContent = 'Исходный ракурс восстановлен.';
  });
  $('#model-spin').addEventListener('click',event => {
    const enabled = !reducedMotion.matches && event.currentTarget.getAttribute('aria-pressed') !== 'true';
    event.currentTarget.setAttribute('aria-pressed',String(enabled));
    model.autoRotate = enabled;
  });
  reducedMotion.addEventListener('change',()=> {
    if(reducedMotion.matches){ model.autoRotate = false; $('#model-spin').setAttribute('aria-pressed','false'); }
    showMode(mode);
  });
  document.addEventListener('visibilitychange',()=> {
    if(document.hidden){ model.autoRotate = false; $('#model-spin').setAttribute('aria-pressed','false'); }
  });
  const fullscreen = $('#stage-fullscreen');
  if(!document.fullscreenEnabled) fullscreen.hidden = true;
  fullscreen.addEventListener('click',async () => {
    try {if(document.fullscreenElement) await document.exitFullscreen();else await stage.requestFullscreen();}
    catch {status.textContent = 'Полный экран недоступен. Рендер можно увеличить кнопкой «Рассмотреть».';}
  });
  document.addEventListener('fullscreenchange',() => {
    fullscreen.innerHTML = document.fullscreenElement ? 'Свернуть <span aria-hidden="true">↙</span>' : 'На весь экран <span aria-hidden="true">↗</span>';
    fullscreen.setAttribute('aria-label',document.fullscreenElement ? 'Выйти из полноэкранного режима' : 'Открыть сцену на весь экран');
  });

  const viewer = $('#render-viewer'), canvas = $('#viewer-canvas'), image = $('#viewer-image'), zoomInput = $('#viewer-zoom');
  const state = {zoom:1,x:0,y:0,drag:null};
  let returnFocus;
  function fittedImage() {
    const box = canvas.getBoundingClientRect();
    const width = image.naturalWidth || 2400, height = image.naturalHeight || 1700;
    const fit = Math.min(box.width/width,box.height/height);
    return {box,width:width*fit,height:height*fit};
  }
  function updateViewer() {
    const fit = fittedImage();
    const limitX = Math.max(0,(fit.width*state.zoom-fit.box.width)/2);
    const limitY = Math.max(0,(fit.height*state.zoom-fit.box.height)/2);
    state.x = Math.min(limitX,Math.max(-limitX,state.x));
    state.y = Math.min(limitY,Math.max(-limitY,state.y));
    image.style.setProperty('--zoom',String(state.zoom));
    image.style.setProperty('--pan-x',`${state.x}px`);
    image.style.setProperty('--pan-y',`${state.y}px`);
    zoomInput.value = String(Math.round(state.zoom*100));
    $('#viewer-scale').textContent = `${Math.round(state.zoom*100)}%`;
  }
  function zoomTo(zoom) {
    const next = Math.min(2.5,Math.max(1,zoom));
    const ratio = next/state.zoom;
    state.x *= ratio;state.y *= ratio;state.zoom = next;
    updateViewer();
  }
  function openViewer(x = .5,y = .5,zoom = 1) {
    returnFocus = document.activeElement;
    viewer.showModal();
    document.body.style.overflow = 'hidden';
    const fit = fittedImage();
    state.zoom = zoom;state.x = (.5-x)*fit.width*zoom;state.y = (.5-y)*fit.height*zoom;
    updateViewer();
    $('#viewer-close').focus();
  }
  $('#render-detail').addEventListener('click',() => openViewer());
  document.querySelectorAll('[data-detail-x]').forEach(button => button.addEventListener('click',() => openViewer(Number(button.dataset.detailX),Number(button.dataset.detailY),2.15)));
  $('#viewer-close').addEventListener('click',() => viewer.close());
  viewer.addEventListener('close',() => {document.body.style.overflow = '';state.drag = null;canvas.classList.remove('is-dragging');returnFocus?.focus();});
  zoomInput.addEventListener('input',() => zoomTo(Number(zoomInput.value)/100));
  $('#viewer-reset').addEventListener('click',() => {state.x = 0;state.y = 0;zoomTo(1);});
  canvas.addEventListener('wheel',event => {event.preventDefault();zoomTo(state.zoom + (event.deltaY < 0 ? .1 : -.1));},{passive:false});
  canvas.addEventListener('pointerdown',event => {
    if(event.button !== 0) return;
    state.drag = {id:event.pointerId,x:event.clientX,y:event.clientY,startX:state.x,startY:state.y};
    canvas.setPointerCapture(event.pointerId);canvas.classList.add('is-dragging');
  });
  canvas.addEventListener('pointermove',event => {
    if(!state.drag || event.pointerId !== state.drag.id) return;
    state.x = state.drag.startX + event.clientX-state.drag.x;
    state.y = state.drag.startY + event.clientY-state.drag.y;
    updateViewer();
  });
  const stopDrag = () => {state.drag = null;canvas.classList.remove('is-dragging');};
  canvas.addEventListener('pointerup',stopDrag);canvas.addEventListener('pointercancel',stopDrag);canvas.addEventListener('lostpointercapture',stopDrag);
  viewer.addEventListener('keydown',event => {
    if(event.target === zoomInput) return;
    if(['+','=','-','0','ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)) event.preventDefault();
    if(event.key === '+' || event.key === '=') zoomTo(state.zoom+.1);
    if(event.key === '-') zoomTo(state.zoom-.1);
    if(event.key === '0') {state.x = 0;state.y = 0;zoomTo(1);}
    if(event.key === 'ArrowLeft') state.x += 40;
    if(event.key === 'ArrowRight') state.x -= 40;
    if(event.key === 'ArrowUp') state.y += 40;
    if(event.key === 'ArrowDown') state.y -= 40;
    updateViewer();
  });
  new ResizeObserver(() => {if(viewer.open) updateViewer();}).observe(canvas);
})();
