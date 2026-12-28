"""Glass-slot FIT COUPON — print this BEFORE the full mount (WM#5978).

Three short slices of the exact glass-clip profile, one per fit_clearance, each debossed on top with
its clearance. Slide each onto the real door's top edge and pick the one that goes on with firm hand
pressure, holds without rattling, and comes off without a tool. That value becomes `fit_clearance`
for the full part. Same GlassClipParams code path as the mount, so the coupon cannot drift from it.

⚠ KNOWN USABILITY DEFECT (first real print, 2026-12-28): the label is debossed into the TOP of the
bridge in this model frame, and the coupon prints BRIDGE-DOWN (print_orient.py), so the label ends up
on the BED face: correct, but invisible from above, and read as "not marked". Flip the coupon to read it.
NEXT GENERATION: put the mark on a face that is visible as printed, and away from the glass-contact
faces: the OUTER face of the outside leg (a vertical wall prints text cleanly), or the top of a leg.
On same-colour PLA, also add a NOTCH COUNT (1/2/3 notches on the outer leg tip for 0.30/0.40/0.50):
legible by touch and at a glance. Changing the label changes the coupon geometry, so re-derive the
locked coupon tests and get them re-reviewed and re-tagged.
"""
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))   # repo root (b123d)
sys.path.insert(0, str(Path(__file__).resolve().parent))      # glass_clip

from build123d import Plane, Pos, Text, extrude
from b123d.common import export_part, require
from glass_clip import GlassClipParams, glass_clip

COUPON_WIDTH = 15.0            # mm along the glass edge
CLEARANCES = (0.30, 0.40, 0.50)
LABEL_DEPTH = 0.6              # mm deboss into the 3 mm bridge
LABEL_SIZE = 3.6               # mm cap height
SPACING = 22.0                 # mm between coupons on the plate (along X)

base = GlassClipParams()       # glass_thickness 6.35 default; override with --glass <mm>
if "--glass" in sys.argv:
    base = replace(base, glass_thickness=float(sys.argv[sys.argv.index("--glass") + 1]))
require(LABEL_DEPTH <= base.bridge_thickness - 1.2, "label deboss leaves < 1.2 mm of bridge")


def coupon(clearance: float):
    p = replace(base, fit_clearance=clearance)
    body = glass_clip(p, COUPON_WIDTH)
    label = Plane.XY.offset(p.bridge_thickness - LABEL_DEPTH) * Text(f"{clearance:.2f}", font_size=LABEL_SIZE)
    return body - extrude(label, LABEL_DEPTH + 0.01), p


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "output"
    # export_part() always writes output/build-report.json, which is the MOUNT's report in this shared
    # output dir. Each coupon's report is renamed away below, so without this the mount's report was
    # silently deleted on every coupon build. Keep it and put it back.
    mount_report = out / "build-report.json"
    kept = mount_report.read_bytes() if mount_report.exists() else None
    plate = None
    for i, c in enumerate(CLEARANCES):
        part, p = coupon(c)
        export_part(part, out, f"glass-coupon-{c:.2f}")
        (out / "build-report.json").rename(out / f"glass-coupon-{c:.2f}.build-report.json")
        if kept is not None:
            mount_report.write_bytes(kept)
        placed = Pos((i - 1) * SPACING, 0, 0) * part
        plate = placed if plate is None else plate + placed
        print(f"coupon {c:.2f}: gap {p.gap:.2f} mm, rib gap {p.rib_gap:.2f} mm "
              f"({'interference' if p.rib_gap < p.glass_thickness else 'free'} "
              f"{abs(p.glass_thickness - p.rib_gap):.2f} mm vs {p.glass_thickness} mm glass)")
