"""Export board parts for the Bambu 3MF packager."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import manifold3d as m
import numpy as np

from .geometry import panel, sample


def _parts():
    for tab, name in [(False, "left"), (True, "right")]:
        for suffix, shape in zip(("", "-checks", "-zones"), sample(tab)):
            yield name + suffix, shape
    for tab, name in [(False, "socket"), (True, "tab")]:
        for suffix, shape in zip(("body", "light", "dark", "zones"), panel(tab)):
            yield name + suffix, shape


def _arrays(shape):
    if shape.status() != m.Error.NoError or shape.is_empty() or shape.volume() <= 0:
        raise ValueError(f"Invalid board mesh ({shape.status()})")
    mesh = shape.to_mesh()
    return np.asarray(mesh.vert_properties[:, :3]), np.asarray(mesh.tri_verts)


def generate(output_dir):
    """Write all 14 unique object fragments, using the slicer's local coordinates."""
    dest = Path(output_dir)
    dest.mkdir(parents=True, exist_ok=True)
    for name, shape in _parts():
        vertices, triangles = _arrays(shape)
        vv = "".join('<vertex x="%.9g" y="%.9g" z="%.9g"/>\n' % tuple(v) for v in vertices.tolist())
        ff = "".join('<triangle v1="%d" v2="%d" v3="%d"/>\n' % tuple(t) for t in triangles.tolist())
        uid = uuid5(NAMESPACE_URL, "forma/chess/board/" + name)
        fragment = (
            f'<object id="1" type="model" p:UUID="{uid}"><mesh><vertices>\n{vv}'
            f"</vertices><triangles>\n{ff}</triangles></mesh></object>\n"
        )
        (dest / f"{name}.xml").write_bytes(fragment.encode("utf-8"))
