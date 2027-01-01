"""Measure the joint coupons. Compare printed tab and socket over the entire insertion path."""

import json
import re
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
import toolpaths as tools

GRIDS = np.arange(0.025, 11.99, 0.025)


def transverse(depth, side, r, socket):
    """Signed sidewall at each x: intersect every nearby extruded bead."""
    keep = (side > 4.0) & (side < 10.35)
    x, y, w = depth[keep], side[keep], r[keep]
    idx = np.argsort(x)
    x, y, w = x[idx], y[idx], w[idx]
    lo = np.searchsorted(x, GRIDS - w.max())
    hi = np.searchsorted(x, GRIDS + w.max(), side="right")
    vals = np.full(len(GRIDS), np.nan)
    for k, (xl, xr) in enumerate(zip(lo, hi)):
        reach = w[xl:xr] ** 2 - (x[xl:xr] - GRIDS[k]) ** 2
        ok = reach > 0
        if not ok.any():
            continue
        radial = np.sqrt(reach[ok])
        yy = y[xl:xr][ok]
        vals[k] = np.min(yy - radial) if socket else np.max(yy + radial)
    return vals


WIDTH = 48.0
LENGTH = 44.0
HEIGHT = 8.80
LEFT = 107.0
RIGHT = 183.0
DEPTH = (6.25, 5.75)
SEAT = 1.0
PREV = 3.72
RIM = 3.80
LEDGE = 4.30
CAP = [3.96, 4.12, 4.30]
DISC = 2.60


def read(path):
    with zipfile.ZipFile(path) as f:
        plates = ET.fromstring(f.read("Metadata/slice_info.config")).findall("plate")
        assert len(plates) == 12
        meta = {t.get("key"): t.get("value") for t in plates[0].findall("metadata")}
        assert meta["outside"] == "false" and meta["support_used"] == "false", meta
        cfg = json.loads(f.read("Metadata/project_settings.config"))
        if cfg.get("enable_support") not in ("0", 0, False):
            print("Check global vs local support state.")
        full = f.read("Metadata/plate_1.gcode").decode()
        assert not re.search(r"(?im)^; FEATURE: .*support", full), "Generated support paths"
        g = tools.layers(f, 1)
        pause = [(k, z) for k, (z, b) in enumerate(g.items(), 1) if re.search(r"(?m)^M400 U1\b", b)]
        assert len(pause) == 1 and pause[0][1] == RIM, pause
        assert [int(e.get("layer")) for e in plates[0].findall("pause_list/pause")] == [pause[0][0]]
        assert len(re.findall(r"(?m)^M400 U1\b", full)) == 1
        assert not tools.PATH.search(g[RIM].split("M400 U1")[0])
        assert tools.MACRO in g[RIM], "Bed drop/return missing"
    zs = list(g)
    i = zs.index(RIM)
    assert zs[i - 1 : i + 4] == [PREV, RIM, *CAP], zs
    assert SEAT in g and zs[-1] == HEIGHT
    print(
        f"No support paths. One shared pause before layer {i + 1}, Z{PREV:.2f} printed, resume at Z{RIM:.2f}."
    )
    return g


def gather(g):
    P = {}
    bases = {}

    # Determine actual Y offset from straight long strip extents and
    # ignore the purge tower and the edge endpoint fillets.
    def span(block, centre):
        x, y, w, *_ = tools.samples(block, (0.0, 0.0), step=0.14)
        mid = (abs(x - centre) < 8.0) & (abs(y - 127.0) < LENGTH / 2 + 3.0)
        lo = (y[mid] - w[mid]).min()
        hi = (y[mid] + w[mid]).max()
        assert abs(hi - lo - LENGTH) < 0.08, (centre, lo, hi)
        cy = (lo + hi) / 2
        span = (abs(abs(y - cy) - 16.0) < 1.0) & (abs(x - centre) < WIDTH / 2 + 1.0)
        back = (x[span] - w[span]).min()
        front = (x[span] + w[span]).max()
        assert abs(front - back - WIDTH) < 0.08 and abs((front + back) / 2 - centre) < 0.04, (
            centre,
            back,
            front,
        )
        print(f"Body X{back:.3f}..{front:.3f} Y{lo:.3f}..{hi:.3f}, excluding tab.")
        return cy

    centres = [span(g[RIM], cx - WIDTH / 2) for cx in (LEFT, RIGHT)]
    assert np.ptp(centres) < 0.035 and abs(np.mean(centres) - 127.0) < 1.10, centres
    cy = round(float(np.mean(centres)), 2)
    last = 0.0
    for z, b in g.items():
        step = 0.052
        x, y, w, bridge, t = tools.samples(b, (0.0, 0.0), step=step)
        mask = (abs(y - cy) < 13.0) & (
            ((x > LEFT - 15) & (x < LEFT + 1)) | ((x > RIGHT - 1) & (x < RIGHT + 15))
        )
        assert np.any(mask), (z, "No joint shoulders")
        P[z] = tuple(v[mask] for v in (x, y, w, bridge, t))
        bases[z], last = last, z
    return P, bases, cy


def check_half(P, bases, cy, socket, panel=False):
    """Infer magnet seat, clip taper, lid, tongue plane and bearing envelope."""
    name, seam, sign, depth = (
        ("slot", LEFT, -1, DEPTH[0]) if socket else ("tab", RIGHT, 1, DEPTH[1])
    )
    cx = seam + sign * depth
    stops = []
    first = []
    fine = []
    tips = []
    local = {}
    filled = []
    pockets = []
    for z, (X, Y, W, *_) in P.items():
        near = (abs(Y - cy) < 13.0) & (abs(X - seam) < 15.0)
        x, y, w = sign * (X[near] - seam), Y[near] - cy, W[near]
        local[z] = (x, y, w)
        dx = x - depth
        for s in (-1, 1):
            line = (abs(s * y - 11.0) < 0.6) & (abs(x) < 0.75)
            (
                first if z <= 0.20 else fine if panel and z == HEIGHT and not socket else stops
            ).append((x - w)[line].min() if socket else (x + w)[line].max())
        if not socket and z in CAP:
            band = (abs(y) < 4.0) & (x > 9.6) & (x < 12.8)
            tips.append(float((x + w)[band].max()))
        if (np.hypot(dx, y) < 3.0).any():
            filled.append(z)
        elif (np.hypot(dx, y) < 4.65).any():
            axis = (abs(y) < 0.13) & (abs(dx) < 4.8)
            ends = [s * min((s * dx - w)[axis & (s * dx > 0)]) for s in (-1, 1)]
            assert abs(ends[1] - ends[0] - 8.5) < 0.055, (name, z, "pocket diameter", ends)
            across = (abs(dx) < 0.1) & (abs(y) < 4.8)
            ribs = [s * min((s * y - w)[across & (s * y > 0)]) for s in (-1, 1)]
            pockets.append((z, depth + np.mean(ends), cy + np.mean(ribs)))
    zero = min(stops) if socket else max(stops)
    assert min(-sign * np.asarray(first)) > -0.02, (name, "first-layer overhang", first)
    if not socket:
        if panel:
            assert np.allclose(fine, [-0.08, -0.08], atol=0.025), ("end bevel", fine)
        assert np.allclose(tips, [11.80, 11.66, 11.49], atol=0.04), ("tab tip bevel", tips)
        print(f"Tab tip bevel through cover {np.round(tips, 3)}")
    assert max(abs(np.asarray(stops))) < 0.03, (name, "offset of hard stop", min(stops), max(stops))
    seat = bases[pockets[0][0]]
    rim = pockets[-1][0]
    plane = filled[-1]
    floor = [z for z in filled if z <= seat]
    cap = [z for z in filled if z > seat]
    assert (seat, rim, plane) == (SEAT, RIM, LEDGE), (name, seat, rim, plane)
    assert [z for z, *_ in pockets] == [z for z in P if seat < z <= rim]
    assert floor == [z for z in P if z <= seat] and cap == CAP, (name, floor, cap)
    centres = np.asarray(pockets)[:, 1:]
    assert np.max(np.abs(centres - [depth, cy])) < 0.035, (name, centres)
    tools.check_insert(P, rim, PREV, cap, "disc", cx, cy, 90)
    u, v = tools.grid(4.0, 4.0)
    mask = np.hypot(u, v) < 3.95
    for z in floor + cap:
        tools.check_fill(P[z], u[mask] + cx, v[mask] + cy, (name, "floor or lid", z))
    profiles = []
    for z, (x, y, w) in local.items():
        # Rotate the printed tab 180 degrees about the Y axis for assembly.
        if (socket and bases[z] < plane) or (not socket and z > plane):
            continue
        x = x - zero
        flanks = np.asarray([transverse(x, s * y, w, socket) for s in (-1, 1)])
        endband = (abs(y) < 4.0) & (x > 9.6) & (x < 12.8)
        end = (x - w)[endband].min() if socket else (x + w)[endband].max()
        low, high = (bases[z], z) if socket else (round(HEIGHT - z, 4), round(HEIGHT - bases[z], 4))
        profiles.append((low, high, flanks, end))
    px, py = np.median(centres, axis=0)
    print(
        f"{name} X={seam + sign * px:.3f}, Y={py:.3f}. Seat Z{seat:.2f}, cover Z{rim:.2f}..{plane:.2f} ({plane - rim:.2f}), dense floor {len(floor)} and cover {len(cap)} layers."
    )
    return dict(plane=plane, seat=seat, rim=rim, centre=px - zero, y=py, profiles=profiles)


def compare(slot, tab):
    checks = []
    for start, finish, wall, back in slot["profiles"]:
        for base, z, body, tip in tab["profiles"]:
            if min(finish, z) - max(start, base) < 0.0001:
                continue
            core = (GRIDS > 1.3) & (GRIDS < 9.60)
            assert np.isfinite(body[:, core]).all() and np.isfinite(wall[:, core]).all()
            assert np.isfinite(wall[np.isfinite(body)]).all()
            # At any partial insertion the tab is closer to the mouth.
            # Compare every point with the tightest flank along its approach.
            fixed = np.nanmin(wall - body, axis=1)
            swept = np.nanmin(np.minimum.accumulate(wall, axis=1) - body, axis=1)
            assert min(swept) > 0 and back > tip, (finish, z, swept, back - tip)
            checks.append((base, z, fixed, swept, back - tip, tip, back))
    # Catch local flank scallops from a modifier touching a wall.
    worst = 0.0
    use = (GRIDS > 1.0) & (GRIDS < 9.5)
    ideal = 8.96 - GRIDS[use] * (8.96 - 7.80) / 9.65
    for start, finish, wall, tip in tab["profiles"]:
        if start >= HEIGHT - 0.20 - 0.001:
            continue  # initial layer compensation
        worst = max(worst, np.max(abs(wall[:, use] - ideal)))
    print(f"Tab flank maximum residual from taper {worst:.4f} mm outside bed layer.")
    assert worst < 0.045, ("tab indentation", worst)
    assert len(checks) >= 20
    lateral = np.min([r[2] for r in checks], axis=0)
    sliding = np.min([r[3] for r in checks], axis=0)
    end = min(r[4] for r in checks)
    vertical = HEIGHT - tab["plane"] - slot["plane"]
    bias = slot["centre"] - tab["centre"]
    separation = HEIGHT - tab["seat"] - slot["seat"] - 2 * DISC
    assert abs(bias - 0.5) < 0.025 and abs(separation - 1.6) < 0.001
    assert abs(tab["y"] - slot["y"]) < 0.035
    print(
        f"Assembly {len(checks)} overlapping layer pairs. Free flanks -Y/+Y {lateral[0]:.3f}/{lateral[1]:.3f}, swept -Y/+Y {sliding[0]:.3f}/{sliding[1]:.3f}."
    )
    print(
        f"End clearance {end:.3f} (tab {max(r[5] for r in checks):.3f}, socket {min(r[6] for r in checks):.3f}), Z gap {vertical:.3f}."
    )
    print(
        f"Disc axes offset {bias:.3f}, seated face separation {separation:.3f}. Flip the right tab only, opposite poles up at insertion."
    )
    assert min(sliding) > 0.095 and np.allclose(lateral, [0.14, 0.14], atol=0.04), sliding
    assert abs(end - 0.30) < 0.04 and abs(vertical - 0.2) < 1.0e-4


def verify(path):
    g = read(path)
    P, bases, cy = gather(g)
    slot = check_half(P, bases, cy, True)
    tab = check_half(P, bases, cy, False)
    compare(slot, tab)
    print(
        "PASS. Single shared magnet pause, grip, seat and 3-layer caps, support-free flipped slide."
    )
