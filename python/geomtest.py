#!/usr/bin/env python3
"""geomtest — LOCKED deterministic geometry tests (pilot, WM#5971).

Measures a finished STL (and optionally its STEP) against an APPROVED test file in
geometry-tests/<design>.json. It reads NOTHING from the model source: no echoes,
no build-report, no parameters — only the geometry. So a part cannot pass by
reporting the right number, and (run via bin/geomtest.sh) cannot pass by editing
the test, because the runner executes THIS file and the test file from the
approved git tag, not the working tree.

Check types (all measured):
  watertight        mesh closed + winding-consistent (raw STL, no repair)
  bbox              mesh extent on an axis, expect +/- tol
  bbox_min          mesh minimum on an axis (e.g. flat on bed at z=0)
  volume_cm3        min <= volume <= max
  section_extent    planar section's extent on an axis (e.g. tip width at x=12)
  radial            planar z-section, densely-sampled boundary within an r-band;
                    BOTH 2*r_min and 2*r_max must lie in expect +/- tol
                    (catches faceting: an n-gon's flats AND vertices are checked)
  point             a point must be inside / outside the solid
  brep              STEP: valid, 1 solid, |V_step - V_stl| / V_step <= rel_tol
                    (SKIP — reported, never silently — when no STEP is given)

Exit: 0 all checks pass (SKIPs listed) · 1 a check FAILED · 3 could not run.
Last stdout line is always `COMPLETE checks=N pass=P fail=F skip=S` or `ERR:...`.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import trimesh

AXES = {"x": 0, "y": 1, "z": 2}


def die(msg: str) -> None:
    print(f"ERR:{msg}")
    sys.exit(3)


def section_points(mesh, origin, normal, step=0.05):
    s = mesh.section(plane_origin=origin, plane_normal=normal)
    if s is None:
        return None
    pts = []
    for poly in s.discrete:
        for a, b in zip(poly[:-1], poly[1:]):
            n = max(2, int(np.ceil(np.linalg.norm(b - a) / step)) + 1)
            pts.append(a + (b - a) * np.linspace(0, 1, n)[:, None])
    return np.vstack(pts) if pts else None


def run_check(c, mesh, step_path):
    t = c["type"]
    if t == "watertight":
        ok = bool(mesh.is_watertight and mesh.is_winding_consistent)
        return ok, {"watertight": bool(mesh.is_watertight), "winding_consistent": bool(mesh.is_winding_consistent)}
    if t == "bbox":
        v = float(mesh.extents[AXES[c["axis"]]])
        return abs(v - c["expect"]) <= c["tol"], {"actual": round(v, 4)}
    if t == "bbox_min":
        v = float(mesh.bounds[0][AXES[c["axis"]]])
        return abs(v - c["expect"]) <= c["tol"], {"actual": round(v, 4)}
    if t == "volume_cm3":
        v = float(mesh.volume) / 1000
        return c["min"] <= v <= c["max"], {"actual": round(v, 4)}
    if t == "section_extent":
        p = section_points(mesh, c["origin"], c["normal"])
        if p is None:
            return False, {"error": "empty section"}
        k = AXES[c["axis"]]
        v = float(p[:, k].max() - p[:, k].min())
        return abs(v - c["expect"]) <= c["tol"], {"actual": round(v, 4)}
    if t == "radial":
        cx, cy = c.get("center", [0, 0])
        p = section_points(mesh, [cx, cy, c["z"]], [0, 0, 1])
        if p is None:
            return False, {"error": "empty section"}
        r = np.hypot(p[:, 0] - cx, p[:, 1] - cy)
        lo, hi = c["band"]
        r = r[(r >= lo) & (r <= hi)]
        if r.size == 0:
            return False, {"error": f"no boundary within r-band {c['band']}"}
        dmin, dmax = 2 * float(r.min()), 2 * float(r.max())
        e, tol = c["expect"], c["tol"]
        ok = abs(dmin - e) <= tol and abs(dmax - e) <= tol
        return ok, {"d_min": round(dmin, 4), "d_max": round(dmax, 4), "samples": int(r.size)}
    if t == "point":
        inside = bool(mesh.contains([c["p"]])[0])
        return inside == c["inside"], {"inside": inside}
    if t == "brep":
        if step_path is None:
            return None, {"skip": "no STEP supplied (mesh-only backend)"}
        from build123d import import_step  # only needed for this check
        shp = import_step(step_path)
        solids = shp.solids()
        vs = float(shp.volume)
        rel = abs(vs - float(mesh.volume)) / vs
        ok = shp.is_valid and len(solids) == 1 and rel <= c["rel_tol"]
        return ok, {"valid": bool(shp.is_valid), "solids": len(solids), "step_volume_mm3": round(vs, 3),
                    "stl_vs_step_rel": round(rel, 6)}
    raise ValueError(f"unknown check type {t!r}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tests")
    ap.add_argument("--stl", required=True)
    ap.add_argument("--step")
    a = ap.parse_args()
    try:
        spec = json.load(open(a.tests))
    except Exception as e:  # noqa: BLE001
        die(f"tests-unreadable:{e}")
    try:
        mesh = trimesh.load(a.stl, process=False, force="mesh")
        mesh.merge_vertices()
    except Exception as e:  # noqa: BLE001
        die(f"stl-unreadable:{e}")
    if len(mesh.faces) == 0:
        die("stl-empty")

    n = p = f = s = 0
    for c in spec["checks"]:
        n += 1
        try:
            ok, detail = run_check(c, mesh, a.step)
        except Exception as e:  # noqa: BLE001 — a crashing check is a FAIL, not a skip
            ok, detail = False, {"error": repr(e)}
        status = "SKIP" if ok is None else ("PASS" if ok else "FAIL")
        p += status == "PASS"; f += status == "FAIL"; s += status == "SKIP"
        exp = {k: c[k] for k in ("expect", "tol", "min", "max", "inside", "rel_tol") if k in c}
        print(json.dumps({"status": status, "id": c["id"], **exp, **detail}))
    print(f"COMPLETE checks={n} pass={p} fail={f} skip={s}")
    sys.exit(1 if f else 0)


if __name__ == "__main__":
    main()
