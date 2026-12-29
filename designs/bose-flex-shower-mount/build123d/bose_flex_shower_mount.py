"""Bose SoundLink Flex — frameless shower-glass mount. One printed part.

Two short GLASS-CLIP segments hook over the door's top edge (shared profile: glass_clip.py). A
BACKPLATE hangs down the inside face of the glass, and two mirrored END CRADLES on it hold the
speaker by its ends. The speaker DROPS IN FROM THE TOP and lifts out: in a wet shower, gravity in an
open-top cradle beats any slide fit. Designed from the speaker's published dimensions (all
parametric); it uses no geometry from any third-party file.

Frame (same as glass_clip.py): X along the glass top edge (centred), Y across the glass (+Y = inside
the shower), Z up, glass top edge at z = 0.

Design notes:
  * Speaker upright, grille facing +Y (into the shower). Its BACK carries a passive radiator
    (the Flex is 1 driver + 2 opposing passive radiators; the smaller one is on the back), which
    must move air: the backplate is OPEN over it (a U, open to the top) and the speaker sits on the
    cradles' back walls, `backplate_standoff` off the plate, leaving ~19 mm of air to the glass by
    default (it was 4.4 mm against a solid plate).
  * End cradles grip only the ENDS (front lips `cradle_length` long), so the grille is unobstructed.
  * Cavity corner radius defaults SMALL: if the cavity rounding exceeded the speaker's real corner
    radius the speaker would ride up on the fillets; a smaller one just leaves a corner gap.
  * End walls are RIMS around a window, so the Flex's utility loop passes through wherever it sits
    and water drains. The floors have drain slots. Nothing holds standing water.
  * The speaker's weight sits on +Y, so the part tends to rotate its bottom INTO the glass. A rounded
    BUMPER RIB low on the backplate makes that a defined soft line contact over a long lever.
  * Print UPRIGHT as installed: cradle floors flat on the bed, walls and lips vertical, the 6.75 mm
    channel ceiling bridges. Only the short outside legs of the clip need (tree) support.
"""
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))   # repo root (b123d)
sys.path.insert(0, str(Path(__file__).resolve().parent))      # glass_clip

from build123d import Box, Cylinder, Plane, Polygon, Pos, RectangleRounded, Rot, extrude
from b123d.common import MIN_FLOOR_CEIL, MIN_WALL, export_part, require
from glass_clip import GlassClipParams, glass_clip


@dataclass(frozen=True)
class MountParams:
    clip: GlassClipParams = field(default_factory=GlassClipParams)
    # --- speaker: SoundLink Flex (2nd Gen), the owner's unit. Bose's own spec: 7.93 x 3.56 x 2.06 in
    #     = 201.4 x 90.4 x 52.3 mm (exact conversions; NOT rounded down, which would eat the fit).
    #     The original 2021 Flex is ~200 x 91 x 53. All parametric: measure your unit if it differs. ---
    speaker_width: float = 201.4         # X, end to end
    speaker_height: float = 90.4         # Z
    speaker_depth: float = 52.3          # Y, back to grille
    speaker_corner_radius: float = 8.0   # cavity corner radius: keep <= the speaker's real radius
    speaker_fit: float = 1.0             # mm clearance all round (drop-in; soft silicone body)
    # --- cradles ---
    wall: float = 3.2                    # cradle walls / lips / end rims
    floor: float = 3.0                   # cradle floor under the speaker
    cradle_length: float = 22.0          # how far each cradle reaches over the speaker's end (X)
    cradle_height: float = 40.0          # how far the cradle rises up the speaker (Z), from its bottom
    end_rim: float = 6.0                 # end-wall rim width around the loop/drain window
    drain_width: float = 6.0             # floor drain slot (Y)
    # --- placement ---
    speaker_top_drop: float = 10.0       # speaker top this far below the glass top edge
    clip_segment_width: float = 25.0     # each of the two glass-clip segments (X); must sit fully over its strap
    backplate_thickness: float = 3.2
    bumper_from_bottom: float = 8.0      # bumper rib centre above the backplate bottom
    # --- REAR PASSIVE RADIATOR (the Flex's back grille: 1 driver + 2 opposing passive radiators,
    #     the smaller one on the BACK). It must move air, so the backplate is OPEN over it and the
    #     speaker stands off the glass. Footprint relative to the centre of the speaker's back face;
    #     defaults are a generous central opening (measure the grille extent to tighten it). ---
    rear_radiator_width: float = 155.0   # X — size is NOT published (Bose; no teardown gives mm): err LARGE
    rear_radiator_height: float = 65.0   # Z   (the grille covers most of the ~201 x 90 back face)
    rear_radiator_offset_x: float = 0.0
    rear_radiator_offset_z: float = 0.0
    radiator_margin: float = 2.0         # extra opening around the footprint
    backplate_standoff: float = 15.0     # speaker back sits this far off the backplate (cradle back walls)
    # --- CROSSBAR (bottom beam of the U): ties the cradles, carries the bumper. Its load is the bumper
    #     reaction, HORIZONTAL (-Y), so DEPTH IN Y is what stiffens it: 12 x 14.5 is ~58x stiffer than
    #     the old 3.2 x 13.2 plate strip (mid-span deflection under 3 N: ~3.5 mm -> ~0.06 mm). ---
    crossbar_height: float = 14.5        # Z, from the part bottom (must stay below the radiator window)
    crossbar_depth: float = 12.0         # Y, from the plate's glass face toward the speaker (< plate + standoff)
    crossbar_chamfer: float = 6.0        # 45 deg top-front chamfer: sheds water, no flat soap shelf

    # derived
    @property
    def cav_w(self): return self.speaker_width + 2 * self.speaker_fit
    @property
    def cav_d(self): return self.speaker_depth + 2 * self.speaker_fit
    @property
    def cav_h(self): return self.speaker_height + 2 * self.speaker_fit
    @property
    def overall_x(self): return self.cav_w + 2 * self.wall
    @property
    def back_y(self):                    # glass-facing face of the backplate (= the clip's inner face)
        return self.clip.gap / 2
    @property
    def cav_y0(self): return self.back_y + self.backplate_thickness + self.backplate_standoff
    @property
    def speaker_back_y(self): return self.cav_y0 + self.speaker_fit
    @property
    def radiator_air_gap(self):
        """Air between the rear radiator and the glass face, through the backplate window."""
        return self.speaker_back_y - self.clip.glass_thickness / 2
    @property
    def speaker_center_z(self): return self.cav_z0 + self.speaker_fit + self.speaker_height / 2
    @property
    def window_half_w(self): return self.rear_radiator_width / 2 + self.radiator_margin
    @property
    def window_bottom_z(self):
        return self.speaker_center_z + self.rear_radiator_offset_z - self.rear_radiator_height / 2 - self.radiator_margin
    @property
    def cav_z0(self): return -self.speaker_top_drop - self.speaker_height - self.speaker_fit
    @property
    def z_min(self): return self.cav_z0 - self.floor


def peaked(width: float, height: float):
    """2D window with a 45 deg PEAKED top: prints without support. A flat-topped window in an upright
    plate is a horizontal ceiling bridging its full width (measured: 43 mm and 134 mm here, and
    geometry_analyze's bridge check passed both, because it measured the plate thickness instead).
    Local frame: x = across, y = up, base at y = 0."""
    require(height >= width / 2 + 0.5, f"window {width:.1f} wide needs >= {width / 2 + 0.5:.1f} height for a 45 deg peak")
    return Polygon((-width / 2, 0), (width / 2, 0), (width / 2, height - width / 2), (0, height),
                   (-width / 2, height - width / 2), align=None)


def cut(a, b, min_removed: float, what: str):
    """a - b, REQUIRING that it removed at least `min_removed` mm^3. A boolean cut whose tool misses
    the part returns the part unchanged with NO error. That happened twice in this design: a 2D
    Pos(x,0,z) put the backplate slots out of plane, and a clockwise-wound wedge extruded -X, away
    from the part. Both passed every check until a render or a probe noticed. This makes a no-op
    cut fail the build."""
    out = a - b
    removed = a.volume - out.volume
    require(removed >= min_removed,
            f"cut '{what}' removed {removed:.1f} mm^3 (< {min_removed:.1f} expected): the tool missed the part")
    return out


def check(p: MountParams) -> None:
    require(p.wall >= MIN_WALL and p.backplate_thickness >= MIN_WALL, "walls < MIN_WALL")
    require(p.floor >= MIN_FLOOR_CEIL, "floor < MIN_FLOOR_CEIL")
    require(p.speaker_corner_radius * 2 < min(p.cav_d, p.cav_h), "speaker corner radius too large")
    require(p.cradle_height < p.speaker_height, "cradle taller than the speaker: it could not be lifted out")
    require(p.cradle_height > p.speaker_corner_radius + 5, "cradle too shallow to retain the speaker")
    require(p.end_rim * 2 < min(p.cav_d, p.cradle_height), "end window would vanish")
    require(p.drain_width < p.cav_d - 2 * p.speaker_corner_radius, "drain slot wider than the flat floor")
    require(abs(p.rear_radiator_offset_x) + p.rear_radiator_width / 2 <= p.speaker_width / 2, "radiator footprint off the back face (X)")
    require(abs(p.rear_radiator_offset_z) + p.rear_radiator_height / 2 <= p.speaker_height / 2, "radiator footprint off the back face (Z)")
    require(abs(p.rear_radiator_offset_x) + p.window_half_w <= p.cav_w / 2 - p.cradle_length,
            "radiator window would cut under the cradles: shorten cradle_length or the window")
    require(p.backplate_standoff >= 0, "negative standoff")
    require(p.overall_x / 2 - p.clip_segment_width >= abs(p.rear_radiator_offset_x) + p.window_half_w,
            "a clip segment overhangs the radiator window: its inside leg would hang unsupported "
            "(measured: a 30 mm segment over a +/-79.5 window left ~4.6 mm of leg in the air)")
    require(p.z_min + p.crossbar_height <= p.window_bottom_z,
            f"crossbar top {p.z_min + p.crossbar_height:.2f} would intrude the radiator window (bottom {p.window_bottom_z:.2f})")
    require(p.crossbar_height >= 8, "crossbar shallower than 8 mm")
    require(p.bumper_from_bottom + p.clip.rib_radius + 1 <= p.crossbar_height, "bumper rib not on the crossbar")
    require(p.backplate_thickness <= p.crossbar_depth < p.backplate_thickness + p.backplate_standoff,
            "crossbar must be at least plate-thick and stay behind the speaker (inside the standoff)")
    require(0 <= p.crossbar_chamfer < min(p.crossbar_depth - p.backplate_thickness + 0.001, p.crossbar_height - 2),
            "crossbar chamfer larger than the beam")
    require(p.clip_segment_width <= p.cradle_length + p.wall + 20, "clip segment far wider than the cradle below it")
    require(p.speaker_top_drop >= 0, "speaker would sit above the glass top edge")


def build(p: MountParams):
    check(p)
    c = p.clip
    t_b = p.backplate_thickness
    # ---- backplate: hangs down the inside face of the glass ----
    # Its top stops just BELOW the clip's inner-corner relief, so it never refills it. (Re-cutting the
    # relief after the union put a cylinder coincident with the clip's own relief face: OCCT returned an
    # INVALID solid whose volume ROSE on a subtraction.) The clip segments supply the inside leg above.
    bp_top = -(c.corner_relief + 0.2)
    bp_h = bp_top - p.z_min
    backplate = Pos(0, p.back_y + t_b / 2, p.z_min + bp_h / 2) * Box(p.overall_x, t_b, bp_h)
    # REAR-RADIATOR WINDOW: open over the radiator footprint (+margin) and OPEN TO THE TOP, so the
    # backplate becomes a U: two side straps (under the clip segments, carrying the cradles) and a
    # bottom beam (carrying the bumper). No top bar means no ceiling to bridge (a closed window here
    # would be a ~150 mm flat ceiling: the exact unprintable span already removed once).
    # It replaces the old backplate drain slots, which all fell inside it.
    wz0 = p.window_bottom_z
    win = Pos(p.rear_radiator_offset_x, p.back_y + t_b / 2, wz0 + 100) * Box(2 * p.window_half_w, t_b + 2, 200)
    win_expected = 2 * p.window_half_w * t_b * (bp_top - wz0) * 0.95
    backplate = cut(backplate, win, win_expected, "rear-radiator window")
    # CROSSBAR: deep in Y (behind the speaker, below the radiator), top-front edge chamfered 45 deg
    cb = Pos(0, p.back_y + p.crossbar_depth / 2, p.z_min + p.crossbar_height / 2) * Box(
        p.overall_x, p.crossbar_depth, p.crossbar_height)
    yf, zt, k = p.back_y + p.crossbar_depth, p.z_min + p.crossbar_height, p.crossbar_chamfer
    # both=True: orientation-agnostic. (This polygon winds CLOCKWISE in the plane, so a one-sided
    # extrude went -X, away from the part, and the chamfer silently did not exist.)
    wedge = extrude(Plane.YZ * Polygon((yf - k, zt + 0.01), (yf + 0.01, zt + 0.01), (yf + 0.01, zt - k), align=None),
                    p.overall_x / 2 + 1, both=True)
    if k > 0:   # zero chamfer means NO cut (not a refused cut)
        cb = cut(cb, wedge, 0.5 * k * k * p.overall_x * 0.95, "crossbar chamfer")
    backplate = backplate + cb
    # bumper rib (rounded, glass side, full width): defined soft contact that takes the moment
    bz = p.z_min + p.bumper_from_bottom
    # Its surface stands fit_clearance/2 proud of the plate's glass face, i.e. nominally just
    # touching the glass (the plate face itself sits fit_clearance/2 off it). The rest overlaps the plate.
    bump = c.fit_clearance / 2
    bumper = Pos(0, p.back_y - bump + c.rib_radius, bz) * Rot(0, 90, 0) * Cylinder(c.rib_radius, p.overall_x)

    # ---- end cradles ----
    cav_yc = p.cav_y0 + p.cav_d / 2
    cradles = None
    for sx in (-1, 1):
        x_end_out = sx * (p.cav_w / 2 + p.wall)
        x_in = sx * (p.cav_w / 2 - p.cradle_length)
        L = abs(x_end_out - x_in)
        xc = (x_end_out + x_in) / 2
        z_top = p.cav_z0 + p.cradle_height
        blk_h = z_top - p.z_min
        outer = Pos(xc, (p.back_y + p.cav_y0 + p.cav_d + p.wall) / 2, p.z_min + blk_h / 2) * Box(
            L, p.cav_y0 + p.cav_d + p.wall - p.back_y, blk_h)
        cradles = outer if cradles is None else cradles + outer
    # speaker cavity (rounded rect in YZ, open to the top), full speaker length
    cav = Pos(0, cav_yc, 0) * Rot(0, 90, 0) * extrude(
        Plane.XY * RectangleRounded(p.cav_h, p.cav_d, p.speaker_corner_radius), p.cav_w / 2, both=True)
    # Rot(0,90,0) maps sketch X -> -Z, sketch Y -> Y, normal -> X: RectangleRounded(height, depth)
    # lands as (Z = height, Y = depth), extruded both ways along X, centred on X = 0.
    cav = Pos(0, 0, p.cav_z0 + p.cav_h / 2) * cav
    # open top: above mid-height the cavity is a straight box up and out (the cradle stops well below)
    above = Pos(0, cav_yc, p.cav_z0 + p.cav_h / 2 + 200) * Box(p.cav_w, p.cav_d, 400)
    cavity = cav + above
    # end windows (utility-loop pass-through + drain): rim of end_rim all round, 45 deg PEAKED top
    ew = None
    for sx in (-1, 1):
        x = sx * (p.cav_w / 2 + p.wall / 2)
        win2d = Pos(cav_yc, p.cav_z0 + p.end_rim) * peaked(p.cav_d - 2 * p.end_rim, p.cradle_height - 2 * p.end_rim)
        w = Pos(x, 0, 0) * extrude(Plane.YZ * win2d, p.wall + 2, both=True)
        ew = w if ew is None else ew + w
    # floor drain slots
    drains = None
    for sx in (-1, 1):
        x = sx * (p.cav_w / 2 - p.cradle_length / 2)
        d = Pos(x, cav_yc, p.z_min + p.floor / 2) * Box(p.cradle_length - 6, p.drain_width, p.floor + 2)
        drains = d if drains is None else drains + d
    cradles = cut(cradles, cavity, 1000.0, "speaker cavity")
    cradles = cut(cradles, ew, 2 * 0.5 * p.wall * (p.cav_d - 2 * p.end_rim) * (p.cradle_height - 2 * p.end_rim), "end windows")
    cradles = cut(cradles, drains, 2 * 0.9 * (p.cradle_length - 6) * p.drain_width * p.floor, "floor drains")

    # ---- glass clip segments above each cradle ----
    clip_p = replace(c, leg_depth_inside=c.leg_depth_outside)
    clips = None
    for sx in (-1, 1):
        x = sx * (p.overall_x / 2 - p.clip_segment_width / 2)
        seg = Pos(x, 0, 0) * glass_clip(clip_p, p.clip_segment_width)
        clips = seg if clips is None else clips + seg

    part = backplate + bumper + cradles + clips
    return part.clean()


if __name__ == "__main__":
    p = MountParams()
    part = build(p)
    out = Path(__file__).resolve().parent / "output"
    export_part(part, out, "bose-flex-shower-mount")
    print(f"overall X {p.overall_x:.2f}  cavity {p.cav_w:.1f} x {p.cav_d:.1f} x {p.cav_h:.1f}  z_min {p.z_min:.2f}")
