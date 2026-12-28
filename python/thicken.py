"""thicken — bring thin features of a solid up to a minimum feature size WITHOUT touching
thick regions (WM#5971 generative-mesh branch).

Method: see thin_additions() — local thickness by morphological opening, corner-crumb rejection,
centre-seeded balls. History (measured, both superseded):
  * skimage.skeletonize(3D, 'lee') returns ZERO voxels for even-width rods and uint8 input.
  * a strict "EDT local maximum" ridge finds plateaus only, so it MISSES TAPERED features
    (155 ridge voxels in a 22M-voxel body; a real thin antenna got 0) — rods passed only
    because a cylinder's EDT is constant along its axis.
Only ADDED material is returned; the caller unions it with the ORIGINAL surface, so regions
that were never thin keep their exact geometry.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy import ndimage


def ball(r_vox: int) -> np.ndarray:
    g = np.arange(-r_vox, r_vox + 1)
    x, y, z = np.meshgrid(g, g, g, indexing="ij")
    return (x * x + y * y + z * z) <= r_vox * r_vox + 1e-9


def thin_additions(mesh: trimesh.Trimesh, min_feature: float, pitch: float = 0.1):
    """Return (added_mesh or None, stats). added_mesh overlaps the original where it joins it.

    LOCAL THICKNESS via morphological opening (exact, computed with distance transforms):
      core  = open(solid, ball r)       r = min_feature/2  -> where a min-size ball FITS
      thin  = solid & ~core
    A thick body's CONVEX CORNERS are also "thin" by this test, but lie close to the core
    (right-angle corner: 0.73 r; edge: 0.41 r). A real thin feature reaches further. So:
      feature = thin voxels farther than 0.8 r from the core, then grown back over the thin
                region by r so the weak NECK where a feature meets the body is included too.
      seeds   = feature voxels near the centre of their cross-section
                (EDT >= 0.75 * max EDT of the 3x3x3 neighbourhood) — works on TAPERS, unlike a
                strict local maximum, and unlike a wide window (which starves the tip of seeds)
      added   = union of balls radius r on the seeds
    """
    vg = mesh.voxelized(pitch).fill()
    # radius in voxels. ROUNDED: 0.6/0.1 == 5.999999999999999 in floating point, and `EDT <= r` then
    # drops voxels exactly 6 away -> a single seed plane grows +/-5 -> a 0.5 mm fin came out 1.10 mm.
    r = round((min_feature / 2) / pitch, 6)
    pad = int(np.ceil(2 * r)) + 3
    solid = np.pad(vg.matrix, pad)
    edt_in = ndimage.distance_transform_edt(solid)
    eroded = edt_in > r
    core = ndimage.distance_transform_edt(~eroded) <= r if eroded.any() else np.zeros_like(solid)
    thin = solid & ~core
    stats = {"pitch_mm": pitch, "min_feature_mm": min_feature, "solid_voxels": int(solid.sum()),
             "core_voxels": int(core.sum()), "thin_voxels": int(thin.sum())}
    if not thin.any():
        stats.update(feature_voxels=0, seed_voxels=0, added_mm3=0.0)
        return None, stats
    d_core = ndimage.distance_transform_edt(~core) if core.any() else np.full(solid.shape, np.inf)
    feature = thin & (d_core > 0.8 * r)
    if feature.any():
        feature = thin & (ndimage.distance_transform_edt(~feature) <= r)   # grow back over the neck
    # Centre test against IMMEDIATE neighbours (3x3x3): along a taper EDT changes ~5% per voxel, so the
    # axis passes; across a section the skin sits at ~40% of the centre, so it fails. A wider window
    # (tried: 2r+1) compares tip voxels against the thicker part uphill -> sparse seeds -> ball caps
    # between them -> the needle fixture measured 1.10 < 1.15.
    seeds = feature & (edt_in >= 0.75 * ndimage.maximum_filter(edt_in, size=3))
    stats.update(feature_voxels=int(feature.sum()), seed_voxels=int(seeds.sum()))
    if not seeds.any():
        stats["added_mm3"] = 0.0
        return None, stats
    grown = ndimage.distance_transform_edt(~seeds) <= r
    stats["added_mm3"] = round(float((grown & ~solid).sum()) * pitch ** 3, 3)
    stats["ball_radius_mm"] = round(r * pitch, 3)
    if stats["added_mm3"] == 0.0:
        return None, stats
    added = trimesh.voxel.ops.matrix_to_marching_cubes(grown, pitch=1.0)
    added.apply_scale(pitch)
    added.apply_translation(vg.translation - pad * pitch)
    return added, stats


def _min_section_dim(m: trimesh.Trimesh, z: float) -> float:
    """Smallest bbox dimension of the z-section (for rod fixtures standing on Z)."""
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    e = s.vertices[:, :2].max(0) - s.vertices[:, :2].min(0)
    return float(e.min())


def test_thicken() -> None:
    """Fixtures, BOTH directions. Each THIN case asserts the thin feature is (a) seeded and
    (b) measured >= 1.15 mm after, at a section where it was thin before. Each THICK case asserts
    nothing is added. Includes the shapes the previous designs failed on (even width, TAPER)."""
    import manifold3d as mf
    import shapely
    def M(t):
        return mf.Manifold(mf.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
    def T(man):
        mm = man.to_mesh(); return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts))
    def fuse(a, b): return T(M(a) + M(b))
    def inscribed(m, z, near=None):
        s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); flat, Tm = s.to_2D()
        pls = flat.polygons_full
        if near is not None:
            def dist(pl):
                c = Tm @ np.array([*pl.centroid.coords[0], 0, 1]); return np.hypot(c[0] - near[0], c[1] - near[1])
            pls = [min(pls, key=dist)]
        return min(2 * shapely.maximum_inscribed_circle(pl, tolerance=0.002).length for pl in pls)
    def check_thin(name, mesh, z, near=None):
        before = inscribed(mesh, z, near)
        add, st = thin_additions(mesh, 1.2, 0.1)
        assert add is not None and st["seed_voxels"] > 0, f"{name}: thin feature NOT seeded ({st}) — silent no-op"
        after = inscribed(fuse(mesh, add), z, near)
        print(f"FIXTURE thin  {name:34s} z={z:5.2f}: {before:.3f} -> {after:.3f} mm  (+{st['added_mm3']} mm3)")
        assert before < 1.15, f"{name}: fixture is not thin at z={z} ({before:.3f}) — fixture is not the world it is named for"
        assert 1.15 <= after <= 1.7, f"{name}: after={after:.3f} not in [1.15, 1.7]"
    def check_thick(name, mesh):
        add, st = thin_additions(mesh, 1.2, 0.1)
        print(f"FIXTURE thick {name:34s}: added {st.get('added_mm3', 0.0)} mm3 (thin voxels {st['thin_voxels']}, feature {st.get('feature_voxels')})")
        assert add is None, f"{name}: {st.get('added_mm3')} mm3 added to a feature that is NOT thin"
    for d in (0.6, 0.7, 0.8, 1.0):        # rods, odd + even voxel widths
        rod = trimesh.creation.cylinder(radius=d / 2, height=10, sections=64)
        check_thin(f"rod d={d}", rod, 0.0)
    cone = trimesh.creation.cone(radius=1.5, height=12, sections=96)      # TAPER: tip thin, base thick
    check_thin("tapered needle (cone r1.5 h12) @ d~0.5", cone, 10.0)
    fin = trimesh.creation.box([10, 0.5, 10])                           # thin PLATE
    check_thin("fin plate 0.5 mm", fin, 0.0)
    block = trimesh.creation.box([10, 10, 10]); block.apply_translation([0, 0, -5])
    stalk = trimesh.creation.cylinder(radius=0.3, height=8.5, sections=64); stalk.apply_translation([0, 0, 3.75])
    rob = T(M(block) + M(stalk))                                       # thin rod on a thick body: the NECK
    check_thin("rod 0.6 on 10 mm block, at the neck", rob, 0.25, near=(0, 0))
    check_thin("rod 0.6 on 10 mm block, mid-stalk", rob, 4.0, near=(0, 0))
    for d in (2.0, 5.0):
        check_thick(f"rod d={d}", trimesh.creation.cylinder(radius=d / 2, height=10, sections=64))
    check_thick("10 mm cube (convex corners must NOT trigger)", trimesh.creation.box([10, 10, 10]))
    # KNIFE EDGES, stated behaviour: a wedge of angle theta sits r/sin(theta/2) - r from the core, which
    # exceeds the 0.8 r cut-off iff theta < ~67.5 deg. So edges SHARPER than ~67 deg are thickened (they are
    # genuinely fragile) and 90 deg corners/edges are not (cube above). A cone r6 h6 has a 45 deg base rim:
    add, st = thin_additions(trimesh.creation.cone(radius=6, height=6, sections=96), 1.2, 0.1)
    print(f"FIXTURE edge  {'cone r6 h6: 45 deg rim (< 67.5)':34s}: added {st.get('added_mm3')} mm3 -> thickened BY DESIGN")
    assert add is not None, "a 45 deg knife-edge rim must be thickened (theta < 67.5 deg)"
    check_thick("sphere r5 (blunt)", trimesh.creation.icosphere(subdivisions=4, radius=5))
    check_thick("capsule r1.5 h8 (blunt, round)", trimesh.creation.capsule(height=8, radius=1.5))
    rb = trimesh.creation.box([10, 10, 6])
    check_thick("box 10x10x6 (90 deg edges)", rb)
    print("FIXTURES PASS")


if __name__ == "__main__":
    test_thicken()
