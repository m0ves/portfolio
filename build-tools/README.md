# CAD-derived portfolio assets

The two GLB files and the four studio images are made from the project's own
CadQuery models. No customer photograph is used in their production.

## Geometry provenance

`extract_cad_meshes.py` imports the unchanged `generate.py` and calls
`build(config)` for the two original JSON configurations. Every returned solid
is tessellated independently at linear deflection 0.18 mm and angular deflection
0.12 rad. The resulting mesh has the original CAD part name. No components are
replaced with Blender primitives, and no mesh decimation is applied.

Generator SHA-256:
`1de4dbbe3c36f45019b9a5a08ea8a84b9738adddeb18ab70ee55d5d1f221c1fd`.

| Variant | Repository config | Bodies / GLB meshes | Triangles |
| --- | --- | ---: | ---: |
| Tall | `examples/tall.json` | 102 | 46,192 |
| Wide | `examples/wide.json` | 97 | 39,364 |

These configuration paths are relative to
`engineering/parametric-tank-generator`. The full source hashes and tessellation
settings are in `mesh-provenance.json`. That original build record identifies the
wide configuration as `parameter_proof/wide.json`, its path in the evidence ZIP;
the repository copy at `examples/wide.json` has exactly the same bytes and SHA-256.

## Units and coordinates

CAD millimetres are converted to metres for rendering. The complete model is
translated upward by 22 mm so that the underside of its feet is at ground level.
Blender uses Z up; the glTF exporter converts to standard glTF Y up.
The models retain all relative component positions. GLB root objects are
`tank_tall` and `tank_wide`. Each child has its original name and a
`cad_part_name` extra field, making component selection possible in a viewer.

GLB is a tessellated visual representation. The project's STEP files remain the
CAD interchange files and the basis for dimensional verification.

## Interactive exploded view

Both GLB files contain one animation named `Explode`, duration 2 seconds,
with LINEAR interpolation. At time 0 the model is assembled. At time 2 upper
components are raised along glTF Y, end panels move outward along X, and supports
move downward along Y. The shell remains fixed. This is an illustrative exploded
view, not a physical assembly or disassembly sequence. The animation changes only
translations; geometry, materials and default assembled transforms are unchanged.

`add_explode_animation.py` verifies that the original binary mesh data is
unchanged and every first keyframe matches its assembled node translation.
The checks are recorded in `animation-verification.json`.

Main tower flange surface hotspots, in glTF metres:

| Variant | Node | Assembled position X, Y, Z | Normal |
| --- | --- | --- | --- |
| Tall | `top-04-tower-flange` | `-0.0222, 0.499, 0.05015` | `0, 1, 0` |
| Wide | `top-01-tower-flange` | `-0.220, 0.274, -0.0207` | `0, 1, 0` |

These points are on the top surface of the front rim, clear of the neck. During
the animation add `0.14 * progress` metres to Y, with progress ranging from 0 to 1.

## Materials and scene

Six PBR materials describe the intended visual finish: graphite blue powder
coat, dark inset panels, satin aluminium, machined steel fasteners, dark metal
necks, and rubber seals/feet. These are rendering choices; they do not assign
engineering material properties to the CAD model.

Studio images are rendered with Blender 4.3.2 / Cycles, 192 samples, AgX, four
large area lights, an orthographic camera, and a matte studio floor. Dark and
light backgrounds use the same CAD-derived mesh. The GLB files contain the tank
and its named parts only; the floor, studio lights, and cameras are excluded.

## Rebuild

Run the following commands **from the repository root**, in an activated Python
environment. The original build used Python 3.12.16, `cadquery==2.7.0`, and Blender
4.3.2. The `blender` executable must be on PATH. CadQuery and Pillow run in the
normal Python environment; Blender uses its bundled Python.

The default CAD source directory is `engineering/parametric-tank-generator`.
It contains `generate.py`, `examples/tall.json`, and `examples/wide.json`.

```bash
python -m pip install -r engineering/parametric-tank-generator/requirements.txt Pillow
python build-tools/extract_cad_meshes.py
blender -b --python build-tools/render_tanks.py -- --variant tall --look dark
blender -b --python build-tools/render_tanks.py -- --variant wide --look dark
blender -b --python build-tools/render_tanks.py -- --variant tall --look light
blender -b --python build-tools/render_tanks.py -- --variant wide --look light
python build-tools/add_explode_animation.py
python build-tools/finalize_assets.py
```

To use a separately extracted original evidence ZIP, point `--source` at the
directory containing `generate.py`:

```bash
python build-tools/extract_cad_meshes.py --source "/path/to/extracted/Tank_Parametric_Proof"
```

The extractor prefers `examples/wide.json` and falls back to
`parameter_proof/wide.json` for that original ZIP layout.

Generated outputs resolve under `build-tools` and the adjacent root `assets`
folder, regardless of the working directory. Add `--preview` to a Blender command
for 960 × 600 / 32 samples, or `--export-only` for a GLB export without a render.
Dark render/export commands write static GLBs; run `add_explode_animation.py`
after them to add the interactive animation. `finalize_assets.py` expects all four
completed 1600 × 1000 PNG renders and both animated GLBs.

Generated `.blend` scenes, PNG renders, intermediate mesh JSON, static GLB
backups, and execution logs are **not included in the repository**. They are
created locally during a rebuild and excluded by `build-tools/.gitignore`.
The published web viewer uses the finished files in `assets` and does not need
those intermediates.

The published WEBP images are 1600 × 1000, converted from the original PNG
renders at quality 92. No text, dimensions, or generated markings are baked into
the images. `finalize_assets.py` requires Pillow and writes the image files and
`assets/cad-assets.json`, including verified sizes, triangle counts and hashes.
