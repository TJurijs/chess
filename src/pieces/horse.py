"""Horse elevation study, millimetres. +X towards the muzzle and +Z up."""

import numpy as np
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes
import manifold3d as m


def _curve(*rows):
    a = np.array(rows)
    f = PchipInterpolator(*a.T)
    return lambda x: f(np.clip(x, a[0, 0], a[-1, 0])).astype(np.float32)


def _max(a, b, k=0.35):
    return np.maximum(a, b) + np.maximum(0, k - np.abs(a - b)) ** 2 / (4 * k)


def _min(a, b, k=0.35):
    return -_max(-a, -b, k)


# Elevations estimated from the two rows in the design reference.
# Abscissas are height here, then distance along the horse in the face curves.
_mane = _curve(
    (18, -10.0),
    (24, -15.0),
    (30, -16.81),
    (35, -18.31),
    (37.5, -18.84),
    (40, -18.93),
    (53, -18.99),
    (56.4, -19.02),
    (58, -18.97),
    (60, -18.62),
    (62, -17.98),
    (64, -16.93),
    (66, -15.48),
    (68, -13.53),
    (69.4, -12.06),
    (71, -10.2),
)
_throat = _curve(
    (28, 17.4),
    (31.20, 16.58),
    (31.55, 16.47),
    (32.0, 15.48),
    (33.0, 13.43),
    (34, 11.50),
    (35.2, 9.42),
    (36.35, 7.77),
    (38, 5.75),
    (40, 3.8),
    (42, 2.24),
    (44, 1.08),
    (46, 0.33),
    (48, 0.04),
    (50.5, 0.04),
    (51.8, 0.19),
    (55, 1.6),
)
_dome = _curve(
    (-12, 69.27),
    (-9.03, 69.41),
    (-7, 69.95),
    (-2.2, 70.28),
    (1.51, 69.86),
    (4.36, 69.58),
    (5.60, 69.24),
    (7.7, 68.0),
)
_ramp = _curve(
    (4.25, 71.16),
    (5.86, 69.26),
    (8.03, 66.58),
    (10.54, 63.83),
    (13.05, 61.53),
    (15.42, 59.56),
    (17.65, 57.91),
    (19.3, 56.88),
)
_jaw = _curve(
    (-4.34, 50.31),
    (0, 51.15),
    (3.8, 51.51),
    (6.37, 51.56),
    (8.25, 51.49),
    (9.28, 51.24),
    (10.07, 50.32),
    (10.53, 50.08),
    (12.28, 49.91),
    (15.67, 49.56),
    (16.82, 49.52),
    (19.1, 49.54),
)
_ear_back = _curve(
    (63, -7.95),
    (64.0, -8.07),
    (69.31, -9.17),
    (70.31, -8.68),
    (71.60, -7.69),
    (72.82, -6.27),
    (73.55, -4.98),
    (73.98, -3.98),
    (74.4, -2.15),
)


def _field(x, y, z):
    # Turned plinth. The volume is cut back on each side so the cheek
    # emerges continuously from a deep arc in the conical breast.
    r = np.hypot(x, y)
    stem = _min(r - 10.12 - 0.56 * (z - 20), r - 11.2 - 1.60 * (z - 21.51), 0.52)
    stem = np.maximum(19.62 - z, stem)
    stem = _max(stem, r - 15.06 - 0.229 * (z - 24.0) - _max(0, z - 31.3, 4) * 0.123, 0.36)
    # Centre of the throat flows up from the broad oval of the shoulder.
    side = y - 5.06 - 0.01235 * np.maximum(0, 44 - z) ** 2.44
    side = side + 0.0285 * np.maximum(x - 0.8, 0) ** 2 * np.clip((45 - z) / 12, 0, 1)
    # A gentle transverse curve carries the side into the lower edge of the mane.
    blend = np.clip((48 - z) * 0.10, 0, 1)
    side += 0.0017 * np.maximum(0, -x - 0.5) ** 2 * blend**2 * (3.0 - 2.0 * blend)
    side += 0.039 * np.maximum(0, x - 3.1)
    neck = x - _throat(z)

    # A long shallow bevel under the jaw catches the light on the cheek.
    ramp = _ramp(x)
    low = _jaw(x)
    muzzle = _max(z - ramp, low - z, 0.50)
    muzzle = _max(muzzle, x - 17.70 + 0.011 * (z - 52), 0.60)
    muzzle = _max(muzzle, -4.56 - x, 0.62)
    step = np.minimum(x - 16.35, 50.53 - z)
    muzzle = _max(muzzle, step, 0.27)
    undercut = np.clip(1 - ((x - 6.92) / 6.92) ** 2, 0, 1)
    lower_plane = low - z + 2.7 * undercut + 1.72 * (y - 4.95)
    muzzle = _max(muzzle, np.minimum(np.minimum(x - 0.10, 13.60 - x), lower_plane), 0.68)
    # Fulcrum at the brow, a tapering flat crest and a squared-off nose.
    cut = 0.79 * (z - ramp) + 1.71 * (y - 2.47)
    muzzle = _max(muzzle, np.minimum(cut, 0.94 * (x - 3.70) - 0.40 * (z - 65.18)), 0.28)
    muzzle = _max(muzzle, y - 3.16 + 0.86 * (x - 17.54), 0.44)
    bust = _min(neck, muzzle, 0.86)
    bust = _max(bust, z - _dome(x), 0.89)

    # Ears have a short horizontal edge before rolling into the nape.
    ear = _max(x + 1.92 + 0.027 * (z - 71.5), _ear_back(z) - x, 0.27)
    ear = _max(ear, z - 74, 0.51)
    ear = _max(ear, 64.1 - z, 0.24)
    ear = _max(ear, 1.80 - y, 0.45)
    bust = _min(bust, ear, 0.51)
    bust = _max(bust, side, 0.54)

    # The gauge of the mane narrows towards the rear, with a folded
    # bevel at the transition from the cheek to the engraved plane.
    rear = _mane(z)
    run = x - rear
    bevel_width = 3.80 + 0.068 * (z - 49) - 0.283 * np.maximum(0, z - 59)
    folded = _min(y - 1.42 - 0.49 * run, y - 3.08 - 2.55 * (run - bevel_width), 0.23)
    # Taper the return behind each ear into the rake of the comb.
    relief = np.minimum(y - 2.75, _ear_back(z) - x - 0.31)
    folded = _max(folded, np.minimum(relief, z - 64.24 + 0.80 * (x + 8.22)), 0.42)
    # Keep the comb from nicking the outer rim of the two rounded ears.
    folded = _min(folded, _max(_ear_back(z) - x, 68.12 - z, 0.36), 0.26)
    # Below the first incision a clean, straight keel runs into the breast.
    folded -= 0.31 * np.maximum(0, 37.7 - z) ** 2
    # Flutes are individual knife cuts, tapering to a fine point.
    rise = np.maximum(0, z - 57)
    arc = z - 42.72 + 0.025 * rise * rise
    tick = np.abs((arc + (0.17 + 0.047 * rise) * run + 0.767) % 1.534 - 0.767)
    wedge = np.minimum(0.287 - tick - 0.091 * run, np.minimum(z - 42.10, 69.2 - z))
    plane = _max(folded, -run, 0.29)
    plane = _max(plane, np.minimum(2.4 * wedge, y - 1.06 - 0.425 * run), 0.106)
    bust = _max(bust, plane, 0.32)
    # Slit rising from the throat. Its two sides converge inside the cheek.
    slash = np.abs(z - 50.71 + 0.438 * x) - 0.493 - 0.061 * x
    slash = _max(slash, -6.33 - x, 0.50)
    slash = _max(slash, x - 0.51, 0.24)
    slash = _max(slash, 3.33 - y - 0.18 * x, 0.36)
    bust = _max(bust, -slash, 0.17)
    return _max(bust, stem, 0.21)


def _horse(step=0.125):
    x = np.arange(-20.4, 19.7, step, dtype=np.float32)
    y = np.arange(0, 17.9, step, dtype=np.float32)
    z = np.arange(18.86, 75.2, step, dtype=np.float32)
    half = np.empty((len(x), len(y), len(z)), np.float32)
    for i in range(0, len(z), 18):
        half[:, :, i : i + 18] = _field(
            x[:, None, None], y[None, :, None], z[None, None, i : i + 18]
        )
    volume = np.concatenate((half[:, :0:-1, :], half), axis=1)
    del half
    v, f, _, _ = marching_cubes(volume, level=0, spacing=(step,) * 3, allow_degenerate=False)
    v += (x[0], -step * (len(y) - 1), z[0])
    mesh = m.Mesh(
        np.ascontiguousarray(v, dtype=np.float32), np.ascontiguousarray(f, dtype=np.uint32)
    )
    horse = m.Manifold(mesh).simplify(0.00009)
    if horse.status() != m.Error.NoError or horse.volume() <= 0:
        raise ValueError(f"Bad horse: {horse.status()}, volume {horse.volume()}")
    return horse.scale((1.0, 1.0, 74.0 / horse.bounding_box()[-1]))


def make_knight():
    from .turn import knight_base

    return knight_base() + _horse()
