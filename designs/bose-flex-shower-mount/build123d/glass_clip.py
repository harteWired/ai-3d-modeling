"""Glass clip for a frameless shower door's top edge — shared by the full mount and the fit coupon.

A U-channel straddles the exposed top edge of the glass and slides down onto it. The profile is
drawn ONCE in 2D (across the glass x up) and extruded along the edge, so the fit-critical gap is
exact. Frame:
    X = along the glass top edge (clip centred on X=0)
    Y = across the glass; glass occupies |y| <= glass_thickness/2; +Y = INSIDE the shower
    Z = up; the glass top edge is at z = 0, glass below

Fit features (all parametric):
  * channel gap = glass_thickness + fit_clearance (nominal free gap over the glass)
  * GRIP RIBS: one rounded rib per leg near the tip, protruding `grip_rib` into the gap, so the
    rib-to-rib gap = glass + clearance - 2*grip_rib. A small NEGATIVE value there (interference)
    is taken up by the legs flexing: snug, no rattle, and no point load on the tempered glass,
    since the rib is a rounded line contact, not a corner.
  * LEAD-IN chamfers on the inner leg tips so it starts square and slides on.
  * CORNER RELIEFS at the inner top corners (45 deg notches in the walls, below the ceiling), so the
    glass's seamed edge (arris) cannot bind in a printed inner corner and stop the clip seating flat
    on the bridge, while the ceiling still prints as a clean, unsupported bridge.
"""
from __future__ import annotations

from dataclasses import dataclass

from build123d import Circle, Plane, Polygon, Pos, Rectangle, Sketch, extrude


@dataclass(frozen=True)
class GlassClipParams:
    glass_thickness: float = 5.7    # mm, MEASURED by Matt on his door (WM#5997, consistent at several spots); was the 6.35 (1/4") placeholder
    fit_clearance: float = 0.10     # mm, total free gap over the glass (both sides). FINAL, Matt's pick (WM#6050): 0.15 coupon good but a hair loose; was 0.40
    grip_rib: float = 0.25          # mm, each rib's protrusion into the gap
    rib_radius: float = 1.2         # mm
    leg_thickness: float = 3.2      # mm (8 perimeters at 0.4)
    bridge_thickness: float = 3.0   # mm, sits on the glass top edge
    leg_depth_outside: float = 20.0 # mm, how far the outside leg reaches down the glass
    leg_depth_inside: float = 20.0  # mm (the full mount extends this into the speaker backplate)
    rib_from_tip: float = 4.0       # mm, rib centre above the leg tip
    lead_in: float = 1.2            # mm, 45 deg entry chamfer on the inner leg tips
    corner_relief: float = 0.6      # mm, 45 deg notch size at the inner top corners (below the ceiling)
    top_chamfer: float = 1.0        # mm, outer top edges (also sheds water)

    @property
    def gap(self) -> float:
        return self.glass_thickness + self.fit_clearance

    @property
    def rib_gap(self) -> float:
        return self.gap - 2 * self.grip_rib

    @property
    def outer_width(self) -> float:
        return self.gap + 2 * self.leg_thickness


def clip_profile(p: GlassClipParams) -> Sketch:
    """2D profile in local (x = across the glass, y = up)."""
    h = p.gap / 2
    t = p.leg_thickness
    w = p.outer_width
    bt = p.bridge_thickness
    # body = bridge + two legs (as one polygon, with the outer top corners chamfered)
    c = p.top_chamfer
    do, di = p.leg_depth_outside, p.leg_depth_inside
    li = p.lead_in
    body = Polygon(
        (-w / 2, -do),            # outside leg, outer bottom
        (-h - li, -do),           # outside leg tip, start of the lead-in
        (-h, -do + li),           # lead-in meets the inner face
        (-h, 0),                  # inner face up to the glass top edge
        (h, 0),                   # channel ceiling (bridge underside)
        (h, -di + li),            # inside leg inner face down
        (h + li, -di),            # lead-in
        (w / 2, -di),             # inside leg, outer bottom
        (w / 2, bt - c),          # outer face up
        (w / 2 - c, bt),          # chamfer
        (-w / 2 + c, bt),
        (-w / 2, bt - c),
        align=None,
    )
    # grip ribs: rounded, protruding grip_rib into the gap, rib_from_tip above each tip
    rr = p.rib_radius
    ribs = (Pos(-h - rr + p.grip_rib, -do + p.rib_from_tip) * Circle(rr)
            + Pos(h + rr - p.grip_rib, -di + p.rib_from_tip) * Circle(rr))
    # Corner reliefs at the inner top corners: 45 deg NOTCHES cut into the walls, entirely BELOW the
    # channel ceiling (z <= 0). They clear the glass's seamed arris exactly as before, but leave the
    # ceiling's first printed layer anchored wall-to-wall, so the slicer sees a clean BRIDGE. The
    # earlier CIRCULAR reliefs were centred on z = 0; their upper halves cut voids into the ceiling
    # layers, the ceiling lost its anchors, and the slicer filled the whole glass slot with tree support
    # (measured: ~115k support segments, interface only under the ceiling) despite bridge_no_support=1.
    r = p.corner_relief
    rel = (Polygon((h, 0.0), (h + r, 0.0), (h, -r), align=None)
           + Polygon((-h, 0.0), (-h - r, 0.0), (-h, -r), align=None))
    return (body + ribs) - rel


def check_params(p: GlassClipParams) -> None:
    from b123d.common import MIN_WALL, require
    require(p.leg_thickness >= MIN_WALL, "leg thinner than MIN_WALL")
    require(p.bridge_thickness >= MIN_WALL, "bridge thinner than MIN_WALL")
    require(p.fit_clearance > 0, "fit_clearance must be > 0 (free gap over the glass)")
    require(0 < p.grip_rib < p.rib_radius, "grip_rib must be in (0, rib_radius)")
    require(p.rib_gap > p.glass_thickness - 0.5,
            f"rib gap {p.rib_gap:.2f} would squeeze the glass by >0.5 mm: crack risk on a thin pane")
    require(p.rib_from_tip > p.lead_in + p.rib_radius * 0.5, "rib overlaps the lead-in chamfer")
    require(p.leg_thickness - p.corner_relief >= MIN_WALL * 0.8, "corner relief eats the leg root")


def glass_clip(p: GlassClipParams, width: float):
    """The clip solid, extruded `width` along X and centred on X = 0."""
    check_params(p)
    return Pos(-width / 2, 0, 0) * extrude(Plane.YZ * clip_profile(p), amount=width)
