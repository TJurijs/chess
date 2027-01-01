"""Read-only prime tower clearance audit for Bambu P1S chess G-code.
Measures nominal widths expanded into XY bounds on all layers and the
first-layer nozzle-load line, including the prime tower's generated brim.
Conservative lower bounds for oblique lines and arcs, not print tolerances.
"""

import math
import re
import zipfile
from collections import defaultdict

import numpy as np

V = re.compile(r"([XYZIJE])(-?[\d.]+)")


def paths(text):
    pre, txt = text.split("; CHANGE_LAYER", 1)
    txt = txt.split("; MACHINE_END_GCODE_START")[0]
    assert "M83" in pre and "\nM82" not in txt
    out = defaultdict(list)
    x = y = z = 0.0
    layer = -1.0
    w = 0.42
    role = "load"
    mode = False
    tower = False
    returning = False
    for cmd in (pre.split(";===== nozzle load line ", 1)[1] + "\n" + txt).splitlines():
        if cmd.startswith("; FEATURE: "):
            role = cmd.split(": ", 1)[1].strip()
        if cmd.startswith("; Z_HEIGHT: "):
            layer = float(cmd.split(": ", 1)[1])
        if cmd.startswith("; LINE_WIDTH: "):
            w = float(cmd.split(": ", 1)[1])
        if cmd.startswith("; WIPE_TOWER_START"):
            tower = True
        if cmd.startswith("; WIPE_TOWER_END"):
            tower = returning = False
        if cmd.startswith("; FilamentChangeGCodeEnd"):
            returning = True
        if cmd.startswith("G90"):
            mode = False
        if cmd.startswith("G91"):
            mode = True
        if not cmd.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            continue
        vs = {k: float(v) for k, v in V.findall(cmd.split(";")[0])}
        a, b, c = x, y, z
        x, y, z = [
            vs.get(k, r if not mode else 0) + (r if mode else 0) for k, r in zip("XYZ", (a, b, c))
        ]
        e = vs.get("E", 0.0)
        if e <= 0:
            # Include every return move that touches the object plane.
            if returning and min(z, c) < layer + 0.001:
                if cmd[1] in "23":
                    cx, cy = a + vs.get("I", 0.0), b + vs.get("J", 0.0)
                    r = math.hypot(a - cx, b - cy)
                    out["return"].append((cx - r, cy - r, cx + r, cy + r, layer))
                elif c > layer + 0.001:
                    out["return"].append((x, y, x, y, layer))
                else:
                    out["return"].append((min(a, x), min(b, y), max(a, x), max(b, y), layer))
            continue
        if (x, y) == (a, b):
            continue
        if layer == -1:
            radius = (
                math.pi * 0.875**2 * e / math.hypot(x - a, y - b) / 0.2 + 0.2 * (1 - math.pi / 4)
            ) / 2
            key = "load"
        else:
            assert tower == (role == "Prime tower"), (cmd, role, layer, tower)
            radius = w / 2
            key = "tower" if tower else "part"
        if cmd[1] in "23":
            cx, cy = a + vs.get("I", 0.0), b + vs.get("J", 0.0)
            theta = math.atan2(b - cy, a - cx)
            sign = 1 if cmd[1] == "3" else -1
            arc = sign * (math.atan2(y - cy, x - cx) - theta) % (math.pi * 2)
            r = math.hypot(a - cx, b - cy)
            xx = [a, x]
            yy = [b, y]
            for i in range(4):
                t = i * math.pi / 2
                if sign * (t - theta) % (2 * math.pi) <= arc:
                    xx.append(cx + r * math.cos(t))
                    yy.append(cy + r * math.sin(t))
            aa, bb, cc, dd = min(xx), min(yy), max(xx), max(yy)
        else:
            aa, bb, cc, dd = min(a, x), min(b, y), max(a, x), max(b, y)
        out[key].append((aa - radius, bb - radius, cc + radius, dd + radius, layer))
    return {k: np.asarray(p) for k, p in out.items()}


def bounds(m):
    return np.r_[m[:, :2].min(axis=0), m[:, 2:4].max(axis=0)]


def distance(m, r):
    return np.hypot(
        np.maximum(0, np.maximum(m[:, 0] - r[2], r[0] - m[:, 2])),
        np.maximum(0, np.maximum(m[:, 1] - r[3], r[1] - m[:, 3])),
    )


def pair(m, b):
    return min(distance(m, r).min() for r in b)


def inside(q):
    return min(q[0], q[1] + 2.0, 256.0 - q[2], 254.0 - q[3])


def plate(f, n):
    t = f.read("Metadata/plate_%s.gcode" % n).decode()
    assert "; WIPE_TOWER_START" in t, ("Missing tower", n)
    q = paths(t)
    m, b, load = [q[k] for k in ("part", "tower", "load")]
    g = bounds(b)
    p = bounds(m)
    gap = distance(m, g)
    first = gap[m[:, 4] < 0.201].min()
    later = b[b[:, 4] > 0.201]
    no_brim = distance(m, bounds(later)).min() if len(later) else float("nan")
    cut = np.array([0.0, -2.0, 18.0, 26.0])
    print(
        f"P{n:02d} tower bounds on Studio bed {g + [0.0, 2.0, 0.0, 2.0]} body {p + [0.0, 2.0, 0.0, 2.0]}, tower Z {b[:, 4].max():.2f}"
    )
    print(
        f" gap {gap.min():.3f} first {first:.3f} after brim {no_brim:.3f} load->tower {pair(b, load):.3f} load->part {pair(m, load):.3f} bed-edge t {inside(g):.3f} p {inside(p):.3f} exclude t {distance(b, cut).min():.3f} p {distance(m, cut).min():.3f} tool return {pair(m, q['return']):.3f}"
    )
    if n in [3, 6]:
        tab = m[(m[:, 1] < p[1] + 11.0)]
        print(" lateral tabs", round(float(distance(tab, g).min()), 3))
    assert (
        min(
            gap.min(),
            inside(p),
            inside(g),
            pair(b, load),
            pair(m, load),
            distance(b, cut).min(),
            distance(m, cut).min(),
            pair(m, q["return"]),
        )
        > 0
    )


def verify(path):
    with zipfile.ZipFile(path) as f:
        for i in [1, 3, 4, 5, 6, 8, 11]:
            plate(f, i)
    print("PASS. Prime towers clear their models, bed cutouts and load lines.")
