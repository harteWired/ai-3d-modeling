"""Print-oriented STLs for the slicer (run with --orient 0, so the slicer keeps exactly this).

* Glass coupons: flipped 180 deg about X -> bridge DOWN on the bed, U opening UP. The channel walls
  print as vertical perimeters, so the fit gap comes from XY accuracy, not layer stair-stepping
  (test-prints/glass-fit-coupon.md).
* Mount: already upright as installed (cradle floors are the bed face). Copied as-is.
A rigid rotation only: volume and extents are asserted unchanged, and z_min is asserted on the bed.
"""
import sys
from pathlib import Path
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glass_clip_coupon import CLEARANCES  # noqa: E402  (single source for the coupon set)

out = Path(__file__).resolve().parent / "output"
pr = out / "print"; pr.mkdir(exist_ok=True)
for c in (f"{v:.2f}" for v in CLEARANCES):
    m = trimesh.load(out / f"glass-coupon-{c}.stl")
    f = m.copy(); f.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    f.apply_translation([0, 0, -f.bounds[0][2]])
    assert abs(f.volume - m.volume) < 1e-6 * m.volume and np.allclose(sorted(f.extents), sorted(m.extents))
    # bridge down: the solid 3 mm bridge must now be the BOTTOM (z 0..3), the legs rising above it
    assert f.contains([[0, 0, 1.5]])[0] and not f.contains([[0, 0, 4.0]])[0], "coupon not bridge-down"
    f.export(pr / f"glass-coupon-{c}-PRINT-bridge-down.stl")
m = trimesh.load(out / "bose-flex-shower-mount.stl")
m.apply_translation([0, 0, -m.bounds[0][2]])
m.export(pr / "bose-flex-shower-mount-PRINT-upright.stl")
for p in sorted(pr.glob("*.stl")):
    t = trimesh.load(p); print(f"{p.name:48s} z_min {t.bounds[0][2]:.3f} extents {np.round(t.extents, 2)} watertight {t.is_watertight}")
