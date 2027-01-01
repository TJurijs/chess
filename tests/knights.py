"""Estimate knight support coverage and continuity from projected extrusion footprints.

The fixture contains just the two measured boolean masks from the approved chin sample.
Pixels are 1/40 mm. The origin is (2, -6) mm relative to the center of the knight.
These checks do not model bridging, thermal contraction or filament spreading.
"""

import json
import math
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

REFZ = [4962, 4978, 4994, 5010, 5058, 5106, 5122, 5138, 5154]
N = 40
W, H = 16 * N, 12 * N


def fields(obj):
    return {e.get("key"): e.get("value") for e in obj.findall("metadata") if e.get("key")}


def area(mask):
    return float(np.sum(mask)) / N**2


def dice(a, b):
    if not (a.any() or b.any()):
        return 1
    return float(2 * (a & b).sum() / (a.sum() + b.sum()))


def descend(s, name):
    return next(e for e in s.findall("plate") if fields(e).get("index") == str(name))


def points(cmd, start, vals):
    dest = vals["X"], vals["Y"]
    if cmd == "1" or "I" not in vals:
        return [start, dest]
    cx = start[0] + vals["I"]
    cy = start[1] + vals.get("J", 0.0)
    r = math.hypot(start[0] - cx, start[1] - cy)
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    a1 = math.atan2(dest[1] - cy, dest[0] - cx)
    da = (a1 - a0) % ((2 if cmd == "3" else -2) * math.pi)
    n = max(1, math.ceil(r * abs(da) / 0.085))
    return (
        [start]
        + [
            (cx + r * math.cos(a0 + i * da / n), cy + r * math.sin(a0 + i * da / n))
            for i in range(1, n)
        ]
        + [dest]
    )


coor = re.compile(r"([XYIJE])(-?[\d.]+)")
R = 17  # pixels per mm for support continuity. Lip uses original 40 px/mm.


def gcode(raw, tool, ids):
    p = None
    owner = None
    w = 0.42
    z = dz = 0
    role = ""
    for line in raw.splitlines():
        if line.startswith("; MACHINE_END_GCODE_START"):
            break
        if line[0:1] == ";":
            if line.startswith("; Z_HEIGHT: "):
                z = round(float(line.split(": ")[1]) * 100)
            elif line.startswith("; LAYER_HEIGHT: "):
                dz = round(float(line.split(": ")[1]) * 100)
            elif line.startswith("; FEATURE: "):
                role = line[11:].strip()
            elif line.startswith("; LINE_WIDTH: "):
                w = float(line.split(": ")[1])
            elif line.startswith("; start printing object, unique label id: "):
                owner = int(line.split()[-1])
            elif line.startswith("; stop printing object"):
                owner = None
        elif line.startswith("T") and re.match(r"^T[0-9]\b", line):
            tool = int(line[1]) + 1
        elif line.startswith(("G1 X", "G2 X", "G3 X")):
            d = {k: float(v) for k, v in coor.findall(line)}
            if "Y" not in d:
                continue
            if (
                p is not None
                and d.get("E", 0) > 0
                and role not in ("Custom", "Prime tower", "Skirt", "Brim", "Skirt/Brim")
            ):
                if owner in ids:
                    typ = (
                        1 if role == "Support interface" else 2 if role.startswith("Support") else 0
                    )
                    yield z, dz, owner, typ, w, points(line[1], p, d), d["E"], tool, role
                elif role.startswith("Support"):
                    raise RuntimeError(("Unknown support ownership", z, owner, line))
            p = d["X"], d["Y"]


def samples(rows, kind):
    rr = []
    for typ, w, pts in rows:
        if bool(typ) != kind:
            continue
        if not kind and max(x for x, y in pts) < -10:
            continue
        for a, b in zip(pts, pts[1:]):
            m = max(1, math.ceil(math.dist(a, b) / 0.19))
            rr.append((m, *a, *b, w / 2))
    if not rr:
        return None
    a = np.asarray(rr)
    m = a[:, 0].astype(int)
    k = np.repeat(np.arange(len(a)), m)
    t = (np.arange(len(k)) - (np.cumsum(m) - m)[k]) / m[k]
    return a[k, 1:3] + (a[k, 3:5] - a[k, 1:3]) * t[:, None], a[k, 5]


def draw(rows, ox, oy, width, height, res):
    imgs = [Image.new("L", (width, height)) for _ in range(3)]
    tools = [ImageDraw.Draw(im) for im in imgs]
    for typ, w, line in rows:
        xy = [(round((x - ox) * res), round((y - oy) * res)) for x, y in line]
        tools[typ].line(xy, 1, width=max(1, round(w * res)), joint="curve")
    return tuple(np.asarray(img) > 0 for img in imgs)


def metric(pts):
    a, b = np.min(pts, axis=0), np.max(pts, axis=0)
    return tuple(float(round(float(x), 2)) for x in np.r_[a, b])


def analyze(data, reference, oid):
    errors = []
    modelpath = defaultdict(list)
    contour = defaultdict(list)
    for (z, h), rows in data.items():
        for typ, w, line in rows:
            if typ:
                contour[z, h].extend(line)
            else:
                modelpath[z, h].extend(line)
    assert contour, "no supports"
    sx, sy, ex, ey = metric([p for seq in contour.values() for p in seq])
    print(
        "Object",
        oid,
        "support XY",
        sx,
        sy,
        ex,
        ey,
        "support Z span",
        min(contour)[0] / 100,
        max(contour)[0] / 100,
        "layers",
        len(contour),
    )
    sx = math.floor(sx) - 1
    sy = math.floor(sy) - 1
    cols = (math.ceil(ex) + 1 - sx) * R
    rows = (math.ceil(ey) + 1 - sy) * R
    # Distinct heights per event allow adaptive tree paths at different Z.
    # Stored labels represent the most recent support or model at each XY.
    prevmod = np.full((rows, cols), -30000, dtype=np.int16)
    prevsup = prevmod.copy()
    prevpet = prevmod.copy()
    islands = []
    chgap = []
    gap = []
    hits = Counter()
    wings = []
    count = []
    foot = []
    zdata = defaultdict(list)
    for z, h in data:
        zdata[z].append(h)
    for z, hs in sorted(zdata.items()):
        if z > max(contour)[0] + 35:
            break
        events = []
        for h in hs:
            r = data[z, h]
            model, pet, pla = draw(r, sx, sy, cols, rows, R)
            sup = pet | pla
            if sup.any():
                labels, n = ndi.label(sup, structure=np.ones((3, 3)))
                areas = np.bincount(labels.ravel(), minlength=n + 1)
                prev = prevsup == z - h
                connected = np.bincount(labels[prev], minlength=n + 1)
                if z == h:
                    foot.append((n, round(float(sup.sum() / R**2), 2)))
                else:
                    for j in np.flatnonzero((connected == 0) & (areas > 0.04 * R**2)):
                        if not j:
                            continue
                        a = labels == j
                        v, u = np.nonzero(a)
                        closest = int(z - h - prevmod[a].max())
                        islands.append(
                            (
                                z / 100,
                                round(float(areas[j]) / R**2, 3),
                                *[
                                    round(float(x), 2)
                                    for x in (u.mean() / R + sx, v.mean() / R + sy)
                                ],
                                closest / 100 if closest < 20000 else None,
                            )
                        )
                    wings.append((round(float((sup & ~prev).sum() / sup.sum()), 3), z / 100))
                count.append((n, z / 100))
                if 2500 <= z <= 4900:
                    d = z - h - int(prevmod[sup].max())
                    if d < 24000:
                        chgap.append((d / 100, z / 100))
                    s = samples(r, True)
                    m = samples([q for h0 in hs for q in data[z, h0]], False)
                    if s and m:
                        d, j = cKDTree(m[0]).query(s[0])
                        gap.append((round(float((d - m[1][j] - s[1]).min()), 3), z / 100))
                hits["on_body"] += int((sup & (prevmod == z - h)).sum())
            if model.any():
                hits["bare_pla"] += int((model & (prevsup == z - h) & (prevpet != z - h)).sum())
                hits["petg"] += int((model & (prevpet == z - h)).sum())
            events.append((model, sup, pet))
        for model, sup, pet in events:
            prevmod[model] = z
            prevsup[sup] = z
            prevpet[pet] = z
    print("  Bed roots and mm2", foot, "detached starts >0.04 mm2", len(islands), islands[:8])
    print(
        "  Chest min same-layer XY clearance / Z",
        min(gap, default=None),
        "vertical clearance / Z",
        min(chgap, default=None),
        "max unsupported fraction / Z",
        max(wings, default=None),
    )
    print("  Full vertical contacts mm2", {k: round(v / R**2, 3) for k, v in hits.items()})
    if not foot or islands:
        errors.append("disconnected tree")
    if hits["on_body"] > 0.02 * R**2 or hits["bare_pla"] > 0.02 * R**2:
        errors.append("PLA touching")
    # Same exact projected mask grid and thresholds as the F sample.
    surf = np.full((H, W), 10000, dtype=np.int32)
    top = np.full_like(surf, -10000)
    base = top.copy()
    for (z, h), rows in sorted(data.items()):
        if z < 4680 or z > 5300:
            continue
        model, inf, sup = draw(rows, 2, -6, W, H, N)
        surf[(surf == 10000) & model] = z - h
        top[(surf == 10000) & inf] = z
        base[(surf == 10000) & sup] = z
    jaw = (surf >= 4900) & (surf <= 5287)
    first = int(surf[jaw].min())
    lip = jaw & (surf == first)
    hit = jaw & (surf == top)
    bare = jaw & (base > top)
    a = area
    fhit, flip = reference
    print(
        "  Lip Z %.2f / coverage %.2f%% / F lip %.2f%% / direct PETG %.2f vs F %.2f mm2 / F ratio %.2f%% / Dice %.4f"
        % (
            first / 100,
            100 * a(lip & hit) / a(lip),
            100 * a(flip & hit) / a(flip),
            a(hit),
            a(fhit),
            100 * a(hit) / a(fhit),
            dice(fhit, hit),
        )
    )
    print(
        "  PLA under chin within 0/0.16/0.32 mm (mm2)",
        [round(a(bare & ((surf - base) <= g)), 3) for g in (0, 16, 32)],
    )
    if (
        first != 4962
        or a(flip & hit) < 0.95 * a(flip)
        or a(hit) < 0.93 * a(fhit)
        or dice(fhit, hit) < 0.9
    ):
        errors.append("review chin coverage")
    if a(bare & (surf == base)) > 0.02:
        errors.append("bare PLA touching chin")
    return errors


def audit(path, p, reference):
    with zipfile.ZipFile(path) as f:
        si = descend(ET.fromstring(f.read("Metadata/slice_info.config")), p)
        fil = {int(e.get("id")): e.get("type") for e in si.findall("filament")}
        info = json.loads(f.read(f"Metadata/plate_{p}.json"))
        raw = f.read(f"Metadata/plate_{p}.gcode").decode().split("; CHANGE_LAYER", 1)[1]
    ids = [int(o.get("identify_id")) for o in si.findall("object") if o.get("skipped") == "false"]
    first = info["first_extruder"] + 1
    print("Plate", p, ids, fil, "first", first, flush=True)
    assert fil[first] == "PLA" and fil[4] == "PETG" and len(fil) == 2
    feet = defaultdict(list)
    for z, dz, o, typ, w, line, e, t, r in gcode(raw.split("; CHANGE_LAYER", 1)[0], first, ids):
        if typ == 0:
            feet[o].extend(line)
    centers = {}
    for o, pts in feet.items():
        a, b, c, d = metric(pts)
        centers[o] = (round((a + c) * 0.5, 2), round((b + d) * 0.5, 2))
    assert set(centers) == set(ids)
    grouped = defaultdict(lambda: defaultdict(list))
    roles = Counter()
    intz = set()
    bad = []
    for z, h, o, typ, w, line, e, t, role in gcode(raw, first, ids):
        if t != (4 if typ == 1 else first):
            bad.append((o, z, t, role))
        if typ == 1:
            intz.add(z)
        roles[t, typ] += e
        if z > 5300 and not typ:
            continue
        x0, y0 = centers[o]
        grouped[o][z, h].append((typ, w, [(x - x0, y - y0) for x, y in line]))
    print(
        "  Filament mm (slot, 0=model, 1=interface, 2=support)",
        {k: round(v, 2) for k, v in roles.items()},
        "incorrect tool use",
        len(bad),
    )
    print(
        "  Interface heights",
        [z / 100 for z in sorted(intz)],
        "missing F",
        [z / 100 for z in REFZ if z not in intz],
        flush=True,
    )
    assert set(REFZ) == intz, (p, sorted(intz))
    issues = {}
    for o in ids:
        errors = analyze(grouped[o], reference, o)
        if errors:
            issues[o] = errors
    print("Plate", p, "REVIEW" if bad or issues else "PASS", issues, flush=True)
    assert not bad and not issues, (p, bad[:5], issues)


def verify(path):
    with np.load(Path(__file__).with_name("chin_reference.npz"), allow_pickle=False) as masks:
        reference = masks["contact"], masks["lip"]
    for p in (8, 11):
        audit(path, p, reference)
    print("PASS. All four knight trees and their PETG interfaces.")
