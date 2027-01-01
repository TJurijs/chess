"""Sub-layer extrusion paths, insert footprints and fill tests. All distances in mm."""

import re

import numpy as np
from scipy.spatial import cKDTree

MOTION = re.compile(
    r"^G([123]) X([-\d.]+) Y([-\d.]+)([^\n]*)|^; (FEATURE|LINE_WIDTH): (.*)|^T([0-3])\s*$", re.M
)
PATH = re.compile(r"^G[123] X[\d.-]+ Y[\d.-]+ .*?E[\d.]", re.M)


def samples(layer, origin, tool=0, step=0.13, feature_test=None):
    """Interpolate straight and circular positive-E moves with feature and width."""
    prev = None
    spans = []
    feature = ""
    width = 0.42
    for cmd, x, y, extra, key, val, t in MOTION.findall(layer):
        if t:
            tool = int(t)
        elif key == "FEATURE":
            feature = val.strip()
        elif key == "LINE_WIDTH":
            width = float(val)
        else:
            end = (float(x) - origin[0], float(y) - origin[1])
            if prev is not None and re.search(r" E[.\d]", extra):
                turn, i, j = 0, 0.0, 0.0
                if cmd in "23":
                    turn = 1 if cmd == "3" else -1
                    i, j = map(float, re.search(r"I([-\d.]+) J([-\d.]+)", extra).groups())
                spans.append(
                    (
                        *prev,
                        *end,
                        turn,
                        i,
                        j,
                        width / 2,
                        feature_test(feature) if feature_test else feature == "Bridge",
                        tool,
                    )
                )
            prev = end
    assert spans, origin
    x, y, a, b, turn, i, j, r, bridge, tools = np.asarray(spans).T
    length = np.hypot(a - x, b - y)
    arc = np.flatnonzero(turn)
    start = np.arctan2(-j, -i)
    delta = np.zeros_like(start)
    delta[arc] = np.mod((np.arctan2(b - y - j, a - x - i) - start)[arc], turn[arc] * 2 * np.pi)
    radius = np.hypot(i, j)
    length[arc] = np.abs(delta[arc]) * radius[arc]
    count = np.maximum(1, np.ceil(length / step).astype(int))
    k = np.repeat(np.arange(len(count)), count + 1)
    frac = (np.arange(len(k)) - np.repeat(np.cumsum(count + 1) - count - 1, count + 1)) / count[k]
    xx = x[k] + frac * (a - x)[k]
    yy = y[k] + frac * (b - y)[k]
    sel = np.flatnonzero(turn[k])
    m = k[sel]
    theta = start[m] + frac[sel] * delta[m]
    xx[sel] = x[m] + i[m] + radius[m] * np.cos(theta)
    yy[sel] = y[m] + j[m] + radius[m] * np.sin(theta)
    return xx, yy, r[k], bridge[k].astype(bool), tools[k]


def layers(f, plate):
    """Group each layer, retaining the line width and feature carried across its boundary."""
    data = f.read(f"Metadata/plate_{plate}.gcode").decode()
    out = {}
    inherited = {}
    for block in data.split("; CHANGE_LAYER")[1:]:
        z = round(float(re.search("Z_HEIGHT: ([0-9.]+)", block)[1]), 3)
        assert z not in out
        out[z] = "".join(v + "\n" for v in inherited.values()) + block
        for key in ("FEATURE", "LINE_WIDTH"):
            vals = re.findall("(?m)^; " + key + ": .+", block)
            if vals:
                inherited[key] = vals[-1]
    return out


def check_fill(p, xx, yy, tag, bridge=False):
    """Require dense extrusion across each tested face on a 0.3 mm XY grid.

    Beside detecting holes, check that the first suspended paths are bridges.
    """
    x, y, w, b, _ = p
    bounds = (abs(x - xx.mean()) < np.ptp(xx) + 2) & (abs(y - yy.mean()) < np.ptp(yy) + 2)
    q = np.column_stack((xx, yy))
    d, j = cKDTree(np.column_stack((x[bounds], y[bounds]))).query(q)
    error = d - w[bounds][j]
    assert error.max() < 0.33 and np.quantile(error, 0.99) < 0.12, (
        tag,
        "coverage",
        error.max(),
        np.quantile(error, 0.99),
    )
    if bridge:
        share = b[bounds][j].mean()
        assert share > 0.70, (tag, "bridge fraction", share)


def grid(x, y):
    xx, yy = np.meshgrid(np.arange(-x, x, 0.3), np.arange(-y, y, 0.3))
    return xx.ravel(), yy.ravel()


def distance(n, x, y):
    if n == "W10":
        return np.hypot(x, y)
    return np.maximum(abs(x), 0.5 * abs(x) + np.sqrt(0.75) * abs(y))


MACRO = "M400\nG91\nG1 Z80 F720\nG90\nM83\nM400\nM400 U1\nG91\nG1 Z-80 F600\nG90\nM83\nM400\n"

# Width, bore, thickness, pocket width, depth, post diameter, rib grip.
GEOM = {
    "W10": (29.80, 10.50, 2.30, 30.30, 2.50, 7.60, 29.65),
    "disc": (8.0, 0.0, 2.60, 8.50, 2.80, 0.0, 7.85),
}


def extrema(vals):
    return f"{min(vals):.3f}..{max(vals):.3f}"


def check_insert(P, rim, previous, lids, label, cx, cy, phase=0):
    width, bore, height, pocket, depth, post, grip = GEOM[label]
    seat = round(rim - depth, 3)
    assert seat in P, (label, "missing seat level", seat, list(P))
    margin = previous - seat - height
    assert margin > 0.095, (label, "protrudes at pause", margin)
    tag = (label, cx, cy)
    radius = pocket / 2.0
    gx, gy = grid(radius, radius * 1.16)
    gd = np.hypot(gx, gy)
    # Verify a dense horizontal seating land and the upward closure over the metal.
    annulus = (gd < radius - 0.45) & (np.hypot(gx, gy) > post / 2 + 0.5)
    check_fill(P[seat], gx[annulus] + cx, gy[annulus] + cy, (tag, "seat"))
    check_fill(P[lids[0]], gx[annulus] + cx, gy[annulus] + cy, (tag, "bridge"), True)
    inner = (gd < radius - 0.28) & ((post == 0.0) | (np.hypot(gx, gy) > post / 2 + 0.1))
    for z in lids:
        layer = P[z]
        check_fill(layer, gx[inner] + cx, gy[inner] + cy, (tag, "cap", z))
    active = 3 if label != "disc" else 2
    angles = np.deg2rad(phase + np.arange(active) * (360.0 / active))
    root = depth - 0.8
    slope = 0.80
    lanes = [[] for _ in angles]
    ramps = [[] for _ in angles]
    clear, posts, entries = [], [], []
    last = seat
    for z in P:
        if not seat < z <= rim:
            continue
        X, Y, W = P[z][:3]
        mask = (abs(X - cx) < radius * 1.22 + 0.60) & (abs(Y - cy) < radius * 1.22 + 0.60)
        x, y, w = X[mask] - cx, Y[mask] - cy, W[mask]
        r = np.hypot(x, y)
        d = r
        core = r < post / 2 + 0.85
        if post:
            assert core.any(), (tag, z, "missing post")
            hub = 2 * (r[core] + w[core]).max()
            assert abs(hub - post) < 0.095, (tag, z, "post", hub)
            posts.append(hub)
        else:
            assert not core.any(), (tag, z, "magnet obstruction")
        tangents = np.arctan2(y[~core], x[~core])
        delta = np.abs((tangents[:, None] - angles[None, :] + np.pi) % (2 * np.pi) - np.pi)
        walls = d[~core] - w[~core]
        angles_clear = delta.min(axis=1) > np.deg2rad(14 if label == "disc" else 7)
        free_width = 2 * min(walls[angles_clear])
        assert abs(free_width - pocket) < 0.12, (tag, z, "wall intrusion", free_width)
        clear.append(free_width)
        for k, ang in enumerate(angles):
            use = delta[:, k] < np.deg2rad(12.0 if label == "disc" else 6.0)
            assert use.any(), (tag, z, k, "missing pressure land")
            dia = 2 * min(walls[use])
            t = np.clip(((z + last) / 2 - seat - root) / slope, 0.0, 1.0)
            expected = grip + (pocket - grip) * t
            assert abs(dia - expected) < 0.125, (tag, z, k, "rib", dia, expected)
            if z <= seat + root + 0.0001:
                assert dia < width and abs(dia - grip) < 0.085, (tag, z, k, "grip", dia)
                lanes[k].append(dia)
            if t > 0 and t < 1:
                ramps[k].append(dia)
            if z == previous:
                entries.append(dia)
                assert dia > width + 0.13, (tag, z, k, "entry", dia)
        last = z
    for i, land in enumerate(lanes):
        assert len(land) >= 5 and len(ramps[i]) >= 2, (tag, i, "missing lead", land, ramps[i])
        assert min(np.diff(ramps[i])) > -0.03, (tag, i, "taper", ramps[i])
    assert len(entries) == active
    hub = "none"
    if post:
        assert bore - max(posts) > 1.8, (tag, "post interference")
        hub = extrema(posts)
    print(
        f"{label} {cx:.2f},{cy:.2f}: seat {seat:.2f}, recess {margin:.2f}, gap {rim - seat - height:.2f}. Pocket {extrema(clear)}, post {hub}, {active} grip ribs {extrema(np.concatenate(lanes))}, entry {extrema(entries)}",
        flush=True,
    )
