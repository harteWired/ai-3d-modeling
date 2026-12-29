#!/usr/bin/env python3
"""render_views — offscreen PNG renders of an STL with pyvista/VTK (no Blender, no display needed).

    render_views.py <part.stl> <out.png> [--title TEXT] [--views iso,front,right,top] [--glass T]
    render_views.py <part.stl> <out.png> --hero [--glass T] [--extra STL COLOR]   # one studio-style iso

`--hero`: a single isometric view in the docs' hero style (soft grey gradient, filament colour, shadows,
no view label, 1600x1200), for README and design-page lead images.

`--glass T` adds a translucent glass pane (thickness T, top edge at z=0, |y| <= T/2) for context on
the shower-mount designs. Views are tiled into one image.
"""
import argparse
import pyvista as pv

ap = argparse.ArgumentParser()
ap.add_argument("stl"); ap.add_argument("out")
ap.add_argument("--title", default="")
ap.add_argument("--views", default="iso,front,right,top")
ap.add_argument("--glass", type=float, default=0.0)
ap.add_argument("--extra", nargs=2, action="append", default=[], metavar=("STL", "COLOR"),
                help="additional context mesh (e.g. a speaker proxy), drawn translucent")
ap.add_argument("--glass-extent", type=float, nargs=2, default=(260.0, 160.0), metavar=("WIDTH", "DEPTH"))
ap.add_argument("--hero", action="store_true", help="single studio-style isometric view, no label")
ap.add_argument("--size", type=int, nargs=2, default=(1600, 1200), metavar=("W", "H"), help="--hero image size")
ap.add_argument("--color", default=None, help="part colour (default: #4f7fc9, or a filament tone with --hero)")
a = ap.parse_args()

pv.OFF_SCREEN = True
mesh = pv.read(a.stl)
if a.hero:
    p = pv.Plotter(off_screen=True, window_size=tuple(a.size), lighting="light kit")
    p.set_background("#c9c9c9", top="#f2f2f2")
    p.add_mesh(mesh, color=a.color or "#cdbfae", smooth_shading=False, specular=0.25, specular_power=20,
               ambient=0.32, diffuse=0.8)
    if a.glass > 0:
        w, d = a.glass_extent
        p.add_mesh(pv.Box(bounds=(-w / 2, w / 2, -a.glass / 2, a.glass / 2, -d, 0)), color="#bfe0ec", opacity=0.22)
    for stl, col in a.extra:
        p.add_mesh(pv.read(stl), color=col, opacity=0.9, smooth_shading=True, specular=0.3)
    p.view_isometric(); p.reset_camera(); cam = p.renderer.GetActiveCamera(); cam.Azimuth(-30); cam.Elevation(-8); cam.Zoom(1.15)
    p.screenshot(a.out)
    print(f"rendered {a.out} (hero)")
    raise SystemExit(0)
views = a.views.split(",")
p = pv.Plotter(off_screen=True, shape=(1, len(views)), window_size=(560 * len(views), 560), border=False)
for i, v in enumerate(views):
    p.subplot(0, i)
    p.add_mesh(mesh, color="#4f7fc9", smooth_shading=False, specular=0.2)
    if a.glass > 0:
        w, d = a.glass_extent
        pane = pv.Box(bounds=(-w / 2, w / 2, -a.glass / 2, a.glass / 2, -d, 0))
        p.add_mesh(pane, color="#9ad0e6", opacity=0.25)
    for stl, col in a.extra:
        p.add_mesh(pv.read(stl), color=col, opacity=0.55)
    {"iso": p.view_isometric, "front": p.view_xz, "right": p.view_yz, "top": p.view_xy}[v]()
    p.add_text(v + (f"  {a.title}" if (a.title and i == 0) else ""), font_size=9)
    p.reset_camera()
p.screenshot(a.out)
print(f"rendered {a.out} ({len(views)} views)")
