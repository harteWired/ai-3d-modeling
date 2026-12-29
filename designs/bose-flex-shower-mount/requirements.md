# Bose SoundLink Flex — frameless shower-glass mount (WM#5978)

One printed part. Two short glass-clip segments slide down over the exposed top edge of a frameless
glass shower door. A backplate hangs down the inside face of the glass, and two mirrored END CRADLES
hold the speaker, which **drops in from the top and lifts out**. The cradles are modelled from the
speaker's **published dimensions**, so no third-party geometry is used (see `CREDITS.md`).

## Inputs

| Item | Value | Source |
|---|---|---|
| Glass thickness | **5.7 mm, MEASURED by Matt** (WM#5997, consistent at several spots) — PARAMETRIC `glass_thickness` | was the 6.35 (1/4") placeholder |
| Speaker | **SoundLink Flex (2nd Gen)** (Matt's, confirmed): **201.4 W × 90.4 H × 52.3 D mm**, ~0.6 kg | Bose's own spec, 7.93 × 3.56 × 2.06 in, converted exactly (NOT rounded down, which would eat the fit). The original 2021 Flex is ~200 × 91 × 53. All PARAMETRIC: Matt measures his unit |
| Printer | Bambu X1C, 0.4 nozzle | repo default |
| Build plate | **Third-party PEX plate → Bambu "High Temp Plate"** (~55 °C for PLA) | WM#6016. Select the matching Bambu plate profile for a third-party plate (a PEX surface → High Temp Plate). Declaring Textured PEI tripped the X1C's plate-mismatch check, and its start G-code also adds `G29.1 Z-0.04`. ⚠ The X1C cannot auto-detect non-Bambu plates: dismiss or disable build-plate detection (disabling trades off Z offset on resume). Pass it explicitly: `project_3mf.py --bed-type "High Temp Plate"` (required, never defaulted) |

## Parametric knobs (`GlassClipParams` in `build123d/glass_clip.py`)

| Parameter | Default | Meaning |
|---|---|---|
| `glass_thickness` | **5.7** (measured) | the pane |
| `fit_clearance` | **0.10** (FINAL, Matt's pick from the coupons, WM#6050) | total FREE gap over the glass (channel = glass + clearance = 5.80 on 5.7 mm glass; rib gap 5.30, i.e. 0.40 mm squeeze). Coupon history: gen 1 0.30/0.40/0.50 (0.30 tightest, still loose, rocked on the rib), gen 2 0.15/0.20/0.25 (0.15 good but a hair loose) |
| `grip_rib` | 0.25 | each rounded rib's protrusion into the gap. Rib gap = glass + clearance − 2·rib = **6.25 → 0.10 mm interference**, taken up by the legs flexing |
| `rib_radius` | 1.2 | rounded LINE contact, never a corner on the glass |
| `leg_thickness` | 3.2 | 8 perimeters at 0.4 |
| `bridge_thickness` | 3.0 | sits on the glass top edge |
| `leg_depth_outside` / `_inside` | 20 / (extends into the speaker backplate) | grip length down the glass |
| `lead_in` | 1.2 | 45° entry chamfer so it starts square and slides on |
| `corner_relief` | 0.6 | relief at the inner top corners, so the glass's seamed arris can't stop it seating flat |

### Speaker cradle and mount knobs (`MountParams` in `build123d/bose_flex_shower_mount.py`)

| Parameter | Default | Meaning |
|---|---|---|
| `speaker_width` / `_height` / `_depth` | 201.4 / 90.4 / 52.3 | 2nd Gen per Bose's spec; measure the real speaker |
| `speaker_corner_radius` | 8 | cavity corner radius. Keep it **≤ the speaker's real radius**: larger, and the speaker rides up on the fillets; smaller just leaves a corner gap |
| `speaker_fit` | 1.0 | clearance all round (drop-in; soft silicone body) |
| `cradle_length` | 22 | how far each cradle reaches over a speaker end (the grille stays clear) |
| `cradle_height` | 40 | how far the cradle rises up the speaker (must be < its height, to lift out) |
| `end_rim` | 6 | rim around the end window (the utility loop passes through; drains) |
| `speaker_top_drop` | 10 | speaker top below the glass top edge |
| `clip_segment_width` | 25 | the two glass-clip segments (two short ones tolerate real-glass straightness). Guarded: each must sit **fully over its strap**, or its inside leg would hang over the window |
| `rear_radiator_width` / `_height` | **155 / 65** | rear passive-radiator footprint. Its size is **not published** (by Bose or any teardown), so the default errs LARGE: most of the ~201 × 90 back face. Matt to measure the back grille |
| `rear_radiator_offset_x` / `_z` | 0 / 0 | footprint offset from the back face's centre |
| `radiator_margin` | 2 | extra opening around the footprint (window = ±79.5 mm, the most the cradles allow) |
| `crossbar_depth` / `_height` | **12 / 14.5** | the U's bottom beam: ties the cradles, carries the bumper. Deep in Y because its load is the bumper reaction (horizontal) |
| `crossbar_chamfer` | 6 | 45° top-front chamfer: sheds water instead of being a soap shelf |
| `backplate_standoff` | 15 | speaker back sits this far off the plate, on the cradle back walls: **19.4 mm of air** from the radiator to the glass |
| `bumper_from_bottom` | 8 | the rounded bumper rib that rests the backplate on the glass |

Guards in code (`check_params`): walls ≥ MIN_WALL; free gap > 0; **rib gap may not squeeze the glass
by more than 0.5 mm** (crack-risk bound on a thin tempered pane); the rib can't overlap the lead-in;
the corner relief can't eat the leg root.

## Design decisions

- **Speaker on the INSIDE of the shower, facing in.** The Flex is IP67 (submersible). Inside, it
  plays straight at the listener instead of over the glass. It can be mirrored to the outside (all
  geometry is in the ±Y frame) if spray turns out to be an annoyance.
- **Rear passive radiator: keep it breathing.** The Flex is 1 driver plus 2 opposing passive radiators,
  and the smaller radiator is behind the BACK grille, which faces the glass in this orientation. A
  radiator moves air to make bass, so a plate pressed against it, or a pane a few mm away, chokes
  the low end. Two measures: (1) the backplate is **open over the radiator footprint and open to the
  top** (a U: two side straps carrying the cradles plus a deep **crossbar** carrying the bumper). That
  leaves no flat ceiling to bridge. (2) The speaker sits on the cradles' back walls,
  `backplate_standoff` (15 mm) off the plate, giving **19.4 mm of air to the glass** (it was 4.4 mm). The
  speaker's back only touches the cradles at its silicone ends. Cost: the centre of mass moves ~15 mm
  further out, so the bumper load goes from ~2 N to ~3 N, still trivial.
- **Crossbar stiffness (Matt: "reads flimsy").** It was literally true: the old bottom strip was the
  3.2 mm plate, 13.2 mm tall, spanning ~159 mm. Its load is the bumper reaction, **horizontal**, so depth
  in Y is what matters: 3.2 → **12 mm** (it fits behind the speaker, inside the standoff, below the
  radiator). The second moment of area goes 36 → 2,088 mm⁴ (~58×), and mid-span deflection under the
  3 N bumper load goes **3.5 mm → 0.06 mm** (PETG E ≈ 2 GPa).
- **Water:** the clip's top is chamfered (sheds water); the U-channel opens downward, so water that
  wicks in runs out with gravity; the speaker holder has **no cups and no closed floor**: drain slots
  under the speaker, so it never sits in standing water.
- **Tempered-glass safety:** load goes into the glass as distributed contact (the bridge on the top
  edge and rounded rib lines), never a printed corner. The interference is small (0.10 mm default)
  and taken up by leg flex. The squeeze bound is enforced in code. Use the coupon before the full
  print.
- **Load path:** about 0.6 kg with its centre of mass about **48.7 mm** into the shower from the glass
  centreline (gap half 3.375 + backplate 3.2 + standoff 15 + fit 1 + half the 52.3 mm depth). The
  weight hangs on the clip segments: the bridge bears on the glass top edge, in compression and
  distributed. The overturning moment (≈ 0.6 × 9.81 × 0.0487 ≈ 0.29 N·m) rotates the BOTTOM of
  the backplate into the glass, where the **rounded bumper rib** takes it over a ~96 mm lever:
  about **3.0 N**, as a line contact on the glass face (it was ~2 N before the radiator
  standoff). That's trivial for PETG and harmless to tempered glass. No strain analysis is needed at
  this load.
- **Print UPRIGHT, as installed.** The cradle floors are flat on the bed, walls and lips print
  vertical, and the 6.75 mm channel ceiling is a short bridge. The end windows have a **45°
  peaked top** and the radiator window is open to the top, so there are no flat ceilings. ⚠ The only overhangs are the **two outside clip legs**
  (their tips hang 85 mm above the bed): enable **tree supports**, limited to those two tips.
  (`geometry_analyze.py`'s bridge check passed the original 43 mm and 134 mm flat window ceilings,
  because it measured the plate thickness. The peaked tops are the fix, and a flat-ceiling scan
  confirms none remain.)
- **Placement on the door:** keep the clip's footprint clear of the top pivot/hinge clamp and any
  header or stop. Check the door's swing: nothing protrudes more than the 3.2 mm outside leg on the
  outside face.

## Material

- **First print: PLA** (Matt's call, WM#5991). The mount hooks over the top of the door, high above the
  spray, so it won't be soaked. A bonus: the coupons and the part are now the **same material**, so the
  coupon fit carries straight over to the real part.
- ⚠ **Watch for creep.** PLA creeps under sustained load in warm, humid air, and the grip ribs hold a
  constant small interference (0.10 mm default). Over weeks they may relax and the clip may start to
  rattle. It **cannot drop**: the weight hangs on the bridge over the glass top edge, and the bumper
  takes the tipping moment. So the failure mode is "looser", not "falls". Fix: re-print at the
  next-tighter coupon value, or switch material.
- **Upgrade: PETG (or ASA)** for steam, durability or creep resistance. ASA if the room gets real sun.

## Deliverables

- `build123d/glass_clip.py`: the shared clip profile (one code path for coupon and mount)
- `build123d/glass_clip_coupon.py`: 3 fit coupons (`CLEARANCES`, generation 2: 0.15 / 0.20 / 0.25), labelled
- `build123d/bose_flex_shower_mount.py`: the full integrated part. Every boolean cut goes through `cut()`, which **refuses a
  cut that removed nothing** (a missed tool returns the part unchanged with no error; that happened twice here)
- `build123d/speaker_proxy.py`: the nominal speaker envelope, for renders and checks only
- `geometry-tests/bose-flex-shower-mount.json`: 62 locked checks: glass slot, speaker cradle, rear-radiator opening + standoff, crossbar
- `geometry-tests/bose-glass-coupon.json`: locked fit tests (discriminating: 0.30/0.50 FAIL them)
- `test-prints/glass-fit-coupon.md`: the coupon print plan
- render(s), STEP + STL
