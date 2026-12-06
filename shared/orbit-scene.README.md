# Orbit exhibit engine

Buildless ES module. Three.js **0.187.0** is vendored under `assets/vendor/three/`
with its MIT license and a provenance manifest. Addon bare imports are rewritten
to the adjacent local build; no import map or CDN is required.

```js
import { createOrbitScene } from './shared/orbit-scene.js';
const exhibit = await createOrbitScene(document.querySelector('.scene'), {
  onReady: ({ id, source, canExplode }) => {},
  onError: ({ id, error, fatal }) => {},
  onInteract: ({ id, type }) => {},
});
await exhibit.select('engineering');
exhibit.setExploded(true);
exhibit.setAutoRotate(false);
exhibit.resetView();
// exhibit.dispose();
```

The engine creates one visible canvas only. The caller owns layout, headings,
controls, status, loading feedback and the CSS poster fallback. The container
must have a nonzero width and height. `createOrbitScene` returns after renderer
initialization and begins loading `space` in the background. `onReady` fires for
each loaded selection; `select` also returns a promise. New selections supersede
older in-flight selections. A WebGL creation failure calls `onError` and rejects
initialization; an asset failure calls `onError` and rejects `select`.

## Exhibits

| ID | Source |
| --- | --- |
| `space` | `assets/cubesat.glb`, original spacecraft concept |
| `engineering` | `assets/tall.glb`, real CAD-derived assembly |
| `visual` | `assets/camera.glb`, original FORM 01 product study |
| `web` | Original layered chrome screens and generated screen graphics |
| `automation` | Original dark device, flow diagram and connected modules |
| `robotics` | Original articulated manipulator visual concept |
| `media` | Original orbital motion composition |

`ai` is a compatibility alias for `visual`, not an AI/server exhibit.
Procedural exhibits are visual concepts, not completed customer projects or
validated engineering designs. The camera and CubeSat are likewise original
visual studies. The caller should keep these distinctions visible.

GLBs are centered and uniformly scaled in a wrapper for presentation; source
geometry is not edited. A clip named `Explode` is scrubbed when present. For
CubeSat, named parent nodes `solar-left`, `solar-right`, `payload`, and
`electronics` have illustrative separation vectors. Procedural groups carry
their own separation vectors. All separation is illustrative, not an assembly
instruction.

## Performance and access

- DPR capped at 1.5, 1024 px shadow map, 256 px PMREM studio environment.
- Auto-orbit starts paused; enable it explicitly with `setAutoRotate(true)`.
- No post-processing pipeline or external textures.
- Rendering pauses when the page is hidden or the container is offscreen.
- Reduced motion disables auto-orbit, smooth transitions and secondary motion.
- Drag / one finger: orbit; wheel / two fingers: constrained zoom.
- Focused canvas: arrow keys orbit, `+` / `-` zoom, `0` resets.
- Optional external controls use the public API; no DOM controls are injected.
- `dispose()` releases observers, controls, geometries, materials and textures.

Official references consulted:

- https://threejs.org/manual/pages/installation.html
- https://threejs.org/docs/pages/OrbitControls.html
- https://threejs.org/docs/pages/GLTFLoader.html
- https://threejs.org/docs/pages/WebGLRenderer.html
- https://threejs.org/docs/pages/RoomEnvironment.html
- https://threejs.org/docs/pages/PMREMGenerator.html
