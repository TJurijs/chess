"""Build the editable twelve-plate 3MF directly from geometry and slicer presets."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import board, pieces

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "src" / "project"
TEMPLATE = PROJECT / "template"
OUTPUT = ROOT / "build"
EDITABLE = "START HERE - Chess.3mf"
PRINT = "PRINT - Chess - P1S 0.4 - SuperTack.gcode.3mf"
MODEL = "Metadata/model_settings.config"
PROFILE = "Metadata/project_settings.config"


def object_xml(parts, fragments, settings):
    """Reuse the stable part IDs and UUIDs referenced by Studio's assembly."""
    header = (PROJECT / "object_header.xml.in").read_bytes()
    chunks = [header]
    count = 0
    assert len(parts) == len(settings.findall("part"))
    for part in parts:
        fragment = (fragments / f"{part['name']}.xml").read_bytes()
        mesh = fragment[fragment.index(b"<mesh>") : fragment.index(b"</object>")]
        faces = mesh.count(b"<triangle ")
        assert faces > 0 and mesh.endswith(b"</mesh>")
        stat = settings.find(f"part[@id='{part['id']}']/mesh_stat")
        stat.set("face_count", str(faces))
        count += faces
        chunks.append(f'<object id="{part["id"]}" type="model" p:UUID="{part["uuid"]}">'.encode())
        chunks.extend((mesh, b"</object>\n"))
    settings.find("metadata[@face_count]").set("face_count", str(count))
    chunks.append(b"</resources><build/></model>")
    return b"".join(chunks)


def package(fragments, filename):
    parts = json.loads((PROJECT / "parts.json").read_bytes())
    declaration, _, raw = (TEMPLATE / MODEL).read_bytes().partition(b"\n")
    model = ET.fromstring(raw)
    assert len(model.findall("plate")) == 12
    assert [o.get("id") for o in model.findall("object")] == list(parts)
    with ZipFile(filename, "w") as archive:

        def write(path, data=None):
            # Keep the original ZIP ordering and build timestamps stable for comparisons.
            seconds = 2 if len(archive.filelist) < 18 else 4
            entry = ZipInfo(path, date_time=(2027, 1, 1, 2, 9, seconds))
            entry.create_system = 0
            if data is None:
                data = (TEMPLATE / path).read_bytes()
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=5)

        for path in ["_rels/.rels", "[Content_Types].xml", PROFILE]:
            write(path)
        for obj in model.findall("object"):
            oid = obj.get("id")
            write(f"3D/Objects/object_{oid}.model", object_xml(parts[oid], fragments, obj))
        write("3D/3dmodel.model")
        write("3D/_rels/3dmodel.model.rels")
        write(MODEL, declaration + b"\n" + ET.tostring(model, encoding="utf-8"))
        write("Metadata/custom_gcode_per_layer.xml")
        write("Metadata/layer_heights_profile.txt")
    with ZipFile(filename) as check:
        assert check.testzip() is None


def build():
    OUTPUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as tmp:
        fragments = Path(tmp)
        board.generate(fragments)
        pieces.generate(fragments)
        package(fragments, fragments / EDITABLE)
        (fragments / EDITABLE).replace(OUTPUT / EDITABLE)
    print(OUTPUT / EDITABLE)


if __name__ == "__main__":
    build()
