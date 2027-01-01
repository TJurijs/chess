"""Forma turning profiles and carving tools in millimetres."""

import numpy as np
from manifold3d import CrossSection, Manifold as M


class Lathe:
    def __init__(self, *pts):
        self.pts = list(pts)

    def l(self, *pts):
        self.pts.extend(pts)

    def b(self, c1, c2, end, n=16):
        a, b, c, d = np.asarray([self.pts[-1], c1, c2, end], float)
        for t in np.linspace(0, 1, n + 1)[1:]:
            u = 1 - t
            self.l(tuple(u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d))

    def turn(self, res=256):
        p = list(self.pts)
        if p[-1][0] != 0:
            p.append((0, p[-1][1]))
        return CrossSection([p]).revolve(res)


def foot(d, plinth, outer, round_z):
    """Flat shoe, small V fillet, convex lower roll. Each turned part has its own ogee."""
    r = d / 2
    p = Lathe((0, 0), (r - 0.45, 0))
    p.b((r - 0.17, 0), (r, 0.13), (r, 0.39), 7)
    p.l((r, plinth - 0.35))
    p.b((r, plinth - 0.08), (r - 0.15, plinth), (r - 0.38, plinth), 7)
    p.l((outer - 1.11, plinth))
    p.b((outer - 1.33, plinth), (outer - 1.32, plinth + 0.16), (outer - 1.11, plinth + 0.27), 6)
    p.b((outer - 0.26, plinth + 0.71), (outer, round_z - 1.26), (outer, round_z))
    return p


def knight_base():
    p = foot(33, 4.1, 16.43, 8.35)
    p.b((16.43, 11.21), (13.20, 13.55), (11.79, 16.52), 24)
    p.b((11.62, 16.87), (11.47, 17.34), (10.85, 17.44), 9)
    p.l((10.46, 17.52))
    p.b((10.09, 17.6), (10.03, 17.68), (10.03, 17.9), 6)
    p.l((10.03, 18.09))
    p.b((10.03, 18.38), (10.38, 18.6), (10.76, 18.85), 6)
    p.b((11.42, 19.26), (11.44, 19.52), (10.8, 19.69), 10)
    p.b((10.40, 19.80), (10.1, 19.81), (10.1, 20.0), 6)
    return p.turn()


def shoulder(p, lip, z, inner, c1, c2, neck, step):
    """Finish the bell with a small rolled arris and sweep up into the stem."""
    p.b((lip - 0.09, z - 1.52), (lip, z - 1.10), (lip, z - 0.57), 8)
    p.b((lip, z - 0.15), (lip - 0.29, z), (lip - 0.74, z), 9)
    p.l((inner + 0.33, z))
    p.b((inner + 0.11, z), (inner + 0.06, z + 0.05), (inner, z + 0.23), 6)
    p.b(c1, c2, (neck, step - 0.38), 48)


def collar(p, sleeve, step, plate, top, thick, upper=None, band=None):
    """Fitted sleeve, curved underside of the lip and flat upper ring."""
    p.l((sleeve - 0.23, step + 0.24))
    p.b((sleeve - 0.07, step + 0.34), (sleeve, step + 0.44), (sleeve, step + 0.61), 6)
    bottom = top - thick
    # Inset ramp under the lip. Limit radial growth to about 0.21 per fine layer.
    cove = (plate - sleeve) / 1.62 + 0.48
    p.b(
        (sleeve, step + 0.77),
        (sleeve - 0.095, bottom - cove - 0.17),
        (sleeve - 0.08, bottom - cove),
        10,
    )
    p.b(
        (sleeve - 0.04, bottom - cove + 0.66),
        (sleeve + 0.57, bottom - cove + 1.00),
        (plate - 0.32, bottom + 0.03),
        19,
    )
    p.b((plate - 0.1, bottom + 0.16), (plate, bottom + 0.24), (plate, bottom + 0.47), 7)
    p.l((plate, top - 0.32))
    p.b((plate, top - 0.09), (plate - 0.11, top), (plate - 0.35, top), 7)
    if upper is None:
        return
    p.b((plate - 0.89, top + 0.07), (upper + 0.70, top + 0.16), (upper + 0.32, top + 0.17), 9)
    p.b((upper + 0.11, top + 0.18), (upper, top + 0.25), (upper, top + 0.46), 5)
    p.l((upper, band - 0.38))
    p.b((upper, band - 0.11), (upper - 0.12, band), (upper - 0.44, band), 7)


def pawn():
    p = foot(30, 3.8, 14.67, 7.23)
    p.b((14.67, 10.06), (11.31, 12.10), (10.99, 14.66), 21)
    shoulder(p, 11.06, 16.21, 9.43, (6.97, 21.15), (4.55, 27.07), 5.14, 33.36)
    collar(p, 6.22, 33.36, 10.54, 39.41, 1.87)
    p.b((9.08, 39.58), (7.57, 39.77), (6.96, 39.80), 11)
    p.b((6.76, 39.81), (6.67, 39.93), (6.67, 40.22), 7)
    p.b((6.67, 41.07), (6.52, 41.17), (5.87, 41.38), 12)
    p.b((5.66, 41.45), (5.58, 41.58), (5.76, 41.75), 5)
    p.b((7.43, 43.32), (8.27, 45.30), (8.27, 48.31), 31)
    p.b((8.27, 52.95), (4.79, 56), (0, 56), 37)
    return p.turn()


def rook():
    p = foot(36, 3.56, 17.89, 6.74)
    p.b((17.89, 9.34), (13.16, 12.20), (12.97, 15.95), 25)
    shoulder(p, 13.07, 17.47, 11.92, (9.71, 23.93), (8.33, 33.22), 9.19, 43.72)
    collar(p, 10.32, 43.72, 13.58, 50.00, 2.77)
    p.l((12.37, 50.0))
    p.b((12.16, 50), (12.07, 50.12), (12.07, 50.34), 6)
    p.l((12.07, 60.70))
    p.b((12.07, 60.9), (11.98, 61), (11.75, 61), 7)
    p.l((9.61, 61))
    p.b((9.36, 61), (9.30, 60.97), (9.30, 60.72), 5)
    p.l((9.30, 55.25))
    p.b((9.30, 54.95), (9.15, 54.68), (8.5, 54.68), 5)
    slot = Lathe((-1.14, 64), (-1.14, 58.41))
    slot.b((-1.14, 58.10), (-1.0, 58.02), (-0.81, 58.02), 6)
    slot.l((0.81, 58.02))
    slot.b((1.0, 58.02), (1.14, 58.10), (1.14, 58.41), 6)
    slot.l((1.14, 64))
    m = (
        CrossSection([slot.pts])
        .extrude(34)
        .translate((0, 0, -17))
        .rotate((90, 0, 0))
        .scale((0.90, 1, 1))
    )
    return p.turn() - m - m.rotate((0, 0, 60)) - m.rotate((0, 0, 120))


def bishop():
    p = foot(34, 3.12, 16.78, 5.58)
    p.b((16.78, 8.69), (11.20, 11.93), (11.20, 15.16), 25)
    shoulder(p, 11.39, 17.37, 9.94, (7.24, 24.38), (5.84, 31.40), 6.48, 40.83)
    collar(p, 7.40, 40.83, 10.68, 47.14, 2.00, 8.61, 49.36)
    p.l((7.63, 49.36))
    p.b((7.31, 49.36), (7.11, 49.62), (7.11, 50.07), 8)
    p.b((7.11, 54.87), (9.75, 58.51), (9.75, 63.57), 25)
    p.b((9.75, 68.41), (6.32, 72.08), (2.19, 73.64), 30)
    p.b((1.99, 73.69), (1.92, 73.85), (2.09, 74.07), 6)
    p.l((3.07, 75.21))
    p.b((3.26, 75.43), (3.25, 75.68), (3.01, 75.91), 6)
    p.b((2.44, 76.45), (1.05, 77), (0, 77), 15)
    slit = M.cube((1.49, 26, 18)).translate((-0.745, -13, 0)).rotate((0, -16.60, 0))
    eye = M.cylinder(26, 1.33, -1, 96, True).rotate((90, 0, 0))
    return p.turn() - ((slit + eye).translate((-1.30, 0, 59.77)))


def queen(heavy=False):
    p = foot(37, 3.65, 18.07, 7.32)
    if heavy:
        # Carry the full hex clearance through the mouth at Z14.60.
        p.b((18.07, 11.22), (15.64, 15.45), (13.85, 17.29), 32)
        p.b((13.36, 17.79), (13.10, 18.03), (13.02, 18.20), 7)
    else:
        p.b((18.07, 11.06), (13.74, 13.43), (13.03, 18.05), 25)
    shoulder(p, 13.02, 19.70, 11.56, (8.21, 28.46), (5.84, 41.26), 7.42, 51.05)
    collar(p, 8.48, 51.05, 12.25, 58.17, 2.1, 8.20, 61.08)
    p.l((7.53, 61.08))
    p.b((7.30, 61.08), (7.13, 61.18), (7.13, 61.82), 9)
    p.b((7.13, 66.68), (8.87, 72.51), (10.75, 74.29), 34)
    p.b((11.39, 74.9), (12.47, 75.38), (12.47, 76.11), 13)
    p.b((12.47, 76.47), (11.54, 77.57), (11.1, 77.57), 13)
    p.b((10.28, 77.57), (9.08, 76.14), (8.21, 76.04), 14)
    p.b((7.06, 75.91), (6.37, 78.70), (2.77, 79.58), 20)
    p.b((2.47, 79.65), (2.38, 79.79), (2.57, 80.03), 7)
    p.l((3.62, 81.49))
    p.b((3.94, 81.93), (3.86, 82.30), (3.50, 82.54), 9)
    p.l((1.72, 83.8))
    p.b((1.53, 83.94), (1.32, 84), (1.13, 84), 7)
    cup = p.turn(320)
    # Round-bottomed scallops cut around the turned lip at an outward tilt.
    scoop = (
        M.sphere(1, 100).scale((4.73, 3.27, 2.70)).rotate((0, 9, 0)).translate((12.18, 0, 78.01))
    )
    for angle in range(0, 360, 36):
        cup = cup - scoop.rotate((0, 0, angle + 18))
    return cup


def king(heavy=False):
    p = foot(39, 3.43, 19.28, 6.99)
    if heavy:
        p.b((19.28, 11.02), (16.98, 13.29), (14.92, 16.05), 27)
        p.b((14.58, 16.51), (14.29, 16.77), (14.18, 17.00), 7)
    else:
        p.b((19.28, 10.22), (14.54, 13.17), (14.13, 16.91), 28)
    shoulder(p, 14.14, 18.52, 12.73, (9.03, 29.28), (7.42, 39.88), 8.09, 53.42)
    collar(p, 8.99, 53.42, 12.99, 61.32, 2.2, 9.11, 64.04)
    p.l((8.16, 64.04))
    p.b((7.93, 64.04), (7.79, 64.17), (7.79, 64.46), 8)
    p.b((7.79, 69.28), (13.27, 73.75), (13.27, 77.49), 33)
    p.b((13.27, 82.14), (9.48, 82.69), (3.3, 84.29), 31)
    p.b((2.97, 84.37), (2.70, 84.39), (2.68, 84.72), 7)
    orb = p.turn(320)
    # A V-edged wheel creates eight pointed almond cuts, strongest at mid-height.
    # The upper crown drops away from the cutter to give a definite top point.
    wheel = Lathe((0, -4), (5.28, -4), (8.93, -0.25))
    wheel.b((9.18, 0), (9.18, 0), (8.93, 0.25), 8)
    wheel.l((5.28, 4), (0, 4))
    cutter = wheel.turn(240).rotate((90, 0, 0)).scale((1, 0.89, 1)).translate((20.18, 0, 78.52))
    for i in range(8):
        orb = orb - cutter.rotate((0, 0, 45 * i))
    # A wide blank with a very shallow central arris and radiused outer edges.
    a = Lathe((2.40, 83.68), (3.24, 84.26), (6.06, 85.98))
    a.b((6.31, 86.14), (6.39, 86.22), (6.39, 86.48), 6)
    a.l((6.39, 90.01))
    a.b((6.39, 90.31), (6.34, 90.44), (6.02, 90.54), 6)
    a.l((2.08, 91.74), (1.90, 91.94))
    section = CrossSection([a.pts + [(-x, z) for x, z in reversed(a.pts)]])
    bar = section.extrude(5.2).translate((0, 0, -2.60)).rotate((90, 0, 0))
    plan = [
        (0, -2.54),
        (6.14, -1.89),
        (6.30, -1.77),
        (6.39, -1.60),
        (6.39, 1.60),
        (6.30, 1.77),
        (6.14, 1.89),
        (0, 2.54),
    ]
    block = CrossSection([plan + [(-x, y) for x, y in plan[-2:0:-1]]])
    bar = bar ^ block.extrude(9.4).translate((0, 0, 83.74))
    crown = Lathe((0, 91.45), (1.90, 91.45), (2.04, 91.71))
    crown.b((2.38, 92.24), (2.97, 93.62), (3.07, 94.42), 16)
    crown.b((3.11, 94.76), (2.92, 95), (2.52, 95), 9)
    return orb + bar + crown.turn()
