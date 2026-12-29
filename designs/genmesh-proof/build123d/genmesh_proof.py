"""genmesh-proof — the DIMENSIONED half of a generative-mesh part (generative-mesh branch).

Rule this file exists to enforce: a generated mesh supplies APPEARANCE only. Every
mechanical interface is modelled here, exactly, and applied AFTER the mesh is
unioned on, so no generated geometry can stand in for (or fill) a real hole.

Outputs (build123d/output/):
  base.stl / base.step       plinth the organic mesh sits on (union operand)
  cutters.stl / cutters.step  magnet pockets + below-bed clip (subtracted LAST)
Frame: plinth bottom on z=0, centred on the origin; the organic mesh is placed on top.

Interface: two 6 x 3 mm N52 disc magnets, press-fit from the bed face.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root

from build123d import Align, Axis, Box, Cylinder, Pos, chamfer
from b123d.common import MIN_FLOOR_CEIL, MIN_WALL, export_part, require

# === Parameters ===============================================================
plinth_d = 40.0          # mm
plinth_h = 5.0           # mm
plinth_chamfer = 0.6     # mm bottom-edge chamfer (elephant-foot relief)

magnet_d = 6.0           # mm nominal magnet diameter
magnet_h = 3.0           # mm nominal magnet thickness
magnet_fit = 0.15        # mm on diameter: snug press-fit for a pocket printed as a first-layer hole
pocket_depth_extra = 0.2 # mm so the magnet sits flush-or-below
magnet_spacing = 20.0    # mm centre-to-centre, along X

pocket_d = magnet_d + magnet_fit             # 6.15
pocket_h = magnet_h + pocket_depth_extra     # 3.2

require(plinth_h - pocket_h >= MIN_FLOOR_CEIL, "ceiling above magnet pocket < MIN_FLOOR_CEIL")
require((plinth_d / 2 - (magnet_spacing / 2 + pocket_d / 2)) >= MIN_WALL, "wall outside pocket < MIN_WALL")
require(magnet_spacing - pocket_d >= MIN_WALL, "web between pockets < MIN_WALL")

base = Cylinder(plinth_d / 2, plinth_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
base = chamfer(base.edges().group_by(Axis.Z)[0], plinth_chamfer)  # bottom circular edge only

pockets = [Pos(sx * magnet_spacing / 2, 0, -0.01) * Cylinder(pocket_d / 2, pocket_h + 0.01,
                                                              align=(Align.CENTER, Align.CENTER, Align.MIN))
           for sx in (-1, 1)]
# Anything a generated mesh pushes below the bed is clipped flat.
below_bed = Pos(0, 0, -50) * Box(400, 400, 100)
cutters = pockets[0] + pockets[1] + below_bed

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "output"
    export_part(base, out, "base")
    (out / "build-report.json").rename(out / "base.build-report.json")
    export_part(cutters, out, "cutters")
    (out / "build-report.json").rename(out / "cutters.build-report.json")
