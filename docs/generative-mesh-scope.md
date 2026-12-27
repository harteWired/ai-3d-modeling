# Generative-mesh branch: scope (WM#5971 phase 2, 2026-12-27)

Organic and decorative prints get their **appearance** from a generated mesh. Their **mechanical
interfaces** come from dimensioned build123d CAD. This branch is kept separate from the code-CAD
pipeline. (It is branched off `build123d-pilot` to reuse `b123d/` and the locked-test gate.)

## The rule this branch is built around

A generated mesh is never trusted for geometry that has to fit something. Concretely:
- Every hole, pocket and mating face is a build123d solid (`designs/<d>/build123d/`).
- `python/mesh_ingest.py` unions the organic mesh onto a CAD base and then **subtracts the CAD
  cutters LAST**. Generated geometry can neither supply a hole nor fill one.
- The organic mesh is simplified **before** the boolean, so the CAD interface reaches the STL
  exactly as build123d tessellated it. Measured pocket diameter: 6.1495–6.150 against 6.15
  nominal. When simplification ran after the union, the pocket measured 6.11.
- Locked tests (`geometry-tests/<d>.json`) pin the **interface only**: pockets, flat bed face,
  footprint, height, and a not-hollow volume. Appearance is deliberately untested.

## Pipeline and status

| stage | tool | status |
|---|---|---|
| image → raw mesh (local, free) | Hunyuan3D shape-only on **Hephaestus** (M4 Max, MPS/MLX), run by hephaestus-master | **GO given; waiting on first run.** Env staged in a throwaway dir; launch gated on ≥80 GB free and no co-resident 122b/72b. Model order: MLX 2.1 port → official 2.0 shapegen → community Mac port. **Not TRELLIS.2** (CUDA-only). |
| transfer | fleet scp → `designs/genmesh-proof/inbox/hunyuan3d/run-NN/` (gitignored) + `SHA256SUMS` | agreed |
| cleanup ("Blender" step) | `python/mesh_ingest.py`: trimesh + manifold3d + voxel remesh | **built, RED-proven on a synthetic stand-in.** Blender is installed on **neither** Grimnir nor Hephaestus. A scripted, deterministic cleanup replaces it, and Blender stays optional for hand sculpting. |
| + mechanical interface | `designs/genmesh-proof/build123d/genmesh_proof.py` (40 mm plinth, 2× 6×3 mm magnet pockets, +0.15 press-fit, 0.6 bed chamfer) | **built**, chamfer verified by volume (22.39 mm³ removed = analytic) |
| validate | `python/geomtest.py` (locked interface tests) + `python/geometry_analyze.py` | **16/16 PASS on stand-in.** RED: pockets not cut → 5 FAIL, rc=1. Overhangs on 20% of surface → supports needed (expected for organic). |
| slice | Bambu Studio 2.9.2.65 headless CLI on **Hephaestus** (run by hephaestus-master) | **Control slice of the stand-in PASSES, cross-checked from Grimnir:** 243 layers (counted in the G-code), Z 0.2→48.6, 12.30 g, 28 min, tree supports, embedded md5 OK. The mesh inside the 3mf is identical to ours (102,024 tris, 27,691.9 mm³) and the only transform is a Z-rotation, so orientation is kept. **Real part (run-01): sliced, interface verified in toolpaths** (below). |

Texturing is out of scope by design. FDM here is single-colour, and Hunyuan's texture stage needs
CUDA (custom rasterizer + xformers) anyway.

### Ingest failure modes found on the stand-in (now guarded)

1. **Overlapping shells are features, not floaters.** "Keep the largest component" silently deleted
   the stand-in's ears. Generated meshes are often several intersecting shells. The fix is to drop
   only components below 1% of the surface area; the real floater was 0.31%.
2. **A leaked voxel fill produces a hollow skin that passes every other check:** watertight, single
   body, z≥0. A 3.6 mm hole let the fill leak, giving 1,385 mm³ against ~22,000 mm³ real. Two fixes:
   morphological close before fill (`--close-mm`, default 4), and a **fill-leak guard** that refuses
   when solid/surface voxels < 3. RED-proven: `--close-mm 0.5` exits rc=3 `ERR:fill-leaked`, and
   no file is written. The normal run reads 15.4.

## Slicing is blocked on Grimnir, and has never run here

`python/slicer_analyze.py` has never found a slicer on this host. It fails loudly (rc=2) rather
than passing, so this is a known gap, not a false green. Every current Linux build of the candidate
slicers hard-links **WebKitGTK 4.1** (plus GStreamer, ffmpeg and libsecret), none of which are
installed:
- PrusaSlicer 2.9.x ships no Linux AppImage at all (Win/macOS only).
- PrusaSlicer 2.8.1 GTK3 AppImage → `libwebkit2gtk-4.1.so.0: not found`. Deleted (it had no
  upstream digest either).
- OrcaSlicer 2.5.5 AppImage (sha256 verified against the GitHub digest `9b54233d…`) → same.
  **Staged** at `.tools/orcaslicer-2.5.5/` (gitignored). It ships native **Bambu X1C** profiles,
  and `slicer_analyze.py` already searches `orca-slicer`.

Unblock options, for persona/Matt to choose:
- **(a) Root lane installs the runtime libraries** (`libwebkit2gtk-4.1-0`, GStreamer, ffmpeg and
  libsecret runtimes), then the staged Orca runs headless. This gives every design a real slice
  gate. It is a root change on a server and pulls in a browser engine, so it needs an owner decision.
- **(b) Slice on Hephaestus**, if Bambu Studio or Orca is installed there (asked; macOS has the
  frameworks).
- **(c) Status quo:** Matt slices in Bambu Studio by hand. The gate's slice step stays manual.

**DECIDED 2026-12-27 (wintermute-persona): (b), slice on Hephaestus with Bambu Studio 2.9.2.65** (macOS-native, so it avoids the WebKitGTK problem). The installer is persona's archive at `/opt/fleet/archive/bambu-studio-20261227/` (sha256 `9e7b79a3…`, matches SHA256SUMS). The reason for not taking (a) is to keep WebKitGTK and a browser engine **off the Grimnir server**. (a) remains a fallback, with its footprint trade-off to go to Matt only if Grimnir itself must slice. (c) hand-slicing is the stopgap until (b) is wired. Plan: hephaestus-master installs it, then slices the stand-in as a CLI control, then the real proof part. Results return to `designs/genmesh-proof/inbox/slice/` with SHA256SUMS, and a slice with 0 layers or 0 g counts as a FAIL. (I had recommended (a), on the grounds that it would activate the slice gate on the host where every design is validated.)

### Run-01: the first real generated mesh (2026-12-27)

- **Generation (hephaestus-master, measured, not assumed):** official Tencent Hunyuan3D-2.0 shapegen
  (`hunyuan3d-dit-v2-0`, HF snapshot `9cd649ba`), octree 256, 50 steps, seed 1234. Input: the repo's
  `demo.png` (a penguin holding an "HY3D" sign on two poles). Device **`mps:0`**, **0** MPS→CPU fallback
  warnings, generation **150 s**, peak RSS 15.1 GB. Raw mesh: 316,616 faces.
- ⛔ **Dependency pin is required:** `transformers==4.49.0`, `diffusers==0.32.2`. transformers 5.x
  renamed DINOv2's attention projections, so the checkpoint's image-encoder `state_dict` fails to load.
  Option (c), the MLX 2.1 port, is dead: its loader 404s on GitHub and PyPI.
- **Transfer:** pulled over the tailnet. Tar sha plus all 6 per-file sums matched the values sent on
  belfry.
- **Ingest:** light repair was enough (2 degenerate faces and one 0.01% floater dropped). The result was
  a valid manifold, so **no voxel remesh** was needed and the surface is the generator's own, simplified
  316k → 38.9k tris (organic only). `--close-mm 0.5`, deliberately small: the mesh had 0 open edges, and
  the 4 mm default would have welded the pole-to-body gaps into webs. Scaled to 45 mm and placed on the
  plinth (footprint 29.0 × 25.3 mm, inside the 40 mm plinth).
- **Locked interface tests: 16/16 PASS.** Pockets 6.1495–6.150 (nominal 6.15), height 48.499, volume
  16.55 cm³.
- **Printability (`geometry_analyze.py`, full-density wall sampling):** 39 thin-wall samples. 31 are the
  sign **poles at 0.8–1.2 mm**: printable as about 2 lines on a 0.4 nozzle, but fragile while holding a
  cantilevered sign. 3 are sub-0.4 mm slivers (foot/plinth junction, hand/pole joint, front), which the
  slicer drops. Overhangs cover 21.5% of the surface → supports.
  ⇒ **This is the generative-mesh risk the gate is there to surface.** The interface is exact. The
  appearance geometry is the generator's, and it has not been reviewed for structural strength.
- Licensing: the raw bundle and every output derived from it (`designs/genmesh-proof/output/*-run[0-9]*`)
  are gitignored. The Tencent Hunyuan3D-2.0 Community License's NOTICE and LICENSE files are in the inbox.

### Run-01 slice: the end-to-end proof is CLOSED (2026-12-27)

**Pipeline:** image → Hunyuan3D-2.0 shape (Hephaestus, MPS) → `mesh_ingest.py` (Grimnir) → locked
tests 16/16 → Bambu Studio X1C slice (Hephaestus) → toolpath verification (Grimnir).

- **The slicer's report** (relayed by hephaestus-master, and matching the files): exit 0, **242
  layers**, 27 min 17 s, **10.05 g = 8.75 g model + 1.30 g support**, tree supports. The 3mf embeds our
  exact mesh (38,860 tris, 16,551.89 mm³, 40 × 40 × 48.499). Its transforms are pure rotations (scale 1,
  det 1), so nothing was scaled. The slicer's object bbox of 55.94 mm is **supports standing on the bed
  outside the round plinth** (the sign reaches into the corners of the square) plus a 1-loop skirt. It
  is not the part.
- **The mechanical interface, read from the printer's own toolpaths** (`python/gcode_layer_check.py`):

  | | CAD | toolpaths |
  |---|---|---|
  | magnet pocket diameter (layers 1–16) | 6.15 | **6.118–6.129** (within the ±0.08 test tolerance) |
  | pocket spacing | 20.0 | **19.995–20.006** |
  | pocket depth: open through / closed by | 3.2 | open at z=3.2 (layer 16), **closed at z=3.4** (layer 17) |
  | plinth span on layer 1 (inside the bed chamfer) | ≈39.0 | **38.98** |
  | plinth span above the chamfer | 40.0 | **39.98** |
  | enclosed holes on layer 1 | 2 | **2** |

  ⇒ **A generated mesh went all the way to printer toolpaths with the CAD interface intact.** The
  thin-pole risk above still stands, and it is what a reviewer decides on (a re-run with a sturdier
  subject, or scaling up).
- ⛔ **Instrument lesson: my first toolpath numbers were WRONG, because Bambu emits arcs.** Arc
  fitting is on, and this slice has **17,333 G2/G3 moves**. A parser reading only G1 skipped most of
  every circle and reported a 40 mm plinth as **32–39 mm**, plus a first-layer "37.7 mm". Those numbers
  were plausible enough to start explaining away (chamfer? elephant-foot? all compensation was 0). They
  were caught by inconsistency: a constant cylinder can't change width from layer to layer. An earlier
  attempt (transform-mapped point probes, then k-means circle fits) was also self-inconsistent and was
  discarded rather than reported. The tracked checker interpolates arcs and **prints the arc count**,
  so an arc-blind run is visible.

### Thicken-thin-features pass + a CORRECTION to the run-01 printability finding (2026-12-27)

⛔ **Correction:** the "sign poles print at 0.8–1.2 mm" finding above, and the three "sub-0.4 slivers",
were **instrument artifacts**. Measured directly (maximum inscribed circle of each cross-section, and
then a clip-free 2D distance transform at the analyzer's own sample points mapped back to world
coordinates), the **poles are ~1.45 mm**, above the 1.2 minimum. Two defects in
`python/geometry_analyze.py`'s thin-wall estimate produced them:
1. **Chord, not diameter.** Its ray follows an estimated normal, so on small round sections it measures
   a chord and **under-reads**.
2. **Grazing slices.** A horizontal slice that skims the top or bottom of a rounded mass leaves a tiny
   island. That reads as "thin" but isn't thin in 3D. Signature: the region collapses from 300+ mm² to
   nothing within 0.1–0.2 mm of z, and the surface normal is near-horizontal (|n_z| 0.67–0.99).
   **And its reported `location` is in the section's projected 2D frame, not world XY.** That's how I
   attributed the samples to "poles". **Run-01 has no genuinely thin 3D features.**

**`python/thicken.py` + `mesh_ingest.py --min-feature 1.2` (default on).** Local thickness by
**morphological opening** (exact, via distance transforms). Corner crumbs of thick bodies are rejected
(>0.8 r from the core; right-angle corners sit at 0.73 r). The selection is grown back over the neck
where a feature joins the body. Balls are stamped at cross-section centres only, and **additions are
clipped to the organic's original bounding box**, so thickening adds girth but never changes height or
footprint. Only added material is unioned on, so never-thin regions keep the generator's surface.
- **Fixtures (15, both directions):** rods 0.6–1.0 → 1.315–1.626; tapered needle 0.5 → 1.253; 0.5 mm
  fin → 1.30; rod-on-block neck 0.6 → 1.315; thick rods, cube, sphere, capsule and 10×10×6 box → **0
  added**. A 45° knife edge is thickened **by design**: edges sharper than ~67.5° are fragile; 90°
  edges are left alone.
- **Integration:** a stand-in with a genuinely thin antenna (precondition asserted: 7.7 mm clear of the
  body, 0.785 mm) → **1.485 mm**, locked tests **16/16**. Run-01 → 0 added (correct), 16/16.
- **Three defects found while building it, all measured:**
  1. `skimage.skeletonize` (3D) returns **0 voxels** for even-width rods.
  2. A strict EDT-local-maximum ridge **misses tapers**.
  3. `0.6/0.1 == 5.999999999999999` silently shrank every ball by one voxel.
  The old **area-based floater filter also deleted thin real features** (a 0.6 mm antenna is 0.39% of
  the surface). Components are now kept if they touch the body, and connectivity is decided **after
  the union**: negligible islands are dropped and reported; a substantial disconnected body still
  refuses.

### Slicing recipe (Hephaestus) and the false-success trap it avoids

```
BambuStudio --orient 0 --arrange 1 --slice 0 \
  --load-settings "Bambu Lab X1 Carbon 0.4 nozzle.json;<0.20mm Standard @BBL X1C + support keys>.json" \
  --load-filaments "<Bambu PLA Basic @BBL X1C, FLATTENED>.json" \
  --outputdir <out> --export-3mf <name>.gcode.3mf <model.stl>
```
- ⛔ **The filament profile MUST be flattened.** Loaded by path, the leaf filament's `inherits` chain
  is NOT resolved, so `filament_density` is null and the slice **succeeds with 0.00 g**. That's a
  plausible, wrong result at exit code 0. hephaestus-master caught it and fixed it by merging
  `fdm_filament_common → fdm_filament_pla → Bambu PLA Basic @base → @BBL X1C` (child non-null wins,
  `inherits` dropped). Machine and process inherits do resolve.
- `--orient 0` keeps our orientation (the plinth and magnet pockets are the bed face). `--arrange 1`
  only rotates and translates in-plane.
- **Acceptance is read from the `.gcode.3mf`, not from the slicer's log:** layer count (`; CHANGE_LAYER`),
  top Z, grams (`slice_info.config` weight), `support_used`, the embedded md5, and the embedded mesh
  compared against the STL we sent. A slice with 0 layers or 0 g is a FAIL.
- Transfer: Grimnir→Hephaestus is a commit-pinned raw GitHub URL (the repo is public).
  Hephaestus→Grimnir is a brief read-only tailnet HTTP serve that I pull from, with SHA256SUMS sent over
  belfry. Taildrop was declined: receiving would need `tailscale set --operator=fleet`, which hands every
  agent control of Grimnir's Tailscale. A durable write-only rrsync inbox will be scoped with persona
  once routine slicing begins.

## Cloud options: FLAGGED for Matt, not signed up

| | Meshy | Tripo |
|---|---|---|
| access | API requires a **Pro-tier or higher subscription**; prepaid credits | API key; credit packs. Also resold per-run via fal.ai / WaveSpeed |
| image→3D cost | **20 credits** mesh-only, 30 with 2K/4K texture, 35 with 8K (API docs). Newer-model pages show 25–30. **The docs disagree with each other.** | official blog: **40 credits** standard (+10 texture). Resellers: **$0.30–$1.00 per run**. Sources disagree. |
| we'd need | an account + subscription, API key stored via `secrets set <ns> <key> -`, a monthly cap | same, or a fal.ai account |
| trade-offs vs local | likely better shape quality and faster; **source images leave the fleet** (privacy); texture is paid-for but unused for FDM | same |

⚠ **Prices are not verified on an official live price page.** The figures come from docs and
reseller listings that disagree. Check meshy.ai/pricing and Tripo's developer console before
budgeting. Decide only after the free local path shows whether its quality is enough.

## Risks and open items

- **Licence:** Hunyuan3D weights are under Tencent's Hunyuan community licence, which carries
  territory and usage restrictions. Personal prints look fine, but read the licence before
  publishing outputs. Raw outputs and source images stay in the gitignored inbox (this repo is
  public).
- **Scale is ambiguous.** Generated meshes are unit-normalised. `--height` sets it, so the spec
  must state the intended height.
- **Thin features:** whiskers, fingers and similar may fall under 0.4 mm nozzle width. The remesh
  pitch is 0.25 mm. Gate on `geometry_analyze.py` thin_walls once real meshes arrive.
- **Not done yet:** a real generated mesh (waiting on the Hephaestus run); a slice (blocked);
  non-author review of `geometry-tests/genmesh-proof.json` (same as the pilot tags). **No
  `geomtest-approved/genmesh-proof` tag was created**, per persona's "don't self-promote".
