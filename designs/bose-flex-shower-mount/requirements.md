# Bose SoundLink Flex — frameless shower-glass mount (WM#5978)

One printed part. A glass clip slides down over the exposed top edge of a frameless glass shower
door, and a speaker holder hangs off it. The holder reuses the speaker grip from
**"Bose Soundlink Flex Bracket" by nwei** on Printables (model 565426, **CC BY-NC**, see
`ATTRIBUTION.md`). The grip is integrated, not reinvented.

## Inputs

| Item | Value | Source |
|---|---|---|
| Glass thickness | **6.35 mm (1/4") — PARAMETRIC** `glass_thickness` | Matt (default; he measures the real pane) |
| Speaker envelope | 201 W × 91 H × 53 D mm, 0.54–0.60 kg | Bose spec + retailer listings (they differ by ±1 mm and ~60 g; envelope rounded UP) |
| Speaker grip | slide-in mirrored L/R end brackets | Printables 565426 (geometry from the STLs) |
| Printer | Bambu X1C, 0.4 nozzle | repo default |

## Parametric knobs (`GlassClipParams` in `build123d/glass_clip.py`)

| Parameter | Default | Meaning |
|---|---|---|
| `glass_thickness` | 6.35 | the pane |
| `fit_clearance` | 0.40 | total FREE gap over the glass (channel = glass + clearance) |
| `grip_rib` | 0.25 | each rounded rib's protrusion into the gap. Rib gap = glass + clearance − 2·rib = **6.25 → 0.10 mm interference**, taken up by the legs flexing |
| `rib_radius` | 1.2 | rounded LINE contact, never a corner on the glass |
| `leg_thickness` | 3.2 | 8 perimeters at 0.4 |
| `bridge_thickness` | 3.0 | sits on the glass top edge |
| `leg_depth_outside` / `_inside` | 20 / (extends into the speaker backplate) | grip length down the glass |
| `lead_in` | 1.2 | 45° entry chamfer so it starts square and slides on |
| `corner_relief` | 0.6 | relief at the inner top corners, so the glass's seamed arris can't stop it seating flat |

Guards in code (`check_params`): walls ≥ MIN_WALL; free gap > 0; **rib gap may not squeeze the glass
by more than 0.5 mm** (crack-risk bound on a thin tempered pane); the rib can't overlap the lead-in;
the corner relief can't eat the leg root.

## Design decisions

- **Speaker on the INSIDE of the shower, facing in.** The Flex is IP67 (submersible). Inside, it
  plays straight at the listener instead of over the glass. It can be mirrored to the outside (all
  geometry is in the ±Y frame) if spray turns out to be an annoyance.
- **Water:** the clip's top is chamfered (sheds water); the U-channel opens downward, so water that
  wicks in runs out with gravity; the speaker holder has **no cups and no closed floor**: drain slots
  under the speaker, so it never sits in standing water.
- **Tempered-glass safety:** load goes into the glass as distributed contact (the bridge on the top
  edge and rounded rib lines), never a printed corner. The interference is small (0.10 mm default)
  and taken up by leg flex. The squeeze bound is enforced in code. Use the coupon before the full
  print.
- **Load:** about 0.6 kg hanging about 30 mm off the glass plane. The moment is resisted by the
  ~20 mm leg couple, giving roughly 0.6·9.81·30/20 ≈ 9 N at a leg tip. That's trivial for PETG at a
  3.2 mm leg. (No strain analysis is needed at this load; it can be added if the speaker sits further
  out.)
- **Placement on the door:** keep the clip's footprint clear of the top pivot/hinge clamp and any
  header or stop. Check the door's swing: nothing protrudes more than the 3.2 mm outside leg on the
  outside face.

## Material

- **Real part: PETG (or ASA).** Wet, warm, soapy and UV-adjacent: PETG tolerates humidity and
  hot-water splash and is less brittle than PLA in a sprung clip. ASA if the bathroom gets real sun.
- **PLA only for the fit coupon.** PLA is stiffer, so a coupon that's snug in PLA will be slightly
  easier in PETG. Re-check one PETG coupon before the full print if the PLA pick was borderline
  (see the test-print plan).

## Deliverables

- `build123d/glass_clip.py`: the shared clip profile (one code path for coupon and mount)
- `build123d/glass_clip_coupon.py`: 3 fit coupons (0.30 / 0.40 / 0.50), labelled
- `build123d/bose_flex_shower_mount.py`: the full integrated part (**pending the bracket STLs**)
- `geometry-tests/bose-glass-coupon.json`: locked fit tests (discriminating: 0.30/0.50 FAIL them)
- `test-prints/glass-fit-coupon.md`: the coupon print plan
- render(s), STEP + STL
