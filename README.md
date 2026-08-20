# 3D Asset Automation Toolkit

Python tooling that drives **Blender in the background** to batch-process game-ready 3D assets. Tested with **Blender 5.0** (also written for 3.6 LTS and 4.x).

Drop a folder of FBX/OBJ/GLB files in, get back named meshes, welded topology, LOD stacks, organized materials, studio preview PNGs, FBX + GLB exports, and a DAM catalog with descriptions and tags.

This is production pipeline work: units, axis conversion, naming conventions, and LOD budgets — not a one-off Blender script.

## What it automates

| Step | What actually happens |
| --- | --- |
| **Batch import** | FBX, OBJ, glTF/GLB, STL, PLY, Collada, Alembic, USD, `.blend` |
| **Rename** | Unreal `SM_Category_Name_LOD0` / `M_Name`, Unity PascalCase, or snake_case |
| **Optimize** | Apply scale, bottom-center origin, weld, degenerate dissolve, recalc normals, auto-smooth |
| **LODs** | Collapse decimate (or unsubdivide) at 50% / 25% / 12.5% faces kept, min-tri floor |
| **Materials** | Guarantee Principled BSDF, name slots, texture-set dedupe, purge unused |
| **Previews** | EEVEE studio lighting, 3/4 camera or turntable, transparent PNG |
| **Export** | Per-LOD FBX + GLB with Unity/Unreal axis and unit presets |
| **Catalog** | Sidecar JSON + CSV; OpenAI vision/text tags when `OPENAI_API_KEY` is set, otherwise heuristic |

## Architecture

Host CPython never imports `bpy`. It writes a JSON job, launches Blender with `--factory-startup`, and Blender loads this repo on `sys.path`.

```mermaid
flowchart LR
  inbox[inbox/ models] --> cli[assetkit CLI]
  cli --> blender[Blender background]
  blender --> import[Import]
  import --> opt[Optimize]
  opt --> name[Rename]
  name --> mats[Materials]
  mats --> lod[LODs]
  lod --> prev[Preview]
  prev --> exp[FBX / GLB]
  exp --> report[report.json]
  report --> ai[Catalog + tags]
  ai --> out[output/assets]
```

```
src/assetkit/            Host CLI, config, naming, AI catalog
src/assetkit/blender/    bpy operators (import → export)
addons/assetkit_panel/   Viewport sidebar for the same ops
config/default.yaml      Pipeline knobs
```

## Install

```bash
# 1. Blender 3.6 LTS or 4.x on PATH, or set BLENDER_PATH
# 2. Toolkit
pip install -e .

assetkit doctor
```

Windows example:

```powershell
$env:BLENDER_PATH = "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"
pip install -e .
assetkit doctor
```

Optional AI catalog (falls back to heuristic without a key):

```bash
pip install -e ".[ai]"
set OPENAI_API_KEY=sk-...
```

## Quick start

No source files required — the demo builds a crate, barrel, and rock inside Blender and runs the full stack:

```bash
assetkit process --demo -o ./output --engine unreal
```

Real batch:

```bash
assetkit init --engine unreal
# copy .fbx / .glb / .obj into ./inbox  (subfolders become category prefixes)
assetkit process -c pipeline.yaml
```

Useful flags:

```bash
assetkit process -i ./inbox -o ./output --formats fbx,glb --engine unity
assetkit process --no-lods --no-preview --dry-run
assetkit catalog ./output
```

## Output layout

```
output/
  report.json
  catalog.json
  catalog.csv
  assets/
    SM_Props_Crate/
      metadata.json
      previews/SM_Props_Crate.png
      exports/fbx/SM_Props_Crate_LOD0.fbx
      exports/fbx/SM_Props_Crate_LOD1.fbx
      exports/glb/SM_Props_Crate_LOD0.glb
```

## 3D production notes

**Units.** Blender stays in meters. Unreal FBX export uses `global_scale=100` (cm). Turn that off in YAML (`export.fbx_scale: 1.0`) if Unreal’s importer already has *Convert Scene Unit* enabled — otherwise assets come in 100× large. Unity keeps scale `1.0`.

**Origins.** Game props get origin at **bottom-center**, then the group is moved to world origin so they sit on the ground plane when dropped into a level.

**LODs.** Ratios are faces *kept* (`0.5` = half of LOD0). Collapse decimate preserves quads better than triangulating first; glTF triangulates on export. A `min_tris` floor stops junk LODs on already-cheap meshes.

**Naming.** Folder `inbox/Weapons/rifle.fbx` → `SM_Weapons_Rifle_LOD0` and `M_Weapons_Rifle`. Incoming `SM_` / `_LOD0` prefixes are stripped so reruns stay idempotent.

**Materials.** Missing slots get a Principled BSDF. Name tokens like `metal` / `glass` / `wood` set metallic-roughness defaults. Duplicate slots that share the same image set are instanced to one datablock.

**Previews.** Key / fill / rim area lights, 50mm camera framed to the world bounds. EEVEE by default so a folder of props does not need a Cycles farm. Transparent film so the PNG drops onto a DAM card.

## Config

See [`config/default.yaml`](config/default.yaml). Engine-oriented copies:

- [`examples/unreal_pipeline.yaml`](examples/unreal_pipeline.yaml)
- [`examples/unity_pipeline.yaml`](examples/unity_pipeline.yaml)

LOD and export snippets:

```yaml
lods:
  ratios: [0.5, 0.25, 0.125]
  method: decimate          # or unsubdivide for subd-heavy models
  min_tris: 64

export:
  formats: [fbx, glb]
  lod_mode: separate        # or lod0_only
  fbx_scale: null           # null = engine preset
```

## Blender UI addon

Edit → Preferences → Add-ons → Install → select `addons/assetkit_panel`. Set **assetkit src folder** to this repo’s `src` directory. The **Assetkit** sidebar then runs optimize / LOD / export on the viewport selection.

Headless still uses the CLI; the addon is for lookdev while a file is open.

## Direct Blender invocation

```bash
blender --background --factory-startup --python scripts/blender_entry.py -- --job job.json --src src
```

Job JSON is what `assetkit process --dry-run` prints. Blender’s Python only needs the stdlib plus `bpy` — PyYAML stays on the host.

## Tests

```bash
pip install -e ".[dev]"
pytest -q
```

Naming, config, catalog, and CLI dry-run tests do not require Blender. `assetkit process --demo` is the integration smoke test.

## License

MIT
