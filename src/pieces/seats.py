"""Captive nut geometry for the finished pieces and plate 02."""

from functools import lru_cache
from math import sqrt

import manifold3d as m
from manifold3d import Manifold as M
import numpy as np


NUT = dict(pawn=10, rook=12, bishop=12, knight=12, king=16, queen=16)
SAMPLES = {10: "pawn", 12: "rook", 16: "king"}

# The flats here are measured hardware sizes. The three ribs carry the load.
ACROSS_FLATS = {10: 16.80, 12: 18.80, 16: 23.70}
POST_DIAMETER = {10: 6.40, 12: 8.00, 16: 10.80}
DEPTH = {10: 8.04, 12: 9.84, 16: 12.72}
RIM = {10: 11.60, 12: 11.60, 16: 14.60}
FLOOR = {n: round(z - DEPTH[n], 2) for n, z in RIM.items()}
PRESS = 0.18
CLEARANCE = 0.50

# Give all test coupons the same pause by extending the foot at the shoe.
TEST_RIM = 14.60
TEST_CAP = 0.96
LIFT = {n: round(TEST_RIM - z, 2) for n, z in RIM.items()}


def _ribs(n, flat):
    tip = ACROSS_FLATS[n] / 2 - PRESS
    side = flat / 2
    # Ramp in over 0.96 mm, hold contact for 2.4 mm, then taper over 0.8 mm.
    points = []
    start = 1.92
    end = start + 2.4
    for z, r in [(start - 0.96, side), (start, tip), (end, tip), (end + 0.8, side)]:
        points += [(r, -0.23, z), (r, 0.23, z), (side + 0.22, 1.05, z), (side + 0.22, -1.05, z)]
    rib = M.hull_points(points)
    return M.batch_boolean([rib.rotate((0, 0, a)) for a in (0, 120, 240)], m.OpType.Add)


@lru_cache(maxsize=6)
def cavity(n, sample=False):
    """Negative volume around the nut, excluding the bridge post and grips."""
    flat = ACROSS_FLATS[n] + CLEARANCE
    h = DEPTH[n]
    block = M.cylinder(h, flat / sqrt(3), quality=6).rotate((0, 0, 30))
    post = M.cylinder(h + 0.20, POST_DIAMETER[n] / 2, quality=120).translate((0, 0, -0.10))
    hole = (block - post - _ribs(n, flat)).translate((0, 0, round(FLOOR[n] + LIFT[n], 2)))
    if not sample:
        hole = hole.translate((0, 0, -LIFT[n]))
    top = TEST_RIM if sample else RIM[n]
    assert np.allclose(hole.bounding_box()[2::3], [top - h, top], atol=1e-6)
    assert hole.status() == m.Error.NoError and len(hole.decompose()) == 1
    return hole


def reinforcement(n, lift):
    """Modifier for five perimeters around the three grip roots."""
    return M.cylinder(2.64, 19.65, quality=84).translate((0, 0, FLOOR[n] + lift + 1.80))


def close(solid, hole):
    """Insert a reversed inner shell without re-triangulating the carved surface."""
    assert abs((hole - solid).volume()) < 1e-5
    outer, inner = solid.to_mesh(), hole.to_mesh()
    vertices = np.vstack([outer.vert_properties, inner.vert_properties])
    faces = np.vstack([outer.tri_verts, inner.tri_verts[:, ::-1] + solid.num_vert()])
    result = M(m.Mesh(vertices, faces))
    assert result.status() == m.Error.NoError
    assert abs(result.volume() + hole.volume() - solid.volume()) < 0.001
    assert result.num_tri() == solid.num_tri() + hole.num_tri()
    return result


def test_base(skin, n):
    """Clip the original turned profile. Raise M10 and M12 by 3 mm."""
    dz = LIFT[n]
    end = round(TEST_RIM + TEST_CAP - dz, 2)
    chopped = skin.trim_by_plane((0, 0, -1), -end)
    if not dz:
        return chopped
    mesh = chopped.to_mesh()
    vertices = mesh.vert_properties.copy()
    use = vertices[:, 2] > 1.0
    z0 = vertices[~use, 2].max()
    z1 = vertices[use, 2].min()
    assert z0 < 0.4 and z1 > 2.6
    rings = (vertices[:, 2] == z0) | (vertices[:, 2] == z1)
    assert np.allclose(
        np.linalg.norm(vertices[rings, :2], axis=1), skin.bounding_box()[3], atol=2e-5
    )
    vertices[use, 2] += dz
    result = M(m.Mesh(vertices, mesh.tri_verts))
    assert result.status() == m.Error.NoError
    return result
