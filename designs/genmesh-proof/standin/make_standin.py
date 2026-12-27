"""SYNTHETIC STAND-IN for a generated mesh — NOT model output. Used only to exercise
python/mesh_ingest.py before a real Hunyuan3D mesh exists. Deliberately carries the
defects generated meshes have: Y-up, unit-normalised scale, an open hole, a detached
floater, and a lumpy organic surface. Deterministic (fixed seed)."""
import sys
import numpy as np
import trimesh

rng = np.random.default_rng(5971)
body = trimesh.creation.icosphere(subdivisions=5, radius=1.0)
v = body.vertices.copy()
# squash/stretch into a seated "pebble creature" silhouette (taller than wide, flat-ish base)
v *= [0.75, 1.0, 0.65]
# smooth low-frequency lumps (sum of a few random spherical bumps)
for _ in range(9):
    c = rng.normal(size=3); c /= np.linalg.norm(c)
    w = rng.uniform(0.25, 0.5); a = rng.uniform(0.05, 0.14)
    d = np.linalg.norm(body.vertices - c, axis=1)
    v += (a * np.exp(-(d / w) ** 2))[:, None] * body.vertex_normals
body = trimesh.Trimesh(v, body.faces, process=False)
# "ears" — two blobs fused on top (Y is up here)
for sx in (-1, 1):
    ear = trimesh.creation.icosphere(subdivisions=3, radius=0.22)
    ear.apply_translation([sx * 0.38, 0.95, 0.0])
    body = trimesh.util.concatenate([body, ear])   # overlapping, NOT booleaned: self-intersecting like real output
# punch an open hole (delete faces near the back)
keep = np.linalg.norm(body.triangles_center - [0, 0.1, -0.65], axis=1) > 0.08
body.update_faces(keep)
# a detached floater
floater = trimesh.creation.icosphere(subdivisions=2, radius=0.05); floater.apply_translation([1.3, 0.2, 0.3])
body = trimesh.util.concatenate([body, floater])
body.export(sys.argv[1])
print(f"wrote STAND-IN {sys.argv[1]}: {len(body.faces)} faces, watertight={body.is_watertight}")
