#!/usr/bin/env python3
"""Derive the Bose mount's LOCKED geometry tests from the design PARAMETERS, by standalone arithmetic.

Deliberately does NOT import the model: a test computed by the code under test cannot disagree with it.
Writes geometry-tests/bose-flex-shower-mount.json and geometry-tests/bose-glass-coupon.json. Those files
gate only once the owner tags them (geomtest-approved/<design>); re-running this is a TEST CHANGE and
needs that review again.

    python3 python/derive_bose_tests.py
Re-run after any parameter change (e.g. a newly measured glass), then RED the previous part, GREEN the new.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "geometry-tests"

# ---------------------------------------------------------------- PARAMETERS (the spec)
G = 5.7            # glass_thickness: measured on the owner's door; was the 6.35 placeholder
CLR = 0.10         # fit_clearance (total free gap) of the MOUNT: FINAL, picked from the fit coupons; was 0.40
COUPON_CLR = 0.20  # the coupon set's MIDDLE value (gen 2 = 0.15 / 0.20 / 0.25); the locked file pins this one
COUPON_TOL = 0.01  # fit-face probe offset: < the 0.025 mm/face step between gen-2 coupons, so neighbours FAIL
RIB = 0.25         # grip_rib protrusion per side
LEG = 3.2          # leg_thickness
BRIDGE = 3.0       # bridge_thickness
LEG_DEPTH = 20.0   # leg_depth_outside
RIB_FROM_TIP = 4.0
LEAD_IN = 1.2
W, H, D = 201.4, 90.4, 52.3                      # SoundLink Flex 2nd Gen, Bose spec 7.93 x 3.56 x 2.06 in
FIT, WALL, T_B, FLOOR = 1.0, 3.2, 3.2, 3.0
CRADLE_L, CRADLE_H, RIM, DROP, SEG = 22.0, 40.0, 6.0, 10.0, 25.0
BUMP_FROM_BOTTOM = 8.0
RW, RH, RX, RZ, RM, SO = 155.0, 65.0, 0.0, 0.0, 2.0, 15.0   # rear radiator window + standoff
CBH, CBD, CBC = 14.5, 12.0, 6.0                             # crossbar height (Z), depth (Y), chamfer

# ---------------------------------------------------------------- DERIVED
h = (G + CLR) / 2; rh = h - RIB
cav_w, cav_d, cav_h = W + 2 * FIT, D + 2 * FIT, H + 2 * FIT
X = cav_w + 2 * WALL
cav_y0 = h + T_B + SO; cav_y1 = cav_y0 + cav_d; cav_yc = cav_y0 + cav_d / 2
spk_back = cav_y0 + FIT
cav_z0 = -DROP - H - FIT; z_min = cav_z0 - FLOOR; lip_top = cav_z0 + CRADLE_H
segx = X / 2 - SEG / 2; bz = z_min + BUMP_FROM_BOTTOM; xe = cav_w / 2; xc = 95.0
cz = cav_z0 + FIT + H / 2 + RZ
whw = RW / 2 + RM; wb = cz - RH / 2 - RM
cb_top = z_min + CBH; cb_front = h + CBD
pm = h + T_B / 2
assert cav_w / 2 - CRADLE_L < xc < cav_w / 2 and cb_top <= wb and X / 2 - SEG >= whw

E = lambda v: round(v, 4)
P = lambda i, x, y, z, ins: {"id": i, "type": "point", "p": [E(x), E(y), E(z)], "inside": ins}
B = lambda i, ax, exp, tol: {"id": i, "type": "bbox", "axis": ax, "expect": E(exp), "tol": tol}


def glass_checks(x, h=h, rh=rh, t=0.03):
    zr = -LEG_DEPTH + RIB_FROM_TIP
    return [
        P("GLASS gap outside face: air", x, -(h - t), -10, False), P("GLASS gap outside face: leg", x, -(h + t), -10, True),
        P("GLASS gap inside face: air", x, h - t, -10, False),     P("GLASS gap inside face: leg", x, h + t, -10, True),
        P("GLASS rib outside: air", -x, -(rh - t), zr, False), P("GLASS rib outside: rib", -x, -(rh + t), zr, True),
        P("GLASS rib inside: air", -x, rh - t, zr, False),     P("GLASS rib inside: rib", -x, rh + t, zr, True),
        P("GLASS channel ceiling: open z=-0.1", x, 0, -0.1, False), P("GLASS bridge solid z=+0.1", x, 0, 0.1, True),
        P("GLASS inside corner NOTCH open just below the ceiling", x, h + 0.15, -0.15, False),
        P("GLASS ceiling ANCHORED over the inside notch (the bridge anchor)", x, h + 0.15, 0.15, True),
        P("GLASS outside corner NOTCH open just below the ceiling", x, -(h + 0.15), -0.15, False),
        P("GLASS ceiling ANCHORED over the outside notch", x, -(h + 0.15), 0.15, True),
    ]


def mount():
    c = [{"id": "watertight", "type": "watertight"},
         B(f"bbox.x overall = cavity {cav_w:.1f} + 2x{WALL}", "x", X, 0.05),
         B("bbox.y outside leg to front lip (incl. standoff)", "y", cav_y1 + WALL + h + LEG, 0.05),
         B("bbox.z cradle floor to bridge top", "z", BRIDGE - z_min, 0.05),
         {"id": f"prints upright: flat bottom at z={z_min:.2f}", "type": "bbox_min", "axis": "z", "expect": E(z_min), "tol": 0.02}]
    c += glass_checks(segx)
    c += [
        P("GLASS path clear between the segments (mid-door)", 0, 0, -5, False),
        P("CLIP segment fully over its strap: inside leg backed at its inner end", X / 2 - SEG + 0.3, pm, -19, True),
        P("backplate strap glass face: air (x=90, z=-50)", 90, h - 0.075, -50, False),
        P("backplate strap glass face: plate (x=90, z=-50)", 90, h + 0.075, -50, True),
        P("BUMPER reaches the glass face", 0, G / 2 + 0.075, bz, True), P("BUMPER does not cross into the glass", 0, G / 2 - 0.075, bz, False),
        P("SPEAKER end face +X: cavity air", xe - 0.075, cav_yc, cav_z0 + 3, False), P("SPEAKER end face +X: rim", xe + 0.075, cav_yc, cav_z0 + 3, True),
        P("SPEAKER end face -X: cavity air", -(xe - 0.075), cav_yc, cav_z0 + 3, False), P("SPEAKER end face -X: rim", -(xe + 0.075), cav_yc, cav_z0 + 3, True),
        P(f"STANDOFF PIN (lower): back wall solid at y={cav_y0 - 0.075:.3f} ({spk_back - G / 2:.2f} mm radiator air; fails at standoff 0)", xc, cav_y0 - 0.075, -80, True),
        P(f"STANDOFF PIN (upper): cavity open at y={cav_y0 + 0.075:.3f} (standoff not larger than designed)", xc, cav_y0 + 0.075, -80, False),
        P("SPEAKER front face: cavity air", xc, cav_y1 - 0.075, -80, False), P("SPEAKER front face: lip", xc, cav_y1 + 0.075, -80, True),
        P("SPEAKER floor: cavity air", xc, cav_yc, cav_z0 + 0.075, False), P("SPEAKER floor: solid", xc, cav_y0 + 8.4, cav_z0 - 0.075, True),
        P("cradle front-lip top: solid", xc, cav_y1 + 1.6, lip_top - 0.1, True), P("cradle front-lip top: air", xc, cav_y1 + 1.6, lip_top + 0.1, False),
        P("LIFT-OUT: open above the cradle", xc, cav_yc, -50, False),
        P("GRILLE (front) clear: no lip mid-speaker", 0, cav_y1 + 1.6, -80, False),
        P("END WINDOW open (loop + drain)", xe + WALL / 2, cav_yc, -80, False),
        P("FLOOR DRAIN open", cav_w / 2 - CRADLE_L / 2, cav_yc, z_min + FLOOR / 2, False),
    ]
    for x in (-RW / 2 + 2, 0, RW / 2 - 2):
        for z in (cz - RH / 2 + 2, cz, cz + RH / 2 - 2):
            c.append(P(f"REAR RADIATOR footprint OPEN in the backplate (x={x:+.1f}, z={z:.1f})", RX + x, pm, z, False))
    c += [
        P("radiator window edge: open just inside (+X)", RX + whw - 0.2, pm, cz, False),
        P("radiator window edge: strap just outside (+X)", RX + whw + 0.2, pm, cz, True),
        P("radiator window edge: open just inside (-X)", RX - whw + 0.2, pm, cz, False),
        P("radiator window edge: strap just outside (-X)", RX - whw - 0.2, pm, cz, True),
        P("radiator window bottom: open just above", 0, pm, wb + 0.1, False),
        P("window OPEN TO THE TOP (no bridged top bar)", 0, pm, -3, False),
        P("RADIATOR AIR PATH: backplate OPEN at the glass face behind the radiator", 0, G / 2 + 0.5, cz, False),
        P(f"CROSSBAR depth (Y): solid at y={cb_front - 0.2:.2f}", 0, cb_front - 0.2, z_min + 4, True),
        P(f"CROSSBAR depth (Y): air at y={cb_front + 0.2:.2f}", 0, cb_front + 0.2, z_min + 4, False),
        P(f"CROSSBAR height (Z): solid at z={cb_top - 0.2:.2f} (beyond the plate)", 0, h + T_B + 2, cb_top - 0.2, True),
        P(f"CROSSBAR height (Z): air at z={cb_top + 0.2:.2f} (beyond the plate)", 0, h + T_B + 2, cb_top + 0.2, False),
        P("CROSSBAR top-front 45deg chamfer present (sheds water)", 0, cb_front - 1.0, cb_top - 1.0, False),
        P("CROSSBAR below the chamfer is solid", 0, cb_front - 1.0, cb_top - CBC - 1.0, True),
        P("CROSSBAR clear of the radiator window", 0, h + T_B + 2, (cb_top + wb) / 2, False),
        {"id": "STEP exact solid agrees with STL", "type": "brep", "rel_tol": 0.005},
    ]
    prov = (f"DERIVED by python/derive_bose_tests.py from the design PARAMETERS (standalone arithmetic, NOT importing the model). "
            f"glass_thickness {G} (the owner's measured pane) + fit_clearance {CLR} -> slot half-gap {h}; grip_rib {RIB} -> rib "
            f"half-gap {rh}; corner reliefs = 45deg notches BELOW the ceiling (ceiling anchored -> a clean bridge); clip segments {SEG} at "
            f"x=+/-{segx:.2f}. Speaker Flex 2nd Gen {W} x {H} x {D} + fit {FIT} -> cavity {cav_w:.1f} x {cav_d:.1f} x {cav_h:.1f}. Rear "
            f"radiator window {RW}x{RH}+{RM}, open to the top; standoff {SO} -> {spk_back - G / 2:.2f} mm of radiator air. Crossbar {CBD} (Y) x "
            f"{CBH} (Z), {CBC} chamfer. Fit faces +/-0.03 (glass), +/-0.075 (speaker). Pre-approval change history: git log.")
    return {"design": "bose-flex-shower-mount", "provenance": prov, "checks": c}


def coupon():
    h = (G + COUPON_CLR) / 2; rh = h - RIB          # the COUPON's own slot, not the mount's
    c = [{"id": "watertight", "type": "watertight"},
         B("bbox.x coupon length", "x", 15.0, 0.05),
         B(f"bbox.y outer width = {2 * h:.2f} + 2x{LEG}", "y", 2 * h + 2 * LEG, 0.02),
         B("bbox.z = 20 leg + 3 bridge", "z", LEG_DEPTH + BRIDGE, 0.05)]
    c += glass_checks(0, h, rh, COUPON_TOL)
    c += [P("LEAD-IN outside: air", 0, -(h + LEAD_IN / 2), -LEG_DEPTH + 0.4, False),
          P("LEAD-IN inside: air", 0, h + LEAD_IN / 2, -LEG_DEPTH + 0.4, False),
          P("leg solid above the lead-in", 0, -(h + LEG / 2 + 0.3), -15, True),
          {"id": "STEP exact solid agrees with STL", "type": "brep", "rel_tol": 0.005}]
    prov = (f"DERIVED by python/derive_bose_tests.py: the {COUPON_CLR:.2f} coupon (generation 2: 0.15 / 0.20 / 0.25) at glass_thickness "
            f"{G} (the owner's measured pane): gap {2 * h:.2f} (half {h:.3f}), rib gap {2 * rh:.2f}; fit faces +/-{COUPON_TOL}, tighter than "
            f"the 0.025 mm/face step between gen-2 coupons, so the 0.15 and 0.25 coupons must FAIL this file. The label moved to "
            f"the outside leg's outer face (0.4 mm deboss, clear of every probe).")
    return {"design": "bose-glass-coupon", "provenance": prov, "checks": c}


if __name__ == "__main__":
    for name, d in (("bose-flex-shower-mount.json", mount()), ("bose-glass-coupon.json", coupon())):
        (OUT / name).write_text(json.dumps(d, indent=2) + "\n")
        print(f"wrote {name}: {len(d['checks'])} checks")
    print(f"glass {G}: slot half-gap {h}, rib half-gap {rh}, mount y-extent {cav_y1 + WALL + h + LEG:.3f}")
