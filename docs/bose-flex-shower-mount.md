# Bose SoundLink Flex Shower Mount

Nobody put calipers on the speaker. The cradle that holds a Bose SoundLink Flex was modeled from Bose's own published dimensions, and the printed part fits it. The owner's verdict on the final print: it "printed great and works well" ([print record](../designs/bose-flex-shower-mount/test-prints/print-record.md#the-printed-part-owners-report)).

The part hangs a SoundLink Flex (2nd Gen) on the inside of a frameless glass shower door. Two U-shaped clips hook over the top edge of the glass, a backplate hangs down the inside face, and two mirrored end cradles hold the speaker by its ends. No adhesive, no hardware, nothing drilled.

<p align="center">
  <img src="images/bose-flex-shower-mount/mount-on-glass.png" width="460" alt="Isometric render of the mount hooked over a translucent glass pane, with a dark speaker-sized block resting in the two end cradles">
</p>

## What was measured, and what wasn't

| Input | Source |
|---|---|
| Speaker, 201.4 × 90.4 × 52.3 mm | **Bose's published spec** (7.93 × 3.56 × 2.06 in), converted exactly. Never measured. |
| Rear passive radiator | **Not published by Bose or any teardown.** The backplate window errs large (155 × 65 mm) so it never chokes the bass. |
| Glass thickness, 5.7 mm | **Measured** by the owner, at several spots along the door. |
| Clip fit on the glass | **Dialed in with printed coupons.** See below. |

The cradle gets 1.0 mm of clearance around the published box, and the speaker sits on the cradles' back walls 15 mm off the backplate. That gap leaves 19.4 mm of air between the rear radiator and the glass, so the bass has room to move.

The only measurement taken was the glass. Everything that touches the speaker came from a spec sheet.

## Dialing the glass fit

The speaker fit is forgiving. The glass fit isn't: too loose and the mount rocks, too tight and you're forcing plastic onto tempered glass. So the clip got its own test prints, 15 mm slices of the exact production profile, sliced with the same settings as the mount.

Each leg carries a rounded **grip rib** near its tip. The channel stays slightly free of the glass, and the ribs grip the glass along a rounded line.

| Round | Clearances | Result on the owner's glass |
|---|---|---|
| 1 | 0.30 / 0.40 / 0.50 | 0.30 was the tightest, and still loose. The rib held at one line and the clip rocked around it. |
| 2 | 0.15 / 0.20 / 0.25 | 0.15 was good but a hair loose. |
| Final | **0.10** | Channel 5.80 mm on 5.7 mm glass, ribs squeezing 0.40 mm. |

Round 1's toolpaths explained the rocking. The channel printed at 6.000 mm and narrowed only at the rib, 5.54–5.60 mm over about 1.4 mm of height. One rib line per leg, with 0.15 mm of free channel per side, is a pivot. Tightening the channel takes the rock out, and the rib profile never changed.

![Three views of the 0.20 fit coupon on a translucent glass pane: isometric, front and side, showing the U channel and its grip ribs](images/bose-flex-shower-mount/glass-coupon-0.20-views.png)

## Locked tests

The mount and the coupon each have a locked test file derived from the spec numbers by a standalone script (`python/derive_bose_tests.py`). That script never imports the model, so the tests can't drift with it. A non-author reviewer approves them, and `bin/geomtest.sh` runs them from an approved git tag.

- **Mount, 65 checks:** the glass slot faces and ribs to ±0.03 mm, the speaker cavity, the radiator window, the standoff, the crossbar, and the bumper rib. The 0.10 mount passes 65 of 65. The earlier 0.40 mount fails 8, all on the glass interface and depth.
- **Coupon, 22 checks:** probes at ±0.01 mm, tighter than the 0.025 mm per-face step between coupons. The middle coupon passes, and its neighbours fail in opposite directions.

```bash
bin/geomtest.sh bose-flex-shower-mount designs/bose-flex-shower-mount/build123d/output/bose-flex-shower-mount.stl \
  designs/bose-flex-shower-mount/build123d/output/bose-flex-shower-mount.step
```

## Printing

The mount prints upright, as installed. That makes the clips' end faces cross the open glass slot, and a slicer reads those perimeters as overhangs and fills the slot with tree support. The fix is generated geometry: `project_3mf.py` writes a slicer project with **support-blocker** volumes filling both slots, built from the same parameters as the part. Tree supports still hold up the clip leg tips.

The final slice ran in the owner's own environment: OrcaSlicer 2.3.1 with the settings from one of their known-good projects, plus 11 part-specific keys (`print-tuning.json`).

| Setting | Value |
|---|---|
| Layers | 0.16 mm |
| Walls | 5 |
| Infill | gyroid 35% |
| Supports | tree, from the build plate only, blocked inside the glass slots |
| Plate | High Temp Plate |
| Print | about 4 h 08 min, 101 g of PLA |

Acceptance is read from the toolpaths themselves (`python/verify_slice.py`):
- the machine config and plate are right;
- there is zero support inside either glass slot;
- both leg tips are supported;
- the clip legs print solid.

The slot check calibrates against the part itself. Asked about the wrong clearance, it refuses the file.

> [!NOTE]
> PLA creeps under steady load in warm, humid air. If the clip loosens over weeks, PETG or ASA is the upgrade.

![Four views of the mount: isometric, front, side and top, showing the two glass clips, the U-shaped backplate open over the rear radiator, the end cradles and the crossbar](images/bose-flex-shower-mount/mount-views.png)

## Files

| File | What it is |
|---|---|
| [`bose-flex-shower-mount-PRINT-upright.stl`](../designs/bose-flex-shower-mount/build123d/output/print/bose-flex-shower-mount-PRINT-upright.stl) | The mount, oriented for printing |
| [`bose-flex-shower-mount.step`](../designs/bose-flex-shower-mount/build123d/output/bose-flex-shower-mount.step) | Exact B-rep, for CAD |
| [`build123d/`](../designs/bose-flex-shower-mount/build123d/) | The parametric model. `glass_clip.py` holds the shared clip profile; set `glass_thickness` and `fit_clearance` for your door. |
| [`requirements.md`](../designs/bose-flex-shower-mount/requirements.md) | Every parameter and design decision |
| [`test-prints/`](../designs/bose-flex-shower-mount/test-prints/) | The coupon procedure and the full print record |
| [`CREDITS.md`](../designs/bose-flex-shower-mount/CREDITS.md) | Idea credit. No third-party geometry is used. |

> [!TIP]
> Different glass? Measure it, set `glass_thickness`, and print the coupons before the mount. Ten minutes of calipers and half an hour of coupons beats four hours of a mount that rocks.
