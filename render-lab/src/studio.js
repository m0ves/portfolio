import * as THREE from 'three';
import { loadStockMaterial, loadStockEnvironment } from './material-library.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';

export const PROFILES = Object.freeze({
  mobile: Object.freeze({ dpr: 1, maxPixels: 420000, maxSamples: 32, frameBudget: 50000, maxBounces: 6 }),
  desktop: Object.freeze({ dpr: 1.5, maxPixels: 1600000, maxSamples: 64, frameBudget: 250000, maxBounces: 10 }),
});

function studioEnvironment() {
  const canvas = document.createElement('canvas');
  canvas.width = 256; canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas 2D unavailable');
  const g = ctx.createLinearGradient(0, 0, 0, 128);
  g.addColorStop(0, '#9ca7b5'); g.addColorStop(.52, '#4e5560'); g.addColorStop(1, '#1d2027');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 256, 128);
  const texture = new THREE.CanvasTexture(canvas);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export async function createStudioScene(modelUrl, { floorMaterial = 'brushed-concrete', environment = 'soft-studio' } = {}) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x252c36);
  scene.environment = await loadStockEnvironment(environment).catch(error => {
    console.warn('HDRI fallback', error);
    return studioEnvironment();
  });
  scene.environmentIntensity = .55;
  const model = (await new GLTFLoader().loadAsync(modelUrl)).scene;
  const wrapper = new THREE.Group();
  wrapper.add(model);
  wrapper.updateMatrixWorld(true);
  const bounds = new THREE.Box3().setFromObject(wrapper);
  const size = bounds.getSize(new THREE.Vector3());
  const largest = Math.max(size.x, size.y, size.z);
  if (!Number.isFinite(largest) || largest <= 0) throw new Error('Empty or invalid model');
  wrapper.scale.setScalar(2.2 / largest);
  wrapper.updateMatrixWorld(true);
  bounds.setFromObject(wrapper);
  const center = bounds.getCenter(new THREE.Vector3());
  wrapper.position.set(-center.x, -bounds.min.y + .025, -center.z);
  scene.add(wrapper);
  const floorPBR = await loadStockMaterial(floorMaterial, { repeat: 40 }).catch(error => {
    console.warn('Floor material fallback', error);
    return new THREE.MeshStandardMaterial({ color: 0x4c5562, roughness: .36, metalness: .12 });
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), floorPBR);
  floor.rotation.x = -Math.PI / 2;
  scene.add(floor);
  const target = new THREE.Vector3(0, size.y * (2.2 / largest) / 2 + .025, 0);
  for (const [color, intensity, w, h, xyz] of [
    [0xfff0dd, 9, 3.2, 3.2, [3.2, 3.4, 2.8]],
    [0xdfeaff, 2.25, 4, 4, [-3.9, 2.1, 2.5]],
    [0xffffff, 13.5, 2.6, 2.6, [-1.9, 3.7, -3.6]],
  ]) {
    const light = new THREE.RectAreaLight(color, intensity, w, h);
    light.position.set(...xyz); light.lookAt(target); scene.add(light);
  }
  const camera = new THREE.PerspectiveCamera(42, 1, .05, 100);
  camera.position.copy(target).add(new THREE.Vector3(2.8, 1.65, 3.35));
  return { scene, camera, target };
}

function disposeScene(scene) {
  const disposed = new Set();
  const free = obj => { if (obj && !disposed.has(obj)) { disposed.add(obj); obj.dispose?.(); } };
  scene.traverse(obj => {
    free(obj.geometry);
    for (const material of Array.isArray(obj.material) ? obj.material : [obj.material]) {
      if (!material) continue;
      for (const value of Object.values(material)) if (value?.isTexture) free(value);
      free(material);
    }
  });
  free(scene.environment);
}

/**
 * One isolated view. The host owns the poster and status UI.
 * Scene changes invalidate the accumulated image; for a different GLB, remount.
 */
export async function mountStudio(host, { modelUrl, mode = 'auto', floorMaterial, environment, onStatus = () => {} }) {
  const profile = matchMedia('(pointer: coarse)').matches ? PROFILES.mobile : PROFILES.desktop;
  const { scene, camera, target } = await createStudioScene(modelUrl, { floorMaterial, environment });
  const controls = new OrbitControls(camera, host);
  controls.target.copy(target);
  controls.enableDamping = true; controls.enablePan = false;
  controls.minDistance = 1.6; controls.maxDistance = 9;
  controls.maxPolarAngle = Math.PI / 2 - .025;
  controls.update(); controls.saveState();
  let raster = null, gpu = null, tracer = null, active = 'poster';
  let disposed = false, inView = true, dirty = true, frameId = 0;
  let width = 1, height = 1, dpr = 1;
  let gpuFailed = false;
  function notify(mode, message, ready = false) { if (!disposed) onStatus({ mode, message, ready }); }
  function size(renderer) { renderer.setPixelRatio(dpr); renderer.setSize(width, height); }
  function resize() {
    width = Math.max(1, host.clientWidth); height = Math.max(1, host.clientHeight);
    dpr = Math.min(devicePixelRatio || 1, profile.dpr, Math.sqrt(profile.maxPixels / (width * height)));
    camera.aspect = width / height; camera.updateProjectionMatrix();
    if (raster) size(raster);
    if (gpu) size(gpu);
    if (tracer && active === 'path') tracer.updateCamera();
    dirty = true;
  }
  function releaseRaster() {
    if (!raster) return;
    raster.domElement.remove(); raster.dispose(); raster = null;
  }
  function releaseGPU() {
    if (tracer) { try { tracer.dispose(); } catch (_) {} tracer = null; }
    if (gpu) { gpu.domElement.remove(); try { gpu.dispose(); } catch (_) {} gpu = null; }
  }
  function useRaster(message) {
    if (disposed) return;
    active = 'poster';
    try {
      if (!raster) {
        RectAreaLightUniformsLib.init();
        raster = new THREE.WebGLRenderer({ antialias: true, alpha: false });
        raster.toneMapping = THREE.ACESFilmicToneMapping;
        size(raster);
        raster.render(scene, camera);
        host.append(raster.domElement);
      }
      active = 'raster'; dirty = true;
      notify('raster', message, true);
    } catch (error) {
      releaseRaster();
      notify('poster', 'Доступен только предварительный кадр: ' + error.message);
    }
  }
  function fallback(error) {
    if (disposed || gpuFailed) return;
    gpuFailed = true;
    active = 'poster';
    releaseGPU();
    useRaster('Экономный режим · WebGPU недоступен');
    console.warn('Render Lab path tracing fallback', error);
  }
  function changed() {
    if (disposed) return;
    dirty = true;
    if (tracer && active === 'path') {
      try { tracer.updateCamera(); }
      catch (error) { fallback(error); }
    }
  }
  controls.addEventListener('change', changed);
  const observer = new ResizeObserver(resize); observer.observe(host);
  const intersection = new IntersectionObserver(entries => { inView = entries[0]?.isIntersecting ?? true; });
  intersection.observe(host);
  resize();
  useRaster('Экономный предпросмотр');
  function frame() {
    if (disposed) return;
    frameId = requestAnimationFrame(frame);
    if (!inView || document.hidden) return;
    controls.update();
    if (active === 'path' && tracer) {
      try { if (!tracer.complete || dirty) tracer.renderSample(); }
      catch (error) { fallback(error); }
    } else if (active === 'raster' && raster && dirty) {
      try { raster.render(scene, camera); }
      catch (error) { releaseRaster(); active = 'poster'; notify('poster', 'Ошибка WebGL · предварительный кадр'); }
    }
    dirty = false;
  }
  frameId = requestAnimationFrame(frame);

  async function enablePathTracing() {
    if (!navigator.gpu) { notify(active, 'WebGPU недоступен · экономный режим', active === 'raster'); return; }
    try {
      notify(active, 'Подготовка трассировки путей…', active === 'raster');
      const [webgpu, path, workers] = await Promise.all([
        import('three/webgpu'), import('three-gpu-pathtracer/webgpu'), import('three-mesh-bvh/worker')
      ]);
      if (disposed) return;
      gpu = new webgpu.WebGPURenderer({ antialias: false, trackTimestamp: true });
      gpu.toneMapping = THREE.ACESFilmicToneMapping;
      await gpu.init();
      if (disposed) { releaseGPU(); return; }
      if (!gpu.backend?.isWebGPUBackend) throw new Error('WebGPU backend not available');
      size(gpu);
      tracer = new path.WebGPUPathTracer(gpu);
      tracer.frameBudget = profile.frameBudget;
      tracer.maxSamples = profile.maxSamples;
      tracer.maxBounces = profile.maxBounces;
      tracer.setBVHWorker(workers.GenerateMeshBVHWorker);
      tracer.addEventListener('progress', event => {
        if (active !== 'path') return;
        const percent = Number.isFinite(event.progress) ? ' · ' + Math.round(100 * event.progress) + '%' : '';
        notify('path', 'Path tracing · ' + event.stage + percent, true);
      });
      tracer.addEventListener('complete', () => { if (active === 'path') notify('path', 'Path tracing · накопление завершено', true); });
      await tracer.setScene(scene, camera);
      if (disposed || gpuFailed) { releaseGPU(); return; }
      size(gpu); tracer.updateCamera();
      gpu.backend?.device?.lost?.then(error => { if (!disposed) fallback(error); });
      tracer.renderSample();
      host.append(gpu.domElement);
      active = 'path'; releaseRaster(); dirty = true;
      notify('path', 'Path tracing · накопление сэмплов', true);
    } catch (error) { fallback(error); }
  }
  if (mode === 'auto') void enablePathTracing();

  return {
    resetView() { if (!disposed) { controls.reset(); changed(); } },
    dispose() {
      if (disposed) return;
      disposed = true; cancelAnimationFrame(frameId);
      observer.disconnect(); intersection.disconnect(); controls.dispose();
      releaseGPU(); releaseRaster(); disposeScene(scene);
    },
  };
}
