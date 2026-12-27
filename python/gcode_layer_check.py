"""gcode_layer_check — Measure a sliced Bambu .gcode.3mf layer from its TOOLPATHS (G1 lines + G2/G3 arcs).
Prints part-only (no Skirt/Support) enclosed holes and the overall edge-to-edge span.

Usage: gcode_layer_check.py <file.gcode.3mf> <layer,layer,...> [layer1.png]

⚠ ARCS ARE THE TRAP: Bambu slices with arc fitting ON, so circular perimeters are emitted as
G2/G3 (17,333 arcs on the genmesh-proof run-01 slice). A parser that reads only G0/G1 silently
skips most of every circle and returns plausible, WRONG perimeter numbers (measured: a 40 mm
plinth read as 32-39 mm). Arcs are interpolated here; the arc count is printed so a 0 is visible.
A lone de-retract (`G1 E.. ` with no XY) leaves a dot at the travel end, which can inflate "span"
by a few mm on one axis; holes are unaffected."""
import sys, zipfile, re, math
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw

def layer_segments(g, idx, step=0.1):
    chunk = re.split(r'^; CHANGE_LAYER', g, flags=re.M)[idx]
    segs = []; x = y = None; feat = None; width = 0.42; n_arc = 0
    for l in chunk.splitlines():
        m = re.match(r'^; FEATURE: (.*)', l)
        if m: feat = m.group(1).strip(); continue
        mw = re.match(r'^; LINE_WIDTH: ([0-9.]+)', l)
        if mw: width = float(mw.group(1)); continue
        cmd = l.split(' ', 1)[0]
        if cmd not in ('G0', 'G1', 'G2', 'G3'): continue
        get = lambda k: (lambda mm: float(mm.group(1)) if mm else None)(re.search(rf' {k}(-?[0-9.]+)', l))
        nx = get('X'); ny = get('Y'); nx = x if nx is None else nx; ny = y if ny is None else ny
        extruding = re.search(r' E[0-9.]', l) is not None
        if x is not None and extruding and feat not in ('Skirt', 'Support'):
            if cmd in ('G2', 'G3'):
                n_arc += 1
                cx, cy = x + (get('I') or 0.0), y + (get('J') or 0.0)
                r = math.hypot(x - cx, y - cy)
                a0 = math.atan2(y - cy, x - cx); a1 = math.atan2(ny - cy, nx - cx)
                if cmd == 'G3':   # counter-clockwise
                    if a1 <= a0: a1 += 2 * math.pi
                else:             # clockwise
                    if a1 >= a0: a1 -= 2 * math.pi
                n = max(2, int(abs(a1 - a0) * r / step) + 1)
                ang = np.linspace(a0, a1, n)
                px, py = cx + r * np.cos(ang), cy + r * np.sin(ang)
                segs += [(px[i], py[i], px[i + 1], py[i + 1], width) for i in range(n - 1)]
            else:
                segs.append((x, y, nx, ny, width))
        x, y = nx, ny
    return segs, n_arc

def measure(path, idx, png=None, res=0.02):
    g = zipfile.ZipFile(path).read('Metadata/plate_1.gcode').decode('utf-8', 'replace')
    segs, n_arc = layer_segments(g, idx)
    S = np.array(segs); P = S[:, :4].reshape(-1, 2); lo = P.min(0) - 2; hi = P.max(0) + 2
    W, H = ((hi - lo) / res).astype(int) + 1
    img = Image.new('L', (W, H), 0); d = ImageDraw.Draw(img)
    px = lambda X, Y: ((X - lo[0]) / res, (hi[1] - Y) / res)
    for x0, y0, x1, y1, w in segs:
        wp = max(1, int(round(w / res))); d.line([px(x0, y0), px(x1, y1)], fill=255, width=wp)
        r = wp / 2; cx, cy = px(x1, y1); d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    mask = np.array(img) > 0
    ys, xs = np.nonzero(mask); span = ((xs.max() - xs.min()) * res, (ys.max() - ys.min()) * res)
    lab, n = ndimage.label(~mask)
    border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    holes = []
    for k in range(1, n + 1):
        if k in border: continue
        a = (lab == k).sum() * res * res
        if a < 0.5: continue
        cy, cx = ndimage.center_of_mass(lab == k)
        holes.append((a, 2 * math.sqrt(a / math.pi), lo[0] + cx * res, hi[1] - cy * res))
    holes.sort(reverse=True)
    if png: img.convert('RGB').resize((W // 4, H // 4)).save(png)
    return len(segs), n_arc, span, holes

if __name__ == '__main__':
    path = sys.argv[1]
    for idx in map(int, sys.argv[2].split(',')):
        nseg, narc, span, holes = measure(path, idx, png=(sys.argv[3] if len(sys.argv) > 3 and idx == 1 else None))
        hs = '; '.join(f'dia {h[1]:.3f} @({h[2]:.2f},{h[3]:.2f})' for h in holes[:4])
        sp = f'{math.hypot(holes[0][2]-holes[1][2], holes[0][3]-holes[1][3]):.3f}' if len(holes) >= 2 else 'n/a'
        print(f'layer {idx:2d}: segs {nseg:5d} (arcs {narc:3d})  edge-to-edge span {span[0]:.3f} x {span[1]:.3f}  '
              f'holes>=0.5mm2: {len(holes)} [{hs}]  spacing of 2 largest {sp}')
