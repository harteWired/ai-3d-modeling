"""Glass-slot FIT COUPON — print this BEFORE the full mount (WM#5978).

Three short slices of the exact glass-clip profile, one per fit_clearance, each debossed with its
clearance on the OUTER face of the outside leg, upright as printed. Slide each onto the real door's top edge and pick the one that goes on with firm hand
pressure, holds without rattling, and comes off without a tool. That value becomes `fit_clearance`
for the full part. Same GlassClipParams code path as the mount, so the coupon cannot drift from it.

LABEL: generation 1 debossed it into the TOP of the bridge; the coupon prints BRIDGE-DOWN
(print_orient.py), so it landed on the BED face and read as "not marked" (first real print, 2026-12-28).
Generation 2 puts it on the outer face of the outside leg, a vertical wall clear of every glass-contact
face, drawn rotated 180 deg in this model frame so that it reads UPRIGHT after the print flip.

SWEEP: generation 2 is 0.15 / 0.20 / 0.25. At 0.30 the owner found the channel "a little loose" with
the grip rib holding at one line: one rib line per leg near the tip is a pivot, and the 0.15 mm/side of
free channel lets the clip rock about it. A tighter channel lets the walls stop the rocking.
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
CLEARANCES = (0.15, 0.20, 0.25)   # generation 2 (gen 1 was 0.30 / 0.40 / 0.50)
LABEL_DEPTH = 0.4              # mm deboss into the 3.2 mm outside leg (leaves 2.8)
LABEL_SIZE = 3.6               # mm cap height
LABEL_Z = -9.0                 # label centre height on the leg (model frame; the leg runs z -20..0)
SPACING = 22.0                 # mm between coupons on the plate (along X)

base = GlassClipParams()       # glass_thickness default = the measured pane (glass_clip.py); override with --glass <mm>
if "--glass" in sys.argv:
    base = replace(base, glass_thickness=float(sys.argv[sys.argv.index("--glass") + 1]))
require(base.leg_thickness - LABEL_DEPTH >= 2.4, "label deboss leaves < 2.4 mm of outside leg")


def coupon(clearance: float):
    p = replace(base, fit_clearance=clearance)
    body = glass_clip(p, COUPON_WIDTH)
    # Plane on the outside leg's outer face (y = -outer_width/2), normal -Y (outward), local x = -X and
    # local y = -Z: the text is upside down in this frame and upright once print_orient flips the part
    # 180 deg about X. The plane sits LABEL_DEPTH inside the face; the extrude cuts outward through it.
    face = Plane(origin=(0, -p.outer_width / 2 + LABEL_DEPTH, LABEL_Z), x_dir=(-1, 0, 0), z_dir=(0, -1, 0))
    label = face * Text(f"{clearance:.2f}", font_size=LABEL_SIZE)
    return body - extrude(label, LABEL_DEPTH + 0.05), p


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
