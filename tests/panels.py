"""Compare all panel seams, magnet and washer pockets on the sliced board."""

import re
import time
import zipfile
from xml.etree import ElementTree as ET

import joint as j
import numpy as np
from joint import CAP, DISC, HEIGHT, LEDGE, PREV, RIM, SEAT, tools
from scipy.spatial import cKDTree

WASH_CENTRES = [
    (x, y) for x in (35.0, 115.0, 195.0) for y in (35.0, 115.0, 195.0) if (x, y) != (115.0, 115.0)
]
POST = 7.6


def centres(data, nominal):
    """Find actual post centres, including the Studio plate offset."""
    X, Y, W = tools.samples(data, (0, 0), step=0.1)[:3]
    out = []
    for cx, cy in nominal:
        inside = np.hypot(X - cx, Y - cy) < 9
        w = W[inside]
        assert w.size, (cx, cy, "missing post")
        extent = np.array([[(v[inside] - w).min(), (v[inside] + w).max()] for v in (X, Y)])
        assert np.allclose(np.diff(extent), POST, atol=0.09), (cx, cy, "post width", extent)
        xy = extent.mean(axis=1)
        assert abs(xy[0] - cx) < 0.06 and abs(xy[1] - cy) < 2.06, (cx, cy, "placement", xy)
        out.append(np.round(xy, 2))
    return out


LEFT = 20.0
FRONT = 18.0  # 20 minus P1S print offset
WASH = [(250.0 - x, 250.0 - y) for x, y in WASH_CENTRES]
STA = (65.0, 165.0)
AXES = ("Left", "Front")
WASH_SEAT = 1.30
NOMINAL = np.asarray(WASH) - [0.0, 2.0]
assert len(WASH) == 8


def read(f, num):
    entry = next(
        p
        for p in ET.fromstring(f.read("Metadata/slice_info.config")).findall("plate")
        if int(p.find("metadata[@key='index']").get("value")) == num
    )
    meta = {t.get("key"): t.get("value") for t in entry.findall("metadata")}
    assert meta["outside"] == "false" and meta["support_used"] == "false", (num, meta)
    full = f.read(f"Metadata/plate_{num}.gcode").decode()
    assert not re.search(r"(?im)^; FEATURE: .*support", full), "Generated support paths"
    g = tools.layers(f, num)
    pause = [(k, z) for k, (z, b) in enumerate(g.items(), 1) if re.search(r"(?m)^M400 U1\b", b)]
    assert pause == [(21, RIM)], (num, pause)
    assert [int(e.get("layer")) for e in entry.findall("pause_list/pause")] == [21]
    assert len(re.findall(r"(?m)^M400 U1\b", full)) == 1
    assert not tools.PATH.search(g[RIM].split("M400 U1")[0])
    assert tools.MACRO in g[RIM], "Bed drop/return missing"
    zs = list(g)
    i = zs.index(RIM)
    assert zs[i - 1 : i + 4] == [PREV, RIM, *CAP], zs
    assert SEAT in g and WASH_SEAT in g and zs[-1] == HEIGHT
    post = np.asarray(centres(g[RIM], WASH))
    assert np.allclose(post, NOMINAL, atol=0.04), post
    print(
        f"Panel {num}, {meta['weight']} g, {len(g)} layers. No supports. Pause L21, Z{PREV:.2f} done, Z{RIM:.2f} resume."
    )
    print("  Measured post centres", post.tolist())
    return g, post


def straight_edge(u, v, w, z):
    # Positive u extends *out* of the body. Project the entire straight seam
    # onto a 0.25 mm grid and remove both openings, top and outer corner trim.
    use = (abs(u) < 0.65) & (v > 3) & (v < 227)
    u, v, w = u[use], v[use], w[use]
    k = np.rint(v * 4).astype(int)
    edge = np.full(921, -np.inf)
    np.maximum.at(edge, k, u + w)
    xx = np.arange(921) / 4.0
    interior = (xx > 4.0) & (xx < 226.0) & (abs(xx - 65) > 13.0) & (abs(xx - 165) > 13.0)
    # An outer line terminates ~0.21 mm from a coincident body boundary.
    # Check nearby projections on both sides of any such boundary.
    edge = np.maximum.reduce([np.roll(edge, d) for d in (-1, 0, 1)])[interior]
    assert np.all(np.isfinite(edge)), (z, "missing straight edge")
    return edge.min(), edge.max()


def gather(g, cc, socket):
    washer_pts = [{} for _ in cc]
    joints = {(axis, s): {} for axis in (0, 1) for s in STA}
    bases = {}
    prev = 0.0
    straight = {}
    for z, b in g.items():
        bases[z], prev = prev, z
        # Interpolate lines and arcs from deposited widths only. Working
        # arrays stay local to each layer over large full-bed prints.
        pts = tools.samples(b, (0.0, 0.0), step=0.090)
        X, Y, W, B, T = pts
        if z <= CAP[-1] or z >= 8.40:
            for i, (cx, cy) in enumerate(cc):
                use = (abs(X - cx) < 17.0) & (abs(Y - cy) < 17.0)
                washer_pts[i][z] = tuple(v[use] for v in pts)
        for axis in (0, 1):
            # Canonical frame for each seam. Tongue projects outwards and
            # socket is recessed. The lengthwise coordinate keeps its sign.
            u = (LEFT - X) if axis == 0 else (FRONT - Y)
            v = (Y - FRONT) if axis == 0 else (X - LEFT)
            use = (abs(u) < 15.1) & (v > -1.0) & (v < 231.0)
            U, V, w, bridge, t = (q[use] for q in (u, v, W, B, T))
            straight[axis, z] = straight_edge(U, V, w, z)
            seam = j.LEFT if socket else j.RIGHT
            for station in STA:
                use = (
                    (abs(V - station) < 13.0)
                    & (U > -15.0 if socket else U > -1.0)
                    & (U < 1.0 if socket else U < 15.0)
                )
                assert use.any(), (AXES[axis], station, z)
                joints[axis, station][z] = (
                    seam + U[use],
                    V[use] - station,
                    w[use],
                    bridge[use],
                    t[use],
                )
    for axis in (0, 1):
        spans = [p for (a, z), p in straight.items() if z > 0.20 and a == axis]
        worst_in = min(r[0] for r in spans)
        worst_out = max(r[1] for r in spans)
        first = straight[axis, 0.20]
        print(
            f"  {AXES[axis]} shoulder, signed edge error {worst_in:+.4f}..{worst_out:+.4f}, first layer {first[0]:+.4f}..{first[1]:+.4f}"
        )
        assert worst_in > -0.12 and worst_out < 0.025 and first[1] < 0.025, (
            AXES[axis],
            worst_in,
            worst_out,
            first,
        )
        if not socket:
            assert np.allclose(straight[axis, HEIGHT], [-0.08, -0.08], atol=0.035), (
                "top edge trim",
                straight[axis, HEIGHT],
            )
    return washer_pts, joints, bases


def washer(P, cx, cy):
    empty = []
    for z, (x, y, w, b, t) in P.items():
        d = np.hypot(x - cx, y - cy)
        if not ((d + w > 4.15) & (d - w < 14.60)).any():
            empty.append(z)
    assert empty == [z for z in P if WASH_SEAT < z <= RIM], (cx, cy, "cavity", empty)
    zs = list(P)
    seat = zs[zs.index(empty[0]) - 1]
    assert abs(PREV - seat - 2.30 - 0.12) < 1e-4, (cx, cy, "seat clearance", seat)
    # Check the three actual radial ribs on the 180-degree rotated panel.
    tools.check_insert(P, RIM, PREV, CAP, "W10", cx, cy, 180)
    u, v = tools.grid(15.0, 15.0)
    d = np.hypot(u, v)
    for z in (0.20, 0.40, 0.60, 8.40, 8.60, HEIGHT):
        mask = d < 14.75
        tools.check_fill(P[z], u[mask] + cx, v[mask] + cy, ("surface", z, cx, cy))
    mask = (d > 5.25) & (d < 14.70)
    ux, uy = u[mask] + cx, v[mask] + cy
    for z in [seat, *CAP]:
        x, y, w, b, t = P[z]
        k = cKDTree(np.column_stack((x, y)))
        distance, q = k.query(np.column_stack((ux, uy)))
        err = distance - w[q]
        assert np.quantile(err, 0.99) < 0.12 and err.max() < 0.33, (cx, cy, z, "metal coverage")
        if z == CAP[0]:
            frac = b[q].mean()
            assert frac > 0.7, (cx, cy, z, "bridge fraction", frac)
    return frac


def panel(f, num, socket):
    start = time.monotonic()
    g, cc = read(f, num)
    W, J, bases = gather(g, cc, socket)
    frac = [washer(P, *c) for P, c in zip(W, cc)]
    print(
        f"  Eight W10s. Minimum bridge fraction over metal {min(frac):.2%}. Outer surfaces and 3-layer caps dense."
    )
    sides = {}
    for (axis, station), P in J.items():
        print(f"  {AXES[axis]} station {station:.0f} mm (local bearing coordinates)")
        # Reuse the measured test coupon convention after rotating into the
        # axis frame, centring each station and preserving measured error.
        h = j.check_half(P, bases, 0.0, socket, panel=True)
        assert abs(h["plane"] - LEDGE) < 1.0e-5 and abs(h["seat"] - SEAT) < 1.0e-5
        sides[axis, station] = h
    for axis in (0, 1):
        t = [s + sides[axis, s]["y"] for s in STA]
        assert abs(t[1] - t[0] - 100.0) < 0.04, (num, AXES[axis], t)
        print(f"  {AXES[axis]} measured disc pitch {t[1] - t[0]:.4f} mm.")
    print(f"Panel {num} hardware PASS in {time.monotonic() - start:.1f} s.")
    return sides


def edge_test(slots, tabs, label):
    # Compare complete insertion from mouth to stop over common Z layers.
    # A single common shift must work for both tabs in an edge pair.
    checks = []
    vertical = []
    for station in STA:
        slot = slots[station]
        tab = tabs[station]
        j.compare(slot, tab)
        for start, finish, wall, back in slot["profiles"]:
            for base, z, body, tip in tab["profiles"]:
                # Vertical assembly is also possible. Any tongue layer whose
                # lower plane ends below a receiver layer's upper plane
                # must have cleared it while the two panels came together.
                if finish > base + 0.0001:
                    vfree = np.nanmin(wall - body, axis=1)
                    assert min(vfree) > 0.10 and back - tip > 0.25, (
                        label,
                        station,
                        start,
                        finish,
                        base,
                        z,
                        vfree,
                    )
                    vertical.append(vfree)
                if min(finish, z) - max(start, base) < 0.0001:
                    continue
                swept = np.nanmin(np.minimum.accumulate(wall, axis=1) - body, axis=1)
                checks.append(
                    (
                        swept,
                        back - tip,
                        HEIGHT - tab["plane"] - slot["plane"],
                        slot["centre"] - tab["centre"],
                        HEIGHT - tab["seat"] - slot["seat"] - 2 * DISC,
                    )
                )
    lateral = np.min([r[0] for r in checks], axis=0)
    end = min(r[1] for r in checks)
    gap = min(r[2] for r in checks)
    bias = np.asarray([r[3] for r in checks])
    separation = np.asarray([r[4] for r in checks])
    lowest = np.min(vertical)
    print(
        f"{label}  {len(checks)} comparisons  vertical insertion flank {lowest:.3f}  swept -{lateral[0]:.3f}..+{lateral[1]:.3f}  end {end:.3f}  Z {gap:.3f}  offset {bias.mean():.3f}  separation {separation.mean():.3f}"
    )
    assert min(lateral) > 0.100 and end > 0.25 and gap > 0.18, (label, lateral, end, gap)
    return lateral


def verify(path):
    with zipfile.ZipFile(path) as f:
        plates = ET.fromstring(f.read("Metadata/slice_info.config")).findall("plate")
        assert len(plates) >= 4, len(plates)
        tabnums = (3, 6)
        slotnums = (4, 5)
        joints = {n: panel(f, n, n in slotnums) for n in (3, 4, 5, 6)}
    allfree = []
    # Exhaust both straight edges for both mirrored members of each type.
    # The outer corner is the common datum each time.
    for slot in slotnums:
        for tab in tabnums:
            for axis in (0, 1):

                def edge(n):
                    return {s: joints[n][axis, s] for s in STA}

                allfree.append(
                    edge_test(edge(slot), edge(tab), f"Socket {slot} / tab {tab} {AXES[axis]}")
                )
    print(
        "PASS. 4 support-free panels, 16 magnet wells and 32 W10s. All 4 pauses, all seats, grip tapers and bridges."
    )
    print(f"Common swept clearance {np.min(allfree, axis=0)} mm.")
