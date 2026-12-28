"""Build slicer PROJECT .3mf files for the Bose mount and the glass-fit coupons.

    project_3mf.py mount   --settings-from <ref.3mf> [--overlay <tuning.json>] --bed-type <name> --out <dst.3mf>
    project_3mf.py coupons --settings-from <ref.3mf> [--overlay <tuning.json>] --bed-type <name> --out <dst.3mf>

* `--bed-type` is REQUIRED, never defaulted: the declared plate must match what is physically on the
  printer, or the X1C's plate check flags the print. A third-party PEX plate maps to Bambu
  "High Temp Plate" (see ../print-tuning.json `_plate`).

* `--settings-from`: a REFERENCE project (Bambu Studio or OrcaSlicer). Its fully-resolved
  Metadata/project_settings.config is embedded, so the slice runs in the owner's real environment
  (machine, filament, process) with no profile flattening. A 3MF that declares BambuStudio:3mfVersion
  but has no project settings segfaulted the headless CLI (exit 139), so the settings are required.
* Printer-CONNECTION keys (host/API/serial-type fields) are always STRIPPED: we want slice settings only.
* `--overlay`: part-specific process tuning applied on top (a JSON of key -> value; list-valued keys
  get every element set). Overridden keys are added to the process entry of
  different_settings_to_system so the slicer shows them as modified.
* MOUNT: the upright mount plus SUPPORT-BLOCKER volumes filling both glass slots. Printed upright, the
  clip segments' end-face perimeters cross the open slot (the glass runs through it), the slicer classes
  them as overhanging walls and fills the slot with tree support; measured across five slices. The
  blocker spans each slot from just above the outside-leg tips (model z -19.8) to just above the ceiling,
  so the leg tips' own support stays allowed. Generated from the SAME parameters as the part.
* COUPONS: the fit coupons (glass_clip_coupon.CLEARANCES, low to high, left to right), bridge-down, in a row.
Deterministic: UUIDs derive from names and zip timestamps are fixed, so equal inputs give equal bytes.
"""
import json
import sys
import uuid
import zipfile
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bose_flex_shower_mount import MountParams  # noqa: E402

NS = uuid.UUID("5e0b05e0-5978-4b05-a0b0-000000005978")
OUT = Path(__file__).resolve().parent / "output" / "print"
CONNECTION_KEYS = {"print_host", "print_host_webui", "printhost_apikey", "printhost_cafile", "printhost_port",
                   "printhost_user", "printhost_password", "printhost_authorization_type",
                   "printhost_ssl_ignore_revoke", "host_type", "bbl_use_printhost", "dev_id", "access_code",
                   "printer_sn", "device_id"}
from glass_clip_coupon import CLEARANCES  # noqa: E402  (single source for the coupon set)
COUPON_CLEARANCES = tuple(f"{c:.2f}" for c in CLEARANCES)
COUPON_PITCH = 40.0                                    # mm between coupon centres: 15 mm part + 2 x 10 mm brim (his setting) + 5 mm, so brims do not fuse


def U(name):
    return str(uuid.uuid5(NS, name))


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


def reference_application(ref: str) -> str:
    """The reference's Application tag: the slicer uses it to recognise a project and load its settings."""
    import re
    m = re.search(r'<metadata name="Application">([^<]+)<', zipfile.ZipFile(ref).read("3D/3dmodel.model").decode())
    if not m:
        raise SystemExit("ERR:reference-has-no-Application-metadata")
    return m.group(1)


def resolved_settings(ref: str, overlay: dict, bed_type: str | None) -> tuple[dict, list[str]]:
    s = json.loads(zipfile.ZipFile(ref).read("Metadata/project_settings.config"))
    stripped = sorted(k for k in s if k in CONNECTION_KEYS)
    for k in stripped:
        del s[k]
    for k, v in overlay.items():
        if k not in s:
            raise SystemExit(f"ERR:overlay-key-not-in-reference {k} (typo, or the slicer does not have it)")
        s[k] = [str(v)] * len(s[k]) if isinstance(s[k], list) else str(v)
    if bed_type:
        s["curr_bed_type"] = bed_type
    if overlay and isinstance(s.get("different_settings_to_system"), list):
        cur = [x for x in s["different_settings_to_system"][0].split(";") if x]
        s["different_settings_to_system"][0] = ";".join(sorted(set(cur) | set(overlay)))
    return s, stripped


def write_project(dst: Path, title: str, objects: list, settings: dict, bed: tuple[float, float], application: str):
    """objects: list of (name, [(part_name, subtype, mesh), ...], (x, y)). Each object is one
    assembly whose parts share a frame; (x, y) is where its frame origin goes on the plate."""
    hdr = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
           'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
           'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
           'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
           ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n')
    I = "1 0 0 0 1 0 0 0 1 0 0 0"
    ident = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
    meshes, comps, items, cfg_objs, insts = [], [], [], [], []
    mid = 1
    for oi, (oname, parts, (x, y)) in enumerate(objects):
        aid = 1000 + oi
        comp_xml, part_xml = [], []
        for pname, subtype, m in parts:
            v = "\n".join(f'     <vertex x="{a:.6f}" y="{b:.6f}" z="{c:.6f}"/>' for a, b, c in m.vertices)
            t = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
            meshes.append(f'  <object id="{mid}" p:UUID="{U(oname + pname)}" type="model">\n   <mesh>\n    <vertices>\n{v}\n'
                          f'    </vertices>\n    <triangles>\n{t}\n    </triangles>\n   </mesh>\n  </object>\n')
            comp_xml.append(f'    <component p:path="/3D/Objects/object_1.model" objectid="{mid}" '
                            f'p:UUID="{U("c" + oname + pname)}" transform="{I}"/>\n')
            part_xml.append(f'    <part id="{mid}" subtype="{subtype}">\n      <metadata key="name" value="{pname}"/>\n'
                            f'      <metadata key="matrix" value="{ident}"/>\n      <metadata key="source_file" value="{pname}.stl"/>\n'
                            f'      <mesh_stat face_count="{len(m.faces)}" edges_fixed="0" degenerate_facets="0" '
                            'facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n    </part>\n')
            mid += 1
        comps.append(f'  <object id="{aid}" p:UUID="{U("asm" + oname)}" type="model">\n   <components>\n'
                     + "".join(comp_xml) + '   </components>\n  </object>\n')
        items.append(f'  <item objectid="{aid}" p:UUID="{U("item" + oname)}" '
                     f'transform="1 0 0 0 1 0 0 0 1 {x:.6f} {y:.6f} 0" printable="1"/>\n')
        nf = sum(len(m.faces) for _, _, m in parts)
        cfg_objs.append(f'  <object id="{aid}">\n    <metadata key="name" value="{oname}"/>\n'
                        f'    <metadata key="extruder" value="1"/>\n    <metadata face_count="{nf}"/>\n'
                        + "".join(part_xml) + '  </object>\n')
        insts.append(f'    <model_instance>\n      <metadata key="object_id" value="{aid}"/>\n'
                     f'      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{oi + 1}"/>\n'
                     '    </model_instance>\n')
    objects_model = hdr + " <resources>\n" + "".join(meshes) + " </resources>\n</model>\n"
    model = (hdr + f' <metadata name="Application">{application}</metadata>\n <metadata name="Title">{title}</metadata>\n <resources>\n' + "".join(comps)
             + f' </resources>\n <build p:UUID="{U("build" + title)}">\n' + "".join(items) + ' </build>\n</model>\n')
    model_cfg = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "".join(cfg_objs)
                 + '  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value=""/>\n'
                 '    <metadata key="locked" value="false"/>\n' + "".join(insts) + '  </plate>\n  <assemble>\n  </assemble>\n</config>\n')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
              ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
              ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n</Types>\n')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    mrels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
             ' <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    files = (("[Content_Types].xml", ctypes), ("_rels/.rels", rels), ("3D/3dmodel.model", model),
             ("3D/_rels/3dmodel.model.rels", mrels), ("3D/Objects/object_1.model", objects_model),
             ("Metadata/model_settings.config", model_cfg),
             ("Metadata/project_settings.config", json.dumps(settings, indent=4, sort_keys=True)))
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files:
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)


def on_bed(mesh_bounds_xy, offset, bed):
    lo, hi = mesh_bounds_xy[0] + offset, mesh_bounds_xy[1] + offset
    if not ((lo >= 0).all() and (hi[0] <= bed[0]) and (hi[1] <= bed[1])):
        raise SystemExit(f"ERR:off-the-bed {lo} {hi} bed {bed}")


def bed_size(settings) -> tuple[float, float]:
    pts = [tuple(map(float, p.split("x"))) for p in settings["printable_area"]]
    xs, ys = [a for a, _ in pts], [b for _, b in pts]
    return max(xs) - min(xs), max(ys) - min(ys)


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    if (len(sys.argv) < 2 or sys.argv[1] not in ("mount", "coupons") or not arg("--settings-from")
            or not arg("--out") or not arg("--bed-type")):
        print(__doc__, file=sys.stderr); return 2
    overlay = json.loads(Path(arg("--overlay")).read_text()) if arg("--overlay") else {}
    overlay = {k: v for k, v in overlay.items() if not k.startswith("_")}       # "_why" etc. are notes
    s, stripped = resolved_settings(arg("--settings-from"), overlay, arg("--bed-type"))
    bed = bed_size(s)
    import numpy as np
    if sys.argv[1] == "mount":
        p = MountParams()
        part = trimesh.load(OUT / "bose-flex-shower-mount-PRINT-upright.stl")
        assert abs(part.bounds[0][2]) < 1e-6, "print STL must sit on z=0"
        blk = blockers(p, -p.z_min)
        c = (part.bounds[0][:2] + part.bounds[1][:2]) / 2
        off = np.array(bed) / 2 - c
        on_bed(part.bounds[:, :2], off, bed)
        objs = [("bose-flex-shower-mount", [("mount", "normal_part", part),
                                            ("glass-slot-support-blockers", "support_blocker", blk)], tuple(off))]
        title = "bose-flex-shower-mount"
    else:
        objs = []
        for i, cl in enumerate(COUPON_CLEARANCES):
            m = trimesh.load(OUT / f"glass-coupon-{cl}-PRINT-bridge-down.stl")
            assert abs(m.bounds[0][2]) < 1e-6, "coupon STL must sit on z=0"
            c = (m.bounds[0][:2] + m.bounds[1][:2]) / 2
            off = np.array(bed) / 2 - c + [(i - 1) * COUPON_PITCH, 0.0]
            on_bed(m.bounds[:, :2], off, bed)
            objs.append((f"glass-coupon-{cl}", [(f"glass-coupon-{cl}", "normal_part", m)], tuple(off)))
        title = "bose-glass-fit-coupons"
    dst = Path(arg("--out"))
    app = reference_application(arg("--settings-from"))
    write_project(dst, title, objs, s, bed, app)
    print(f"wrote {dst}: app {app}; {len(objs)} object(s); bed {bed[0]:.0f}x{bed[1]:.0f}; bed_type {s.get('curr_bed_type')}; "
          f"overlay {len(overlay)} key(s); stripped connection keys {stripped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
