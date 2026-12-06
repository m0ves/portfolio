# CubeSat — original visual exhibit concept

This asset was created specifically for the portfolio's interactive web exhibition. It is an **original procedural visual concept**, generated from primitives and custom meshes. It is **not an export, modification or verification of the author's earlier CubeSat CAD assembly**.

There are no imported spacecraft models, third-party textures, photographs or client images. The procedural source contains the complete geometry, materials and studio-lighting setup.

## Outputs

- `assets/cubesat.glb` — five independently selectable assemblies; metre units, Y up, X across the deployed solar wings, +Z toward the front of the instrument.
- `assets/cubesat-poster.webp` — 1600 × 1200 studio render on pure black, without text.
- `assets/cubesat-manifest.json` — provenance, exact exported bounds, group names and suggested exhibit-only separation vectors.
- `build-tools/cubesat-source.blend` — editable Blender scene, including the original lighting and camera.
- `build-tools/cubesat-generate.py` — complete deterministic generator.

The nominal frame is **100 × 100 × 340.5 mm**. The opened exhibit occupies approximately **459 × 340.5 × 113.1 mm** in glTF X/Y/Z order; the manifest records the measured bounds. The wings are modeled in the deployed state.

## Rebuild

The source was generated and rendered using **Blender 4.3.2**. From the repository root:

```bash
blender -b --python build-tools/cubesat-generate.py
```

For a quick, smaller lighting preview:

```bash
blender -b --python build-tools/cubesat-generate.py -- --quick
```

The generator writes GLB, manifest and Blender scene, renders with Cycles, then uses Pillow to composite the transparent render onto pure black and save WebP. Pillow must be available to Blender's Python for the final conversion. If it is unavailable, the script retains the PNG and prints a conversion instruction. The generator needs no downloaded assets or network access.

Rendering uses ordinary Cycles samples, without a required GPU or OpenImageDenoise installation. The regular render uses 192 samples. Quick mode uses 64 samples at 960 × 720.

## Web interaction

The GLB contains the parent nodes `frame`, `payload`, `solar-left`, `solar-right` and `electronics`, each with one merged child mesh. Their origins coincide with the frame center. Every part remains correctly positioned when those parent nodes are at `[0, 0, 0]`.

The `explode_translation_m` fields in the manifest are optional presentation offsets. They separate the upper payload, electronics stack and solar wings for inspection. They are **not a deployment simulation or an assembly procedure**. No animation or physics is baked into the model.

Materials use ordinary metallic/roughness PBR and clearcoat. There are no texture images, Draco dependencies, embedded cameras or lights in the GLB. The scene uses 21 materials and approximately 51 material primitives, rather than hundreds of individually rendered screws and electronic components.

## What is modeled

The scene includes chamfered aluminium L-section corner rails, cross-ties, fastener heads and sockets, a partly open six-board electronics stack, PCB headers and contact blades, ICs and passives, standoffs, wiring clips and harnesses, two hinged solar wings with individually clipped-corner cells and mesh contact grids, rear stiffeners, a layered aperture with a curved optical front element, a planar antenna patch and a restrained gold thermal blanket.

These are visually meaningful details for exploring an engineering object. Their appearance does not establish hardware capability, electrical connectivity, material certification or physical suitability.

## Reference and scope

The [Cal Poly CubeSat Design Specification, Rev. 14.1](https://www.nasa.gov/wp-content/uploads/2018/01/cubesatdesignspecificationrev14_12022-02-09.pdf) was consulted only for the nominal proportions of a 3U body. The geometry is not claimed to conform to that specification or any launch-provider interface.

No flight qualification, clearance assessment, manufacturing review, structural calculation, thermal calculation, electrical design validation or test result is implied. This asset is a newly made visual concept for a browser exhibition.
