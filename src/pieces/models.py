"""Rebuild the six exteriors, three test bases and nonprinting modifiers."""

import io
from math import sqrt
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import manifold3d as m
from manifold3d import Manifold as M
import numpy as np
import trimesh

from . import horse, turn
from .seats import NUT, RIM, SAMPLES, cavity, close, reinforcement, test_base


def exterior(name):
    """Create the turned or carved blank with the original float32 tessellation."""
    n = NUT[name]
    if name == "knight":
        blank = horse.make_knight()
    elif name in ("king", "queen"):
        blank = getattr(turn, name)(heavy=True)
    else:
        blank = getattr(turn, name)()

    # Preserve the exact triangle order used to cut the approved samples.
    # The original blank was exported with a temporary enclosed hex bore.
    # Replicate this step in memory, then discard that bore before fitting
    # the current press-fit seats. Only the outside surface is retained.
    width, thickness, pin = {10: (17, 8, 7.0), 12: (19, 10, 8.6), 16: (24, 13, 12.0)}[n]
    z = RIM[n]
    seat = round(0.20 + 0.12 * round((z - thickness - 0.60) / 0.12), 4)
    if seat > z - thickness - 0.40 + 0.0001:
        seat -= 0.12
    bore = M.cylinder(z - seat, (width + 0.60) / sqrt(3), quality=6)
    core = M.cylinder(z - seat + 2, pin / 2, quality=96).translate((0, 0, -1))
    stock = blank - (bore - core).translate((0, 0, seat))
    raw = stock.to_mesh()
    mesh = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)
    data = trimesh.exchange.stl.export_stl(mesh)
    stage = trimesh.load_mesh(io.BytesIO(data), file_type="stl")
    inside, outer = sorted(stage.split(only_watertight=False, repair=False), key=lambda s: s.volume)
    assert inside.volume < 0 and inside.is_watertight and outer.is_volume
    vertices = np.ascontiguousarray(outer.vertices, np.float32)
    triangles = np.ascontiguousarray(outer.faces, np.uint32)
    result = M(m.Mesh(vertices, triangles))
    assert result.status() == m.Error.NoError and not result.is_empty()
    return result


def knight_blockers():
    """Keep automatic supports out of the nut pocket, mane and cheek."""
    post = M.cylinder(14, 12.4, quality=64)
    mane = M.cube((9, 13, 31)).translate((-20, -6.5, 35))
    cheek = M.cube((9, 13, 4.0)).translate((-9, -6.5, 50.7))
    return post, mane + cheek


def _write(directory, name, *solids):
    """Write a Bambu 3MF object fragment. The project assigns final IDs."""
    vertices, faces = [], []
    offset = 0
    for solid in solids:
        assert solid.status() == m.Error.NoError and solid.volume() > 0
        mesh = solid.to_mesh()
        vertices.append(
            "".join(
                '<vertex x="%.9g" y="%.9g" z="%.9g"/>\n' % tuple(v)
                for v in mesh.vert_properties[:, :3].tolist()
            )
        )
        faces.append(
            "".join(
                '<triangle v1="%d" v2="%d" v3="%d"/>\n' % tuple(t)
                for t in (mesh.tri_verts + offset).tolist()
            )
        )
        offset += solid.num_vert()
    uid = uuid5(NAMESPACE_URL, "forma:chess:pieces:" + name)
    vv = "\n".join(vertices)
    ff = "\n".join(faces)
    xml = (
        f'<object id="1" type="model" p:UUID="{uid}"><mesh><vertices>\n'
        f"{vv}</vertices><triangles>\n{ff}</triangles></mesh></object>\n"
    )
    (directory / (name + ".xml")).write_bytes(xml.encode("utf-8"))


def generate(output_dir):
    """Create XML fragments for plates 02 and 07–12 in output_dir."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    for name, n in NUT.items():
        skin = exterior(name)
        side = M.cylinder(RIM[n] + 6, 29, quality=32) - skin
        assert cavity(n).min_gap(side, 8) > 1.18, name
        _write(output, name, close(skin, cavity(n)))
        if SAMPLES[n] == name:
            _write(output, f"seal{n}", close(test_base(skin, n), cavity(n, sample=True)))
            for lift in (0, 3):
                _write(output, f"zone{n}_{lift}", reinforcement(n, lift))
    _write(output, "keep-open", *knight_blockers())
