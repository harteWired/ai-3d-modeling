# AI 3D Modeling

[![by harteWired](https://img.shields.io/badge/by-harteWired-e6a562?style=flat&labelColor=15151e)](https://github.com/harteWired)

Describe a part. Get a printable one: spec'd, modeled as exact geometry, gated by tests the modeler cannot edit, sliced, and handed to you for approval. No CAD skills required.

An AI-native modeling pipeline built on [Claude Code](https://docs.anthropic.com/en/docs/claude-code). You own the design intent (dimensions, constraints, how parts mate). The AI does the CAD work and iterates until the geometry passes quantitative review. It runs on two machines: a headless Linux build server and an Apple-silicon Mac.

**Printer:** Bambu Lab X1 Carbon. 256 × 256 × 256 mm, 0.4 mm nozzle, PLA.

**New here?** The [Getting Started guide](docs/GETTING-STARTED.md) takes you from a fresh clone to your first shipped part.

![AI 3D Modeling Pipeline. A spec feeds three modeling routes: interactive SolidCraft over MCP, automated build123d code-CAD, and a generative-mesh branch that merges a Hunyuan3D mesh onto a CAD base. All routes pass a spec-sourced locked-test gate, geometry analysis, and print review, with failures looping back to modeling. Passing parts are sliced with Bambu Studio or OrcaSlicer on an Apple-silicon Mac, accepted from the printer toolpaths, test-printed, and approved by a human before printing on the X1 Carbon.](docs/images/pipeline.svg)

## Latest Build: a Speaker Mount Built From a Spec Sheet

<img src="docs/images/bose-flex-shower-mount/mount-on-glass.png" width="240" align="right" alt="Render of the Bose speaker mount hooked over a glass shower door, with the speaker resting in its two end cradles">

A shower-glass mount for a Bose SoundLink Flex, and nobody measured the speaker. The cradle was modeled from Bose's published dimensions, and the printed part fits the speaker. The one thing measured was the glass, and two rounds of printed fit coupons dialed the clip onto it. Locked tests and toolpath checks did the rest.

The full story: [the design page](docs/bose-flex-shower-mount.md) and [case study 6](docs/case-studies.md#6-no-measurements-of-the-speaker-and-it-fit).

<br clear="right">

## Modeling Routes

Three routes produce the geometry. All three end at the same gate.

| Route | Use it for | Tool |
|---|---|---|
| **Interactive** | One-off complex parts you and Claude co-design | [SolidCraft](https://github.com/tangency-labs/solidcraft), driven over MCP |
| **Automated** | Repeatable parts, mating surfaces, anything a test must guard | [build123d](https://github.com/gumyr/build123d) code-CAD |
| **Generative** | Organic and decorative parts | A generated mesh merged onto a CAD base |

**SolidCraft** is an open-source parametric CAD application with a built-in MCP server. Claude sketches, constrains, extrudes, measures, edits parameters, and exports STEP, STL, or 3MF. It is early software with unsigned installers; wire it up with `claude mcp add solidcraft -- solidcraft-cli mcp --allow-path <dir>`.

**build123d** is Python on the OpenCascade kernel, so parts are exact solids with STEP export. A model is a script, parameters, and tests, and the STL is a build product. Builds are byte-reproducible and the kernel version is pinned.

**OpenSCAD** stays in the tree for simple prismatic parts and the Gridfinity library.

![Modeling routes. A spec routes to one of three modeling routes: interactive SolidCraft driven over MCP for one-off hands-on parts, automated build123d code-CAD for repeatable parts with mating surfaces, or the generative branch for organic and decorative parts. All three export STEP or STL to the locked-test gate. A pass continues to slicing. A failure returns to the route choice.](docs/images/routes.svg)

## The Locked-Test Gate

Every route passes through one gate. Each design has a test file whose values come from the spec and never from model output. A checker measures the finished geometry (bounding box, volume, sections, radial diameters, point-in-solid, STEP-versus-STL agreement) and reads no reports or parameters, so a part cannot pass by reporting the right number.

- **Spec-sourced.** Tests derive from `spec.json` and `requirements.md`.
- **Tamper-evident.** `bin/geomtest.sh` runs the checker and tests from an approved git tag, never the working tree. An edit shows up as `DRIFT`, and changing a test means moving the tag, which is a reviewer's act. Every agent shares one Unix user, so this makes tampering visible without preventing a deliberate tag move.
- **Backend-agnostic.** The same tests gate an OpenSCAD STL and a build123d STL plus STEP.

![The locked-test gate. Test values come from spec.json and requirements.md into a geometry-tests file for the design, which is pinned to an approved git tag. The runner, bin/geomtest.sh, executes the checker and the tests from the tag against the model output, STL and STEP. It exits 0 when all checks pass, 1 when a check fails, 3 when it could not run because there is no tag or no STL, and 4 when the checks pass but the working-tree tests or checker were edited, reported as DRIFT and needing re-approval.](docs/images/gate.svg)

After the gate, a geometry analyzer slices the mesh at every layer height and a reviewer checks overhangs, bridges, walls, and mating clearances against FDM and PLA limits. Worked examples and proofs: [`docs/case-studies.md`](docs/case-studies.md).

## The Generative-Mesh Branch

Appearance comes from a generated mesh. Fit comes from dimensioned CAD. A generated mesh never supplies a hole and never fills one.

![The generative-mesh chain. A reference image goes to Hunyuan3D-2.0 running locally on the Mac, which produces a raw mesh. mesh_ingest orients, scales, repairs, and simplifies the mesh, then unions it onto a build123d base. The build123d cutters are subtracted last, so every hole and mating face comes from CAD. The locked interface tests gate the result. A pass is sliced with Bambu Studio or OrcaSlicer and verified in the toolpaths. A failure returns to ingest.](docs/images/generative.svg)

Hunyuan3D-2.0 runs locally on the Mac. `python/mesh_ingest.py` repairs and simplifies the mesh, unions it onto a build123d base, and subtracts the CAD cutters last, so every hole, pocket, and mating face comes from CAD. Locked tests pin the interface (pockets, bed face, footprint, height) and leave appearance untested. Ingest refuses a hollow fill, keeps overlapping shells, and thickens features below the printable minimum.

> [!NOTE]
> The Hunyuan3D weights ship under Tencent's community licence, which carries territory and usage restrictions. Generated outputs and source images stay out of this public repo. The tracked, reproducible subject is a synthetic stand-in, `designs/genmesh-proof/output/genmesh-proof-standin.stl`.

## Slicing

Bambu Studio or OrcaSlicer slices headless on the Mac, which keeps a browser engine off the Linux server. For a real print, the slice runs in the owner's own environment. The project file embeds the fully resolved settings from one of the owner's known-good projects, strips the printer-connection fields, and layers a short, reviewed list of part-specific keys on top. It can also carry generated support-blocker volumes, which keep support out of places it must never go, such as a slot the glass runs through. The Bose mount's [`project_3mf.py`](designs/bose-flex-shower-mount/build123d/project_3mf.py) is the worked example.

Acceptance is read from the `.gcode.3mf` toolpaths and never from the slicer's log. `python/verify_slice.py` checks the machine config and the declared build plate on every real print, plus part-specific checks where a design needs them (for the Bose mount: no support in the glass slots, supported leg tips, solid clip legs). `python/gcode_layer_check.py` confirms a mechanical interface survived slicing. Printing is a human step. You approve the sliced file and send it to the printer.

## Where It Runs

![Architecture diagram. The build server, a headless Linux machine, runs the agent chain, build123d, the locked-test gate, mesh ingest, geometry analysis, and the toolpath check. The Apple-silicon Mac runs SolidCraft, local Hunyuan3D generation, and Bambu Studio or OrcaSlicer slicing. Files move between them by commit-pinned URL and a short read-only serve, with checksums. A separate workstation is off the pipeline.](docs/images/architecture.svg)

Nothing in the pipeline depends on a desktop workstation.

## What It Does

- **Exact geometry.** build123d produces B-rep solids with STEP export.
- **Spec-sourced locked tests.** Tests come from the spec, run from an approved tag, and gate every backend.
- **Generative meshes with CAD interfaces.** Appearance from the mesh, fit from dimensioned CAD.
- **Industrial design loop.** The `id-designer` agent runs a mockup-first aesthetic pass on visible parts (`requiresId: true`) and critiques each render. Shared aesthetic library at `designs/_id-library/`.
- **Ground-truth printability.** trimesh slices the mesh at every layer height, and slicer G-code confirms support and bridge behavior.
- **Automated review.** Overhangs, bridges, wall thickness, and mating clearances are checked against FDM and PLA limits before a part ships.
- **Closed-form strain analysis.** Load-bearing parts declare a `loadCase`; `strain-analyzer` reports beam-theory safety factors with an FDM interlayer derate and flags FEA when the margin is tight.
- **Test print planning.** Critical fits become minimal-material hollow test pieces.
- **Multi-part assemblies.** Interference and fit checks across parts.

## Designs

| Design | Preview | Arch | Description | STL |
|--------|---------|:----:|-------------|-----|
| [Bose Flex Shower Mount](docs/bose-flex-shower-mount.md) | ![Bose Flex Shower Mount](docs/images/bose-flex-shower-mount/mount-on-glass.png) | v4 (build123d) | Hangs a Bose SoundLink Flex on a frameless glass shower door, modeled from the published spec with no speaker measurements. | [STL](designs/bose-flex-shower-mount/build123d/output/print/bose-flex-shower-mount-PRINT-upright.stl) · [STEP](designs/bose-flex-shower-mount/build123d/output/bose-flex-shower-mount.step) |
| [Shibumi Mount Adapter](docs/shibumi-mount-adapter.md) | ![Shibumi Mount Adapter](docs/images/shibumi-mount-adapter/socket-iso.png) | v1 (OpenSCAD) · _fit-test_ | Capture socket that slides onto a beach-chair cleat. | [A](designs/shibumi-mount-adapter/output/fit-test/socket-A-nominal-gap4.0.stl) · [B](designs/shibumi-mount-adapter/output/fit-test/socket-B-snug-gap4.2.stl) · [C](designs/shibumi-mount-adapter/output/fit-test/socket-C-sliding-gap4.35.stl) |
| [Mailbox Stand-off Grate](docs/mailbox-standoff-grate.md) | ![Mailbox Stand-off Grate](docs/images/mailbox-standoff-grate/mailbox-standoff-grate-hero.png) | v4 (Fusion + Python) | Four-piece dovetail drainage grate that lifts mail above pooled water. | [STL](designs/mailbox-standoff-grate/output/assembly-perf.stl) · [3MFs](docs/mailbox-standoff-grate.md#downloads) |
| [Caterpillar 18650 Holder](docs/caterpillar-18650-holder.md) | ![Caterpillar 18650 Holder](docs/images/caterpillar-18650-holder/caterpillar-18650-holder-hero.png) | v4 (Fusion) | Desk caddy for six 18650 cells in a zig-zag caterpillar form. | [STL](designs/caterpillar-18650-holder/output/caterpillar-18650-holder.stl) |
| [Caterpillar Capsule Holder](docs/caterpillar-capsule-holder.md) | ![Caterpillar Capsule Holder](docs/images/caterpillar-capsule-holder/caterpillar-capsule-holder-hero.png) | v4 (Fusion) | Drawer caddy for six battery capsules in a zig-zag caterpillar form. | [STL](designs/caterpillar-capsule-holder/output/caterpillar-capsule-holder.stl) |
| [Battery Capsule Holder (Fusion)](docs/battery-capsule-holder-fusion.md) | ![Battery Capsule Holder (Fusion)](docs/images/battery-capsule-holder/battery-capsule-holder-fusion-hero.png) | v4 (Fusion) | Six-capsule drawer rack, built in Fusion as a clean-room redesign. | [STL](designs/battery-capsule-holder-fusion/output/battery-capsule-holder-fusion.stl) |
| [Battery Capsule Holder (OpenSCAD)](docs/battery-capsule-holder-openscad.md) | ![Battery Capsule Holder (OpenSCAD)](docs/images/battery-capsule-holder/battery-capsule-holder-iso.png) | v4 (OpenSCAD) | Organic six-capsule drawer rack with outer-grip sockets. | [STL](designs/battery-capsule-holder/output/battery-capsule-holder.stl) |
| [Workout Dumbbell Holder](docs/workout-dumbbell-holder.md) | ![Workout Dumbbell Holder](docs/images/workout-dumbbell-holder/workout-dumbbell-holder-iso.png) | v4 (Fusion) | Clip-on dumbbell holder for a vertical treadmill rail. | [STL](designs/workout-dumbbell-holder/output/workout-dumbbell-holder.stl) · [F3D](designs/workout-dumbbell-holder/output/workout-dumbbell-holder.f3d) |
| [P-touch Cradle](docs/ptouch-cradle.md) | ![P-touch Cradle](docs/images/ptouch-cradle/assembly-hero.png) | v4 | Two-part desk dock for a Brother PT-P750W with a label-catch tray. | [Cradle](designs/ptouch-cradle/output/cradle.stl) · [Tray](designs/ptouch-cradle/output/tray.stl) |
| [Glitter Wizard Hat](docs/glitter-wizard-hat.md) | ![Glitter Wizard Hat](docs/images/glitter-wizard-hat/gwh-large-iso.png) | v4.1 | Replacement lava-lamp cap with star and moon cutouts, in two sizes. | [Large](designs/glitter-wizard-hat/output/glitter-wizard-hat-large.stl) · [Small](designs/glitter-wizard-hat/output/glitter-wizard-hat-small.stl) |
| [Caliper-Test Gridfinity Bin](docs/caliper-test.md) | ![Caliper-Test Gridfinity Bin](docs/images/caliper-test/caliper-test-iso.png) | v4 | Gridfinity 2×1 bin shaped to a 6-inch digital caliper. | [STL](gridfinity-bins/designs/caliper-test/output/caliper-test.stl) |
| [Waffle Caulk Spudger](docs/waffle-caulk-spudger.md) | ![Waffle Caulk Spudger](docs/images/waffle-caulk-spudger/waffle-caulk-spudger-iso.png) | v4 | Hand tool for smoothing a caulk bead in waffle-grid channels. | [STL](designs/waffle-caulk-spudger/output/waffle-caulk-spudger.stl) |
| [Humidity-Output V2](docs/humidity-output-v2.md) | ![Humidity-Output V2](docs/images/humidity-output-v2/humidity-output-v2-iso.png) | v4 | Duct mount for a 4-inch flex line on an HDPE tub lid, with a foam seal. | [STL](designs/humidity-output-v2/output/humidity-output-v2.stl) |
| [Humidity-Output V1](docs/humidity-output.md) | ![Humidity-Output V1](docs/images/humidity-output/humidity-output-iso.png) | v1 | Original duct mount, superseded by V2. | [STL](designs/humidity-output/output/humidity-output.stl) |
| [Fan-Tub Adapter v2.0](docs/fan-tub-adapter-v2.md) | ![Fan-Tub Adapter v2.0](docs/images/fan-tub-adapter-base/fan-tub-adapter-base-iso.png) | v1 | 119 mm fan mount with a two-part snap-fit and no fasteners. | [Base](designs/fan-tub-adapter-base/output/fan-tub-adapter-base.stl) · [Clip](designs/fan-tub-adapter-clip/output/fan-tub-adapter-clip.stl) |
| [Fan-Tub Adapter v1.0](docs/fan-tub-adapter.md) *(frozen)* | ![Fan-Tub Adapter v1.0](docs/images/fan-tub-adapter/fan-tub-adapter-iso.png) | v1 | Original bolt-on fan mount, frozen and superseded by v2.0. | [STL](designs/fan-tub-adapter/output/fan-tub-adapter.stl) |
| [Fan-Tub Adapter v3.0](docs/fan-tub-adapter-v3-proposal.md) *(proposal, stalled)* | — | v4 | Proposed shroud-cap redesign; stalled. | — |

## How It Works

Specialized agents split the work. Each owns a stage, hands off through structured files, and never sees the full conversation history. The orchestrator (the top-level Claude session) manages the dialogue and dispatches agents. `id-designer` (`requiresId`) and `strain-analyzer` (`requiresStrainAnalysis`) are opt-in. Dispatch rules are in [`AGENT-WORKFLOW.md`](AGENT-WORKFLOW.md).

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

## Where We Came From

Autodesk Fusion 360 over MCP and OpenSCAD got the project here. The Fusion bridge needed a hand-started desktop session and is retired; SolidCraft takes the interactive role, and [`docs/fusion-mcp-setup.md`](docs/fusion-mcp-setup.md) keeps the record. OpenSCAD was the default backend and remains for simple parts. Blender hero renders produced the gallery images; Blender is not installed on either machine today, so new parts ship without hero renders.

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

## License

MIT
