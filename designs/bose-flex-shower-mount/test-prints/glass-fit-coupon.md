# Test print: glass-slot fit coupon (print BEFORE the full mount)

**Why:** the only fit that can't be verified in CAD is the clip on the real glass. Real pane
thickness varies (1/4" nominal is often 5.8–6.4 mm measured), and so does the printer's channel
accuracy. Three 15 mm slices of the exact production profile (`glass_clip.py`, same code path) settle
it in ~25 min of printing, for a few grams instead of a full part.

## Measure first
Caliper the glass at the top edge, in 3 places along the door. The default is the owner's measured
5.7 mm; for another pane, regenerate with the real value:
`.venv/bin/python designs/bose-flex-shower-mount/build123d/glass_clip_coupon.py --glass <mm>`

## Print
| | |
|---|---|
| Files | `build123d/output/glass-coupon-<c>.stl` for each `CLEARANCES` value in `glass_clip_coupon.py` (generation 2: **0.15 / 0.20 / 0.25**). The value is debossed on the outside leg's outer face, upright as printed |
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
`fit_clearance`. If the tightest is still loose, or the loosest still tight, regenerate around the edge
value by editing `CLEARANCES` (then re-derive the locked coupon test, below). If you picked in PLA and it was borderline, print that one
value in PETG and confirm, because PETG flexes more.

## Locked dimensional gate (before printing anything)
`bin/geomtest.sh bose-glass-coupon <coupon-0.20.stl> <...step>` pins the MIDDLE coupon (`COUPON_CLR` in
`python/derive_bose_tests.py`, generation 2: 0.20) at ±0.01 mm on its gap and rib faces, and its outer width at ±0.02.
It is **discriminating:** the neighbouring coupons FAIL it (5 checks each, in opposite directions), so a
wrong-clearance file can't pass as the right one. The probe offset must stay below the per-face step
between coupons (0.025 mm for 0.05 mm steps). Changing `CLEARANCES` means re-deriving this file and moving the tag.

## ⛔ Before printing ANY sliced file: machine-config acceptance
`python -I python/verify_slice.py machine <file.gcode.3mf>` must exit **0** ("ACCEPTABLE FOR A REAL
PRINTER"). It reads the config the slicer **actually used** from the G-code header (a 256×256 bed, 250 mm
height, a corexy machine) and the start sequence (G29 bed levelling, M620 AMS handling, a real bed
temperature). Reason: the first headless slices silently fell back to the CLI's **defaults**, because
the machine profile's `inherits` chain was not resolved. That gave a 200×200 bed, a 35 °C Cool-Plate bed
temperature, no bed levelling and no AMS load, and the file looked perfectly normal.

## Labels and the fit history
- **Generation 1 (0.30 / 0.40 / 0.50):** the label was debossed into the bridge, which prints on the **bed side**
  (bridge-down), so it read as "not marked" until flipped. On 5.7 mm glass the owner picked **0.30 as the
  tightest, and still a little loose**: the grip rib held at one line and the clip rocked in the free channel
  (0.15 mm/side). One rib line per leg near the tip is a pivot; the walls must take out the rock.
- **Generation 2 (0.15 / 0.20 / 0.25):** a tighter sweep, and the label moved to the **outer face of the outside
  leg** (0.4 mm deboss), clear of every glass-contact face and readable as printed. Left to right on the plate:
  0.15 / 0.20 / 0.25. All three keep the rib squeeze inside the glass guard (rib gap > glass − 0.5 mm).
