# Render Lab · draft

Reference renderer: [three-gpu-pathtracer](https://github.com/gkjohnson/three-gpu-pathtracer), MIT. The author's [studio rover example](https://gkjohnson.github.io/tools/docs/three-gpu-pathtracer/) is the visual/performance reference. No NASA model is included. CC0 stock materials and HDRIs are catalogued separately; all assets are served locally. Original portfolio GLBs and posters are imported locally.

## Build and preview
Requires Node 22.12+ (or a compatible newer Node). From this directory:
```sh
npm ci
npm run check
npm run dev
npm run build
npm run preview
```
The Vite build produces a portable static site in dist/ with relative asset URLs. Do not copy node_modules or publish the raw source as a runnable site. Direct rendering dependency versions match upstream v0.0.30's peer ranges; Use the committed lockfile for reproducible installs. Do not upgrade three-mesh-bvh independently without regression testing.

## Integration
`src/studio.js` is the reusable core: load a GLB, normalize display scale, studio lighting, orbit controls, WebGPU progressive rendering, WebGL preview/fallback, pixel budgets, lifecycle. `src/main.js` is only the portfolio-specific model selection and UI. For an Azimut site, copy the core and supply that site's approved models and posters. Eventually publish a shared package instead of maintaining divergent copies. The existing homepage and its orbit-scene engine are untouched.

## Release gate
- Build on a clean runner and retain the lockfile.
- Compare three existing models with their current offline renders, including material appearance and camera usability.
- Test on a real Android phone (the rover working is evidence for the upstream demo, not this implementation), desktop GPU and WebGPU-disabled browser. Test both modes, failure, resize, offscreen pause, repeated loads and tab changes.
- Record time to first useful frame, sample convergence, mobile heat and memory behavior.
- Keep a static poster available; no rendering at all on browsers without WebGL2 or WebGPU.
- Verify notices for all distributed libraries and rights to every published asset.
- Only after these tests, add a build step to the Pages workflow and navigation links. No production deployment in this branch.

## Material library

Six stock PBR presets and two 1K HDRI studios are declared in stock-assets.json. The actual files are stored under public/materials and shipped by Vite. Select the floor and light presets in the Render Lab UI; the engineering GLB source materials stay unchanged. For future scenes, import loadStockMaterial and loadStockEnvironment from src/material-library.js and supply a local baseUrl if the library is mounted at a different path. Run python3 scripts/import-stock.py --verify to validate completeness and hashes. The import script can rebuild the library from the original providers; it is not invoked in the browser or a normal build.

The initial import produced 23 verified binary files (16,677,404 bytes). The temporary import workflow was removed after the files were committed. Normal CI uses npm ci and verifies the local assets without contacting the stock providers. To curate additional assets, update stock-assets.json, run the importer manually, inspect the provenance and commit the files.
