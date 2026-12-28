# AI 3D Modeling

[![by harteWired](https://img.shields.io/badge/by-harteWired-e6a562?style=flat&labelColor=15151e)](https://github.com/harteWired)

Describe a part. Get a printable one: spec'd, modeled as exact geometry, checked against tests the modeler cannot edit, sliced, and handed to you for approval. No CAD skills required.

This is an AI-native modeling pipeline built on [Claude Code](https://docs.anthropic.com/en/docs/claude-code). You own the design intent: dimensions, constraints, how things mate. The AI does the CAD work and iterates until the geometry passes quantitative review. Two routes cover the work: **SolidCraft** for interactive, hands-on design, and **build123d** for repeatable code-CAD. A third branch turns a generated mesh into a printable part without ever trusting it with a hole. Everything runs on two machines: a headless Linux build server and an Apple-silicon Mac.

**Printer:** Bambu Lab X1 Carbon. 256 × 256 × 256 mm, 0.4 mm nozzle, PLA.

**New here?** The [Getting Started guide](docs/GETTING-STARTED.md) takes you from a fresh clone to your first shipped part.

![AI 3D Modeling Pipeline. A spec feeds three modeling routes: interactive SolidCraft over MCP, automated build123d code-CAD, and a generative-mesh branch that merges a Hunyuan3D mesh onto a CAD base. All routes pass a spec-sourced locked-test gate, geometry analysis, and print review, with failures looping back to modeling. Passing parts are sliced with Bambu Studio on an Apple-silicon Mac, accepted from the printer toolpaths, test-printed, and approved by a human before printing on the X1 Carbon.](docs/images/pipeline.svg)

## Two Modes

The old pipeline had one front door, a CAD application that needed a person to start it. The new one has two, and each fits a different job.

| | Interactive | Automated |
|---|---|---|
| **Tool** | [SolidCraft](https://github.com/tangency-labs/solidcraft) | [build123d](https://github.com/gumyr/build123d) |
| **Use it for** | One-off complex parts you and Claude co-design | Repeatable parts, mating surfaces, anything a test must guard |
| **How Claude drives it** | MCP server built into the CAD app | Writes Python; the script is the source of truth |
| **Output** | STEP, IGES, 3MF, STL, OBJ, glTF, OpenUSD | Exact B-rep solids, STEP and STL |
| **Runs on** | The Mac or the build server | The build server or the Mac |

**SolidCraft** is an open-source parametric CAD application written in Rust, with an MCP server built in. Claude sketches, constrains, extrudes, measures, changes parameters, and exports. Wire it up with one command:

```bash
claude mcp add solidcraft -- solidcraft-cli mcp --allow-path <dir>
```

It is early software. Version 0.75.0 shipped on 27 December 2026, the project calls it usable for simple parts, and the installers are unsigned. It is stood up and proven here: the source was checksum-verified before it ran, the MCP handshake works, and a smoke test built a part and exported STEP and STL. It is the interactive route for one-off parts, with build123d carrying production.

**build123d** is Python on the OpenCascade kernel, so parts come out as exact solids with STEP export. A model is a script, a set of parameters, and a set of tests. The STL is a build product. Outputs are byte-reproducible, so after a kernel bump `git diff --stat` shows exactly what moved. The version is pinned (`build123d==0.15.0`) for that reason.

```mermaid
flowchart LR
    accTitle: Two-mode route
    accDescr: A spec routes to SolidCraft, build123d, or the generative branch. All three export to the locked-test gate. A pass continues to slicing, a failure returns to the route choice.
    S["Spec"] --> Q{"Part type"}
    Q -->|"One-off, hands-on"| SC["SolidCraft<br/>MCP-driven CAD"]
    Q -->|"Repeatable, mating surfaces"| B["build123d<br/>code-CAD"]
    Q -->|"Organic, decorative"| G["Generative branch"]
    SC --> X["STEP / STL"]
    B --> X
    G --> X
    X --> T{"Locked-test gate"}
    T -->|pass| SL["Slice"]
    T -->|fail| Q
```

## The Locked-Test Gate

An agent that can edit its own tests will fix a failing part by weakening the test. The gate removes that option.

Each design has a test file, `geometry-tests/<design>.json`. Its values come from `spec.json` and `requirements.md`, never from model output. The checker, `python/geomtest.py`, measures geometry only: mesh bounding box, volume, planar sections, radial diameters (both the flats and the vertices of an n-gon), point-in-solid, and STEP-versus-STL agreement. It reads no build report and no parameters, so a part cannot pass by reporting the right number.

`bin/geomtest.sh` runs the checker and the test file from the git tag `geomtest-approved/<design>`, never from the working tree. Editing either one changes nothing that runs, and the edit surfaces as `DRIFT`. Changing a test means moving the tag, which is a reviewer's act.

```mermaid
flowchart TD
    accTitle: Locked-test gate
    accDescr: Test values come from the spec and are pinned to an approved git tag. The runner executes the checker and tests from the tag against the model output and exits 0 on pass, 1 on a failed check, 3 when it cannot run, and 4 when the working tree has drifted from the approved tests.
    SPEC["spec.json + requirements.md"] --> TESTS["geometry-tests/design.json<br/>values copied from the spec"]
    TESTS --> TAG["Approved tag<br/>geomtest-approved/design"]
    MODEL["Model output<br/>STL + STEP"] --> RUN["bin/geomtest.sh<br/>runs checker and tests from the tag"]
    TAG --> RUN
    RUN -->|"all checks pass"| P["exit 0<br/>pass"]
    RUN -->|"a check fails"| F["exit 1<br/>fail"]
    RUN -->|"no tag or no STL"| E["exit 3<br/>could not run"]
    RUN -->|"passes, but tests or checker edited"| D["exit 4<br/>DRIFT, needs re-approval"]
```

The gate makes tampering visible. It cannot prevent a deliberate tag move, because every agent shares one Unix user.

**It works on any backend.** The same test file gates an OpenSCAD STL and a build123d STL plus STEP. Three shipped designs were re-modeled in build123d and run against the same locked tests:

| Design | OpenSCAD STL | build123d STL + STEP |
|---|---|---|
| waffle-caulk-spudger | 15 of 15 pass, 1 skipped (no STEP) | 16 of 16 |
| humidity-output-v2 | 20 of 22, **1 fail**, 1 skipped | 22 of 22 |
| shibumi-mount-adapter | 21 of 21 pass, 1 skipped | 22 of 22 |

**It caught a real defect on its first run.** The foam-groove top chamfer on humidity-output-v2 is documented as exactly 45°. It measures 54.5° from vertical, past the 45° overhang limit. A derivation from the source, the locked test, and the existing overhang analyzer agreed (54.4° on the OpenSCAD mesh, 45.2° on the build123d one). The groove's cutting polygon extends its outer corner to `R+1` for a clean cut, which tilts the chamfer line. In a stack of CSG operations that is hard to see. In build123d the mating surface is one profile list and the error is obvious.

**It fails when it should.** Four scenarios, all measured:

| Scenario | Result |
|---|---|
| Mutant spigot OD 105.4 (outside ±0.3 mm), the model's own assertion removed | exit 1, 7 checks fail |
| Same mutant, tests loosened to ±5 mm, and the checker sabotaged to always pass | exit 1, same 7 fail, `DRIFT` named for both files |
| Edited tests with a good part | exit 4 |
| A design with no approved tag | exit 3 |

The full write-up, with fidelity numbers and an ergonomics comparison, is in [`docs/build123d-pilot.md`](docs/build123d-pilot.md).

## The Generative-Mesh Branch

Organic and decorative prints get their appearance from a generated mesh. Their mechanical interfaces come from dimensioned CAD. A generated mesh never supplies a hole and never fills one.

```mermaid
flowchart LR
    accTitle: Generative-mesh chain
    accDescr: A reference image goes to Hunyuan3D on the Mac. The raw mesh is oriented, scaled, repaired, and simplified, then unioned onto a build123d base. The build123d cutters are subtracted last. The locked interface tests gate the result, which is sliced and verified in the toolpaths.
    IMG["Reference image"] --> H["Hunyuan3D-2.0<br/>on the Mac, local"]
    H --> R["Raw mesh<br/>untouched"]
    R --> I["mesh_ingest<br/>orient, scale, repair, simplify"]
    CAD["build123d<br/>base + cutters"] --> U
    I --> U["Union onto CAD base"]
    U --> C["Subtract CAD cutters last"]
    CAD --> C
    C --> G{"Locked interface tests"}
    G -->|pass| SL["Bambu Studio slice"]
    G -->|fail| I
    SL --> TP["Toolpath check"]
```

The order of operations carries the guarantee. `python/mesh_ingest.py` simplifies the organic mesh before the boolean and subtracts the CAD cutters last, so the interface reaches the STL exactly as build123d tessellated it. A magnet pocket measured 6.1495 to 6.150 mm against a 6.15 mm nominal. When simplification ran after the union, the same pocket measured 6.11. Locked tests pin the interface only (pockets, flat bed face, footprint, height, a not-hollow volume). Appearance is left untested on purpose.

**The first real mesh went all the way to toolpaths.** Hunyuan3D-2.0 generated it on the Mac in 150 seconds, on the Apple GPU. Ingest, 16 of 16 locked interface tests on that real mesh (run-01, not published because of its licence), a Bambu Studio slice (242 layers, 10.05 g including 1.30 g of support), and a toolpath check followed. The mechanical interface, read from the printer's own G-code:

| Feature | CAD | Toolpaths |
|---|---|---|
| Magnet pocket diameter, layers 1 to 16 | 6.15 mm | 6.118 to 6.129 mm |
| Pocket spacing | 20.0 mm | 19.995 to 20.006 mm |
| Pocket closes | z = 3.2 mm | open at 3.2, closed at 3.4 |
| Enclosed holes on layer 1 | 2 | 2 |

The real mesh is licence-encumbered and stays out of this repo. The tracked, reproducible subject is a synthetic stand-in (`designs/genmesh-proof/output/genmesh-proof-standin.stl`), which passes the same 16 interface tests, so you can run the gate yourself with `bin/geomtest.sh genmesh-proof designs/genmesh-proof/output/genmesh-proof-standin.stl`.

The ingest step guards against the failure modes found on a synthetic stand-in. A leaked voxel fill produces a hollow skin that passes watertight, single-body, and above-the-bed checks, so ingest refuses when the solid-to-surface voxel ratio falls below 3. Overlapping shells are features, so "keep the largest component" is out. A thicken pass lifts sub-1.2 mm features to printable girth.

> [!NOTE]
> The Hunyuan3D weights ship under Tencent's community licence, which carries territory and usage restrictions. Raw outputs and source images stay out of this public repo. Read the licence before publishing anything generated.

## Slicing

Bambu Studio 2.9.2.65 slices headless on the Mac. macOS ships the frameworks it needs, which keeps a browser engine off the Linux server. Acceptance is read from the `.gcode.3mf`, never from the slicer's log: layer count, top Z, grams, support use, the embedded checksum, and the embedded mesh compared against the STL that was sent. A slice with 0 layers or 0 g fails.

Two traps shaped the recipe:

1. **Filament profiles must be flattened.** Loaded by path, the leaf profile's `inherits` chain does not resolve, `filament_density` comes back null, and the slice succeeds with 0.00 g at exit code 0.
2. **Bambu emits arcs.** Arc fitting writes G2 and G3 moves, 17,333 of them in the first real slice. A parser that reads only G1 skips most of every circle and reports a 40 mm plinth as 32 to 39 mm. `python/gcode_layer_check.py` interpolates arcs and prints the arc count, so an arc-blind run shows.

Printing stays a human step. A person approves the sliced file and sends it to the X1 Carbon.

## Where It Runs

![Architecture diagram. The build server, a headless Linux machine, runs the agent chain, build123d, the locked-test gate, mesh ingest, geometry analysis, and the toolpath check. The Apple-silicon Mac runs SolidCraft, local Hunyuan3D generation, and Bambu Studio slicing. Files move between them by commit-pinned URL and a short read-only serve, with checksums. A separate workstation is off the pipeline.](docs/images/architecture.svg)

Nothing in the pipeline depends on a desktop workstation.

## What It Does

- **Exact geometry.** build123d produces B-rep solids with STEP export. Parts with lofts, fillets, revolves, or a sealing surface start here.
- **Spec-sourced locked tests.** Tests come from the spec, run from an approved tag, and gate every backend.
- **Generative meshes with CAD interfaces.** Appearance from Hunyuan3D, fit from dimensioned CAD.
- **Industrial design loop.** The `id-designer` agent runs a mockup-first aesthetic pass before modeling on visible parts (`requiresId: true`), then critiques each render with a concrete fix list. Shared aesthetic library at `designs/_id-library/`.
- **Ground-truth printability.** trimesh slices the mesh at every layer height, and the slicer's own G-code confirms support and bridge behavior.
- **Automated review.** Every overhang, bridge, wall thickness, and mating clearance is checked against FDM and PLA limits before the part ships.
- **Closed-form strain analysis.** Load-bearing parts (`requiresStrainAnalysis: true`) declare a `loadCase`; `strain-analyzer` runs beam-theory σ = Mc/I against the critical sections and reports safety factors with an FDM interlayer derate. It flags FEA when the margin is tight.
- **Test print planning.** Critical fitment interfaces become minimal-material hollow test pieces, so you verify fit before committing to a full print.
- **Multi-part assemblies.** Interference and fit checks across parts with trimesh and PyVista.

## Designs

| Design | Preview | Arch | Description | STL |
|--------|---------|:----:|-------------|-----|
| [Shibumi Mount Adapter](docs/shibumi-mount-adapter.md) | ![Isometric render of the Shibumi mount capture socket — a rounded-rectangle tray with inward-curling capture lips at the top of the long walls, an open mouth at the near end and a closed arch bridge at the far end, and a low inverted-U tongue of two thin rails on the floor](docs/images/shibumi-mount-adapter/socket-iso.png) | v1 (OpenSCAD) · _fit-test_ | Phase 1 of a beach-chair accessory program: a reverse-engineered **capture socket** — the molded mount that slides onto the chair's cleat. A flat cleat blade (27.6 × 4.02 mm) enters the **open mouth** and slides in lengthwise; inward **capture lips** trap its back face and two thin floor **rails** set its seat; a closed **arch bridge** caps the far end. Dimensions reverse-engineered from caliper photos via a 4-way multi-model pass (in-plane geometry closes on two independent sums). 28.2 × 40.1 × 12.5 mm, watertight, prints support-free stood on its arch end. Ships as a **3-piece clearance ladder** (gap 4.0 / 4.2 / 4.35) to dial the slide-on fit. Later phases add holders (bottle / table / phone) reusing this mount. | [A](designs/shibumi-mount-adapter/output/fit-test/socket-A-nominal-gap4.0.stl) · [B](designs/shibumi-mount-adapter/output/fit-test/socket-B-snug-gap4.2.stl) · [C](designs/shibumi-mount-adapter/output/fit-test/socket-C-sliding-gap4.35.stl) |
| [Mailbox Stand-off Grate](docs/mailbox-standoff-grate.md) | ![Top-down hero of the assembled mailbox grate — four dovetailed quadrant tiles forming one continuous 45-degree diamond cross-hatch mesh, with mostly-solid two-color letters M, H, H, K (one per quadrant) peppered with small drain holes, inside a solid perimeter frame](docs/images/mailbox-standoff-grate/mailbox-standoff-grate-hero.png) | v4 (Fusion + Python) | A raised drainage grate for a **leaky mailbox** — floats mail ~15 mm above pooled water on stand-off legs and drains through the deck. Interior beats the bed *and* the door, so it prints as **four interlocking dovetail-jigsaw quadrants** (2×2, 126.8 × 177.6 mm each) assembled in the box. Top is a **continuous 45° cross-hatch mesh** (~46 % open) with one **two-color letter** per quadrant — **M / H / H / K** — each a mostly-solid glyph with small drain holes (no snag-prone open center, color only the top ~1 mm). Assembled 237.6 × 339.2 × 19 mm, jigsaw interference 0, ~283 g PLA; legs run full-height through the deck so it prints flat, support-free. | [STL](designs/mailbox-standoff-grate/output/assembly-perf.stl) · [3MFs](docs/mailbox-standoff-grate.md#downloads) |
| [Caterpillar 18650 Holder](docs/caterpillar-18650-holder.md) | ![Top-three-quarter view of the caterpillar 18650 holder — a segmented zig-zag caterpillar body holding six round 18650 wells that alternate up and down the chain, each with a small central nipple-indent at its floor, a rounded head lobe with two eye dimples and two antenna nubs, and a tapered tail](docs/images/caterpillar-18650-holder/caterpillar-18650-holder-hero.png) | v4 (Fusion) | A desk caddy holding 6 bare **18650 cells** upright, shaped as a **zig-zag caterpillar** (derivative of the capsule caterpillar). Six round Ø19.2 mm wells in a nose-to-tail zig-zag chain (±7 mm, ~42° spine), a segmented body with a **head** (eye dimples + antenna nubs) and tapered **tail**. Each socket floor has a **nipple indent** (Ø7 × 1.8 mm) so button-top cells insert **positive-side-down** (negative end up). ~1.5 mm walls; loose drop-in. 119.5 × 45.9 × 24.5 mm, watertight, prints flat support-free. | [STL](designs/caterpillar-18650-holder/output/caterpillar-18650-holder.stl) |
| [Caterpillar Capsule Holder](docs/caterpillar-capsule-holder.md) | ![Top-three-quarter view of the caterpillar capsule holder — a segmented zig-zag caterpillar body holding six deep teardrop sockets that alternate up and down in a nose-to-tail nested chain, with a rounded head lobe bearing two eye dimples and two antenna nubs at one end and a tapered tail at the other](docs/images/caterpillar-capsule-holder/caterpillar-capsule-holder-hero.png) | v4 (Fusion) | A drawer caddy holding 6 battery capsules upright, shaped as a **zig-zag caterpillar**. The six teardrop sockets are strung into a nose-to-tail nested chain that zig-zags (±10 mm, ~42° spine), giving a segmented body with a rounded **head** (eye dimples + antenna nubs) and a tapered **tail**. Tightly packed (~1.45 mm walls); capsules drop in either end up, outer-grip only (never the bore). 169 × 61.5 × 24.5 mm, watertight, prints flat sockets-up support-free. | [STL](designs/caterpillar-capsule-holder/output/caterpillar-capsule-holder.stl) |
| [Battery Capsule Holder (Fusion)](docs/battery-capsule-holder-fusion.md) | ![Top-three-quarter view of the Fusion battery capsule holder — a soft-filleted rounded-rectangle slab with six deep teardrop sockets in a staggered interlocked layout, alternate pockets flipped 180° so their pointed ends nest into the wedge gaps beside neighbouring fat ends](docs/images/battery-capsule-holder/battery-capsule-holder-fusion-hero.png) | v4 (Fusion) | _**One-shot model test** — generated in a single modeling pass, no design iteration._ **Clean-room** independent redesign of the same 6-capsule drawer rack — built in Fusion by an agent walled off from the OpenSCAD solution (it never saw the `.scad`/spec/renders, only the problem brief). A soft-filleted **rounded slab** (vs the organic dune-hull): 80.4 × 73.9 × 21 mm, six 18 mm teardrop sockets in a staggered interlocked layout, 1 mm × 45° lead-in chamfers, four ⌀15 rubber-pad foot recesses. Converged independently with the OpenSCAD build on the fit-critical numbers (0.35 mm clearance, 2.0 mm min wall). | [STL](designs/battery-capsule-holder-fusion/output/battery-capsule-holder-fusion.stl) |
| [Battery Capsule Holder (OpenSCAD)](docs/battery-capsule-holder-openscad.md) | ![Isometric view of the battery capsule holder — an organic superellipse blob rack with six nested teardrop sockets, alternate ones flipped 180° so their points tuck into neighbours' round-back gaps; the dune-hull body swells at the base and draws inward toward the chamfered socket mouths](docs/images/battery-capsule-holder/battery-capsule-holder-iso.png) | v4 (OpenSCAD) | _**One-shot model test** — generated in a single modeling pass, no design iteration._ Organic drawer rack holding 6 battery capsules upright, beaker-rack style. Outer-grip-only blind sockets (18 mm) never touch the capsule bore; capsules drop in either end up. Densely **nested teardrops** (alternate rows rotated 180°), a non-rectangular superellipse base, walls that swell at the base and ramp inward to 1.5 mm chamfer lead-ins, and four non-slip foot recesses. Dims from user calipers. **Sibling [Fusion build](docs/battery-capsule-holder-fusion.md)** tackles the same brief a different way. | [STL](designs/battery-capsule-holder/output/battery-capsule-holder.stl) |
| [Workout Dumbbell Holder](docs/workout-dumbbell-holder.md) | ![Top-threequarter view of the workout dumbbell holder — sleeve cube wraps the treadmill rail extrusion (with the −X short wall cut for console clearance, visible as the chamfered front-left edge); horizontal cantilever fork plate extending up-right with the R23 saddle slot opening at the top edge; r=22 quarter-cylinder buttresses smooth the fork-sleeve junction; arc-shaped reinforcing ribs along the fork underside](docs/images/workout-dumbbell-holder/workout-dumbbell-holder-iso.png) | v4 (Fusion) | Clip-on holder for a vertical treadmill rail extrusion. Dual engagement — plug inside the rail, sleeve around the outside — with a horizontal slot through which the dumbbell shaft hangs vertically along the rail. Top + bottom r=22 buttresses, ribs along the fork bottom, sleeve −X wall removed for control-panel clearance. **First design routed to the Fusion 360 MCP backend.** 3 test prints modeled. | [STL](designs/workout-dumbbell-holder/output/workout-dumbbell-holder.stl) · [F3D](designs/workout-dumbbell-holder/output/workout-dumbbell-holder.f3d) |
| [P-touch Cradle](docs/ptouch-cradle.md) | ![Two-part assembly hero render — warm mocha cradle with light cream tray pulled forward in the label-catch position. Three-quarter view reads the tray's r=20 S-curve side sweeps, low front wall, and r=1.6mm rolled top-edge fillet. Blender Cycles, complementary-beige PLA palette.](docs/images/ptouch-cradle/assembly-hero.png) | v4 | Quiet two-part desk dock for Brother PT-P750W. Symmetric 25mm bathtub cradle holds printer; removable tray catches auto-cut labels. No decoration — clean fillets, S-curve corner sweeps on the tray, top-edge fillet r=wall_t aligned across both parts. 2 test prints (tray-slot fit + printer-pocket U-fit). | [Cradle](designs/ptouch-cradle/output/cradle.stl) · [Tray](designs/ptouch-cradle/output/tray.stl) |
| [Glitter Wizard Hat](docs/glitter-wizard-hat.md) | ![Conical wizard hat cap for vintage lava lamps with single row of alternating star and moon cutouts near the base](docs/images/glitter-wizard-hat/gwh-large-iso.png) | v4.1 | Replacement cap for vintage Glitter Wizard lava lamps. Hollow cone with star/moon cutouts, retention lip for bottle neck fit. Two sizes: large (114.3 mm) and small (95 mm). | [Large](designs/glitter-wizard-hat/output/glitter-wizard-hat-large.stl) · [Small](designs/glitter-wizard-hat/output/glitter-wizard-hat-small.stl) |
| [Caliper-Test Gridfinity Bin](docs/caliper-test.md) | ![Gridfinity 2x1 bin with two-stage caliper pocket — wide display cavity at bottom, narrow beam slot at top, 45-degree finger-relief chamfer at opening](docs/images/caliper-test/caliper-test-iso.png) | v4 | Gridfinity 2×1 12u bin for a 6-inch digital caliper. Two-stage contoured pocket seats the display body; the beam extends above the rim for grab-and-go access. 4 test prints for fitment verification. | [STL](gridfinity-bins/designs/caliper-test/output/caliper-test.stl) |
| [Waffle Caulk Spudger](docs/waffle-caulk-spudger.md) | ![Caulk spreader tool for waffle-grid bin lid channels — convex spreader tip, taper zone, and ergonomic handle](docs/images/waffle-caulk-spudger/waffle-caulk-spudger-iso.png) | v4 | Handheld caulk spreading tool for 9.4 mm waffle-grid channels. Convex tip profiles a smooth bead for adapter bonding. No supports, prints flat. | [STL](designs/waffle-caulk-spudger/output/waffle-caulk-spudger.stl) |
| [Humidity-Output V2](docs/humidity-output-v2.md) | ![Humidity duct mount V2 — spigot with lead-in taper and foam seal zone](docs/images/humidity-output-v2/humidity-output-v2-iso.png) | v4 | 4" flex duct mount for HDPE tub lids. Spigot with EPDM foam seal, zip-tie clamping, lead-in taper. 2 test prints for fitment verification. | [STL](designs/humidity-output-v2/output/humidity-output-v2.stl) |
| [Humidity-Output V1](docs/humidity-output.md) | ![Humidity duct mount V1 — original spigot design](docs/images/humidity-output/humidity-output-iso.png) | v1 | Original duct mount — superseded by V2 (spigot was oversized, no lead-in taper, fins started mid-air). | [STL](designs/humidity-output/output/humidity-output.stl) |
| [Fan-Tub Adapter v2.0](docs/fan-tub-adapter-v2.md) | ![Fan-tub adapter base plate with snap-fit clip system](docs/images/fan-tub-adapter-base/fan-tub-adapter-base-iso.png) | v1 | 119mm fan mount for Martha tent lids. Two-part snap-fit — base plate caulked to lid, retention clip with cantilever arms. Zero fasteners. | [Base](designs/fan-tub-adapter-base/output/fan-tub-adapter-base.stl) · [Clip](designs/fan-tub-adapter-clip/output/fan-tub-adapter-clip.stl) |
| [Fan-Tub Adapter v1.0](docs/fan-tub-adapter.md) *(frozen)* | ![Original single-piece fan mount with bolt-on design](docs/images/fan-tub-adapter/fan-tub-adapter-iso.png) | v1 | Original bolt-on fan mount. Y-branch waffle engagement, hex nut counterbores, thumbscrew attachment. Superseded by v2.0. | [STL](designs/fan-tub-adapter/output/fan-tub-adapter.stl) |
| [Fan-Tub Adapter v3.0](docs/fan-tub-adapter-v3-proposal.md) *(proposal — stalled)* | — | v4 | Shroud-cap + guided-snap proposal addressing v2 flimsiness. Design dirs stubbed (`requirements.md` + `spec.json` only); implementation paused. Forward-looking only. | — |

## How It Works

Specialized agents split the work. Each owns a stage, communicates through structured files, and never sees the full conversation history. The orchestrator (the top-level Claude session) manages the dialogue and dispatches agents. Two stages are opt-in through spec flags: `id-designer` (`requiresId`) and `strain-analyzer` (`requiresStrainAnalysis`).

<details>
<summary><b>Agent details</b></summary>

| Agent | What it does | Key outputs |
|-------|-------------|-------------|
| **spec-writer** | Turns user intent into structured requirements. Flags tight tolerances, printability risks, test print candidates. Sets `modelingBackend`, `requiresId`, `requiresStrainAnalysis`. | `requirements.md`, `spec.json` |
| **id-designer** | Conversational industrial-design agent. Two modes: *design* (mockup-first aesthetic loop before modeling) and *critique* (post-render fix list after each iteration). Only runs when `requiresId: true`. | `id/brief.md`, `id/modeler-notes-v*.md` |
| **modeler** | Writes OpenSCAD (build123d designs are built with `bin/b123d.sh` and gated by the locked tests), iterates against validation until PASS. Reads `id/brief.md` as the aesthetic contract. Produces a feature inventory in print-Z order for the reviewer. | `<name>.scad`, `modeling-report.json` |
| **modeler-fusion** *(legacy)* | Built geometry in Autodesk Fusion 360 via MCP under the same input/output contract as **modeler**, when `modelingBackend: "fusion"`. Retired from the pipeline. | `output/<name>.stl`, `modeling-report.json` |
| **geometry-analyzer** | Slices the rendered STL at every layer height (trimesh). Optionally runs PrusaSlicer for G-code-level bridge/support analysis. Works on STL regardless of modeling backend. | `geometry-report.json`, `slicer-report.json` |
| **strain-analyzer** | Closed-form beam-theory on declared critical sections. Reports σ = Mc/I, allowable stress (with FDM interlayer derate), safety factor, tip deflection. Flags FEA when the closed-form margin is tight or the section isn't a clean prism. Only runs when `requiresStrainAnalysis: true`. | `strain-report.json`, `review-strain.md` |
| **print-reviewer** | Checks every feature transition, overhang, bridge, wall thickness, and mating clearance against FDM limits. Classifies bridges as functional or avoidable. Read-only. | `review-printability.md` |
| **fit-reviewer** | Mesh-based interference and clearance checks for multi-part assemblies. | `review-fitment.json` |
| **test-print-planner** | Identifies critical geometries (tight fitment, near-limit overhangs, novel features) and specs minimal-material test pieces. Hollow volumes by default. | `test-prints.json`, stub design dirs |
| **shipper** | Renders views, writes the GitHub design page, updates README, commits, pushes. | `docs/<name>.md`, committed artifacts |

</details>

<details>
<summary><b>Pipeline scaling by complexity</b></summary>

| Complexity | Criteria | Pipeline |
|---|---|---|
| **Simple** | Single part, ≤5 features | `spec-writer` → `modeler` → `shipper` |
| **Medium** | Single part, >5 features | Full pipeline with geometry analysis, print review, test prints; `strain-analyzer` if load-bearing |
| **Complex** | Multi-part assembly | Parallel modelers + analyzers, fit-reviewer added, parallel test prints; `strain-analyzer` per loaded part |

</details>

### Ground-truth geometry

Printability cannot be inferred from source code. The mesh is the ground truth, and the source is a recipe that may not produce what you expect.

The geometry analyzer slices the actual STL at 0.2mm intervals, computing per-layer cross-sections, overhang faces, bridge spans, and wall thickness. The optional slicer pass runs PrusaSlicer (same lineage as Bambu Studio and OrcaSlicer: Slic3r, PrusaSlicer, BambuStudio, OrcaSlicer) and parses the G-code for support material and bridge moves. The print reviewer reads this quantitative data and never the source arithmetic.

### Test prints: verify before you commit

Mating interfaces with tight clearances get test prints automatically. A 90° arc section of a spigot costs a fraction of the material and prints in minutes. That is enough to trial-fit against the real duct and know if the OD is right before burning hours on the full part.

## Where We Came From

Two earlier capabilities got the project here and are now behind it.

**Autodesk Fusion 360 via MCP** handled organic shapes, compound curves, and freeform surfaces. The bridge needed a desktop Fusion session started by hand and an MCP server that no longer runs on current libraries, so it came off the critical path. SolidCraft takes over the interactive role. The designs it produced stay in the gallery, and [`docs/fusion-mcp-setup.md`](docs/fusion-mcp-setup.md) records the setup.

**OpenSCAD** was the default backend through v4.2: headless, git-native, and fast for rectilinear parts. The shipped designs above were built with it, and it keeps the simple prismatic parts and the Gridfinity library (`scad-lib/gridfinity*`), where porting showed no measured benefit. The `cli-anything-openscad` render-views pipeline is also still the only view renderer.

Blender hero renders (Cycles, with GPU autodetect through `CYCLES_DEVICE`) produced the gallery images. Blender is not installed on either machine today, so new parts ship without hero renders until that returns.

## Quick Start

```bash
# build123d and the generative branch (Python venv)
uv pip install --python .venv/bin/python \
  -r requirements.txt -r requirements-build123d.txt -r requirements-genmesh.txt

# Build a design, then run its locked tests
bin/b123d.sh humidity-output-v2

# Gate any STL (OpenSCAD outputs too), optionally with its STEP
bin/geomtest.sh <design> <stl> [<step>]

# Merge a generated mesh onto a CAD base
python python/mesh_ingest.py <raw.glb> --base base.stl --cutters cutters.stl \
  --height 45 --out part.stl
```

The OpenSCAD tooling installs separately:

```bash
# Installs OpenSCAD, Xvfb, cli-anything-openscad, a Python venv, and PrusaSlicer
sudo bash setup.sh
npm install

node bin/validate.js designs/humidity-output-v2
node bin/geometry-analyze.js designs/humidity-output-v2 --skip-slicer
node bin/strain-analyze.js designs/workout-dumbbell-holder      # needs requiresStrainAnalysis + loadCase
node bin/check-assembly.js assemblies/<name>.json
```

> [!IMPORTANT]
> `setup.sh` requires sudo. It installs system packages and creates a Python venv. Run it once per environment.

> [!NOTE]
> `bin/geomtest.sh` reads the approved test tags (`geomtest-approved/<design>`). A fresh clone has them; a shallow or tag-less fetch does not, and the gate exits 3 with `ERR:no-approved-tests`.

## Project Structure

```
designs/<name>/
├── requirements.md          # What to build (from spec-writer)
├── spec.json                # Validation targets + tolerances
├── build123d/<name>.py      # Code-CAD source (build123d designs)
├── <name>.scad              # Parametric OpenSCAD source (OpenSCAD designs)
├── output/
│   ├── <name>.stl           # Print-ready mesh
│   ├── geometry-report.json # Mesh analysis (trimesh)
│   ├── strain-report.json   # Beam-theory safety factor (if requiresStrainAnalysis)
│   ├── review-printability.md
│   └── test-prints.json     # Test print manifest
└── test-prints/             # Minimal-material test pieces

b123d/                       # Shared build123d helpers: FDM constants, export_part()
geometry-tests/<name>.json   # Locked tests, run from the approved tag
python/                      # geomtest, mesh_ingest, thicken, gcode_layer_check, analyzers
scad-lib/                    # FDM/PLA constants, materials, OpenSCAD helpers
```

## FDM/PLA Tolerances

Every design includes `fdm-pla.scad`. These constants come from real prints on the X1 Carbon. `b123d/common.py` mirrors them for build123d.

| Fit Type | Offset | Use Case |
|----------|--------|----------|
| Press fit | −0.15 mm | Friction-held joints |
| Clearance fit | +0.25 mm | Easy insert/remove |
| Sliding fit | +0.35 mm | Moving parts |
| Hole compensation | +0.4 mm diameter | Bolt holes, dowel holes |
| Min wall | 1.2 mm (3 perimeters) | Structural walls |
| Max overhang | 45° | Unsupported overhangs |
| Max bridge | 10 mm | Horizontal spans |

## Architecture Versions

| Version | Name | What changed |
|---------|------|-------------|
| **v1** | Monolithic | Single CLAUDE.md, inline printability review, no ground-truth geometry |
| **v2** | Multi-agent | Specialized agents with file-based handoff. Print reviewer reads SCAD source. Better, but still inferring |
| **v3** | Ground-truth geometry | geometry-analyzer produces mesh-based reports. Reviewer consumes quantitative data, not source code |
| **v4** | Test print planning | test-print-planner identifies critical geometries. Upstream agents flag candidates. Avoidable bridges get flagged, not silently passed |
| **v4.1** | CLI-Anything integration | OpenSCAD rendering via `cli-anything-openscad` Python CLI: parallel views, JSON output with auto-parsed dimensions, thread-safe Xvfb. Replaces direct subprocess management |
| **v4.2** | Strain analysis + GPU renders | `strain-analyzer` adds closed-form bending stress + safety factor as an opt-in pipeline stage (`requiresStrainAnalysis` flag, `loadCase` block in spec.json, `scad-lib/materials.json` library). Blender Cycles renders pick GPU via `CYCLES_DEVICE` autodetect with safe CPU fallback for contributors without a GPU |
| **v5** | Two modes, locked gate, generative branch | SolidCraft joins build123d as the second front door. Spec-sourced locked tests gate every backend from an approved git tag. A generated mesh merges onto a CAD base with the interface subtracted last. Slicing moves to Bambu Studio on the Mac, and acceptance is read from the printer's toolpaths. Fusion 360 retires from the pipeline |

## License

MIT
