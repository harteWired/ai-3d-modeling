"""Waffle Caulk Spudger — build123d re-model (pilot, WM#5971).

Parity target: ../waffle-caulk-spudger.scad (same parameters, same frame).
Frame: tool along +X (tip at X=0), Y = width (centred), Z up, flat bottom on Z=0.

What changes vs the OpenSCAD version, and why:
  * TAPER: OpenSCAD approximates the tip->handle transition with 40 hull()ed
    0.01 mm slabs and a linearly-interpolated fillet. Here it is ONE ruled loft
    between the real tip section and the real handle section — exact surfaces,
    and the loft starts from the domed tip profile, so there is no step at
    X=25 (the .scad taper starts from a plain 8.8x5.4 rectangle while the tip
    it abuts is domed).
  * Tip arc base: the .scad unions a 1.2 mm slab with an r=4.4 circle centred
    at Z=1.0, leaving a 0.005 mm ledge at Z=1.0..1.2. Here the dome springs
    from Z=1.0 directly (design intent; <0.01 mm difference).
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root

from build123d import (
    Box, CenterArc, Cylinder, Face, Line, Plane, Pos, Sphere, Wire, extrude, loft,
)
from b123d.common import MIN_WALL, export_part, require

# === Parameters (identical names/values to the .scad) =======================
tip_width = 8.8
tip_arc_radius = 4.4
tip_arc_sag = 4.2
tip_base_height = 1.2
tip_total_height = tip_base_height + tip_arc_sag  # 5.4
tip_length = 25.0

taper_length = 15.0

handle_length = 120.0
handle_width = 18.0
handle_height = 10.0
handle_fillet = 3.0
handle_tail_radius = handle_width / 2  # 9.0

overall_x = 145.0
arc_center_z = tip_base_height + tip_arc_sag - tip_arc_radius  # 1.0

# requirements.md:37 — "tip 25 + taper 15 + handle 120 - 15 overlap = 145": the
# 120 mm handle is measured from the tip end and INCLUDES the taper zone.
require(abs(tip_length + handle_length - overall_x) < 1e-9, "tip + handle (incl. taper) != overall_x")
handle_span = overall_x - tip_length - taper_length  # 105
require(handle_span > handle_tail_radius, "handle shorter than its tail radius")
require(tip_arc_radius <= tip_width / 2 + 1e-9, "tip arc wider than tip")
require(tip_base_height >= MIN_WALL, "tip base thinner than MIN_WALL")


# === Cross-sections (in the YZ plane; local u = Y, v = Z) ===================
# Both profiles have SIX edges in the same order (bottom, right side, 3 upper
# curves/segments, left side) so the loft maps flank->fillet, crown->top.
def tip_wire() -> Wire:
    r, cz, hw = tip_arc_radius, arc_center_z, tip_width / 2
    return Wire([
        Line((-hw, 0), (hw, 0)),
        Line((hw, 0), (hw, cz)),
        CenterArc((0, cz), r, 0, 60),
        CenterArc((0, cz), r, 60, 60),
        CenterArc((0, cz), r, 120, 60),
        Line((-hw, cz), (-hw, 0)),
    ])


def handle_wire() -> Wire:
    hw, h, f = handle_width / 2, handle_height, handle_fillet
    return Wire([
        Line((-hw, 0), (hw, 0)),
        Line((hw, 0), (hw, h - f)),
        CenterArc((hw - f, h - f), f, 0, 90),
        Line((hw - f, h), (-hw + f, h)),
        CenterArc((-hw + f, h - f), f, 90, 90),
        Line((-hw, h - f), (-hw, 0)),
    ])


def at_x(x: float, wire: Wire) -> Face:
    return Plane.YZ.offset(x).location * Face(wire)


x_taper = tip_length
x_handle = tip_length + taper_length
x_tail_c = overall_x - handle_tail_radius

# --- Tip: dome extruded 0..25, nose rounded by a sphere (as in the .scad) ---
tip = extrude(at_x(0, tip_wire()), amount=tip_length)
nose_keep = Pos(tip_arc_radius, 0, arc_center_z) * Sphere(tip_arc_radius) + Pos(
    (tip_arc_radius + tip_length) / 2, 0, 0) * Box(tip_length - tip_arc_radius, 40, 40)
tip = tip & nose_keep

# --- Taper: one ruled loft ---------------------------------------------------
taper = loft([at_x(x_taper, tip_wire()), at_x(x_handle, handle_wire())], ruled=True)

# --- Handle: extrude, then round the tail in plan (cylinder intersection) ---
handle = extrude(at_x(x_handle, handle_wire()), amount=overall_x - x_handle)
tail_keep = Pos((x_handle + x_tail_c) / 2, 0, 0) * Box(x_tail_c - x_handle, 40, 40) + Pos(
    x_tail_c, 0, 0) * Cylinder(handle_tail_radius, 40)
handle = handle & tail_keep

part = (tip + taper + handle).clean()

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "output"
    export_part(part, out, "waffle-caulk-spudger")
