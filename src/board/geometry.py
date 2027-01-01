"""Board and joint sample, in millimetres. Z zero touches the build plate.

The two tab quadrants print checks up. The sockets print checks down.
Both magnet and washer pockets therefore open at the same print height.
"""

from functools import lru_cache
from math import cos, pi, sin

import manifold3d as m

M = m.Manifold
CELL = 55.0
RIM = 10.0
SIZE = RIM + 4 * CELL
HEIGHT = 8.80
FACE = 0.60
LINE_GAP, LINE_WIDTH = 1.80, 1.30
STATIONS = (65.0, 165.0)
WASH_CENTRES = [
    (x, y) for x in (35.0, 115.0, 195.0) for y in (35.0, 115.0, 195.0) if (x, y) != (115.0, 115.0)
]

# Clearances and fit dimensions for the printed P1S parts.
OPEN_Z = 3.80
SLIDE_GAP = 0.20
LAND = round((HEIGHT - SLIDE_GAP) / 2, 2)
TAB = [(-0.5, 9.02), (0, 8.96), (9.65, 7.8), (11.8, 5.65)]
SOCKET = [(-0.50, 9.75), (0.0, 9.55), (1.2, 8.96), (9.8, 7.93), (12.10, 5.63)]
EXTENSION = TAB[-1][0]
TAB_AXIS, SOCKET_AXIS = 5.75, 6.25
MAG_DEPTH, MAG_BORE, MAG_GRIP = 2.80, 8.50, 7.85
MAG_SEAT = round(OPEN_Z - MAG_DEPTH, 2)
WASH_DEPTH, WASH_BORE, WASH_GRIP, POST = 2.50, 30.30, 29.65, 7.60
WASH_SEAT = round(OPEN_Z - WASH_DEPTH, 2)
LEAD = 0.80

# Test strips reproduce one sliding joint at full thickness.
WIDTH, HALF, WASH_X = 48.0, 22.0, -30.0


def union(items):
    return M.batch_boolean(list(items), m.OpType.Add)


def box(width, length, height, x, y, z):
    return M.cube((width, length, height)).translate((x, y, z))


def washer_ribs():
    points = []
    for z, r in [
        (-0.1, WASH_GRIP / 2),
        (WASH_DEPTH - LEAD, WASH_GRIP / 2),
        (WASH_DEPTH, WASH_BORE / 2),
    ]:
        points.extend(
            [
                (r, -0.23, z),
                (r, 0.23, z),
                (WASH_BORE / 2 + 0.24, 0.97, z),
                (WASH_BORE / 2 + 0.24, -0.97, z),
            ]
        )
    rib = M.hull_points(points).translate((0, 0, WASH_SEAT))
    return union(rib.rotate((0, 0, a)) for a in (0, 120, 240))


@lru_cache(maxsize=1)
def washer_pocket():
    """Negative volume around the bridge post, with three tapered grip ribs."""
    disc = M.cylinder(WASH_DEPTH, WASH_BORE / 2, quality=216).translate((0, 0, WASH_SEAT))
    pillar = M.cylinder(WASH_DEPTH + 0.2, POST / 2, quality=128).translate((0, 0, WASH_SEAT - 0.10))
    cut = disc - pillar - washer_ribs()
    assert cut.status() == m.Error.NoError and len(cut.decompose()) == 1
    return cut


def magnet_pocket(tab):
    """Opposed grip flats with an insertion taper on top."""
    pocket = M.cylinder(MAG_DEPTH, MAG_BORE / 2, quality=120)
    points = []
    for h, r in [
        (-0.1, MAG_GRIP / 2),
        (MAG_DEPTH - LEAD, MAG_GRIP / 2),
        (MAG_DEPTH, MAG_BORE / 2 - 0.02),
    ]:
        for x, y in [(-0.98, 4.45), (-0.23, r), (0.23, r), (0.98, 4.45)]:
            points.append((x, y, h))
    bump = M.hull_points(points)
    cut = pocket - bump - bump.mirror((0, 1, 0))
    return cut.translate((0, 0, OPEN_Z - MAG_DEPTH)).translate(
        (TAB_AXIS if tab else -SOCKET_AXIS, 0, 0)
    )


def joint(tab):
    """Add the solid tongue or cut the slot out of the mating panel."""
    path = TAB if tab else SOCKET
    region = m.CrossSection([[(x, -y) for x, y in path] + path[::-1]])
    if not tab:
        return region.extrude(HEIGHT - LAND + 1).mirror((1, 0, 0)).translate((0, 0, LAND))
    nose = [(EXTENSION - 0.4, LAND), (EXTENSION + 1, LAND), (EXTENSION + 1, LAND - 1.4)]
    bevel = M.hull_points([(x, y, z) for x, z in nose for y in (-10, 10)])
    return region.extrude(LAND) - bevel


def magnet_zone(tab):
    # Cover the full width of both flanks to reinforce them to five walls.
    x0, x1 = (-4.0, EXTENSION) if tab else (-15.75, 0.0)
    return box(x1 - x0, 23, MAG_DEPTH, x0, -11.5, MAG_SEAT)


def trim_edge(span, left, right):
    """Match the 0.08 mm inset of the opposing first layer at the play surface."""
    path = [
        (span, HEIGHT - 0.2),
        (span + 0.5, HEIGHT - 0.2),
        (span + 0.5, HEIGHT + 0.2),
        (span - 0.32, HEIGHT + 0.2),
    ]
    return M.hull_points([(x, y, z) for x in (left, right) for y, z in path])


def sample(tab):
    slab = box(WIDTH, 2 * HALF, HEIGHT, -WIDTH, -HALF, 0)
    if tab:
        solid = slab + joint(tab)
        edge = trim_edge(HALF, -WIDTH - 1, 1)
        ends = edge + edge.mirror((0, 1, 0))
        solid -= ends
    else:
        solid = slab - joint(tab)
    solid -= magnet_pocket(tab)
    solid -= washer_pocket().translate((WASH_X, 0, 0))
    check = box(WIDTH, HALF, FACE, -WIDTH, -HALF if tab else 0, HEIGHT - FACE if tab else 0)
    if tab:
        check -= ends
    body = solid - check
    sleeve = box(36, 36, WASH_DEPTH, -WIDTH, -18, WASH_SEAT)
    assert abs(body.volume() + check.volume() - solid.volume()) < 0.001
    return body, check, magnet_zone(tab) + sleeve


def blank():
    # Keep the inside seams square. Round only the outside corner.
    points = []
    for z, b in [(0, 0.6), (0.6, 0), (HEIGHT - 1.6, 0), (HEIGHT, 1.6)]:
        points.extend([(SIZE, SIZE, z), (b, SIZE, z), (SIZE, b, z)])
        for i in range(25):
            a = pi * (1 + i / 48)
            points.append((6 + (6 - b) * cos(a), 6 + (6 - b) * sin(a), z))
    return M.hull_points(points)


def checker(dark_at_origin):
    # Tiny corner flats prevent diagonal tiles touching along a single edge.
    k, n = 0.05, CELL
    tile = m.CrossSection(
        [[(0, k), (k, 0), (n - k, 0), (n, k), (n, n - k), (n - k, n), (k, n), (0, n - k)]]
    ).extrude(FACE)
    return union(
        tile.translate((RIM + CELL * i, RIM + CELL * j, 0))
        for i in range(4)
        for j in range(4)
        if (i + j) % 2 == (0 if dark_at_origin else 1)
    )


def keyline():
    inner, outer = LINE_GAP, LINE_GAP + LINE_WIDTH

    def bend(radius):
        return [
            (RIM + radius * cos(pi + i * pi / 48), RIM + radius * sin(pi + i * pi / 48))
            for i in range(25)
        ]

    path = [
        (RIM - outer, SIZE),
        *bend(outer),
        (SIZE, RIM - outer),
        (SIZE, RIM - inner),
        *reversed(bend(inner)),
        (RIM - inner, SIZE),
    ]
    return m.CrossSection([path]).extrude(FACE)


def on_edges(shape):
    """Two copies on each of the X and Y seams."""
    rotated = shape.rotate((0, 0, 90))
    return union(
        part
        for t in STATIONS
        for part in (shape.translate((SIZE, t, 0)), rotated.translate((t, SIZE, 0)))
    )


def oriented(shape, tab):
    return shape.mirror((0, 0, 1)).translate((0, 0, HEIGHT)) if tab else shape


def panel_stock(tab):
    slab = oriented(blank(), tab)
    ledges = on_edges(joint(tab))
    shell = slab + ledges if tab else slab - ledges
    wells = union(washer_pocket().translate((x, y, 0)) for x, y in WASH_CENTRES)
    return shell - wells - on_edges(magnet_pocket(tab))


def panel(tab):
    solid = panel_stock(tab)
    if solid.status() != m.Error.NoError or len(solid.decompose()) != 1:
        raise ValueError("Each quadrant must be one connected solid.")
    field = box(4 * CELL, 4 * CELL, FACE, RIM, RIM, 0.0)
    black, line = checker(tab), keyline()
    if tab:
        edge = trim_edge(SIZE, -1, SIZE + 1)
        trim = edge + edge.mirror((1.0, -1.0, 0.0))
        field, black, line = (oriented(a, tab) - trim for a in (field, black, line))
        solid -= trim
    light = field - black
    body = solid - field - line
    dark = black + line
    assert abs(solid.volume() - body.volume() - light.volume() - dark.volume()) < 0.005
    zones = on_edges(magnet_zone(tab)) + union(
        box(36, 36, WASH_DEPTH, x - 18.0, y - 18.0, WASH_SEAT) for x, y in WASH_CENTRES
    )
    # The slicer layout places the local origin near the far corner of the bed.
    return tuple(part.rotate((0, 0, 180)) for part in (body, light, dark, zones))
