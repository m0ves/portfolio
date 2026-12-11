import { mountStudio } from './studio.js';
import { MATERIALS, ENVIRONMENTS } from './material-library.js';
import cubesat from '../../assets/cubesat.glb?url';
import cubePoster from '../../assets/cubesat-poster.webp?url';
import camera from '../../assets/camera.glb?url';
import cameraPoster from '../../assets/camera-studio.webp?url';
import tank from '../../assets/tall.glb?url';
import tankPoster from '../../assets/tall-studio.webp?url';

const models = {
  cubesat: { url: cubesat, poster: cubePoster, label: 'CubeSat · оригинальная визуальная концепция' },
  camera: { url: camera, poster: cameraPoster, label: 'Камера · оригинальная визуальная концепция' },
  tank: { url: tank, poster: tankPoster, label: 'Ёмкость · CAD-модель' },
};
const params = new URLSearchParams(location.search);
const model = Object.hasOwn(models, params.get('model')) ? params.get('model') : 'cubesat';
const quality = params.get('quality') === 'fast' ? 'fast' : 'auto';
const el = id => document.getElementById(id);
function choose(id, items, fallback) {
  const control = el(id);
  for (const item of items) control.add(new Option(item.label, item.id));
  const selected = params.get(id);
  control.value = items.some(item => item.id === selected) ? selected : fallback;
  return control.value;
}
const floorMaterial = choose('floor', MATERIALS, 'brushed-concrete');
const environment = choose('environment', ENVIRONMENTS, 'soft-studio');
el('model').value = model; el('quality').value = quality;
el('poster').src = models[model].poster;
el('provenance').textContent = models[model].label;
function navigate() {
  const p = new URLSearchParams({ model: el('model').value, quality: el('quality').value, floor: el('floor').value, environment: el('environment').value });
  location.search = p.toString();
}
el('model').addEventListener('change', navigate);
el('quality').addEventListener('change', navigate);
el('floor').addEventListener('change', navigate);
el('environment').addEventListener('change', navigate);
try {
  const studio = await mountStudio(el('viewport'), {
    modelUrl: models[model].url, mode: quality, floorMaterial, environment,
    onStatus({ message, ready }) { el('status').textContent = message; el('reset').disabled = !ready; },
  });
  el('reset').addEventListener('click', () => studio.resetView());
  window.addEventListener('pagehide', event => { if (!event.persisted) studio.dispose(); });
} catch (error) {
  el('status').textContent = 'Предварительный кадр · не удалось загрузить интерактивную сцену';
  console.error(error);
}
