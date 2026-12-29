"""verify_slice — verify a sliced Bambu .gcode.3mf from its TOOLPATHS (arc-aware) and its RESOLVED config,
not from the slicer's report.

  python -I python/verify_slice.py machine <file.gcode.3mf> [--expect-plate "Textured PEI Plate"]   # ACCEPTANCE before any real print
  python -I python/verify_slice.py layers  <file>   # layer heights by band + key settings actually used
  python -I python/verify_slice.py coupons <file>   # glass-coupon leg gaps from the toolpaths
  python -I python/verify_slice.py mount   <file>   # where support actually landed
  python -I python/verify_slice.py legs    <file>   # clip legs printed solid
  python -I python/verify_slice.py slot    <file> [--glass 5.7 --clearance 0.10]   # BOSE: slots support-free + leg tips supported
"""
import sys, re, zipfile, math
import numpy as np
from scipy import ndimage

def layers(g):
    parts = re.split(r'^; CHANGE_LAYER', g, flags=re.M)
    return parts, [float(re.findall(r'^; Z_HEIGHT: ([0-9.]+)', p, re.M)[0]) for p in parts[1:]]

def segs_by_feature(chunk, step=0.1):
    """All extrusion segments, arcs interpolated, tagged by feature (incl. Support)."""
    out = []; x = y = None; feat = None; w = 0.42
    for l in chunk.splitlines():
        m = re.match(r'^; FEATURE: (.*)', l)
        if m: feat = m.group(1).strip(); continue
        mw = re.match(r'^; LINE_WIDTH: ([0-9.]+)', l)
        if mw: w = float(mw.group(1)); continue
        cmd = l.split(' ', 1)[0]
        if cmd not in ('G0', 'G1', 'G2', 'G3'): continue
        get = lambda k: (lambda mm: float(mm.group(1)) if mm else None)(re.search(rf' {k}(-?[0-9.]+)', l))
        nx, ny = get('X'), get('Y'); nx = x if nx is None else nx; ny = y if ny is None else ny
        if x is not None and re.search(r' E[0-9.]', l):
            if cmd in ('G2', 'G3'):
                cx, cy = x + (get('I') or 0), y + (get('J') or 0); r = math.hypot(x - cx, y - cy)
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                if cmd == 'G3' and a1 <= a0: a1 += 2 * math.pi
                if cmd == 'G2' and a1 >= a0: a1 -= 2 * math.pi
                n = max(2, int(abs(a1 - a0) * r / step) + 1); ang = np.linspace(a0, a1, n)
                px, py = cx + r * np.cos(ang), cy + r * np.sin(ang)
                out += [(feat, px[i], py[i], px[i + 1], py[i + 1], w) for i in range(n - 1)]
            else:
                out.append((feat, x, y, nx, ny, w))
        x, y = nx, ny
    return out

def raster(segs, res=0.02):
    from PIL import Image, ImageDraw
    P = np.array([[s[1], s[2], s[3], s[4]] for s in segs]); lo = P.reshape(-1, 2).min(0) - 2; hi = P.reshape(-1, 2).max(0) + 2
    W, H = ((hi - lo) / res).astype(int) + 1; img = Image.new('L', (W, H), 0); d = ImageDraw.Draw(img)
    for _, x0, y0, x1, y1, w in segs:
        wp = max(1, int(round(w / res))); d.line([((x0 - lo[0]) / res, (hi[1] - y0) / res), ((x1 - lo[0]) / res, (hi[1] - y1) / res)], fill=255, width=wp)
    return np.array(img) > 0, lo, hi, res

def coupons(path):
    z = zipfile.ZipFile(path); g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace'); parts, zs = layers(g)
    k = int(np.argmin([abs(v - 13.0) for v in zs])) + 1
    segs = [s for s in segs_by_feature(parts[k]) if s[0] not in ('Skirt', 'Support')]
    mask, lo, hi, res = raster(segs)
    lab, n = ndimage.label(mask)
    objs = ndimage.find_objects(lab)
    legs = sorted([(sl, (lab[sl] == i + 1).sum()) for i, sl in enumerate(objs)], key=lambda t: -t[1])[:6]
    # Pair legs by GEOMETRY, not proximity: --arrange may rotate a coupon 90 deg and packs coupons ~2 mm
    # apart, so a nearest-neighbour pairing matches legs ACROSS coupons (measured: a "1.98 mm gap" that
    # was the arrangement spacing). Same orientation + overlap along the long axis + facing edges 4..10 mm.
    boxes = []
    for sl, _ in legs:
        x0, x1 = lo[0] + sl[1].start * res, lo[0] + sl[1].stop * res
        y1, y0 = hi[1] - sl[0].start * res, hi[1] - sl[0].stop * res
        boxes.append((x0, x1, y0, y1, 'x' if (x1 - x0) > (y1 - y0) else 'y'))
    used = set(); rows = []
    for i, a in enumerate(boxes):
        for j, b in enumerate(boxes):
            if j <= i or i in used or j in used or a[4] != b[4]: continue
            if a[4] == 'x':   # legs run along X; gap is along Y
                ov = min(a[1], b[1]) - max(a[0], b[0]); lo_b, hi_b = sorted((a, b), key=lambda t: t[2]); gap = hi_b[2] - lo_b[3]
            else:
                ov = min(a[3], b[3]) - max(a[2], b[2]); lo_b, hi_b = sorted((a, b), key=lambda t: t[0]); gap = hi_b[0] - lo_b[1]
            if ov > 10 and 4.0 <= gap <= 10.0:
                used |= {i, j}; rows.append((gap, a[4], (a[0] + b[0]) / 2, (a[2] + b[2]) / 2))
    for gap, ax, x, y in sorted(rows):
        print(f"   coupon (legs along {ax}) near ({x:6.1f},{y:6.1f}): gap between legs (extrusion edge to edge) = {gap:.3f} mm")
    print(f"   paired {len(rows)} coupons from {len(legs)} leg regions")

def mount(path):
    z = zipfile.ZipFile(path); g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace'); parts, zs = layers(g)
    sup_layers = []; sup = []
    for k in range(1, len(parts)):
        s = [t for t in segs_by_feature(parts[k]) if t[0] and 'upport' in t[0]]
        if s: sup_layers.append(zs[k - 1]); sup += s
    print(f"mount: {len(zs)} layers, top z {zs[-1]}; support on {len(sup_layers)} layers, z {min(sup_layers) if sup_layers else None}..{max(sup_layers) if sup_layers else None}")
    if not sup: print("   NO SUPPORT EXTRUSION AT ALL"); return
    mask, lo, hi, res = raster(sup, res=0.1)
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=10))     # merge a tree's branches into one island
    print(f"   support islands (XY, all layers merged): {n}")
    for i, sl in enumerate(ndimage.find_objects(lab)):
        w = (sl[1].stop - sl[1].start) * res; h = (sl[0].stop - sl[0].start) * res
        print(f"   island {i+1}: {w:6.1f} x {h:5.1f} mm  at x {sl[1].start*res+lo[0]:6.1f}..{sl[1].stop*res+lo[0]:6.1f}, y {hi[1]-sl[0].stop*res:6.1f}..{hi[1]-sl[0].start*res:6.1f}")


def layer_profile(path, band_z=80.0):
    z = zipfile.ZipFile(path); g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace'); parts, zs = layers(g)
    dz = np.diff([0.0] + zs)
    lo_band = dz[np.array(zs) < band_z]; hi_band = dz[np.array(zs) >= band_z]
    fmt = lambda a: f"n={len(a)}, dz median {np.median(a):.3f} (min {a.min():.3f}, max {a.max():.3f})" if len(a) else "n=0"
    print(f"layer heights: below z={band_z}: {fmt(lo_band)} | from z={band_z} up: {fmt(hi_band)}")
    for k in ('wall_loops', 'sparse_infill_pattern', 'sparse_infill_density', 'layer_height', 'outer_wall_speed',
              'bridge_speed', 'support_type', 'support_on_build_plate_only', 'bridge_no_support', 'enable_support',
              'nozzle_temperature ', 'top_shell_layers', 'bottom_shell_layers', 'filament_type', 'filament_settings_id'):
        h = re.findall(rf'^; {k.strip()} = (.*)$', g, re.M); print(f"   {k.strip():28s} = {h[0] if h else 'ABSENT'}")

def legs_solid(path, z_target=94.0):
    """The clip legs (3.2 mm) should be SOLID perimeters: raster a clip-band layer (part features only), find
    narrow regions ~3.2 mm wide, and report their filled fraction."""
    z = zipfile.ZipFile(path); g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace'); parts, zs = layers(g)
    k = int(np.argmin([abs(v - z_target) for v in zs])) + 1
    segs = [s for s in segs_by_feature(parts[k]) if s[0] not in ('Skirt', 'Support')]
    mask, lo, hi, res = raster(segs, res=0.02)
    filled = ndimage.binary_fill_holes(mask)
    lab, n = ndimage.label(filled)
    print(f"legs @ z={zs[k-1]:.2f}: {n} part regions")
    for i, sl in enumerate(ndimage.find_objects(lab)):
        w = (sl[1].stop - sl[1].start) * res; h = (sl[0].stop - sl[0].start) * res
        region = lab[sl] == i + 1
        frac = mask[sl][region].mean()
        print(f"   region {i+1}: {w:6.2f} x {h:6.2f} mm, extruded fraction of its interior {frac:.3f}")


def machine_check(path, expect_plate=None):
    """ACCEPTANCE for anything going to a real X1C: the MACHINE config the slicer actually USED (from the
    G-code header) and the real start sequence. Exists because every early headless slice silently used
    the CLI's defaults (200x200 bed, 100 mm height, generic start G-code: 35 C bed, no G29, no M620)."""
    z = zipfile.ZipFile(path); g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace')
    h = lambda k: (re.findall(rf'^; {k} = (.*)$', g, re.M) or ['ABSENT'])[0].strip()
    body = [l for l in g.split('; EXECUTABLE_BLOCK_START', 1)[-1].splitlines() if l and not l.startswith(';')]
    head = body[:3000]
    bed = [int(m) for l in head for m in re.findall(r'^M(?:190|140) S(\d+)', l)]
    checks = [
        ("printable_area 256x256", h('printable_area').replace(' ', '') == '0x0,256x0,256x256,0x256', h('printable_area')),
        ("printable_height 250", h('printable_height') == '250', h('printable_height')),
        ("printer_structure corexy", h('printer_structure') == 'corexy', h('printer_structure')),
        ("start seq: G29 bed levelling", any(l.startswith('G29') for l in head), ''),
        ("start seq: M620 AMS filament handling", any(l.startswith('M620') for l in head), ''),
    ]
    # BED TEMPERATURE must equal the DECLARED plate's first-layer temperature for this filament (from the same header).
    # (Was ">= 45 C": that rejected a CORRECT Cool-Plate PLA setup at 35 C, and could not tell a wrong plate anyway.)
    plate = h('curr_bed_type')
    key = {'Cool Plate': 'cool_plate_temp_initial_layer', 'Engineering Plate': 'eng_plate_temp_initial_layer',
           'High Temp Plate': 'hot_plate_temp_initial_layer', 'Textured PEI Plate': 'textured_plate_temp_initial_layer',
           'Supertack Plate': 'supertack_plate_temp_initial_layer', 'Cool Plate (SuperTack)': 'supertack_plate_temp_initial_layer'}.get(plate)
    want = int(h(key).split(',')[0]) if key and h(key) not in ('ABSENT', '') else None
    first_bed = next((b for b in bed if b > 0), None)
    checks.append((f"bed temp = {plate} first-layer temp for this filament", want is not None and first_bed == want,
                   f"plate {plate!r}, expected {want}, first bed command {first_bed}"))
    # Is the declared plate the one actually on the printer? Only an OUTSIDE fact answers that (the owner's own project).
    if expect_plate:
        checks.append((f"declared plate is the expected {expect_plate!r}", plate == expect_plate, plate))
    ok = True
    for name, passed, detail in checks:
        ok &= passed; print(f"   {'PASS' if passed else 'FAIL'}  {name}  {detail}")
    print("MACHINE CONFIG:", "ACCEPTABLE FOR A REAL PRINTER" if ok else "NOT ACCEPTABLE: do not print")
    sys.exit(0 if ok else 1)

def slot_check(path, glass=5.7, clearance=0.10, rib=0.25, leg=3.2):
    """BOSE MOUNT: support must NOT fill the glass slots. Frame CALIBRATED from the part's own toolpaths (a
    3MF-bbox offset was ~2 mm wrong in Y and manufactured 'support inside the leg' readings). Only the
    clip segments' x-span is examined (tree branches legitimately cross the free air between segments),
    and lead-in / straight-wall / rib / ceiling bands are reported separately. Exit 1 if any support is in a slot."""
    z = zipfile.ZipFile(path); g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace'); parts, zs = layers(g)
    zoff = -104.4                                            # model z = print z - 104.4 (part bottom on the bed)
    k10 = int(np.argmin([abs(v + zoff + 10.0) for v in zs])) + 1
    part = [s for s in segs_by_feature(parts[k10]) if s[0] and 'upport' not in s[0] and s[0] != 'Skirt']
    P = np.array([[s[1], s[2], s[3], s[4]] for s in part]).reshape(-1, 2)
    cx = (P[:, 0].min() + P[:, 0].max()) / 2; cy = (P[:, 1].min() + P[:, 1].max()) / 2
    ext = (P[:, 0].max() - P[:, 0].min() + 0.42, P[:, 1].max() - P[:, 1].min() + 0.42)
    h = (glass + clearance) / 2; rh = h - rib                  # slot half-gap, rib-crest half-gap (PARAMETRIC: was hard-coded 6.35 mm glass)
    print(f"glass {glass} + clearance {clearance}: slot half-gap {h:.3f}, rib half-gap {rh:.3f}")
    print(f"calibration @ model z=-10: part extents x {ext[0]:.3f} (design 209.8), y {ext[1]:.3f} (design {2*h + 2*leg:.2f})")
    if abs(ext[1] - (2 * h + 2 * leg)) > 0.1:
        print("   FAIL  calibration: the part's clip-band Y extent does not match this glass/clearance (wrong --glass?)"); sys.exit(1)
    total = 0
    for name, zlo, zhi, face in (("lead-in", -20.0, -18.6, None), ("rib band", -17.0, -15.0, rh),
                                 ("straight walls", -14.6, -0.5, h), ("under the ceiling", -0.5, 0.0, h)):
        lo, hi, n = 9.0, -9.0, 0
        for k in range(1, len(parts)):
            mz = zs[k - 1] + zoff
            if not (zlo < mz < zhi): continue
            for f, x0, y0, x1, y1, w in segs_by_feature(parts[k]):
                if not f or 'upport' not in f or not (80.4 <= abs((x0 + x1) / 2 - cx) <= 104.4): continue
                a, b = y0 - cy, y1 - cy
                if max(a, b) + w / 2 > -h and min(a, b) - w / 2 < h:
                    lo = min(lo, min(a, b) - w / 2); hi = max(hi, max(a, b) + w / 2); n += 1
        total += n
        gap = f", gap to fit face {min(lo + face, face - hi):+.3f} mm" if (n and face) else ""
        print(f"   {'FAIL' if n else 'PASS'}  support in the slot, {name:17s} (z {zlo}..{zhi}): {n} segs{gap}")
    # POSITIVE requirement: the outside-leg TIPS still get support (a blocker that also removed it would
    # leave two clip legs printing into air, and "no support in the slot" alone would PASS that).
    tips = {}
    for k in range(1, len(parts)):
        mz = zs[k - 1] + zoff
        if not (-21.0 < mz < -20.0): continue
        for f, x0, y0, x1, y1, w in segs_by_feature(parts[k]):
            if not f or 'upport' not in f: continue
            mx = (x0 + x1) / 2 - cx; my = (y0 + y1) / 2 - cy
            if 80.4 <= abs(mx) <= 104.4 and -(h + leg) + 0.2 <= my <= -h - 0.2:
                tips[np.sign(mx)] = tips.get(np.sign(mx), 0) + 1
    tip_ok = tips.get(-1.0, 0) > 0 and tips.get(1.0, 0) > 0
    print(f"   {'PASS' if tip_ok else 'FAIL'}  support UNDER the outside-leg tips (z -21..-20): -X {tips.get(-1.0, 0)} segs, +X {tips.get(1.0, 0)} segs")
    ok = total == 0 and tip_ok
    print("GLASS SLOTS:", ("CLEAN, leg tips supported" if ok else
          (f"SUPPORT INSIDE ({total} segs)" if total else "") + ("" if tip_ok else " LEG TIPS UNSUPPORTED") + ": do not print"))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    kw = {}
    if '--glass' in sys.argv: kw['glass'] = float(sys.argv[sys.argv.index('--glass') + 1])
    if '--clearance' in sys.argv: kw['clearance'] = float(sys.argv[sys.argv.index('--clearance') + 1])
    if '--expect-plate' in sys.argv: kw['expect_plate'] = sys.argv[sys.argv.index('--expect-plate') + 1]
    fn = {'coupons': coupons, 'mount': mount, 'layers': layer_profile, 'legs': legs_solid, 'machine': machine_check, 'slot': slot_check}[sys.argv[1]]
    fn(sys.argv[2], **kw) if kw else fn(sys.argv[2])
