import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import catalog from '../stock-assets.json';

export const MATERIALS = Object.freeze(catalog.materials.map(Object.freeze));
export const ENVIRONMENTS = Object.freeze(catalog.environments.map(Object.freeze));
const root = new URL('./materials/', document.baseURI);

/** Caller owns and disposes the returned material and all its maps. */
export async function loadStockMaterial(id, { repeat = 1, baseUrl = root, color = 0xffffff } = {}) {
  const item = MATERIALS.find(m => m.id === id);
  if (!item) throw new RangeError('Unknown stock material: ' + id);
  const loader = new THREE.TextureLoader();
  const maps = {};
  const settled = await Promise.allSettled(item.maps.map(async role => {
    const texture = await loader.loadAsync(new URL(item.id + '/' + role + '.jpg', baseUrl).href);
    maps[role] = texture;
    texture.colorSpace = role === 'color' ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(repeat, repeat);
    texture.anisotropy = 4;
  }));
  const failed = settled.find(result => result.status === 'rejected');
  if (failed) {
    Object.values(maps).forEach(texture => texture.dispose());
    throw failed.reason;
  }
  return new THREE.MeshStandardMaterial({
    color, map: maps.color, normalMap: maps.normal,
    normalScale: new THREE.Vector2(1, 1),
    roughness: 1, roughnessMap: maps.roughness,
    metalness: item.metallic ? 1 : 0, metalnessMap: maps.metalness ?? null,
  });
}

/** Linear high dynamic range environment, no CDN request in browser. */
export async function loadStockEnvironment(id, { baseUrl = root } = {}) {
  if (!ENVIRONMENTS.some(e => e.id === id)) throw new RangeError('Unknown HDRI: ' + id);
  const tex = await new HDRLoader().loadAsync(new URL('hdri/' + id + '.hdr', baseUrl).href);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  return tex;
}
