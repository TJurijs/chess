"""Verify the editable Forma project and optionally inspect its sliced toolpaths.

Run python tests/verify.py [directory] from the repository root.
Use --quick for editable-only checks and -v for individual measurements.
Full checks use a temporary Studio export unless --sliced is specified.
"""

import argparse
import contextlib
import hashlib
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "START HERE - Chess.3mf"


# For each plate, object count, filament slots, and the pause Z sequence.
# The pause tuple is layer, last completed Z, open rim Z and first lid Z, in mm.
BOARD = (21, 3.72, 3.80, 3.96)
HEAVY = (121, 14.48, 14.60, 14.72)
PIECES = (96, 11.48, 11.60, 11.72)
PLATES = [
    (2, {1, 3}, BOARD),
    (3, {1}, HEAVY),
    (1, {2, 3}, BOARD),
    (1, {2, 3}, BOARD),
    (1, {2, 3}, BOARD),
    (1, {2, 3}, BOARD),
    (12, {2}, PIECES),
    (2, {2, 4}, PIECES),
    (2, {2}, HEAVY),
    (12, {3}, PIECES),
    (2, {3, 4}, PIECES),
    (2, {3}, HEAVY),
]


def meta(e):
    return {t.get("key"): t.get("value") for t in e.findall("metadata")}


def wipes(g, bodyslot):
    g = g.split("; CHANGE_LAYER", 1)[1].split("; MACHINE_END_GCODE_START")[0].split("M620 S255")[0]
    changes = list(re.finditer(r"(?m)^T(\d+)\b", g))
    assert [t[1] for t in changes] == ["3", str(bodyslot - 1)] * 5
    for i, tc in enumerate(changes):
        line = g[tc.start() : (changes[i + 1].start() if i + 1 < len(changes) else len(g))].split(
            "; start printing object"
        )[0]
        to = int(tc[1]) + 1
        heat = "M109 S" + str(255 if to == 4 else 220)
        flush = sum(
            sum(float(t) for t in re.findall(r"(?m)^G1 E(\d+\.?\d*)", ch)) * math.pi * 0.875**2
            for ch in re.findall(r"(?s); FLUSH_START(.*?); FLUSH_END", line)
        )
        tower = line.split("; CP_TOOLCHANGE_WIPE", 1)[-1].split("; WIPE_TOWER_END")[0]
        prime = (
            sum(float(t) for t in re.findall(r"(?m)^G1 [^;\n]*?\bE([0-9.]+)", tower))
            * math.pi
            * 0.875**2
        )
        assert (
            line.index("; FLUSH_START")
            < line.index(heat)
            < line.rindex("; FLUSH_END")
            < line.index("; wipe and shake")
            < line.index("; CP_TOOLCHANGE_WIPE")
            < line.index("; WIPE_TOWER_END")
            < line.rindex("; WIPE_START")
            < line.rindex("; WIPE_END")
        )
        assert "G1 X165 F15000; wipe and shake" in line and 799 < flush < 810 and prime > 40, (
            i,
            flush,
            prime,
        )


def objects(model):
    """Match the two groups of six types and the PETG chin settings."""
    for first in (703, 1003):
        for number in [first, first + 3, first + 6, first + 101, first + 200, first + 203]:
            values = meta(model.find(f"object[@id='{number}']"))
            assert values["sparse_infill_pattern"] == "gyroid", number
            assert values["sparse_infill_density"] == ("3%" if first == 1003 else "5%"), number
            if number == first + 101:
                assert (
                    values["support_type"] == "tree(auto)"
                    and values["support_style"] == "tree_hybrid"
                )
                assert values["support_on_build_plate_only"] == "1"
                assert (
                    values["support_interface_filament"] == "4"
                    and values["support_interface_top_layers"] == "1"
                )
                assert (
                    float(values["support_interface_spacing"])
                    == float(values["support_top_z_distance"])
                    == 0
                )


def tower(gcode, number):
    settings = dict(re.findall(r"(?m)^; prime_tower_(\w+) = (\S+)", gcode))
    assert settings["rib_wall"] == "0", number
    assert settings["width"] == "55", number


def editable(orig):
    """Validate profiles, model assignments and pauses without running Studio."""
    assert orig.testzip() is None and not any(k.endswith("gcode") for k in orig.namelist())
    cfg = json.loads(orig.read("Metadata/project_settings.config"))
    assert cfg["printer_model"] == "Bambu Lab P1S"
    assert cfg["nozzle_diameter"] == ["0.4"] and cfg["curr_bed_type"] == "Supertack Plate"
    assert cfg["machine_pause_gcode"] == "M400 U1"
    assert cfg["different_settings_to_system"][-1] == ""
    assert cfg["prime_tower_width"] == "55" and cfg["prime_tower_rib_wall"] == "0"
    assert (
        cfg["additional_cooling_fan_speed"] == ["0"] * 4
        and cfg["supertack_plate_temp"] == ["45"] * 4
    )
    pr = ET.fromstring(orig.read("Metadata/model_settings.config"))
    objects(pr)
    plates = pr.findall("plate")
    events = ET.fromstring(orig.read("Metadata/custom_gcode_per_layer.xml")).findall("plate")
    assert len(events) == len(plates) == len(PLATES)
    assert cfg["filament_ids"] == ["GFA01"] * 3 + ["GFG00"]
    assert cfg["filament_type"] == ["PLA", "PLA", "PLA", "PETG"]
    assert cfg["filament_colour"][3] == "#3385D6"
    assert cfg["enable_prime_tower"] == "1" and cfg["flush_multiplier"] == ["1"]
    assert cfg["flush_into_infill"] == cfg["flush_into_support"] == cfg["flush_into_objects"] == "0"
    models = {obj.get("id"): obj for obj in pr.findall("object")}
    assert len(models) == 21
    for i, (plate, event, expected) in enumerate(zip(plates, events, PLATES), 1):
        count, slots, pause_z = expected
        assert int(meta(plate)["plater_id"]) == int(event.find("plate_info").get("id")) == i
        (pause,) = event.findall("layer")
        assert pause.get("gcode") == "M400 U1" and float(pause.get("top_z")) == pause_z[2], i
        instances = plate.findall("model_instance")
        assert len(instances) == count, i
        used = set()
        for instance in instances:
            oid = meta(instance)["object_id"]
            assert orig.getinfo(f"3D/Objects/object_{oid}.model").file_size > 0
            obj = models[oid]
            for part in obj.findall("part[@subtype='normal_part']"):
                used.add(int(meta(part)["extruder"]))
            if i in (8, 11):
                settings = meta(obj)
                assert settings["enable_support"] == "1"
                assert settings["support_filament"] == settings["extruder"]
                used.add(int(settings["support_interface_filament"]))
        assert used == slots, (i, used)


def manifest(f):
    """Check all twelve emitted toolpaths against the validated project settings."""
    assert f.testzip() is None
    assert len([k for k in f.namelist() if k.endswith(".gcode")]) == 12 and not any(
        k.startswith("3D/Objects/") for k in f.namelist()
    )
    slices = ET.fromstring(f.read("Metadata/slice_info.config")).findall("plate")
    assert len(slices) == len(PLATES)
    out = []
    for ix, s in enumerate(slices):
        i = ix + 1
        expected_count, slots, pause_z = PLATES[ix]
        m = meta(s)
        assert int(m["index"]) == i
        assert m["outside"] == "false"
        count = len(s.findall("object"))
        assert count == expected_count and all(
            o.get("skipped") == "false" for o in s.findall("object")
        )
        info = json.loads(f.read(f"Metadata/plate_{i}.json"))
        assert info["bed_type"] == "supertack_plate" and abs(info["nozzle_diameter"] - 0.4) < 0.001
        filename = f"Metadata/plate_{i}.gcode"
        payload = f.read(filename)
        # Verify the digest expected by Bambu Studio.
        expected = f.read(filename + ".md5").decode().strip().lower()
        assert hashlib.md5(payload, usedforsecurity=False).hexdigest() == expected, (
            i,
            "G-code checksum",
        )
        g = payload.decode()
        assert "; printer_model = Bambu Lab P1S" in g, i
        tower(g, i)
        assert g.splitlines().count("M400 U1") == 1
        assert "; PAUSE_PRINTING\nM400 U1\n" in g, (i, "Expected stock P1S pause")
        assert "; machine_pause_gcode = M400 U1\n" in g, i
        layers = g.split("; CHANGE_LAYER")[1:]
        z = [round(float(t), 3) for t in re.findall("Z_HEIGHT: ([0-9.]+)", g)]
        assert len(z) == len(layers)
        assert len(s.findall("pause_list/pause")) == 1, i
        n = int(s.find("pause_list/pause").get("layer"))
        assert "M400 U1" in layers[n - 1]
        assert (n, *z[n - 2 : n + 1]) == pause_z, (i, n, z[n - 2 : n + 1])
        assert not re.search(r"(?m)^M106 P2 S[1-9]", g[g.index("; CHANGE_LAYER") :])
        support = m["support_used"] == "true"
        assert support == (i in (8, 11))
        filaments = {int(v.get("id")): float(v.get("used_g")) for v in s.findall("filament")}
        assert set(filaments) == slots, (i, filaments)
        assert set(info["filament_ids"]) == {k - 1 for k in filaments}
        if i in (8, 11):
            wipes(g, 2 if i == 8 else 3)

        assert all(v > 0 for v in filaments.values())
        assert int(m["prediction"]) > 0
        out.append((filaments, int(m["prediction"])))
    return out


def totals(rows):
    for label, group in [
        ("Tests", rows[:2]),
        ("Board", rows[2:6]),
        ("Pieces", rows[6:]),
        ("Full set without tests", rows[2:]),
    ]:
        grams = [round(sum(f.get(k, 0) for f, _ in group), 2) for k in range(1, 5)]
        seconds = sum(t for _, t in group)
        print(
            f"{label} | draft {grams[0]:.2f} g | light {grams[1]:.2f} g | dark {grams[2]:.2f} g | PETG {grams[3]:.2f} g | {seconds} s"
        )


def suite():
    import checkers
    import joint
    import knights
    import nuts
    import panels
    import towers

    return [
        ("Tower clearances", towers.verify),
        ("Checker registration", checkers.verify),
        ("Joint coupons", joint.verify),
        ("Nut seats and caps", nuts.verify),
        ("Board washers and seams", panels.verify),
        ("Knight trees and interfaces", knights.verify),
    ]


def main():
    sys.path.insert(0, str(ROOT))
    from src.slice import DEFAULT_STUDIO, temporary_slice

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory",
        type=Path,
        nargs="?",
        default=ROOT,
        help="Directory containing the editable 3MF",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--quick",
        action="store_true",
        help="Check the editable project with standard Python and no slicer",
    )
    mode.add_argument("--studio", type=Path, help="Override the Bambu Studio executable")
    mode.add_argument("--sliced", type=Path, help="Inspect an existing full Studio export instead")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show all measurements")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Tests require assertions. Run Python without -O.")
    project = args.directory / PROJECT
    if not project.is_file():
        parser.error(f"Missing file {project}")
    if not zipfile.is_zipfile(project):
        parser.error(f"{project} is not a 3MF archive. If using Git LFS, run git lfs pull.")
    with zipfile.ZipFile(project) as source:
        editable(source)
    print("PASS. Editable project, profiles, inserts and AMS assignments on 12 plates.", flush=True)
    if args.quick:
        return
    if args.sliced is not None:
        if not zipfile.is_zipfile(args.sliced):
            parser.error(f"Missing or invalid export {args.sliced}")
        source = contextlib.nullcontext(args.sliced)
    else:
        source = temporary_slice(project, args.studio or DEFAULT_STUDIO)
    with source as job:
        verify_export(job, args.verbose)


def verify_export(job, verbose):
    with zipfile.ZipFile(job) as export:
        rows = manifest(export)
    totals(rows)
    print(
        "PASS. Checksums, insert layers, filament assignments and knight flushes on 12 plates.",
        flush=True,
    )
    for name, test in suite():
        print(f"Checking {name.lower()}...", flush=True)
        if verbose:
            test(job)
        else:
            report = io.StringIO()
            try:
                with contextlib.redirect_stdout(report):
                    test(job)
            except Exception:
                print(report.getvalue(), file=sys.stderr)
                raise
            print(f"PASS. {name}.", flush=True)
    print("All checks passed.")


if __name__ == "__main__":
    main()
