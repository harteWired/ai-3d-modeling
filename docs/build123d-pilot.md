# build123d pilot (WM#5971, 2026-12-27)

Parallel to OpenSCAD, **not** a rip-and-replace. OpenSCAD stays for simple procedural parts.

## Setup

```bash
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-build123d.txt
bin/b123d.sh <design>            # build -> STEP + STL + build-report.json -> locked tests
bin/geomtest.sh <design> <stl> [<step>]   # gate ANY STL (OpenSCAD outputs too)
```

- `build123d==0.15.0` + `nanocct==8.0.2.2` (0.15 ships its own OCCT binding, not `cadquery-ocp`).
  Pinned exactly: a kernel bump can move geometry. Outputs are byte-reproducible, so after a bump
  `git diff --stat designs/*/build123d/output` shows exactly what moved.
- Model: `designs/<d>/build123d/<d_underscored>.py`. Helpers: `b123d/common.py` (FDM constants
  mirrored from `scad-lib/fdm-pla.scad`, `require()` = OpenSCAD `assert`, `export_part()`).

## Locked tests: how "the modeler can't weaken the test" works

- `geometry-tests/<d>.json` holds the checks. The values come from `spec.json`/`requirements.md`,
  **never from model output**. `python/geomtest.py` measures **geometry only**: mesh bbox/volume,
  planar sections, radial diameters (both n-gon flats AND vertices), point-in-solid, and STEP-vs-STL
  agreement. It reads no echoes, no build report and no parameters, so a part can't pass by
  *reporting* the right number.
- `bin/geomtest.sh` runs the checker **and** the test file **from tag `geomtest-approved/<d>`**,
  never from the working tree. Editing either one changes nothing that runs, and the edit is
  reported as `DRIFT`. Exit codes: `0` pass, `1` a check failed, `3` could not run (no tag, no
  STL), `4` passed but the tree has drifted from the approved tests.
- **Changing a test means moving the tag.** That's a reviewer act, not a modeler fix.
- `.claude/settings.json` denies Edit/Write on those paths. It's a **tripwire only**: Bash
  bypasses it.
- ⚠ **This is tamper-EVIDENT, not tamper-proof.** Every agent is uid `fleet`, so anyone can move a
  local tag or edit the runner. What it does buy: weakening a test can no longer happen as a side
  effect of "fixing the part". It takes a deliberate, visible tag move (plus a force-push for a
  pushed tag).
- Current tags were **created by the author (3d-printing) as PROPOSED** and are pending non-author
  review (wintermute-persona).

### RED proofs (2026-12-27, all measured)

| # | scenario | result |
|---|---|---|
| A | mutant spigot OD 105.4 (outside ±0.3), model's own `require()` removed | **rc=1**, 7 checks FAIL (OD 105.39–105.40) |
| B | same mutant, working-tree test loosened to ±5 mm **and** checker sabotaged to always exit 0 | **rc=1**, same 7 FAIL + `DRIFT` named for both files |
| C | drifted tests + a GOOD part | **rc=4**, not 0 |
| D | design with no approved tag | **rc=3** `ERR:no-approved-tests` |

Note on A: the mutant was first stopped by the model's own assertion (ridge chamfer ≠ 45°). That's
useful, but those asserts live in modeler-editable code. The locked gate is the layer that holds.

## Parts re-modelled

| design | awkward in OpenSCAD | build123d construction |
|---|---|---|
| waffle-caulk-spudger | taper = 40 `hull()`ed 0.01 mm slabs with an interpolated fillet; step at x=25 (the taper starts square, but the tip it meets is domed) | **one ruled loft** from the real tip section to the real handle section (matched 6-edge profiles) |
| humidity-output-v2 | spigot = cylinder + cones + a subtracted `rotate_extrude` groove; 80-gon mating OD | **one revolved (r,z) profile** for spigot, ridge, groove, both chamfers and taper |
| shibumi-mount-adapter | `offset(r) offset(-r)` rounding; 2D lip frame | Sketch booleans + `offset(-r)`→`offset(+r, ARC)`. **1:1 parity, 0.00% volume difference** |

## Results: same locked tests on both backends

| design | OpenSCAD STL | build123d STL+STEP |
|---|---|---|
| waffle-caulk-spudger | 15/15 + 1 SKIP (no STEP) | **16/16** |
| humidity-output-v2 | 20/22: **1 FAIL** (below) + 1 SKIP | **22/22** |
| shibumi-mount-adapter | 21/21 + 1 SKIP | **22/22** |

Fidelity, measured diameters on humidity-output-v2 (nominal 106.000):

| | OD d_min–d_max | spread |
|---|---|---|
| OpenSCAD `$fn=80` | 105.918 – 106.000 | 0.082 (n-gon flats) |
| build123d STL @ 0.05 rad | 105.992 – 106.000 | 0.008 |
| build123d STEP | exact cylinder r=53 | 0 |

### Defects the locked tests found in the shipped OpenSCAD designs

1. **humidity-output-v2: the "exactly 45°" foam-groove top chamfer is 54.5° from vertical, past
   the 45° overhang limit.** The groove's subtraction polygon puts its outer corner at `R+1`
   (extended for a clean cut), so the chamfer line runs (50.5, 44)→(54, 46.5) instead of reaching
   r=53 at z=46.5. Three readings agree: the derivation (predicted OD 104.50 at z=45.25), the locked
   test (measured 104.42–104.50 vs 103.5 expected), and the existing `geometry_analyze.py`
   (overhang `min_angle` **54.4°** on the OpenSCAD STL vs 45.2° on build123d). The overhang is
   small (~2.5 mm tall), and printed test pieces may have tolerated it. It is **not fixed in the
   .scad** because that's an owner decision.
2. **humidity-output-v2: the external shark fins sit 3 mm off their radial line** (y −4.5…−1.5
   instead of ±1.5). `rotate([90,0,0])` sends the extrusion to −Y, and the `translate([0,-t/2,0])`
   meant to centre it then pushes it further. Not functional. It is deliberately not pinned by
   the test.
3. shibumi-mount-adapter: z extent is 12.51 (the lip is extruded +0.01 above the wall top). This is
   cosmetic and within tolerance.

## Ergonomics: build123d vs OpenSCAD (pilot-sized evidence, n=3)

**build123d is better at:**
- Lofts, revolves, true fillets. The spudger taper went from a 40-iteration hull loop plus a 20-line
  comment fighting `rotate()` to two profile functions and one `loft()`.
- **The mating surface is one readable profile.** The humidity profile list *is* the drawing
  (`(R, z_taper_start), (taper_tip_od/2, z_spigot_top)`). The chamfer bug above is exactly the class
  that is hard to see in stacked CSG and obvious in a profile.
- STEP export (exact B-rep) for Fusion/vendors; `shape.is_valid`; real Python (asserts, loops,
  imports, the test tooling in the same language).
- Determinism: STL **and** STEP byte-identical across rebuilds (after pinning the STEP header
  timestamp). OpenSCAD STLs here reorder facets on every render (phantom diffs, see charter).
- Speed: 1.6–6.7 s per part including STEP+STL export.

**OpenSCAD is still better or equal at:** trivial extrude/difference parts (shibumi was a wash),
the existing `cli-anything-openscad` render-views pipeline (build123d has no PNG view renderer
wired in yet), and `-D` parameter overrides from the CLI.

**Gotchas found (now handled in `b123d/common.py`):**
- OCCT tessellation leaves **zero-area sliver triangles at surface poles**. A closed, valid,
  filleted box loads in trimesh as `is_watertight=False` (8 slivers). `export_part()` drops
  degenerate faces and asserts watertight.
- Mesh density: `angular_tolerance` dominates; linear tolerance barely moves it. 0.05 rad gives
  4k–21k triangles at ≤0.017 mm sag on r=53. **The triangulation is cached on the shape**, so
  re-tessellating the same object at a new tolerance silently returns the first mesh.
- STEP header carries a wall-clock timestamp, now pinned to 1970-01-01.
- `Plane.XZ` maps local v→global +Z (normal −Y). Worth knowing before writing revolve profiles.

## Migration-scope recommendation

1. **New mechanical parts with lofts, fillets, revolves, or a mating/sealing surface → build123d +
   locked geometry tests by default.** That's where both the fidelity and the readability wins
   were measured.
2. **Keep OpenSCAD for simple prismatic/procedural parts** and gridfinity (`scad-lib/gridfinity*`).
   No measured benefit from porting them.
3. **Adopt the locked-test gate for BOTH backends now.** It's backend-agnostic (it already gates
   OpenSCAD STLs) and it found a real defect in a shipped design on its first run. Priority for
   tests: parts with a mating interface (fan-tub-adapter family, humidity-output, ptouch-cradle).
4. Don't bulk-port existing designs. Port one only when it next needs a revision (humidity-output-v2's
   chamfer is a candidate; the build123d version is already correct).
5. Before scaling up, wire these in: a view renderer for build123d (STEP→PNG, or reuse the STL
   path), a `modeler-b123d` agent prompt that knows the test gate exists and that it must not move
   tags, and a reviewer convention for tag moves.
