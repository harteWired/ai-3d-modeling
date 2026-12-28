# Getting Started

Clone this repo, run one setup script, launch Claude Code inside it, and describe a part. The agents and validation pipeline do the rest. You get a printable, reviewed STL without touching CAD. This page is the full setup path, from a fresh machine to your first shipped part.

## Quickstart

Six steps to your first part.

```bash
git clone https://github.com/harteWired/ai-3d-modeling.git
cd ai-3d-modeling
sudo bash setup.sh        # OpenSCAD + Xvfb + PrusaSlicer + Python venv
uv pip install --python .venv/bin/python \
  -r requirements.txt -r requirements-build123d.txt -r requirements-genmesh.txt
npm install            # Node tooling
claude                    # launch Claude Code in the repo root
```

Then, in Claude Code:

```
Design a wall bracket for a 35 mm conduit, two M4 screw holes 60 mm apart.
```

Claude reads `CLAUDE.md` on launch, runs the spec, model, gate, review pipeline, and writes the result to `designs/<name>/`. Ask it to render or ship when you're happy.

> [!NOTE]
> `npm test` does not run the suite on Node 24, where `node --test test/` resolves the directory as a module. Use `node --test test/*.test.js`. The cube fixture is gitignored, so render it first: `xvfb-run -a openscad -o test/fixtures/cube-10mm.stl test/fixtures/cube-10mm.scad`.

> [!NOTE]
> `setup.sh` uses `apt-get`, so it targets Debian and Ubuntu. On other systems, install OpenSCAD, PrusaSlicer, and Python 3 yourself, then run `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` by hand. The build123d step needs [uv](https://docs.astral.sh/uv/).

## Two modes

The pipeline has two front doors. Pick by the job.

| | Interactive | Automated |
|---|---|---|
| **Tool** | [SolidCraft](https://github.com/tangency-labs/solidcraft) | [build123d](https://github.com/gumyr/build123d) |
| **Use it for** | One-off complex parts you and Claude co-design | Repeatable parts, mating surfaces, anything a test must guard |
| **Setup** | Install SolidCraft, then `claude mcp add solidcraft -- solidcraft-cli mcp --allow-path <dir>` | The `uv pip install` line above |
| **Build** | Claude drives the CAD app over MCP, then exports STEP or STL | `bin/b123d.sh <design>` builds STEP and STL, then runs the locked tests |

Both end at the same gate. A third branch, the generative-mesh route, merges a generated mesh onto a CAD base for organic parts. The [README](../README.md) covers all three.

## What you need

**Required:**

1. **[Claude Code](https://docs.anthropic.com/en/docs/claude-code)**. The workflow runs through it.
2. **git** and a **Debian or Ubuntu shell** with `sudo` (for `setup.sh`).
3. **Node.js 18+**. The validation CLI is ESM and uses the built-in `node --test`.
4. **Python 3** and **uv**. trimesh, manifold3d, and build123d run in a local `.venv`.

`setup.sh` installs the rest: **OpenSCAD**, **Xvfb** (headless rendering), and **PrusaSlicer** (slice checks).

**Optional:**

- **SolidCraft** for the interactive mode. It is early software with unsigned installers, so verify the source before you run it.
- **Bambu Studio** on a Mac for slicing. The pipeline slices headless there, and acceptance is read from the `.gcode.3mf`. Without it, slice by hand in any slicer and the gate and reviews still run.
- **Blender** for the warm studio hero renders: `bash scripts/install-blender.sh`. The pipeline works without it; you skip the gallery renders.
- **Gemini MCP** to validate renders during iteration. The pipeline degrades gracefully without it.
- **Autodesk Fusion 360**, a retired backend. See [Where We Came From](../README.md#where-we-came-from).

## What's in the repo

Cloning gets you everything. The pieces that matter:

| Path | What it is |
|---|---|
| `CLAUDE.md` | Project instructions Claude Code auto-loads: printer specs, FDM tolerances, conventions. |
| `AGENT-WORKFLOW.md` | The orchestration guide: which agent runs when, by design complexity. |
| `.claude/agents/` | The 10 specialized agents (spec-writer, modeler, reviewers, shipper, and more). Tracked in git, so they ship with the clone. |
| `.claude/settings.json` | Claude Code settings, including the deny rules that protect the locked tests. |
| `b123d/` | Shared build123d helpers: FDM constants and `export_part()`. |
| `geometry-tests/` | Locked tests, one JSON per design. They run from an approved git tag. |
| `scad-lib/` | Shared OpenSCAD libraries: `fdm-pla.scad`, `bambu-x1c.scad`, Gridfinity modules. |
| `bin/` | The CLIs: `b123d.sh`, `geomtest.sh`, `validate.js`, `geometry-analyze.js`, `check-assembly.js`, `strain-analyze.js`, `render-hero.js`. |
| `python/` | The analysis backends the CLIs call, plus `geomtest.py`, `mesh_ingest.py`, and `gcode_layer_check.py`. |
| `designs/` | Every shipped design: `requirements.md`, `spec.json`, the model source, and `output/`. Read these as worked examples. |
| `docs/` | The design pages (one per model), the pilot write-ups, and this guide. |
| `setup.sh` and `requirements*.txt` | The setup surface. |

Start by reading one finished design. `designs/humidity-output-v2/` has both an OpenSCAD and a build123d model, so you can compare them against the same locked tests.

## How the workflow runs

You describe a part. An orchestrator dispatches specialized agents, each with its own context window, handing off through files instead of chat history. Simple parts take a short path; assemblies take the long one.

```mermaid
flowchart LR
    accTitle: Agent workflow
    accDescr: The user describes a part. The spec-writer produces the spec, an optional id-designer sets the aesthetic brief, the model is built, then the locked-test gate runs. Geometry analysis, an optional strain analysis, and print review follow. Test-print planning and shipping come last, and a human approves the physical print.
    U["You describe a part"] --> SW["spec-writer"]
    SW -->|requiresId| ID["id-designer"]
    SW --> M["Model<br/>SolidCraft, build123d, or modeler"]
    ID --> M
    M --> G{"Locked-test gate"}
    G -->|fail| M
    G -->|pass| GA["geometry-analyzer"]
    GA -->|requiresStrainAnalysis| SA["strain-analyzer"]
    GA --> PR["print-reviewer + fit-reviewer"]
    SA --> PR
    PR --> TP["test-print-planner"]
    TP --> SH["shipper"]
    SH --> OUT["Validated STL + docs, committed"]
    OUT --> HU["You approve the print"]
```

- **spec-writer** turns your brief into `requirements.md` and `spec.json`, screening for printability conflicts. The locked tests take their values from these files.
- **id-designer** runs only for parts with a face or motif (`requiresId: true`). It is a conversational, mockup-first aesthetic pass.
- **Model** is SolidCraft for interactive work, build123d for repeatable parts, or the **modeler** agent for OpenSCAD. Each iterates until the gate passes.
- **The locked-test gate** (`bin/geomtest.sh`) measures the finished STL against the approved tests. Neither you nor the agents can loosen a test by editing it; changing a test means moving the approved git tag.
- **geometry-analyzer**, **print-reviewer**, **fit-reviewer**, and the opt-in **strain-analyzer** check the mesh against FDM and PLA limits and the spec.
- **test-print-planner** breaks fit-critical interfaces into minimal test pieces.
- **shipper** commits, tags, and pushes.

`AGENT-WORKFLOW.md` has the full dispatch rules. You rarely invoke agents by hand. Describe the part and let the orchestrator route it.

## Everyday commands

```bash
bin/b123d.sh <design>                                # build a build123d design, then run its locked tests
bin/geomtest.sh <design> <stl> [<step>]              # gate any STL, from the approved tag
node bin/validate.js designs/<name>                  # full render + analysis pipeline (OpenSCAD)
node bin/validate.js designs/<name> --render-only    # render, skip analysis
node bin/validate.js designs/<name> --analyze-only   # analysis, skip render
node bin/geometry-analyze.js designs/<name>          # mesh + slicer analysis
node bin/strain-analyze.js designs/<name>            # closed-form bending stress (opt-in)
node bin/check-assembly.js assemblies/<name>.json    # multi-part interference + fit
node --test test/*.test.js                           # unit tests (render test/fixtures/cube-10mm.stl first)
```

## The printer

Everything targets a **Bambu Lab X1 Carbon**: 256 × 256 × 256 mm build volume, 0.4 mm nozzle, 0.2 mm default layer height, PLA. The FDM tolerance table in `CLAUDE.md` (press, clearance, and sliding fits, min wall, max overhang) is what the reviewers check against. Retarget it for a different printer by editing `CLAUDE.md`, `scad-lib/bambu-x1c.scad`, and `b123d/common.py`.

Printing is a human step. The pipeline hands you a sliced file, and you approve and send it.

## Troubleshooting

- **`openscad: command not found`**: rerun `sudo bash setup.sh`. It installs OpenSCAD and Xvfb.
- **Python import errors**: the dependencies live in `.venv`. The CLIs call `.venv/bin/python3` directly. If you added a package, reinstall with the `uv pip install` line from the quickstart.
- **`ERR:no-approved-tests` from the gate**: the `geomtest-approved/<design>` tag is missing. A fresh clone has the tags; a shallow or tag-less fetch does not. Run `git fetch --tags`.
- **Gate exits 4 (`DRIFT`)**: the test file or checker in your working tree differs from the approved tag. The approved copy ran and passed. Changing a test needs a reviewer to move the tag.
- **PrusaSlicer checks skipped**: the CLI is optional and non-fatal. Slice analysis falls back to trimesh only.
- **Slice reports 0.00 g at exit 0**: the filament profile was loaded by path and its `inherits` chain did not resolve. Flatten the profile first; see [`docs/generative-mesh-scope.md`](generative-mesh-scope.md).
- **No hero renders**: Blender isn't installed. Run `bash scripts/install-blender.sh`, or skip them.

## Where to go next

- Read the [README](../README.md) for the two modes, the gate, and the generative branch.
- Read `AGENT-WORKFLOW.md` for the orchestration detail.
- Read [`docs/build123d-pilot.md`](build123d-pilot.md) for the build123d comparison and the gate's proofs.
- Browse `designs/` for worked examples.

Now describe a part.
