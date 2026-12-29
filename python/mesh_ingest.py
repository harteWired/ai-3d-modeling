#!/usr/bin/env python3
"""mesh_ingest — turn a GENERATED mesh (Hunyuan3D / Meshy / Tripo ...) into a printable
part by combining it with a DIMENSIONED build123d interface (generative-mesh branch).

    mesh_ingest.py <raw.glb|obj|stl> --base base.stl --cutters cutters.stl \
                   --height 45 --sink 1.5 [--up y|z] [--pitch 0.25] --out part.stl

Pipeline (each step recorded in <out>.ingest-report.json):
  1. load (GLB scenes are concatenated; texture/material data is ignored, since FDM is single-colour)
  2. orient: --up y (the Hunyuan/glTF convention) rotates Y-up to Z-up
  3. scale uniformly so the mesh is --height mm tall; centre in XY; put its lowest
     point --sink mm BELOW the base top, so the union has real volume overlap
  4. repair: merge, drop degenerate faces, keep the largest body (generated "floaters" dropped),
     fill holes. If the result is still not a valid manifold -> VOXEL REMESH at --pitch
     (fill + marching cubes + Taubin smoothing), which is watertight by construction
  5. union with --base, then SUBTRACT --cutters LAST. A generated mesh can never
     supply or obstruct a mechanical feature; every hole comes from the CAD cutters.
  6. verify: single body, watertight, winding-consistent, nothing below z=0

The interface is NOT trusted to this script; the locked geometry tests check it afterwards.
Exit: 0 ok · 3 could not produce a valid part (reason on the last line, ERR:...).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh


def die(msg: str) -> None:
    print(f"ERR:{msg}")
    sys.exit(3)


def to_manifold(m: trimesh.Trimesh) -> mf.Manifold:
    mesh = mf.Mesh(vert_properties=np.asarray(m.vertices, dtype=np.float32),
                   tri_verts=np.asarray(m.faces, dtype=np.uint32))
    mesh.merge()
    return mf.Manifold(mesh)


def from_manifold(man: mf.Manifold) -> trimesh.Trimesh:
    mm = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=True)


def load_any(path: str) -> trimesh.Trimesh:
    obj = trimesh.load(path, force=None, process=False)
    if isinstance(obj, trimesh.Scene):
        geoms = [g for g in obj.dump() if isinstance(g, trimesh.Trimesh)]
        if not geoms:
            die("no-triangle-geometry-in-scene")
        obj = trimesh.util.concatenate(geoms)
    if not isinstance(obj, trimesh.Trimesh) or len(obj.faces) == 0:
        die("not-a-triangle-mesh")
    return trimesh.Trimesh(obj.vertices, obj.faces, process=False)  # drop visuals


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--base", required=True)
    ap.add_argument("--cutters", required=True)
    ap.add_argument("--height", type=float, required=True, help="mm, generated mesh height after scaling")
    ap.add_argument("--sink", type=float, default=1.5, help="mm the mesh bottom sits below the base top")
    ap.add_argument("--up", choices=["y", "z"], default="y")
    ap.add_argument("--pitch", type=float, default=0.25, help="mm voxel size for the remesh fallback")
    ap.add_argument("--force-remesh", action="store_true")
    ap.add_argument("--close-mm", type=float, default=4.0, help="seal surface openings up to ~this wide before filling")
    ap.add_argument("--min-fill-ratio", type=float, default=3.0, help="refuse if solid/surface voxels below this (hollow)")
    ap.add_argument("--min-part", type=float, default=0.01, help="components at/above this fraction of surface area are always kept")
    ap.add_argument("--max-island", type=float, default=0.001,
                    help="disconnected bodies after the union are dropped (and reported) up to this fraction of the main body's volume; above it, refuse")
    ap.add_argument("--touch-tol", type=float, default=0.002, help="a smaller component is kept if its surface comes within this fraction of the body size")
    ap.add_argument("--min-feature", type=float, default=1.2,
                    help="mm; thicken organic features thinner than this (MIN_WALL); 0 = off")
    ap.add_argument("--thicken-pitch", type=float, default=0.1, help="mm voxel size for the thicken pass")
    ap.add_argument("--simplify", type=float, default=0.02, help="mm manifold simplify tolerance (0 = off)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rep: dict = {"input": Path(a.raw).name, "steps": []}
    m = load_any(a.raw)
    rep["raw"] = {"vertices": len(m.vertices), "faces": len(m.faces),
                  "watertight": bool(trimesh.Trimesh(m.vertices, m.faces).is_watertight)}

    # 2. orient
    if a.up == "y":
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        rep["steps"].append("rotated Y-up -> Z-up")

    # 4a. light repair BEFORE scaling decisions (component sizes are scale-free)
    m.merge_vertices()
    m.update_faces(m.nondegenerate_faces())
    m.remove_unreferenced_vertices()
    # Generated meshes are often several OVERLAPPING shells (an ear, a tail) — those are
    # features, not floaters. Drop only components below --min-part of total surface area.
    # A FLOATER is a component DISCONNECTED from the body, not a small one: a thin real feature
    # (antenna, whisker, pole) has tiny surface area BY NATURE, so an area cut deletes exactly the
    # parts the thicken pass exists to rescue (measured: a 0.6 mm antenna = 0.39% of surface, dropped).
    # Rule: keep the largest shell, keep anything >= --min-part of surface, and keep any smaller
    # shell whose SURFACE comes within --touch-tol of the kept body (sampled, so a rod crossing the
    # body between its end rings is still seen). Drop only small AND disjoint shells.
    parts = m.split(only_watertight=False)
    if len(parts) > 1:
        total = sum(p.area for p in parts)
        parts.sort(key=lambda p: p.area, reverse=True)
        main = parts[0]
        tol = a.touch_tol * float(main.extents.max())
        kept, dropped, rescued = [main], [], []
        for p in parts[1:]:
            if p.area / total >= a.min_part:
                kept.append(p); continue
            pts, _ = trimesh.sample.sample_surface(p, min(4000, max(200, len(p.faces) * 4)), seed=5971)
            pts = np.vstack([pts, p.vertices])
            _, dist, _ = trimesh.proximity.closest_point(main, pts)
            if float(dist.min()) <= tol:
                kept.append(p); rescued.append(p)
            else:
                dropped.append((p, float(dist.min())))
        if dropped or rescued:
            rep["steps"].append(
                f"components: dropped {len(dropped)} DISJOINT floater(s) "
                f"(area {[f'{p.area / total:.2%}' for p, _ in dropped]}, gap {[round(d / main.extents.max(), 4) for _, d in dropped]} x body); "
                f"kept {len(rescued)} small shell(s) that TOUCH the body (area {[f'{p.area / total:.2%}' for p in rescued]})")
        m = trimesh.util.concatenate(kept)
    trimesh.repair.fill_holes(m)
    trimesh.repair.fix_normals(m)

    # 3. scale + place
    ext = m.extents
    s = a.height / ext[2]
    m.apply_scale(s)
    base = trimesh.load(a.base, force="mesh")
    base_top = float(base.bounds[1][2])
    lo = m.bounds[0]; ctr = (m.bounds[0] + m.bounds[1]) / 2
    m.apply_translation([-ctr[0], -ctr[1], base_top - a.sink - lo[2]])
    rep["scale_factor"] = round(float(s), 6)
    rep["placed"] = {"footprint_xy_mm": [round(float(v), 2) for v in m.extents[:2]],
                     "base_footprint_xy_mm": [round(float(v), 2) for v in base.extents[:2]]}

    # 4b. manifold or remesh
    org = None
    if not a.force_remesh and m.is_watertight:
        cand = to_manifold(m)
        if cand.status() == mf.Error.NoError and not cand.is_empty():
            org = cand
            rep["steps"].append("generated mesh was a valid manifold after light repair; used directly")
    if org is None:
        from scipy import ndimage
        surf = m.voxelized(a.pitch)
        k = max(1, int(round(a.close_mm / 2 / a.pitch)))  # closing seals openings up to ~close_mm wide
        grid = np.pad(surf.matrix, k + 2)
        closed = ndimage.binary_dilation(grid, iterations=k)
        solid = ndimage.binary_erosion(ndimage.binary_fill_holes(closed), iterations=k) | grid
        n_surf, n_solid = int(grid.sum()), int(solid.sum())
        rep["voxel_fill"] = {"pitch_mm": a.pitch, "close_mm": a.close_mm, "surface_voxels": n_surf,
                             "solid_voxels": n_solid, "solid_over_surface": round(n_solid / n_surf, 2)}
        # FILL-LEAK GUARD: a leaked fill leaves only the skin (solid ~= surface), which is still
        # watertight + single-body and passes every other check — so refuse it explicitly.
        if n_solid < a.min_fill_ratio * n_surf:
            die(f"fill-leaked: solid/surface voxels = {n_solid / n_surf:.2f} < {a.min_fill_ratio} "
                f"(hollow skin; raise --close-mm or repair the hole upstream)")
        rm = trimesh.voxel.ops.matrix_to_marching_cubes(solid, pitch=1.0)
        rm.apply_scale(a.pitch)
        rm.apply_translation(surf.translation - (k + 2) * a.pitch)
        trimesh.smoothing.filter_taubin(rm, iterations=10)
        rm = max(rm.split(only_watertight=False), key=lambda p: p.volume)
        org = to_manifold(rm)
        if org.status() != mf.Error.NoError or org.is_empty():
            die(f"remesh-not-manifold:{org.status()}")
        rep["steps"].append(f"VOXEL REMESH at pitch {a.pitch} mm (fill + marching cubes + Taubin x10)")
    # Simplify the ORGANIC mesh only, before any boolean: the CAD interface must reach the
    # output exactly as build123d tessellated it, never re-approximated.
    if a.simplify > 0:
        org = org.simplify(a.simplify)
        rep["steps"].append(f"simplified ORGANIC mesh only (manifold, tolerance {a.simplify} mm)")
    rep["organic_volume_mm3"] = round(org.volume(), 2)

    # 4c. THICKEN thin features of the ORGANIC mesh to --min-feature (python/thicken.py).
    # Only ADDED material is unioned on, so never-thin regions keep the generator's exact surface.
    # Runs before the CAD union/cut, so it can never touch an interface feature.
    if a.min_feature > 0:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from thicken import thin_additions
        added, tst = thin_additions(from_manifold(org), a.min_feature, a.thicken_pitch)
        rep["thicken"] = tst
        if added is not None:
            add_m = to_manifold(added)
            if add_m.status() != mf.Error.NoError or add_m.is_empty():
                die(f"thicken-additions-not-manifold:{add_m.status()}")
            # Thickening may add GIRTH, never change the ENVELOPE: a ball stamped at a tip grows it by
            # up to r (measured: overall height 48.5 -> 49.05, failing the locked height test). Clip the
            # additions to the organic's original bounding box so --height and the footprint still hold.
            bb = np.array(org.bounding_box())          # flat (minx, miny, minz, maxx, maxy, maxz), UNthickened
            lo, hi = bb[:3], bb[3:]
            env = mf.Manifold.cube(tuple(hi - lo)).translate(tuple(lo))
            add_m = add_m ^ env                        # manifold3d: ^ is INTERSECTION (verified: 4.0 not 8.0)
            org = org + add_m
            rep["steps"].append(f"THICKENED thin features to >= {a.min_feature} mm "
                                f"({tst['feature_voxels']} thin-feature voxels, {tst['seed_voxels']} seeds, +{tst['added_mm3']} mm3)")
        else:
            rep["steps"].append(f"thicken: no feature thinner than {a.min_feature} mm (nothing added)")
        rep["organic_volume_after_thicken_mm3"] = round(org.volume(), 2)

    # 5. union base, subtract cutters LAST
    part = (org + to_manifold(base)) - to_manifold(trimesh.load(a.cutters, force="mesh"))
    if part.status() != mf.Error.NoError:
        die(f"boolean-failed:{part.status()}")
    # CONNECTIVITY IS MEASURED HERE, after the union, not guessed before it. The main body is the
    # largest (it contains the plinth). Any other body is disconnected BY DEFINITION: a speck the
    # component filter kept because it came "near" the surface without overlapping it (measured:
    # run-01's 0.01% shell). Negligible islands are dropped AND reported; a substantial second body
    # (e.g. the whole figure not reaching the plinth) still REFUSES.
    bodies = sorted(part.decompose(), key=lambda b: b.volume(), reverse=True)
    rep["bodies_after_boolean"] = len(bodies)
    if len(bodies) > 1:
        main_v = bodies[0].volume()
        extra = [b.volume() for b in bodies[1:]]
        if sum(extra) > a.max_island * main_v:
            die(f"expected 1 body after boolean, got {len(bodies)}; disconnected volume "
                f"{sum(extra):.2f} mm3 = {sum(extra) / main_v:.3%} of the main body (> {a.max_island:.1%}) "
                f"— mesh not touching base? check --sink")
        part = bodies[0]
        rep["steps"].append(f"dropped {len(extra)} disconnected island(s) after the union "
                            f"({[round(v, 3) for v in extra]} mm3, {sum(extra) / main_v:.4%} of the part)")

    out = from_manifold(part)
    ok = out.is_watertight and out.is_winding_consistent and out.bounds[0][2] >= -1e-6
    rep["result"] = {"watertight": bool(out.is_watertight), "winding_consistent": bool(out.is_winding_consistent),
                     "triangles": len(out.faces), "volume_mm3": round(float(out.volume), 2),
                     "bbox_mm": [round(float(v), 3) for v in out.extents],
                     "z_min": round(float(out.bounds[0][2]), 4)}
    if not ok:
        die("result-failed-verification " + json.dumps(rep["result"]))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    out.export(a.out)
    Path(a.out + ".ingest-report.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
