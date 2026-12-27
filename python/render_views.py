#!/usr/bin/env python3
"""render_views — offscreen PNG renders of an STL with pyvista/VTK (no Blender, no display needed).

    render_views.py <part.stl> <out.png> [--title TEXT] [--views iso,front,right,top] [--glass T]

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
a = ap.parse_args()

pv.OFF_SCREEN = True
mesh = pv.read(a.stl)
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
