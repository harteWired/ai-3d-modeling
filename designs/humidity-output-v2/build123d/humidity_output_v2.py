"""Humidity-Output V2 duct mount — build123d re-model (pilot, WM#5971).

Parity target: ../humidity-output-v2.scad + scad-lib/humidity-output-v2-params.scad.
Frame: origin = plate bottom centre, Z up, spigot axis = Z.

What changes vs the OpenSCAD version, and why:
  * SPIGOT: the .scad stacks cylinder + cone (taper) + two cones (ridge) and
    subtracts a rotate_extrude()d groove polygon. Here the whole duct-mating
    surface — spigot OD, 45 deg ridge chamfer, ridge flat, foam groove, its 45 deg
    top chamfer, lead-in taper — is ONE (r, z) profile revolved once. The mating
    OD is then an exact cylinder in the STEP (the .scad's is an 80-gon whose
    flats sit 0.04 mm inside nominal radius).
  * EXTERNAL SHARK FINS: the .scad places them with
        rotate(i*60) translate([0,-t/2,0]) rotate([90,0,0]) linear_extrude(t)
    rotate([90,0,0]) sends the extrusion to -Y (y in [-t,0]), so the translate
    shifts the fin to y in [-1.5t, -0.5t] — each fin sits 3 mm OFF the radial
    line it was meant to straddle. Here they are centred (design intent). The
    locked test does not pin fin tangential position (not a functional dim).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root

from build123d import (
    Axis, Circle, Cylinder, Plane, Polygon, Pos, Rot, RectangleRounded,
    SlotCenterToCenter, extrude, revolve,
)
from b123d.common import MIN_WALL, export_part, require

# === Parameters (names/values = scad-lib/humidity-output-v2-params.scad) ====
square_size, channel_w, waffle_h = 63.7, 9.4, 4.6
cutout = 2 * square_size + channel_w           # 136.8
corner_r = 4
flange_w = channel_w / 2                       # 4.7
frame_outer = cutout + 2 * flange_w            # 146.2
branch_root = cutout / 2 + channel_w / 2       # 73.1
branch_w, branch_len = 9.0, 25

frame_t_outer = waffle_h                       # 4.6
inner_pad_t, inner_pad_size, inner_pad_r = 5.0, 130, 8

spigot_od, spigot_wall = 106, 5
spigot_id = spigot_od - 2 * spigot_wall        # 96
taper_height, taper_tip_od = 8, 100

fin_count = 6
fin_int_t, fin_int_d_base, fin_int_taper_z, fin_wall_lap = 2, 6, 10, 1
fin_ext_t, fin_ext_r = 3, 9

foam_w, foam_groove_d = 19, 2.5
foam_groove_chamfer_h = foam_groove_d
lower_ridge_h, lower_ridge_w, lower_ridge_od = 4, 5, 114

z_spigot_start = inner_pad_t                                # 5
z_lower_ridge_bot = z_spigot_start + 15                     # 20
z_lower_ridge_top = z_lower_ridge_bot + lower_ridge_w       # 25
z_foam_bot = z_lower_ridge_top                              # 25
z_foam_top = z_foam_bot + foam_w                            # 44
z_spigot_top = z_foam_top + 18                              # 62
z_taper_start = z_spigot_top - taper_height                 # 54
fin_ext_h = z_lower_ridge_bot - z_spigot_start - 2          # 13

R, Ri = spigot_od / 2, spigot_id / 2
require(spigot_wall >= MIN_WALL, "spigot wall < MIN_WALL")
require((R - foam_groove_d) - Ri >= MIN_WALL, "wall at foam groove floor < MIN_WALL")
require(fin_int_t >= MIN_WALL, "internal fin < MIN_WALL")
require(fin_ext_h / fin_ext_r >= 1.0, "shark fin shallower than 45 deg")
require((taper_tip_od - spigot_id) / 2 >= MIN_WALL, "taper tip wall < MIN_WALL")
require(abs((lower_ridge_od / 2 - R) - lower_ridge_h) < 1e-9, "ridge chamfer must be exactly 45 deg")

# === Base plate ==============================================================
plate = extrude(RectangleRounded(frame_outer, frame_outer, corner_r), frame_t_outer)
pad = extrude(RectangleRounded(inner_pad_size, inner_pad_size, inner_pad_r), inner_pad_t)

branches = None
for sx, sy in [(1, 1), (-1, 1), (-1, -1), (1, -1)]:
    cx, cy = sx * branch_root, sy * branch_root
    reach = branch_len - branch_w / 2
    arm_x = Pos(cx + sx * reach / 2, cy) * SlotCenterToCenter(reach, branch_w)
    arm_y = Pos(cx, cy + sy * reach / 2) * Rot(0, 0, 90) * SlotCenterToCenter(reach, branch_w)
    blob = Pos(cx, cy) * Circle((branch_w + 2) / 2)
    b = extrude(arm_x + arm_y + blob, frame_t_outer)
    branches = b if branches is None else branches + b

# === Spigot: ONE revolved (r, z) profile ====================================
# Starts 0.5 mm inside the pad so the fuse has volume overlap, not a shared face.
profile_rz = [
    (0, z_spigot_start - 0.5),
    (R, z_spigot_start - 0.5),
    (R, z_lower_ridge_bot),                                  # spigot OD
    (lower_ridge_od / 2, z_lower_ridge_bot + lower_ridge_h), # 45 deg underside chamfer
    (lower_ridge_od / 2, z_lower_ridge_top),                 # ridge flat (1 mm)
    (R - foam_groove_d, z_foam_bot),                         # ridge top face -> groove floor
    (R - foam_groove_d, z_foam_top),                         # foam groove floor
    (R, z_foam_top + foam_groove_chamfer_h),                 # 45 deg groove-top chamfer
    (R, z_taper_start),                                      # spigot OD
    (taper_tip_od / 2, z_spigot_top),                        # lead-in taper
    (0, z_spigot_top),
]
spigot = revolve(Plane.XZ * Polygon(*profile_rz, align=None), Axis.Z)

# === External shark fins (centred on their radial line) =====================
ext_fin = extrude(
    Plane.XZ * Polygon((R - 1, z_spigot_start), (R + fin_ext_r, z_spigot_start),
                       (R - 1, z_spigot_start + fin_ext_h), align=None),
    amount=fin_ext_t / 2, both=True)
ext_fins = None
for i in range(fin_count):
    f = Rot(0, 0, i * 360 / fin_count) * ext_fin
    ext_fins = f if ext_fins is None else ext_fins + f

body = plate + branches + pad + spigot + ext_fins
bore = Pos(0, 0, -1) * Cylinder(Ri, z_spigot_top + 2, align=None)

body = body - bore

# === Internal fins (added AFTER the bore, overlap 1 mm into the wall) =======
z_full = z_spigot_top - fin_int_taper_z  # 52
int_fin = extrude(
    Plane.XZ * Polygon((Ri - fin_int_d_base, 0), (Ri + fin_wall_lap, 0),
                       (Ri + fin_wall_lap, z_spigot_top), (Ri, z_spigot_top),
                       (Ri - fin_int_d_base, z_full), align=None),
    amount=fin_int_t / 2, both=True)
for i in range(fin_count):
    body = body + Rot(0, 0, i * 360 / fin_count) * int_fin

part = body.clean()

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "output"
    export_part(part, out, "humidity-output-v2")
