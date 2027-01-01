"""Measure all sealed nuts, including their grip ribs, cap and underside."""

import re
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
import toolpaths as tp
from toolpaths import check_fill, distance, grid

WALL = 2.10
DENSE = {
    "Outer wall",
    "Inner wall",
    "Gap infill",
    "Internal solid infill",
    "Bottom surface",
    "Top surface",
    "Bridge",
    "Overhang wall",
    "Floating vertical shell",
}
OFFSETS = np.linspace(-0.20, 0.20, 9)


def backing_coverage(u, v, w, a):
    """Total width of dense material in the nominal wall, excluding all gaps.

    Combine the positive-E bead intersections behind the tip on nine
    parallel rays. A small isolated hole and an unreinforced wall can have
    similar uninterrupted depths, so keep both metrics.
    """
    m = (u > a - 0.5) & (u < a + WALL + 0.5) & (abs(v) < w + 0.21)
    u, v, w = u[m], v[m], w[m]
    widths = []
    largest = 0.0
    for offset in OFFSETS:
        inside = w * w - (v - offset) ** 2
        ok = inside > 0
        half = np.sqrt(inside[ok])
        lo = np.clip(u[ok] - half, a, a + WALL)
        hi = np.clip(u[ok] + half, a, a + WALL)
        index = lo.argsort()
        lo, hi = lo[index], np.maximum.accumulate(hi[index])
        largest = max(largest, np.max(np.r_[lo, a + WALL] - np.r_[a, hi]))
        widths.append(np.maximum(hi - np.maximum(lo, np.r_[a, hi[:-1]]), 0.0).sum())
    return np.array(widths), largest


def limits(a):
    return f"{np.min(a):.3f}..{np.max(a):.3f}"


# Across flats, thickness, inside diameter, pocket depth, post diameter.
HARDWARE = {
    10: (16.8, 7.7, 8.7, 8.04, 6.4),
    12: (18.8, 9.5, 10.4, 9.84, 8.0),
    16: (23.7, 12.4, 14.0, 12.72, 10.8),
}
LIFT, HOLD, TAPER = 1.92, 2.4, 0.8
PLATES = [2, 7, 8, 9, 10, 11, 12]
NAMES = {10: "pawn", 12: "rook", 16: "king"}


def placements(plate):
    if plate == 2:
        return [(NAMES[n], n, x, 126) for n, x in ((10, 80), (12, 128), (16, 176))]
    if plate in (7, 10):
        return [("pawn", 10, x, y) for x in (65, 107, 149, 191) for y in (60, 102)] + [
            ("rook" if x in (63, 193) else "bishop", 12, x, 147) for x in (63, 106, 150, 193)
        ]
    if plate in (8, 11):
        return [("knight", 12, x, 126) for x in (86, 166)]
    if plate in (9, 12):
        return [("king", 16, 103, 126), ("queen", 16, 153, 126)]
    raise ValueError(plate)


def tracks(block, high=False):
    # Use the same point samples for dense wall rays, fill, support and fit.
    step = 0.025 if high else 0.085
    p = tp.samples(block, (0.0, 0.0), step=step)
    if "; FEATURE: Support" in block:
        sup = tp.samples(
            block, (0.0, 0.0), step=step, feature_test=lambda feature: feature.startswith("Support")
        )[3]
        assert len(sup) == len(p[0])
    else:
        sup = np.zeros_like(p[0], bool)
    if high:
        mask = tp.samples(block, (0.0, 0.0), step=step, feature_test=DENSE.__contains__)[3]
        assert len(mask) == len(p[0])
    else:
        mask = sup
    return (*p, sup, mask)


def state(key, rim):
    name, n, cx, cy = key
    af, metal, bore, depth, post = HARDWARE[n]
    seat = round(rim - depth, 2)
    a = (af + 0.50) / 2
    hx, hy = grid(a + 0.4, a * 1.155 + 0.4)
    d = distance("M", hx, hy)
    rad = np.hypot(hx, hy)
    return dict(
        a=a,
        tip=af / 2 - 0.18,
        seat=seat,
        post=post,
        bore=bore,
        metal=metal,
        gap=round(depth - metal, 2),
        hx=hx,
        hy=hy,
        d=d,
        rad=rad,
        support=[],
        grips=[],
        back=[],
        ramps=[],
        outs=[],
        positions=[],
        posts=[],
        flats=[],
        count=0,
        bridge=0,
        closures=[],
        seats=[],
        floors=[],
        lid_notes=[],
    )


def dense_foot(p, s, z, test, tag, rim, index):
    hx, hy, d, r = s["hx"], s["hy"], s["d"], s["rad"]
    af = s["a"]
    post = s["post"]
    land = (d < af - 0.45) & (r > post / 2 + 0.55)

    def check(sel, bridge=False):
        check_fill(p, hx[sel], hy[sel], tag, bridge)

    if index < 3:
        check(d < af - 0.2)
        s["floors"].append(z)
    if 0.0 <= round(s["seat"] - z, 3) < 0.24:
        check(land)
        s["seats"].append(z)
    if 0.0 < round(z - rim, 3) <= 0.96:
        if round(z - rim, 3) == 0.12:
            check(land, True)
            s["bridge"] = z
        try:
            check(land)
        except AssertionError:
            if test or round(z - rim, 3) <= 0.36:
                raise
            s["lid_notes"].append(z)
        else:
            s["closures"].append(z)


def grip(p, dense, s, tag, h):
    a, tip = s["a"], s["tip"]
    x, y, w = p[:3]
    rr = np.hypot(x, y)
    core = rr < s["post"] / 2 + 1.0
    assert core.any(), (tag, "missing column")
    bounds = np.asarray([[(u[core] - w[core]).min(), (u[core] + w[core]).max()] for u in (x, y)])
    assert abs(bounds.mean(axis=1)).max() < 0.045, (tag, "column centre", bounds)
    od = 2 * (rr[core] + w[core]).max()
    assert abs(od - s["post"]) < 0.095 and s["bore"] - od > 1.8, (tag, "diameter", od)
    s["posts"].append(od)
    uall, vall, under = x[~core], y[~core], w[~core]
    D = distance("M", uall, vall)
    t = h - s["seat"]
    frac = float(np.clip(min((t - LIFT + 0.96) / 0.96, (LIFT + HOLD + TAPER - t) / TAPER), 0, 1))
    desired = a - (a - tip) * frac
    assert (D - under).min() >= desired - 0.065, (tag, "stray material", desired, (D - under).min())
    if frac > 0.99999:
        s["positions"].append(h)
    for k in range(6):
        co, si = np.cos(k * np.pi / 3), np.sin(k * np.pi / 3)
        u, v = uall * co + vall * si, vall * co - uall * si
        flank = (u > 0) & (abs(v) > 1.35) & (abs(v) < 3.15)
        for sign in (-1, 1):
            edge = flank & (v * sign > 0.0)
            lo = (u - under)[edge].min()
            assert abs(lo - a) < 0.055, (tag, "wall", k, lo, a)
            s["flats"].append(lo * 2)
        face = (u > 0) & (abs(v) < 0.95)
        pos = (u - under)[face].min()
        expected = desired if k % 2 == 0 else a
        assert abs(pos - expected) < 0.058, (tag, k, "contact or taper", pos, expected)
        if k % 2 == 1:
            continue
        if 0.00001 < frac < 0.99999:
            s["ramps" if t < LIFT else "outs"].append(2 * pos)
        if frac < 0.99999:
            continue
        xx, yy, ww = dense
        uu, vv = xx * co + yy * si, yy * co - xx * si
        hit = (abs(vv) < 0.95) & (uu > tip - 0.1)
        loc = (uu - ww)[hit].min()
        assert abs(loc - tip) < 0.034, (tag, k, "missing tip", loc, tip)
        contact = hit & (abs((uu - ww) - loc) < 0.008)
        vc = vv[contact]
        assert len(vc) > 4 and abs(vc.min() + vc.max()) < 0.06 and np.ptp(vc) > 0.20, (
            tag,
            k,
            "short tip",
            len(vc),
            np.ptp(vc),
        )
        s["grips"].append(loc * 2)
        # Report how much dense material was actually laid immediately behind each
        # rib. Measure the first 2.10 mm from the grip tip; the wall can be wider.
        widths, gap = backing_coverage(uu, vv, ww, tip)
        s["back"].append((widths.min(), gap, tag[-1], k))
    s["count"] += 1


def check(path, plate):
    entries = placements(plate)
    test = plate == 2
    knight = plate in (8, 11)
    rim = 14.6 if plate in (2, 9, 12) else 11.6
    stop = 121 if rim == 14.6 else 96
    with zipfile.ZipFile(path) as f:
        layers = tp.layers(f, plate)
        info = ET.fromstring(f.read("Metadata/slice_info.config"))
        sheet = next(
            p
            for p in info.findall("plate")
            if p.find("metadata[@key='index']").get("value") == str(plate)
        )
        assert [int(e.get("layer")) for e in sheet.findall("pause_list/pause")] == [stop]
        real = sorted(
            e.get("name").split()[0].lower()
            for e in sheet.findall("object")
            if e.get("skipped") == "false"
        )
        expected = sorted(row[0] for row in entries)
        assert real == expected and len(sheet.findall("object")) == len(expected), (
            plate,
            "piece inventory",
            expected,
            real,
        )
        assert [int(e.get("id")) for e in sheet.findall("filament")] == [
            1 if test else 2 if plate < 10 else 3
        ] + ([4] if knight else [])
    heights = list(layers)
    events = [
        (i, z)
        for i, (z, L) in enumerate(layers.items(), 1)
        for _ in re.findall(r"(?m)^M400 U1\b", L)
    ]
    assert events == [(stop, rim)] and tp.MACRO in layers[rim], events
    assert not tp.PATH.search(layers[rim].split("M400 U1")[0])
    assert np.allclose(
        heights[: stop + 8], [0.20 + 0.12 * i for i in range(stop + 8)], atol=0.00005
    )
    if test:
        assert heights[-1] == 15.56
    assert any("; FEATURE: Support" in layer for layer in layers.values()) == knight
    if knight:
        assert [round(b - a, 3) for a, b in zip(heights, heights[1:]) if 48.98 <= a < 51.86] == [
            0.16
        ] * 18
        assert [
            z
            for z, chunk in layers.items()
            if "; FEATURE: Support interface" in chunk.split("; Z_HEIGHT:", 1)[1]
        ] == [49.62, 49.78, 49.94, 50.10, 50.58, 51.06, 51.22, 51.38, 51.54]
    stats = {key: state(key, rim) for key in entries}
    print(
        f"{plate:02d}: {len(entries)} pieces, stop before layer {stop}, printed {heights[stop - 2]}, final open {rim:.2f}, first lid {heights[stop]:.2f}",
        flush=True,
    )
    prev = 0.0
    for i, (z, layer) in enumerate(layers.items()):
        if z > round(rim + 0.96, 3):
            break
        h = (prev + z) * 0.5
        high = any(LIFT - 1e-4 <= h - q["seat"] <= LIFT + HOLD + 1e-4 for q in stats.values())
        X, Y, W, B, T, S, D = tracks(layer, high)
        for key, s in stats.items():
            name, n, cx, cy = key
            tag = plate, key, z
            window = (abs(X - cx) < s["a"] + 3.0) & (abs(Y - cy) < s["a"] * 1.155 + 3.0)
            if S.any():
                radial = np.hypot(X[S] - cx, Y[S] - cy) - W[S]
                assert radial.min() > s["a"] * 1.155 + 0.05, (tag, "internal support", radial.min())
                s["support"].append(radial.min())
            local = window & ~S
            p = X[local] - cx, Y[local] - cy, W[local], B[local], T[local]
            assert len(p[0]) > 90, (tag, "missing material")
            dense_foot(p, s, z, test, tag, rim, i)
            if s["seat"] < z <= rim:
                q = local & D
                dense = X[q] - cx, Y[q] - cy, W[q]
                grip(p, dense, s, tag, h)
        prev = z
    for key, s in stats.items():
        name, n, cx, cy = key
        margin = heights[stop - 2] - s["seat"] - s["metal"]
        assert margin > 0.1999 and s["gap"] >= 0.31, (plate, key, "clearance", margin, s["gap"])
        assert len(s["positions"]) == 20 and len(s["grips"]) == 60, (plate, key, s["positions"])
        assert s["count"] == round((rim - s["seat"]) / 0.12)
        for cat, sign in [("ramps", -1), ("outs", 1)]:
            seq = np.asarray(s[cat]).reshape(-1, 3)
            assert len(seq) >= 5 and np.min(np.diff(seq, axis=0) * sign) > -0.03, (
                plate,
                key,
                cat,
                seq,
            )
        assert len(s["floors"]) == 3 and len(s["seats"]) == 2
        assert s["bridge"] == round(rim + 0.12, 2) and len(s["closures"]) >= (8 if test else 5)
        assert bool(s["support"]) == knight
        backmin = min(s["back"])
        supportmsg = f" external supports r>={min(s['support']):.2f}" if knight else ""
        print(
            f"  {name:7s} M{n}, XY {cx:3d},{cy:3d}, floor {s['seat']:.2f}, pause gap {margin:.2f}, cap gap {s['gap']:.2f}, flats {limits(s['flats'])}, post {limits(s['posts'])}, grip {limits(s['grips'])}, rib backing {backmin[0]:.3f}/2.10 gap {max(b[1] for b in s['back']):.3f}, lid layers {len(s['closures'])}{supportmsg}",
            flush=True,
        )
        assert backmin[0] > 1.95 and max(b[1] for b in s["back"]) < 0.05, (
            plate,
            key,
            "thin backing",
            backmin,
        )
    return len(entries)


def verify(path):
    count = sum(check(path, plate) for plate in PLATES)
    assert count == 35
    print(
        f"PASS. {count} sealed seats including three test bases, all grip ribs, bridges and pause clearances."
    )
