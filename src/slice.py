"""Slice the rebuilt editable project with Bambu Studio. No printer connection."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .package import EDITABLE, MODEL, OUTPUT, PRINT, PROFILE

TOWER = {
    "prime_tower_width": "28",
    "prime_tower_infill_gap": "100%",
    "prime_tower_line_width": "0.42",
}
SLICE = "Metadata/slice_info.config"
SEQUENCE = "Metadata/filament_sequence.json"


def copy_with(source, target, overrides):
    with ZipFile(source) as src, ZipFile(target, "w", ZIP_DEFLATED, compresslevel=5) as dst:
        if not overrides.keys() <= set(src.namelist()):
            raise ValueError("Missing Studio fields in the 3MF archive")
        for path in src.namelist():
            dst.writestr(path, overrides[path] if path in overrides else src.read(path))


def small_tower(project, dest):
    """Studio stores tower parameters globally. Keep this copy local to plate 11."""
    with ZipFile(project) as z:
        cfg = json.loads(z.read(PROFILE))
    assert cfg["prime_tower_rib_wall"] == "0"
    cfg.update(TOWER)
    changes = cfg["different_settings_to_system"]
    changes[0] = ";".join(sorted(set(changes[0].split(";")) | set(TOWER)))
    copy_with(project, dest, {PROFILE: json.dumps(cfg, indent=2, ensure_ascii=False).encode()})


def run_studio(executable, project, plate, folder):
    print("Slicing", plate or "all plates", flush=True)
    folder.mkdir()
    target = folder / PRINT
    log = OUTPUT / f"studio-{plate}.log"
    cmd = [
        str(executable),
        "--arrange",
        "0",
        "--slice",
        str(plate),
        "--min-save",
        "--export-3mf",
        target.name,
        str(project),
    ]
    with log.open("wb") as stream:
        result = subprocess.run(
            cmd,
            cwd=folder,
            stdout=stream,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if result.returncode:
        raise RuntimeError(f"Bambu Studio exited with {result.returncode}. See {log}")
    report = json.loads((folder / "result.json").read_bytes())
    rows = report["sliced_plates"]
    expected = [plate] if plate else list(range(1, 13))
    if (
        report["return_code"]
        or sorted(row["id"] for row in rows) != expected
        or any(row.get("warning_message") for row in rows)
    ):
        raise RuntimeError(f"Check the Bambu Studio warnings and plates in {log}")
    return target


def block(raw, field):
    matches = []
    for part in re.findall(rb"<plate>.*?</plate>", raw, re.S):
        prop = ET.fromstring(part).find(f"metadata[@key='{field}']")
        if prop is not None and prop.get("value") == "11":
            matches.append(part)
    if len(matches) != 1:
        raise ValueError("Expected one entry for plate 11")
    return matches[0]


def combine(full, knight, dest):
    """Transfer Studio's complete native plate, including its checksums and previews."""
    changes = {}
    with ZipFile(full) as base, ZipFile(knight) as donor:
        for name in [
            "plate_11.png",
            "plate_11_small.png",
            "plate_no_light_11.png",
            "top_11.png",
            "pick_11.png",
            "plate_11.json",
            "plate_11.gcode",
            "plate_11.gcode.md5",
        ]:
            key = "Metadata/" + name
            changes[key] = donor.read(key)
        for key, field in [(SLICE, "index"), (MODEL, "plater_id")]:
            raw = base.read(key)
            changes[key] = raw.replace(block(raw, field), block(donor.read(key), field), 1)
        seq = json.loads(base.read(SEQUENCE))
        seq["plate_11"] = json.loads(donor.read(SEQUENCE))["plate_11"]
        changes[SEQUENCE] = json.dumps(seq, indent=2).encode()
    copy_with(full, dest, changes)
    with ZipFile(dest) as z, ZipFile(full) as base, ZipFile(knight) as donor:
        assert z.testzip() is None
        for plate in range(1, 13):
            key = f"Metadata/plate_{plate}.gcode"
            data = z.read(key)
            assert data == (donor if plate == 11 else base).read(key)
            assert hashlib.md5(data).hexdigest() == z.read(key + ".md5").decode().strip().lower()
            assert data.splitlines().count(b"M400 U1") == 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--studio", type=Path, default=Path("C:/Program Files/Bambu Studio/bambu-studio.exe")
    )
    args = parser.parse_args()
    exe = args.studio.resolve()
    project = OUTPUT / EDITABLE
    if not __debug__:
        parser.error("Use Python without -O so integrity checks are enabled.")
    if not exe.is_file():
        parser.error("Pass --studio with the path to the Bambu Studio executable.")
    if not project.is_file():
        parser.error("Run python -m src.package first.")
    with TemporaryDirectory(dir=OUTPUT) as tmp:
        folder = Path(tmp)
        small_tower(project, folder / EDITABLE)
        full = run_studio(exe, project, 0, folder / "base")
        knight = run_studio(exe, folder / EDITABLE, 11, folder / "knights")
        combine(full, knight, folder / PRINT)
        (folder / PRINT).replace(OUTPUT / PRINT)
    print(OUTPUT / PRINT)


if __name__ == "__main__":
    main()
