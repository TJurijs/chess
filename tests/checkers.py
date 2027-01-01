"""Read the actual exported Bambu G-code, with no build scripts or CAD imports.

Coordinates are in the assembled board viewed from white. Use the specified
joint origin in machine coordinates. Do not fit, shift or scale trace positions
to match. Test all three checker layers and the physical face of each quadrant.
"""

import json
import re
import zipfile
from xml.etree import ElementTree as ET

import numpy as np

ORIGIN = (20.0, 18.0)  # nominal X20 Y20 with Studio Y offset of -2
QUADS = {3: (-1, -1), 4: (1, -1), 5: (-1, 1), 6: (1, 1)}
TOL = 0.010001
CELL = 55.0
IVORY = 2
BLACK = 3
TOOL = re.compile(r"^T([0-3])(?:\s|$)")
MOVE = re.compile(r"^G[0123]\s")
VALUE = re.compile(r"\b([XYEIJ])(-?[0-9.]+)")


def paths(chunk, tool):
    """Emit positive linear and arc extrusions. Tower paths are not panel material."""
    x = y = np.nan
    relative = False
    feature = ""
    width = 0.42
    spans = []
    for ln in chunk.splitlines():
        if ln.startswith("; FEATURE: "):
            feature = ln[11:].strip()
            continue
        if ln.startswith("; LINE_WIDTH: "):
            width = float(ln[14:])
            continue
        cmd = ln.split(";", 1)[0].strip()
        t = TOOL.match(cmd)
        if t:
            tool = int(t[1])
            continue
        if cmd == "G91":
            relative = True
            continue
        if cmd == "G90":
            relative = False
            continue
        if not MOVE.match(cmd):
            continue
        vals = {k: float(v) for k, v in VALUE.findall(cmd)}
        if "X" not in vals and "Y" not in vals:
            continue
        a, b = x, y
        if relative:
            x += vals.get("X", 0)
            y += vals.get("Y", 0)
        else:
            x = vals.get("X", x)
            y = vals.get("Y", y)
        if (
            vals.get("E", 0) <= 0
            or "tower" in feature.lower()
            or "brim" in feature.lower()
            or not np.isfinite(a + b)
        ):
            continue
        surf = {"Bottom surface": 1, "Top surface": 2, "Outer wall": 3}.get(feature, 0)
        if cmd[1] == "1":
            spans.append((a, b, x, y, tool + 1, surf, width))
        elif cmd[1] in "23":
            c, d = a + vals["I"], b + vals["J"]
            radius = np.hypot(a - c, b - d)
            theta = np.arctan2(b - d, a - c)
            delta = (np.arctan2(y - d, x - c) - theta) % ((1 if cmd[1] == "3" else -1) * 2 * np.pi)
            alpha = np.linspace(
                theta, theta + delta, max(2, int(np.ceil(abs(delta) * radius / 0.25)) + 1)
            )
            arc = np.c_[c + radius * np.cos(alpha), d + radius * np.sin(alpha)]
            spans.extend((u, v, s, t, tool + 1, 0, width) for (u, v), (s, t) in zip(arc, arc[1:]))
    assert spans
    return np.array(spans)


def surfaces(f, n):
    cfg = json.loads(f.read(f"Metadata/plate_{n}.json"))
    g = f.read(f"Metadata/plate_{n}.gcode").decode()
    plates = ET.fromstring(f.read("Metadata/slice_info.config")).findall("plate")
    info = next(pl for pl in plates if pl.find("metadata[@key='index']").get("value") == str(n))
    fil = {
        int(v.get("id")): (v.get("type"), v.get("tray_info_idx"), v.get("color"))
        for v in info.findall("filament")
    }
    print(f"Plate {n:02} tool IDs {fil}", flush=True)
    assert set(fil) == {IVORY, BLACK} and all(t[:2] == ("PLA", "GFA01") for t in fil.values()), fil
    profile = json.loads(f.read("Metadata/project_settings.config"))
    for i in fil:
        assert profile["filament_settings_id"][i - 1].startswith("Bambu PLA Matte")
        assert profile["filament_colour"][i - 1].upper() == fil[i][2].upper()
    assert int(fil[IVORY][2][1:3], 16) > 175 and int(fil[BLACK][2][1:3], 16) < 70
    assert "; FEATURE: Support" not in g
    tool = cfg["first_extruder"]
    chunks = g.split("; CHANGE_LAYER")[1:]
    assert len(chunks) == 47, (n, len(chunks))
    sx, sy = QUADS[n]
    # Both tab faces are on top, both socket faces on the bed.
    active = [8.40, 8.60, 8.80] if sx * sy == 1 else [0.20, 0.40, 0.60]
    data = {}
    for chunk in chunks:
        z = round(float(re.search("Z_HEIGHT: ([0-9.]+)", chunk)[1]), 3)
        if z in active:
            p = paths(chunk, tool)
            p[:, [0, 2]] = (p[:, [0, 2]] - ORIGIN[0]) * sx
            p[:, [1, 3]] = (p[:, [1, 3]] - ORIGIN[1]) * sy
            data[z] = p
        changes = re.findall(r"(?m)^T([0-3])(?:\s|$)", chunk)
        if changes:
            tool = int(changes[-1])
    assert list(data) == active, (n, list(data), active)
    material = {}
    for use in info.findall("layer_filament_lists/layer_filament_list"):
        tools = tuple(sorted(int(i) + 1 for i in use.get("filament_list").split()))
        for span in use.get("layer_ranges").split(","):
            limits = list(map(int, span.split()))
            for j in range(limits[0], limits[-1] + 1):
                assert j not in material
                material[j] = tools
    face_layers = range(44, 47) if sx * sy == 1 else range(0, 3)
    assert material == {k: ((IVORY, BLACK) if k in face_layers else (IVORY,)) for k in range(47)}, (
        n,
        material,
    )
    return data


def colourgrid(p, n, z):
    # Dense sampling of each extrusion on the interior of every cell.
    x, y, a, b, tool, surf, w = p.T
    count = np.maximum(1, np.ceil(np.hypot(a - x, b - y) / 0.38).astype(int))
    ix = np.repeat(np.arange(len(count)), count)
    t = (np.arange(len(ix)) - np.repeat(np.cumsum(count) - count, count) + 0.5) / count[ix]
    u = x[ix] + t * (a - x)[ix]
    v = y[ix] + t * (b - y)[ix]
    mat = tool[ix].astype(int)
    sx, sy = QUADS[n]
    mask = (
        (np.abs(u) < 220)
        & (np.abs(v) < 220)
        & (np.abs(u % CELL - CELL / 2) < CELL / 2 - 0.65)
        & (np.abs(v % CELL - CELL / 2) < CELL / 2 - 0.65)
    )
    c = np.floor(u[mask] / CELL).astype(int) + 4
    r = np.floor(v[mask] / CELL).astype(int) + 4
    assert np.all((c < 4) == (sx < 0)) and np.all((r < 4) == (sy < 0))
    colour = np.where((c + r) % 2, IVORY, BLACK)
    assert np.array_equal(mat[mask], colour), (
        n,
        z,
        "wrong filament inside checker cell",
        np.unique((8 * r + c)[mat[mask] != colour], return_counts=True),
    )
    counts = np.bincount(8 * r + c, minlength=64)
    assert np.count_nonzero(counts) == 16 and counts[counts > 0].min() > 12000, (
        n,
        z,
        counts.tolist(),
    )
    # Detect missing interior material down to a roughly 2.45 mm subcell.
    xx = np.floor((u[mask] % CELL - 0.65) * 22 / (CELL - 1.30)).astype(int)
    yy = np.floor((v[mask] % CELL - 0.65) * 22 / (CELL - 1.30)).astype(int)
    covered = np.bincount(((8 * r + c) * 22 + yy) * 22 + xx)
    assert np.count_nonzero(covered) == 16 * 22 * 22, (n, z, "incomplete cell interiors")
    # Each outer 10 mm border has a narrow dark inlay. Inspect straight runs
    # every 1 mm along both axes, away from the single radiused corner.
    for outer, along in ((u * sx, v * sy), (v * sy, u * sx)):
        for lo, hi, expected in [
            (220.40, 221.40, IVORY),
            (221.90, 223.00, BLACK),
            (223.50, 228.00, IVORY),
        ]:
            use = (outer > lo) & (outer < hi) & (along > 2.0) & (along < 218.0)
            assert np.all(mat[use] == expected) and len(np.unique(np.floor(along[use]))) == 216, (
                n,
                z,
                "border",
                lo,
                hi,
                np.unique(mat[use], return_counts=True),
            )
    print(
        f"  Z {z:.2f} 16/16 squares and both inlaid borders, minimum {min(counts[counts > 0])} interior samples per square"
    )


def cell_indices(n):
    sx, sy = QUADS[n]
    for c in range(0 if sx < 0 else 4, 4 if sx < 0 else 8):
        for r in range(0 if sy < 0 else 4, 4 if sy < 0 else 8):
            yield c, r


def boundaries(p, n):
    """Measure checker transitions from actual dark outer-wall paths."""
    x, y, a, b, tool, surf, w = p.T
    ext = (tool == BLACK) & (surf == 3) & (np.hypot(x - a, y - b) > 9.0)
    out = {}
    for c, r in cell_indices(n):
        if (c + r) % 2:
            continue
        u, v = (c - 3.5) * CELL, (r - 3.5) * CELL
        sel = ext & (abs((x + a) / 2 - u) < 27.55) & (abs((y + b) / 2 - v) < 27.55)
        assert np.count_nonzero(sel) >= 4, (n, c, r, "outer walls")
        edges = np.array(
            [
                (np.minimum(x, a) - w / 2)[sel].min(),
                (np.maximum(x, a) + w / 2)[sel].max(),
                (np.minimum(y, b) - w / 2)[sel].min(),
                (np.maximum(y, b) + w / 2)[sel].max(),
            ]
        )
        expected = np.array([u - 27.5, u + 27.5, v - 27.5, v + 27.5])
        error = edges - expected
        assert np.all(abs(error) < np.where(expected == 0, 0.121, 0.035)), (
            n,
            c,
            r,
            edges,
            expected,
            error,
        )
        out[c, r] = edges
    print(
        "  Eight 55 mm dark cells, measured from extrusion envelopes. Absolute error at internal colour boundaries <=",
        round(
            max(abs((z + 27.5) % 55 - 27.5) for edge in out.values() for z in edge if abs(z) > 0.2),
            4,
        ),
    )
    return out


def traces(p, n):
    # Evaluate at the near-joint face and separately at every cell's centreline.
    x, y, a, b, tool, surf, w = p.T
    feature = 2 if QUADS[n][0] * QUADS[n][1] == 1 else 1
    long = (surf == feature) & (np.hypot(x - a, y - b) > 9.0)
    active = long & (abs(x + a) < 440.0) & (abs(y + b) < 440.0)
    assert active.sum() > 1450, (n, "missing checker fill lines", active.sum())
    assert np.max(abs(y[active] - b[active])) <= 0.00101, (
        n,
        "not horizontal",
        np.max(abs((y - b)[active])),
    )
    lower = np.minimum(x, a)
    upper = np.maximum(x, a)

    def crossing(probe, c, r):
        yc = (r - 3.5) * CELL
        sel = long & (lower < probe) & (probe < upper) & (abs(y - yc) < 27.5)
        assert np.all(tool[sel] == (BLACK if (c + r) % 2 == 0 else IVORY)), (
            n,
            c,
            r,
            probe,
            "checker strokes",
        )
        pos = np.sort(y[sel] + (probe - x[sel]) * (b[sel] - y[sel]) / (a[sel] - x[sel]))
        assert 109 <= len(pos) <= 124, (n, c, r, probe, "line count", len(pos))
        assert np.max(np.diff(pos)) < 0.55 and np.min(np.diff(pos)) > 0.35, (
            n,
            c,
            r,
            probe,
            "pitch",
            np.diff(pos),
        )
        return pos

    out = {}
    seams = {}
    for c, r in cell_indices(n):
        pos = crossing((c - 3.5) * CELL, c, r)
        out[c, r] = pos
        if c in (3, 4):
            s = crossing(QUADS[n][0] * 2.0, c, r)
            assert len(s) == len(pos) and np.max(abs(pos - s)) < 0.00101, (
                n,
                c,
                r,
                "centre and seam stroke count",
                len(pos),
                len(s),
            )
            seams[c, r] = s
    counts = [len(pos) for pos in out.values()]
    pitches = [np.mean(np.diff(pos)) for pos in out.values()]
    print(
        f"  Surface horizontal on all 16 cells, {min(counts)}..{max(counts)} lines per cell, average pitches {min(pitches):.6f}..{max(pitches):.6f} mm."
    )
    return out, seams


def register(edges, alllines, seams):
    # Physical horizontal joint: lines run parallel. Every dark-to-light
    # crossing at x = 55*k must have the same location in the row opposite.
    def transition(c, r, axis):
        # c,r denote the cell to the left/below a checker transition
        if (c + r) % 2 == 0:
            return edges[c, r][1 + 2 * axis]
        return edges[(c + 1, r) if axis == 0 else (c, r + 1)][2 * axis]

    for a in (0, 1):
        gap = []
        for j in range(7):
            if j == 3:
                continue  # panel seam contains an intentional first-layer inset
            a1, a2 = [transition(j, r, 0) if a == 0 else transition(r, j, 1) for r in (3, 4)]
            gap.append(abs(a1 - a2))
        print(
            f"  Maximum colour-boundary mismatch crossing {('horizontal', 'vertical')[a]} panel seam {max(gap):.4f} mm."
        )
        assert max(gap) <= TOL, ("colour boundary mismatch", gap)
    # Across vertical joint compare each actual Y coordinate, measured from
    # the fixed assembly origin. No fitting and no modulo alignment.
    bad = []

    def offsets(left, right):
        return abs(left - right) if len(left) == len(right) else np.array([np.inf])

    total = 0
    worst = 0.0
    for r in range(8):
        left, right = seams[3, r], seams[4, r]
        d = offsets(left, right)
        print(
            f"  Rank {r + 1}, {len(left)}/{len(right)} strokes at vertical joint, largest Y difference {d.max():.4f} mm. Endpoints {left[0]:.3f}/{right[0]:.3f} through {left[-1]:.3f}/{right[-1]:.3f}."
        )
        if d.max() > TOL:
            bad.append(("vertical", r + 1, d.max()))
        total += len(left)
        worst = max(worst, d.max())
    print(f"  Vertical joint: {total} strokes, largest offset {worst:.4f} mm.")
    # The two rows on either side of the horizontal joint should be
    # mirror images of one another in Y. Actual print lines end at perimeters.
    total = 0
    worst = 0.0
    for c in range(8):
        below, above = alllines[c, 3], alllines[c, 4]
        d = offsets(-below[::-1], above)
        if d.max() > TOL:
            bad.append(("horizontal", c + 1, d.max()))
            print(
                f"    File {c + 1}: {len(below)}/{len(above)} mirrored strokes, largest offset {d.max():.4f} mm."
            )
        total += len(below)
        worst = max(worst, d.max())
    print(f"  Horizontal joint: {total} mirrored strokes, largest offset {worst:.4f} mm.")
    # Diagnostic for internal square-to-square phase alignment.
    offsets_all = [
        offsets(alllines[c, r], alllines[c + 1, r]).max()
        for c in range(7)
        if c != 3
        for r in range(8)
    ]
    print(
        f"  Internal checker transitions with phase mismatch > 0.01 mm: {sum(d > TOL for d in offsets_all)} of {len(offsets_all)}, maximum {max(offsets_all):.4f} mm."
    )
    assert not bad, bad


def verify(path):
    all_edges = {}
    all_strokes = {}
    seam_strokes = {}
    with zipfile.ZipFile(path) as f:
        for n in QUADS:
            data = surfaces(f, n)
            for z, p in data.items():
                colourgrid(p, n, z)
            actual = data[8.80 if QUADS[n][0] * QUADS[n][1] == 1 else 0.20]
            all_edges.update(boundaries(actual, n))
            strokes, seams = traces(actual, n)
            all_strokes.update(strokes)
            seam_strokes.update(seams)
    assert len(all_edges) == 32 and len(all_strokes) == 64 and len(seam_strokes) == 16
    register(all_edges, all_strokes, seam_strokes)
    print(
        "PASS. All 64 checker cells on all three layers, upper and lower colours, perimeters, directions and joint registration."
    )
