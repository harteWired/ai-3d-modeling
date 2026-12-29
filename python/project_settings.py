"""Inspect and diff Bambu Studio / OrcaSlicer project settings, VALUE-BLIND for sensitive keys.

    scan <project.3mf>            app/version, plate, presets used, and every SENSITIVE-named field
                                  anywhere in the package (name + set/empty + length, NEVER the value)
    diff <a> <b> [--keys k1,k2]   key-by-key diff of two settings sets (each a .3mf or a flat .json);
                                  sensitive keys are reported as "differs" with lengths only

Why value-blind: a project 3MF can carry printer-connection fields (host, API key, serial, access code).
Printing a value moves it into a transcript; this tool only ever prints names, lengths and hashes-free
yes/no answers for those. Exit codes: 0 ok, 2 bad input, 3 could not read.
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

# token-level match on snake_case names, so "start_gcode" does not match "access_code"
SENSITIVE_TOKENS = {"host", "hostname", "api", "apikey", "key", "serial", "sn", "password", "passwd",
                    "token", "secret", "cert", "certificate", "ip", "url", "user", "username",
                    "device", "lan", "cloud", "account", "uid"}
SENSITIVE_PHRASES = ("access_code", "printhost", "print_host", "dev_id", "device_id", "printer_sn")
# keys whose name trips a token but which are known slicer settings, not connection data
NOT_SENSITIVE = {"filament_settings_id", "print_settings_id", "printer_settings_id",
                 "default_filament_profile", "default_print_profile", "inherits"}


def sensitive(name: str) -> bool:
    n = name.lower()
    if n in NOT_SENSITIVE:
        return False
    if any(p in n for p in SENSITIVE_PHRASES):
        return True
    return bool(set(re.split(r"[^a-z0-9]+", n)) & SENSITIVE_TOKENS)


def load_settings(path: str) -> dict:
    p = Path(path)
    if p.suffix == ".json":
        return json.loads(p.read_text())
    with zipfile.ZipFile(p) as z:
        return json.loads(z.read("Metadata/project_settings.config").decode())


ABSENT = object()


def shape(v) -> str:
    """Describe a value without revealing it."""
    if v is ABSENT:
        return "absent"
    if isinstance(v, list):
        return f"list[{len(v)}] " + ("all-empty" if all(str(x) == "" for x in v) else "SET")
    s = str(v)
    return "empty" if s == "" else f"SET len={len(s)}"


def scan(path: str) -> int:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        print(f"package: {len(names)} entries")
        hits = []
        for n in names:
            if not n.endswith((".config", ".model", ".xml", ".json", ".rels")):
                continue
            text = z.read(n).decode("utf-8", "replace")
            if n == "Metadata/project_settings.config":
                continue
            # XML-style metadata names: <metadata name="X"> / key="X" / <header_item key="X">
            for attr in re.findall(r'(?:name|key)="([^"]+)"', text):
                if sensitive(attr):
                    hits.append((n, attr))
        s = json.loads(z.read("Metadata/project_settings.config").decode()) \
            if "Metadata/project_settings.config" in names else {}
        model = z.read("3D/3dmodel.model").decode("utf-8", "replace") if "3D/3dmodel.model" in names else ""
    app = re.search(r'<metadata name="Application">([^<]*)<', model)
    print(f"application: {app.group(1) if app else 'ERR:no-Application-metadata'}")
    for k in ("version", "curr_bed_type", "default_bed_type", "printer_settings_id", "print_settings_id",
              "filament_settings_id", "printer_model", "nozzle_diameter", "layer_height"):
        if k in s:
            print(f"  {k} = {s[k]}" if not sensitive(k) else f"  {k}: {shape(s[k])}")
    print(f"project_settings: {len(s)} keys")
    sens = sorted(k for k in s if sensitive(k))
    print(f"SENSITIVE-named project keys: {len(sens)}")
    for k in sens:
        print(f"  {k}: {shape(s[k])}")
    print(f"SENSITIVE-named metadata attrs elsewhere: {len(hits)}")
    for n, a in sorted(set(hits)):
        print(f"  {n}: {a}")
    print(f"COMPLETE scanned_keys={len(s)} sensitive_set="
          f"{sum(1 for k in sens if not shape(s[k]).startswith(('empty', 'list[0]')) and 'all-empty' not in shape(s[k]))}")
    return 0


def diff(a: str, b: str, only: list[str] | None) -> int:
    A, B = load_settings(a), load_settings(b)
    keys = sorted(set(A) | set(B)) if not only else only
    n_diff = 0
    for k in keys:
        va, vb = A.get(k, ABSENT), B.get(k, ABSENT)
        if va == vb:
            continue
        n_diff += 1
        if sensitive(k):
            print(f"{k}: differs (a {shape(va)} | b {shape(vb)})")
        elif k.endswith("gcode") or len(str(va)) + len(str(vb)) > 160 and ABSENT not in (va, vb):
            print(f"{k}: differs (long: a len={len(str(va))} | b len={len(str(vb))})")
        else:
            print(f"{k}: {'<absent>' if va is ABSENT else va} -> {'<absent>' if vb is ABSENT else vb}")
    print(f"COMPLETE compared={len(keys)} differing={n_diff}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "scan":
        return scan(argv[1])
    if len(argv) >= 3 and argv[0] == "diff":
        only = argv[argv.index("--keys") + 1].split(",") if "--keys" in argv else None
        return diff(argv[1], argv[2], only)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as e:
        print(f"ERR:could-not-read {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(3)
