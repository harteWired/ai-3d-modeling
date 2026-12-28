"""Shared build123d helpers for the 3d-printing pipeline (pilot, WM#5971).

Mirrors scad-lib/fdm-pla.scad so a build123d model and an OpenSCAD model read the
same tolerances. Export goes through `export_part()` only — it is where the two
build123d/OCCT mesh quirks found during the pilot are handled:

  1. OCCT tessellation leaves ZERO-AREA sliver triangles at surface poles
     (e.g. the corner of three fillets). trimesh counts them as non-manifold
     edges, so a perfectly closed B-rep exports as `is_watertight == False`.
     We drop degenerate faces and re-merge before writing the STL.
  2. In build123d 0.15.0 the linear tolerance barely moves the mesh (spudger:
     4431..5703 tris across lin 0.05..0.001 at ang 0.1); `angular_tolerance`
     dominates (5.7k tris at 0.1 rad vs 181k at 0.02). ALSO: OCCT caches the
     triangulation on the shape, so re-tessellating the same shape object with
     different tolerances returns the FIRST mesh — measure in a fresh process.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import trimesh
from build123d import Shape, export_step

# --- scad-lib/fdm-pla.scad -------------------------------------------------
FDM_PRESS_FIT = -0.15
FDM_CLEARANCE_FIT = 0.25
FDM_SLIDING_FIT = 0.35
FDM_HOLE_COMPENSATION = 0.4
MIN_WALL = 1.2
MIN_FLOOR_CEIL = 0.8
MAX_OVERHANG_ANGLE = 45
MAX_BRIDGE_SPAN = 10
NOZZLE_DIA = 0.4
LAYER_HEIGHT = 0.2

# Tessellation: 0.05 rad => worst chord sag on the r=53 mm spigot = 53*(1-cos(0.025))
# ~ 0.017 mm (spec tolerance 0.3). Pilot parts: 4k-21k triangles at this setting.
LINEAR_TOL = 0.001
ANGULAR_TOL = 0.05


def require(cond: bool, msg: str) -> None:
    """OpenSCAD `assert()` equivalent — fail the build, never warn."""
    if not cond:
        raise SystemExit(f"ASSERTION FAILED: {msg}")


def export_part(shape: Shape, out_dir: Path, name: str, angular_tol: float = ANGULAR_TOL) -> dict:
    """Write <name>.step (exact B-rep) + <name>.stl (clean mesh) + build-report.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    require(shape.is_valid, f"{name}: B-rep is not valid (BRepCheck)")
    solids = shape.solids()
    require(len(solids) == 1, f"{name}: expected exactly 1 solid, got {len(solids)}")

    step_path = out_dir / f"{name}.step"
    stl_path = out_dir / f"{name}.stl"
    require(export_step(shape, str(step_path)), f"{name}: STEP export failed")
    # OCCT stamps wall-clock time into the STEP header; that is the ONLY byte that
    # differs between rebuilds, so pin it -> rebuilds are byte-identical (no phantom diffs).
    txt = step_path.read_text()
    txt, n = re.subn(r"(FILE_NAME\('[^']*',)'[^']*'", r"\1'1970-01-01T00:00:00'", txt, count=1)
    require(n == 1, f"{name}: STEP header timestamp not found (format changed?)")
    step_path.write_text(txt)

    verts, faces = shape.tessellate(LINEAR_TOL, angular_tol)
    mesh = trimesh.Trimesh([tuple(v) for v in verts], faces, process=False)
    mesh.merge_vertices()
    n_degenerate = int((~mesh.nondegenerate_faces()).sum())
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    mesh.merge_vertices()
    trimesh.repair.fix_normals(mesh)
    require(mesh.is_watertight, f"{name}: mesh not watertight after degenerate-face cleanup")
    mesh.export(str(stl_path))

    bb = shape.bounding_box()
    report = {
        "name": name,
        "backend": "build123d",
        "brep": {
            "valid": True,
            "volume_mm3": round(shape.volume, 4),
            "bbox": {"x": round(bb.size.X, 4), "y": round(bb.size.Y, 4), "z": round(bb.size.Z, 4)},
            "bbox_min": [round(bb.min.X, 4), round(bb.min.Y, 4), round(bb.min.Z, 4)],
            "faces": len(shape.faces()),
        },
        "mesh": {
            "angular_tolerance_rad": angular_tol,
            "max_chord_sag_per_mm_radius": round(1 - math.cos(angular_tol / 2), 6),
            "triangles": len(mesh.faces),
            "degenerate_faces_dropped": n_degenerate,
            "watertight": bool(mesh.is_watertight),
            "volume_mm3": round(float(mesh.volume), 4),
        },
        "files": {"step": step_path.name, "stl": stl_path.name},
    }
    (out_dir / "build-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return report
