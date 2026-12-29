"""Speaker PROXY for renders and checks only, not printed: the nominal Flex envelope placed where the
mount's parameters put it (centred in the cavity, resting on the cavity floor with speaker_fit)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3])); sys.path.insert(0, str(Path(__file__).resolve().parent))
from build123d import Plane, Pos, RectangleRounded, Rot, export_stl, extrude
from bose_flex_shower_mount import MountParams

p = MountParams()
body = Rot(0, 90, 0) * extrude(Plane.XY * RectangleRounded(p.speaker_height, p.speaker_depth, p.speaker_corner_radius),
                               p.speaker_width / 2, both=True)
y = p.cav_y0 + p.speaker_fit + p.speaker_depth / 2
z = p.cav_z0 + p.speaker_fit + p.speaker_height / 2
out = Path(__file__).resolve().parent / "output" / "speaker-proxy.stl"
export_stl(Pos(0, y, z) * body, str(out), angular_tolerance=0.05)
print("wrote", out)
