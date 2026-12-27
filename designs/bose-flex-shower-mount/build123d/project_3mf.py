"""Build a Bambu Studio PROJECT .3mf: the upright mount + SUPPORT-BLOCKER volumes filling both glass slots.

Why this exists: printed upright, the clip segments' end-face perimeters must cross the open glass
slot (the glass runs through it, so the slot is open at both ends). The slicer classes those as
overhanging walls and fills the slot with tree support. That is not a bridge, so bridge_no_support
doesn't cover it; measured across five slices. A support blocker is the right tool. Embedding it in
the project as a `support_blocker` part makes it reproducible: it is generated from the SAME
parameters as the part, so a re-slice after Matt measures his glass needs no human GUI step.

The blocker spans each slot from just ABOVE the outside-leg tips (model z -19.8) to just above the
ceiling. The leg tips' own support (below z = -20, under y -6.6..-3.4) stays allowed.
Deterministic: UUIDs derive from names, so the same inputs give a byte-identical 3MF.
"""
import sys
import uuid
import zipfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bose_flex_shower_mount import MountParams  # noqa: E402

BED = 256.0
NS = uuid.UUID("5e0b05e0-5978-4b05-a0b0-000000005978")


def U(name):
    return str(uuid.uuid5(NS, name))


def mesh_xml(oid, name, m):
    v = "\n".join(f'     <vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in m.vertices)
    t = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    return (f'  <object id="{oid}" p:UUID="{U(name)}" type="model">\n   <mesh>\n    <vertices>\n{v}\n    </vertices>\n'
            f'    <triangles>\n{t}\n    </triangles>\n   </mesh>\n  </object>\n')


def blockers(p: MountParams, z_lift: float) -> trimesh.Trimesh:
    """Two boxes, one per glass slot, in the PRINT frame (model z + z_lift)."""
    c = p.clip
    half_gap = c.gap / 2 - 0.075                      # stay just inside the slot walls
    x_in = p.overall_x / 2 - p.clip_segment_width - 1.0
    x_out = p.overall_x / 2 + 1.0
    z0, z1 = -c.leg_depth_outside + 0.2 + z_lift, 0.3 + z_lift
    boxes = []
    for sx in (-1, 1):
        b = trimesh.creation.box(extents=[x_out - x_in, 2 * half_gap, z1 - z0])
        b.apply_translation([sx * (x_in + x_out) / 2, 0.0, (z0 + z1) / 2])
        boxes.append(b)
    return trimesh.util.concatenate(boxes)


def main():
    """--settings-from <bambu.3mf>: embed that project's Metadata/project_settings.config. A 3MF that
    declares BambuStudio:3mfVersion but lacks project settings segfaulted the headless CLI (exit 139, no
    log); Bambu's own split-file projects (which carry the settings) load fine."""
    settings_src = sys.argv[sys.argv.index("--settings-from") + 1] if "--settings-from" in sys.argv else None
    p = MountParams()
    out = Path(__file__).resolve().parent / "output" / "print"
    part = trimesh.load(out / "bose-flex-shower-mount-PRINT-upright.stl")
    z_lift = -p.z_min                                  # print frame = model frame + (0, 0, -z_min)
    assert abs(part.bounds[0][2]) < 1e-6, "print STL must sit on z=0"
    blk = blockers(p, z_lift)
    # placement on the plate: centre the PART's XY bbox on the bed centre
    cx, cy = (part.bounds[0][:2] + part.bounds[1][:2]) / 2
    tx, ty = BED / 2 - cx, BED / 2 - cy
    lo = part.bounds[0][:2] + [tx, ty]; hi = part.bounds[1][:2] + [tx, ty]
    assert (lo >= 0).all() and (hi <= BED).all(), f"part off the bed: {lo} {hi}"

    hdr = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
           'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
           'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
           'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
           ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n')
    objects = hdr + " <resources>\n" + mesh_xml(1, "mount", part) + mesh_xml(2, "slot-blockers", blk) + " </resources>\n</model>\n"
    I = "1 0 0 0 1 0 0 0 1 0 0 0"
    model = (hdr + ' <metadata name="Application">BambuStudio-02.09.02.65</metadata>\n <metadata name="Title">bose-flex-shower-mount</metadata>\n'
             f' <resources>\n  <object id="3" p:UUID="{U("assembly")}" type="model">\n   <components>\n'
             f'    <component p:path="/3D/Objects/object_1.model" objectid="1" p:UUID="{U("c-mount")}" transform="{I}"/>\n'
             f'    <component p:path="/3D/Objects/object_1.model" objectid="2" p:UUID="{U("c-blk")}" transform="{I}"/>\n'
             f'   </components>\n  </object>\n </resources>\n <build p:UUID="{U("build")}">\n'
             f'  <item objectid="3" p:UUID="{U("item")}" transform="1 0 0 0 1 0 0 0 1 {tx:.6f} {ty:.6f} 0" printable="1"/>\n'
             ' </build>\n</model>\n')
    ident = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
    def part_xml(pid, subtype, name, m):
        return (f'    <part id="{pid}" subtype="{subtype}">\n      <metadata key="name" value="{name}"/>\n'
                f'      <metadata key="matrix" value="{ident}"/>\n      <metadata key="source_file" value="{name}.stl"/>\n'
                f'      <metadata key="source_object_id" value="0"/>\n      <metadata key="source_volume_id" value="{pid - 1}"/>\n'
                '      <metadata key="source_offset_x" value="0"/>\n      <metadata key="source_offset_y" value="0"/>\n      <metadata key="source_offset_z" value="0"/>\n'
                f'      <mesh_stat face_count="{len(m.faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n    </part>\n')
    settings = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <object id="3">\n'
                '    <metadata key="name" value="bose-flex-shower-mount"/>\n    <metadata key="extruder" value="1"/>\n'
                f'    <metadata face_count="{len(part.faces) + len(blk.faces)}"/>\n'
                + part_xml(1, "normal_part", "mount", part) + part_xml(2, "support_blocker", "glass-slot-support-blockers", blk) +
                '  </object>\n  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value=""/>\n    <metadata key="locked" value="false"/>\n'
                '    <model_instance>\n      <metadata key="object_id" value="3"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="1"/>\n    </model_instance>\n'
                '  </plate>\n  <assemble>\n  </assemble>\n</config>\n')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
              ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
              ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n</Types>\n')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    mrels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
             ' <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    dst = out / "bose-flex-shower-mount-PRINT-with-slot-blockers.3mf"
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in (("[Content_Types].xml", ctypes), ("_rels/.rels", rels), ("3D/3dmodel.model", model),
                           ("3D/_rels/3dmodel.model.rels", mrels), ("3D/Objects/object_1.model", objects),
                           ("Metadata/model_settings.config", settings)) + (
                           (("Metadata/project_settings.config", zipfile.ZipFile(settings_src).read("Metadata/project_settings.config").decode()),)
                           if settings_src else ()):
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)
    print(f"wrote {dst.name}: part {len(part.faces)} tris, blockers {len(blk.faces)} tris, "
          f"placed at ({tx:.2f}, {ty:.2f}); blocker boxes x +/-{p.overall_x/2 - p.clip_segment_width - 1:.2f}..{p.overall_x/2 + 1:.2f}, "
          f"|y| < {p.clip.gap/2 - 0.075:.3f}, print z {blk.bounds[0][2]:.2f}..{blk.bounds[1][2]:.2f}")


if __name__ == "__main__":
    main()
