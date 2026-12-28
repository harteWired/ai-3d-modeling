# Test print: glass-slot fit coupon (print BEFORE the full mount)

**Why:** the only fit that can't be verified in CAD is the clip on the real glass. Real pane
thickness varies (1/4" nominal is often 5.8–6.4 mm measured), and so does the printer's channel
accuracy. Three 15 mm slices of the exact production profile (`glass_clip.py`, same code path) settle
it in ~25 min of printing, for a few grams instead of a full part.

## Measure first
Caliper the glass at the top edge, in 3 places along the door. If it isn't 6.35 ± 0.05, regenerate
with the real value:
`.venv/bin/python designs/bose-flex-shower-mount/build123d/glass_clip_coupon.py --glass <mm>`

## Print
| | |
|---|---|
| Files | `build123d/output/glass-coupon-0.30.stl`, `-0.40.stl`, `-0.50.stl` (the value is debossed on top) |
| Orientation | **bridge DOWN on the bed** (U opening upward), so the channel walls print as clean vertical perimeters and the gap is set by XY accuracy, not by layer stair-stepping |
| Material | PETG ideally (that's what the real part is). PLA is fine for a first pass, but it's stiffer (see Read) |
| Settings | 0.20 mm layers, 4+ walls, 40% infill, no supports needed (only the 45° lead-ins overhang) |

## Test, on the real door
For each coupon, slide it straight down over the top edge, at the spot where the mount will live.
| Result | Means |
|---|---|
| Won't start, or needs a tool or tapping | too tight: **never force it onto tempered glass** |
| Goes on with firm hand pressure, no rattle when tapped, pulls off by hand | ✅ **pick this one** |
| Slides freely, rattles, or tilts | too loose |

**Read:** take the tightest coupon that still installs and removes by hand. Its label is your
`fit_clearance`. If 0.30 is still loose, or 0.50 still tight, regenerate around the edge value
(e.g. `CLEARANCES = (0.20, 0.25, 0.30)`). If you picked in PLA and it was borderline, print that one
value in PETG and confirm, because PETG flexes more.

## Locked dimensional gate (before printing anything)
`.venv/bin/python -I python/geomtest.py geometry-tests/bose-glass-coupon.json --stl <coupon-0.40.stl> --step <...step>`
pins the 0.40 coupon's gap faces and rib faces at ±0.03 mm. It is **discriminating:** the 0.30 and
0.50 coupons FAIL it (5 checks each), so a wrong-clearance file can't pass as the right one.

## ⛔ Before printing ANY sliced file: machine-config acceptance
`python -I python/verify_slice.py machine <file.gcode.3mf>` must exit **0** ("ACCEPTABLE FOR A REAL
PRINTER"). It reads the config the slicer **actually used** from the G-code header (a 256×256 bed, 250 mm
height, a corexy machine) and the start sequence (G29 bed levelling, M620 AMS handling, a real bed
temperature). Reason: the first headless slices silently fell back to the CLI's **defaults**, because
the machine profile's `inherits` chain was not resolved. That gave a 200×200 bed, a 35 °C Cool-Plate bed
temperature, no bed levelling and no AMS load, and the file looked perfectly normal.

## ⚠ Reading the labels: FLIP THE COUPON (known defect, fix in the next generation)
Each coupon's clearance (0.30 / 0.40 / 0.50) is debossed 0.6 mm into the bridge. The coupon prints
**bridge-down**, so the label is on the **bed-side face**, hidden from a top view. On the first real print
it was read as "not marked". **Flip the coupon over to read it.** On the plate they print left to right as
0.30 / 0.40 / 0.50.
Next generation: put the mark on a face that is visible as printed and clear of the glass-contact faces
(the outer face of the outside leg, or the top of a leg), and add a notch count (1/2/3) so it reads on
same-colour PLA by touch or at a glance. That is a geometry change, so the locked coupon tests must be
re-derived, re-reviewed and re-tagged.
