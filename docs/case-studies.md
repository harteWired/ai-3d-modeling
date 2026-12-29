# Case Studies

Worked examples and measured proofs for the pipeline. The [README](../README.md) describes what each stage does; this page shows it working. Each study names the files that reproduce it.

1. [The gate across backends](#1-the-gate-across-backends)
2. [A real defect caught on the first run](#2-a-real-defect-caught-on-the-first-run)
3. [The gate fails when it should](#3-the-gate-fails-when-it-should)
4. [A generated mesh to printer toolpaths](#4-a-generated-mesh-to-printer-toolpaths)
5. [Slicing traps](#5-slicing-traps)
6. [No measurements of the speaker, and it fit](#6-no-measurements-of-the-speaker-and-it-fit)

## 1. The gate across backends

The same locked test file gates an OpenSCAD STL and a build123d STL plus STEP. Three shipped designs were re-modeled in build123d and run against the same locked tests:

| Design | OpenSCAD STL | build123d STL + STEP |
|---|---|---|
| waffle-caulk-spudger | 15 of 15 pass, 1 skipped (no STEP) | 16 of 16 |
| humidity-output-v2 | 20 of 22, **1 fail**, 1 skipped | 22 of 22 |
| shibumi-mount-adapter | 21 of 21 pass, 1 skipped | 22 of 22 |

The full comparison, with fidelity numbers and an ergonomics write-up, is in [`build123d-pilot.md`](build123d-pilot.md).

## 2. A real defect caught on the first run

The foam-groove top chamfer on humidity-output-v2 is documented as exactly 45°. It measures 54.5° from vertical, past the 45° overhang limit. A derivation from the source, the locked test, and the existing overhang analyzer agreed (54.4° on the OpenSCAD mesh, 45.2° on the build123d one).

The groove's cutting polygon extends its outer corner to `R+1` for a clean cut, which tilts the chamfer line. In a stack of CSG operations that is hard to see. In build123d the mating surface is one profile list and the error is obvious.

## 3. The gate fails when it should

Four scenarios, all measured:

| Scenario | Result |
|---|---|
| Mutant spigot OD 105.4 (outside ±0.3 mm), the model's own assertion removed | exit 1, 7 checks fail |
| Same mutant, tests loosened to ±5 mm, and the checker sabotaged to always pass | exit 1, same 7 fail, `DRIFT` named for both files |
| Edited tests with a good part | exit 4 |
| A design with no approved tag | exit 3 |

## 4. A generated mesh to printer toolpaths

`python/mesh_ingest.py` simplifies the organic mesh before the boolean and subtracts the CAD cutters last, so the interface reaches the STL exactly as build123d tessellated it. A magnet pocket measured 6.1495 to 6.150 mm against a 6.15 mm nominal. When simplification ran after the union, the same pocket measured 6.11.

The first real mesh went all the way to toolpaths. Hunyuan3D-2.0 generated it on the Mac in 150 seconds, on the Apple GPU. Ingest, 16 of 16 locked interface tests on that real mesh (run-01, not published because of its licence), a Bambu Studio slice (242 layers, 10.05 g including 1.30 g of support), and a toolpath check followed. The mechanical interface, read from the printer's own G-code:

| Feature | CAD | Toolpaths |
|---|---|---|
| Magnet pocket diameter, layers 1 to 16 | 6.15 mm | 6.118 to 6.129 mm |
| Pocket spacing | 20.0 mm | 19.995 to 20.006 mm |
| Pocket closes | z = 3.2 mm | open at 3.2, closed at 3.4 |
| Enclosed holes on layer 1 | 2 | 2 |

The real mesh is licence-encumbered and stays out of this repo. The tracked, reproducible subject is a synthetic stand-in (`designs/genmesh-proof/output/genmesh-proof-standin.stl`), which passes the same 16 interface tests. Run the gate yourself with:

```bash
bin/geomtest.sh genmesh-proof designs/genmesh-proof/output/genmesh-proof-standin.stl
```

Ingest guards against the failure modes found on the stand-in. A leaked voxel fill produces a hollow skin that passes watertight, single-body, and above-the-bed checks, so ingest refuses when the solid-to-surface voxel ratio falls below 3. Overlapping shells are features, so "keep the largest component" is out. A thicken pass lifts sub-1.2 mm features to printable girth. The full log is in [`generative-mesh-scope.md`](generative-mesh-scope.md).

## 5. Slicing traps

Two traps shaped the slicing recipe:

1. **Filament profiles must be flattened.** Loaded by path, the leaf profile's `inherits` chain does not resolve, `filament_density` comes back null, and the slice succeeds with 0.00 g at exit code 0.
2. **Bambu emits arcs.** Arc fitting writes G2 and G3 moves, 17,333 of them in the first real slice. A parser that reads only G1 skips most of every circle and reports a 40 mm plinth as 32 to 39 mm. `python/gcode_layer_check.py` interpolates arcs and prints the arc count, so an arc-blind run shows.

Acceptance is read from the `.gcode.3mf`: layer count, top Z, grams, support use, the embedded checksum, and the embedded mesh compared against the STL that was sent. A slice with 0 layers or 0 g fails.

## 6. No measurements of the speaker, and it fit

The [Bose SoundLink Flex shower mount](bose-flex-shower-mount.md) holds a speaker nobody measured. The cradle comes from Bose's published dimensions (7.93 × 3.56 × 2.06 in), converted exactly, with 1.0 mm of clearance. The one dimension Bose doesn't publish, the rear passive radiator, got a deliberately oversized window. The owner reports that the printed part works well and the speaker fits ([print record](../designs/bose-flex-shower-mount/test-prints/print-record.md#the-printed-part-owners-report)).

The input that was measured was the glass: 5.7 mm. Even that wasn't enough to set the clip fit, because printed channels and real panes both vary. Two rounds of 15 mm coupons settled it (0.30–0.50, then 0.15–0.25, landing on 0.10). The first round's toolpaths showed why the 0.30 coupon rocked: one grip rib per leg near the tip is a pivot in a free channel. So the fix was a tighter channel, and the rib stayed as designed.

Three things made a no-measurement part safe to print:
- **Locked tests from the spec.** 65 checks on the mount and 22 on the coupon, derived by a script that never imports the model, and approved by a non-author reviewer.
- **Acceptance from the toolpaths.** Zero support inside the glass slots, supported leg tips, and a slot check that refuses the file when asked about the wrong clearance.
- **The owner's own slicer environment.** OrcaSlicer 2.3.1 and the settings from one of their known-good projects, plus 11 part-specific keys.

