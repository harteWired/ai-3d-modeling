"""Shibumi Mount Adapter (Phase 1 capture socket) — build123d re-model (pilot, WM#5971).

Parity target: ../shibumi-mount-adapter.scad (v1 nominal; label="" so no deboss).
Frame: origin = socket FLOOR centre; +Z up; -Y = open mouth; +Y = closed arch end.
The backing plate sits below the floor (Z = -2.5 .. 0).

The .scad builds rounded rectangles as offset(r) offset(-r) square() and the
lip frame as a 2D difference. Same construction here with Sketch booleans;
the floor-rail "opening" (round convex corners only) uses offset(-r) then
offset(+r, Kind.ARC), exactly the .scad's offset(r) offset(-r).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root

from build123d import Kind, Pos, Rectangle, RectangleRounded, extrude, offset
from b123d.common import MIN_WALL, export_part, require

# === Parameters (identical to the .scad) ====================================
backing_x, backing_y, backing_thickness, backing_corner_r = 28.2, 40.1, 2.5, 3.0
socket_outer_x, socket_outer_y = 28.2, 40.1
wall_base_thick, standoff_height, outer_corner_r = 3.5, 10.0, 3.0
cavity_x, cavity_y, cavity_corner_r = 21.2, 33.0, 2.0
lip_overhang, lip_zone_height = 2.1, 3.0
rail_width, rail_height, rail_offset, central_slot, rail_corner_r = 2.15, 3.0, 4.5, 8.2, 0.6

socket_depth = standoff_height - lip_zone_height  # 7.0
rail_inner_x = central_slot / 2
rail_outer_x = central_slot / 2 + rail_width
rail_center_x = (rail_inner_x + rail_outer_x) / 2
rail_y_far = cavity_y / 2
rail_bridge_depth = rail_width + 2
rail_y_near = -cavity_y / 2 + 3

require(wall_base_thick >= MIN_WALL, "wall < MIN_WALL")
require(wall_base_thick - lip_overhang >= 0.8, "lip residual wall too thin")
require(socket_depth > 0, "socket_depth must be positive")
require(cavity_x + 2 * wall_base_thick <= socket_outer_x + 0.01, "cavity + walls != outer")

# === Backing plate ===========================================================
backing = Pos(0, 0, -backing_thickness) * extrude(
    RectangleRounded(backing_x, backing_y, backing_corner_r), backing_thickness)

# === Socket walls: outer minus cavity minus mouth channel ===================
mouth_len = socket_outer_y / 2 - cavity_y / 2 + 0.03
walls_2d = (RectangleRounded(socket_outer_x, socket_outer_y, outer_corner_r)
            - RectangleRounded(cavity_x, cavity_y, cavity_corner_r)
            - Pos(0, -socket_outer_y / 2 - 0.02 + mouth_len / 2) * Rectangle(cavity_x, mouth_len))
walls = extrude(walls_2d, standoff_height)

# === Capture lips: cavity outline minus (inset void + open mouth channel) ===
inner_w = cavity_x - 2 * lip_overhang  # 17.0
inner_l = cavity_y - 2 * lip_overhang  # 28.8
lip_2d = (RectangleRounded(cavity_x, cavity_y, cavity_corner_r)
          - RectangleRounded(inner_w, inner_l, cavity_corner_r)
          - Pos(0, (-cavity_y / 2 - 1) / 2) * Rectangle(inner_w, cavity_y / 2 + 1))
lips = Pos(0, 0, socket_depth) * extrude(lip_2d, lip_zone_height)

# === Floor rails: inverted-U tongue, convex corners rounded =================
rail_len_y = rail_y_far - rail_y_near
rail_mid_y = (rail_y_far + rail_y_near) / 2
u_2d = (Pos(-rail_center_x, rail_mid_y) * Rectangle(rail_width, rail_len_y)
        + Pos(rail_center_x, rail_mid_y) * Rectangle(rail_width, rail_len_y)
        + Pos(0, rail_y_far - rail_bridge_depth / 2) * Rectangle(2 * rail_center_x + rail_width, rail_bridge_depth))
u_open = offset(offset(u_2d, -rail_corner_r, kind=Kind.ARC), rail_corner_r, kind=Kind.ARC)
rails = extrude(u_open, rail_height)

part = (backing + walls + lips + rails).clean()

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "output"
    export_part(part, out, "shibumi-mount-adapter")
