"""Generate the Forma chess print and assembly guide using Bambu Studio totals."""

from pathlib import Path
import math, json, os
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor as C
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics as fm
from PIL import Image
from pypdf import PdfReader
from diagram import diagram

here = Path(__file__).resolve().parent
src = here
renders = here
out = here.parents[1] / "build"
out.mkdir(parents=True, exist_ok=True)
dest = out / "Chess - Print guide.pdf"
data = json.loads((src / "summary.json").read_text(encoding="utf-8-sig"))
j = {int(x["id"]): x for x in data}
assert sorted(j) == list(range(1, 13))
assert [n for n in j if j[n].get("petg", 0)] == [8, 11]
assert j[8]["ivory"] and j[11]["black"]
for v in data:
    v.setdefault("petg", 0)
assert all(len(j[i]["pauses"]) == 1 for i in j)


def total(key, ids=range(3, 13)):
    return sum(float(j[i][key]) for i in ids)


def duration(s):
    h, m = divmod(int(round(s / 60)), 60)
    if not h:
        return f"{m} min"
    return f"{h} h {m:02} min"


def pause(i, k=0):
    return int(j[i]["pauses"][k])


def grams(g):
    return f"{float(g):,.1f} g"


for key, f in [
    ("r", "segoeui.ttf"),
    ("m", "seguisb.ttf"),
    ("b", "segoeuib.ttf"),
    ("serif", "georgia.ttf"),
    ("it", "georgiai.ttf"),
    ("mono", "consola.ttf"),
]:
    fm.registerFont(TTFont(key, str(Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / f)))
W, H = A4
L, R = 36, W - 36
full = R - L
cx = W / 2
tot = 4
ink = "#172427"
body = "#35484D"
teal = "#006B61"
darkteal = "#07544D"
muted = "#506569"
faint = "#E8F4F1"
paper = "#FFFFFF"
rule = "#C9D6D4"
grey = "#F2F5F4"
ivory = "#F4E9D1"
blue = "#3385D6"
blueink = "#155591"
graphite = "#1B2529"
silver = "#BDD1D6"
rust = "#B44520"
warm = "#FFF2E8"
red = "#B83635"
p = Canvas(str(dest), pagesize=A4, pageCompression=1, invariant=True)
p.setTitle("Forma chess  |  P1S print and assembly guide")
p.setAuthor("Forma chess")
p.setSubject("Weighted chess pieces, magnetic board and pause settings for the Bambu Lab P1S")


def text(x, y, t, s=10, f="r", col=ink, align="l", limit=None):
    t = str(t)
    w = fm.stringWidth(t, f, s)
    if limit is not None:
        assert w <= limit, (x, y, t, w, limit)
    x -= {"l": 0, "r": w, "c": w / 2}[align]
    assert x > 5 and x + w < W - 5 and 10 < y < H - 7, (x, y, t, w)
    p.setFont(f, s)
    p.setFillColor(C(col))
    p.drawString(x, H - y, t)


def par(x, y, t, w=full, s=10.4, lh=14.6, col=body, f="r", maxy=None):
    row = ""
    for word in t.split():
        trial = (row + " " + word).lstrip()
        if fm.stringWidth(trial, f, s) > w:
            text(x, y, row, s, f, col, limit=w)
            row = word
            y += lh
        else:
            row = trial
    if row:
        text(x, y, row, s, f, col, limit=w)
    if maxy is not None:
        assert y <= maxy, (round(y, 1), maxy, t[:55])
    return y


def rect(x, y, w, h, fill=paper, edge=None, lw=0.6):
    p.setLineWidth(lw)
    if fill:
        p.setFillColor(C(fill))
    if edge:
        p.setStrokeColor(C(edge))
    p.rect(x, H - y - h, w, h, fill=int(bool(fill)), stroke=int(bool(edge)))


def line(x, y, x1, y1, col=rule, lw=0.65):
    p.setStrokeColor(C(col))
    p.setLineWidth(lw)
    p.line(x, H - y, x1, H - y1)


def dot(x, y, r, fill, edge=None, lw=0.65):
    p.setLineWidth(lw)
    if fill:
        p.setFillColor(C(fill))
    if edge:
        p.setStrokeColor(C(edge))
    p.circle(x, H - y, r, fill=int(bool(fill)), stroke=int(bool(edge)))


def shape(points, fill, edge=None, lw=0.65):
    b = p.beginPath()
    b.moveTo(points[0][0], H - points[0][1])
    for x, y in points[1:]:
        b.lineTo(x, H - y)
    b.close()
    if fill:
        p.setFillColor(C(fill))
    if edge:
        p.setStrokeColor(C(edge))
    p.setLineWidth(lw)
    p.drawPath(b, fill=int(bool(fill)), stroke=int(bool(edge)))


def arrow(x, y, x1, y1, col=rust, lw=2, head=6.5):
    ang = math.atan2(y1 - y, x1 - x)
    line(x, y, x1 - 1.6 * math.cos(ang), y1 - 1.6 * math.sin(ang), col, lw)
    shape(
        [(x1, y1)]
        + [(x1 - head * math.cos(ang + d), y1 - head * math.sin(ang + d)) for d in (-0.58, 0.58)],
        col,
    )


def picture(name, x, y, w, h, dy=0.5):
    image = renders / (name + ".png")
    iw, ih = Image.open(image).size
    scale = max(w / iw, h / ih)
    ww, hh = iw * scale, ih * scale
    p.saveState()
    mask = p.beginPath()
    mask.rect(x, H - y - h, w, h)
    p.clipPath(mask, fill=0, stroke=0)
    p.drawImage(
        str(image), x + (w - ww) * 0.5, H - y - h + (h - hh) * (1 - dy), ww, hh, mask="auto"
    )
    p.restoreState()


def label(x, y, t, col=teal, align="l", s=8.5):
    text(x, y, t.upper(), s, "b", col, align)


def sub(x, y, t, s=16.5):
    text(x, y, t, s, "serif")


def table(y, cols, header, rows, h=24, size=10, headsize=8, emphasis=(), seps=()):
    rect(L, y, full, 22, ink)

    def cell(col, t, yy, cc, ff, ss):
        x1, x2, align = col
        x = {"l": x1 + 8, "r": x2 - 8, "c": (x1 + x2) / 2}[align]
        text(x, yy, t, ss, ff, cc, align, x2 - x1 - 7)

    for col, t in zip(cols, header):
        cell(col, t.upper(), y + 14.1, paper, "b", headsize)
    for i, row in enumerate(rows):
        yy = y + 22 + i * h
        if not i % 2:
            rect(L, yy, full, h, grey)
        if i in seps:
            line(L, yy, R, yy, rule, 0.8)
        for k, (col, t) in enumerate(zip(cols, row)):
            cell(
                col,
                t,
                yy + h / 2 + size * 0.33,
                teal if k in emphasis else ink if k == 0 else body,
                "m" if k == 0 or k in emphasis else "r",
                size,
            )
    line(L, y + 22 + len(rows) * h, R, y + 22 + len(rows) * h)


def columns(stops, aligns):
    return list(zip([L] + stops, stops + [R], aligns))


def page(n, section, title):
    p.bookmarkPage("p" + str(n))
    p.addOutlineEntry(title, "p" + str(n))
    for a in range(2):
        for b in range(2):
            rect(L + 7 * a, 23 + 7 * b, 7, 7, teal if a == b else ivory)
    label(L + 23, 34, "Forma    /    Chess", ink)
    label(R, 34, section, teal, "r")
    line(L, 49, R, 49)
    text(L - 1, 87, title, 30, "serif")
    line(L, 801, R, 801)
    label(L, 819, "P1S   /   0.4 mm   /   SuperTack", muted, s=8)
    for q, name in enumerate(["Setup", "Tests", "Board", "Pieces"], 1):
        x = 213 + q * 65
        label(x, 819, name, teal if q == n else muted, "c", 7.9)
        p.linkRect(name, "p" + str(q), (x - 22, H - 826, x + 22, H - 806), thickness=0)
        if q == n:
            line(x - 16, 801, x + 16, 801, teal, 1.8)
    text(R, 819, f"{n} / {tot}", 8.5, "m", muted, "r")


def note(y, h, heading, msg, intense=False):
    bg, col = (warm, rust) if intense else (faint, teal)
    rect(L, y, full, h, bg)
    rect(L, y, 2.4, h, col)
    text(L + 13, y + 18, heading, 10.6, "b", col)
    par(L + 13, y + 35, msg, full - 26, 10, 13.4, body, maxy=y + h - 7)


def circle(x, y, r, letter, fill=teal, col=paper):
    dot(x, y, r, fill)
    text(x, y + 3.1, letter, 9.3, "b", col, "c")


def hexagon(x, y, r, color=silver, edge=body, lw=0.6):
    shape(
        [
            (
                x + r * math.cos(math.radians(30 + a * 60)),
                y + r * math.sin(math.radians(30 + a * 60)),
            )
            for a in range(6)
        ],
        color,
        edge,
        lw,
    )


def washer(x, y, r):
    dot(x, y, r, silver, body, 0.65)
    dot(x, y, r * 0.35, ivory, body, 0.5)


def nut(x, y, r):
    hexagon(x, y, r)
    dot(x, y, r * 0.45, ivory, body, 0.5)


def jump(x, y, t, target, w=None, col=teal):
    size = 9.4
    wid = fm.stringWidth(t, "m", size)
    text(x, y, t, size, "m", col, limit=w)
    line(x, y + 2.6, x + wid, y + 2.6, col, 0.44)
    area = (x - 2, H - y - 5, x + wid + 2, H - y + 11)
    if type(target) == int:
        p.linkRect(t, "p" + str(target), area, thickness=0)
    else:
        p.linkURL(target, area, relative=0, thickness=0)


def testbed(x, y, w, h):
    rect(x, y, w, h, grey)
    text(x + w / 2, y + h - 8, "FRONT   /   PRINTER DOOR", 7.4, "b", muted, "c")


def call(x, y, txt):
    text(x, y, txt, 10.5, "b", teal)


def ell(x, y, rx, ry, c, stroke=None):
    if stroke:
        p.setStrokeColor(C(stroke))
    p.setLineWidth(0.6)
    p.setFillColor(C(c))
    p.ellipse(x - rx, H - y - ry, x + rx, H - y + ry, fill=1, stroke=int(bool(stroke)))


def linkSafety(y):
    rect(L, y, full, 45, warm)
    text(L + 11, y + 17, "Keep loose magnets away from children.", 10.45, "b", rust)
    text(
        L + 11,
        y + 34,
        "If you think someone swallowed a magnet, seek medical care immediately.",
        10,
        "r",
        body,
    )
    jump(
        R - 105,
        y + 30,
        "CPSC magnet safety",
        "https://www.cpsc.gov/Safety-Education/Safety-Education-Centers/Magnets",
        101,
        rust,
    )


def disc(u, v, marked=True):
    ell(u, v + 5, 18, 6, "#889FA4", body)
    rect(u - 18, v, 36, 5, "#889FA4")
    for s in (-18, 18):
        line(u + s, v, u + s, v + 5, body, 0.6)
    ell(u, v, 18, 6, "#D6E4E6", body)
    if marked:
        ell(u, v, 4.35, 2.1, ink)


def marker(u, v):
    shape([(u - 2, v - 5), (u + 3, v), (u + 19, v - 14), (u + 14, v - 19)], teal, ink, 0.5)
    shape([(u - 1, v - 5), (u + 3, v - 1), (u - 4, v + 2)], ink)


def mdot(x, y, vis=True):
    dot(x, y, 7.3, "#FEBD54", ink, 0.85)
    if vis:
        dot(x, y, 2.7, ink)


def joint(x, y, tab):
    w, h = 85, 78
    rect(x, y, w, h, red, ink, 0.6)
    a = x + w
    d = 1 if tab else -1
    shape(
        [
            (a, y + 21),
            (a + 17 * d, y + 24),
            (a + 21 * d, y + 28),
            (a + 21 * d, y + 50),
            (a + 17 * d, y + 54),
            (a, y + 57),
        ],
        red if tab else "#CB5756",
        ink,
        0.6,
    )
    if tab:
        line(a, y + 21.4, a, y + 56.6, red, 1.5)
    washer(x + 33, y + 39, 25.8)
    dot(x + 33, y + 39, 8.2, red)
    mdot(a + d * 10.4, y + 39, not tab)
    text(
        x + w / 2,
        y + 97,
        "Tab   /   dot DOWN" if tab else "Socket   /   dot UP",
        10.2,
        "b",
        ink,
        "c",
    )


def panel(x, tab, y):
    w = 194
    mid = x + w / 2
    text(
        mid,
        y - 17,
        "03 + 06    /    TABS    /    DOT DOWN"
        if tab
        else "04 + 05    /    SOCKETS    /    DOT UP",
        10.05,
        "b",
        rust if tab else teal,
        "c",
    )
    rect(x, y, w, w, ivory, muted)
    for i in [35, 115, 195]:
        for k in [35, 115, 195]:
            if (i, k) != (115, 115):
                washer(x + i * w / 230, y + k * w / 230, 12.5)
    for i in [65, 165]:
        for f in [0, 1]:

            def pt(a, b):
                return (x + a, y + i * w / 230 + b) if not f else (x + i * w / 230 + b, y + w - a)

            if tab:
                shape(
                    [pt(0, -9), pt(-8, -8), pt(-10, -6), pt(-10, 6), pt(-8, 8), pt(0, 9)],
                    ivory,
                    muted,
                )
            else:
                shape(
                    [pt(0, -9), pt(8, -8), pt(10, -6), pt(10, 6), pt(8, 8), pt(0, 9)],
                    "#E4D7B9",
                    muted,
                )
            xx, yy = pt(-4.85 if tab else 5.3, 0)
            dot(xx, yy, 4.7, "#FAB640", ink, 0.65)
            if not tab:
                dot(xx, yy, 1.92, ink)
    label(mid, y + w / 2 - 2, "Checks up" if tab else "Checks down", ink, "c", 8.4)
    text(
        mid,
        y + w / 2 + 12,
        "Dot hidden" if tab else "Dot visible",
        9.3,
        "m",
        rust if tab else teal,
        "c",
    )
    rect(mid - 23, y + w + 2, 46, 6, "#A9B6B4")
    label(mid, y + w + 24, "Front    /    Printer door", muted, "c", 8.1)


def grid(x, y, s, n):
    for i in range(4):
        for k in range(4):
            rect(x + i * s, y + k * s, s + 0.12, s + 0.12, ivory if (i + k) % 2 == 0 else graphite)
    dot(x + 2 * s, y + 2 * s, 14, teal, paper, 1.6)
    text(x + 2 * s, y + 2 * s + 3.8, f"{n:02}", 11, "b", paper, "c")


page(1, "01    /    Setup", "Forma chess")
text(R, 85, "Print & assembly guide", 14, "it", teal, "r")
picture("Set", L, 98, full, 313, 0.605)
text(
    L,
    428,
    "460 × 460 × 8.8 mm board   /   55 mm squares   /   95 mm king   /   32 pieces",
    11.1,
    "m",
    ink,
)
credit = "Inspired by the official FIDE World Championship chess set."
jump(L, 445, credit, "https://shop.worldchess.com/pages/championship-chess-set")
text(
    L + fm.stringWidth(credit, "m", 9.4) + 7,
    445,
    "Forma is an independent design.",
    9.5,
    "r",
    muted,
)
sub(L, 473, "Hardware")
text(R, 472, "Totals include both tests.", 9.8, "m", teal, "r")
table(
    482,
    columns([161, 205, 254, 303], "lcccl"),
    ["Hardware", "Set", "Tests", "Total", "Target dimensions in mm"],
    [
        ("M10 hex nut", "16", "1", "17", "16.8 across flats × 7.7 high"),
        ("M12 hex nut", "12", "1", "13", "18.8 across flats × 9.5 high"),
        ("M16 hex nut", "4", "1", "5", "23.7 across flats × 12.4 high"),
        ("Large M10 washer", "32", "2", "34", "29.8 outer × 10.5 inner × 2.3 thick"),
        ("Axial disc magnet", "16", "2", "18", "8 diameter × 2.6 thick"),
    ],
    20.3,
    10,
    8.35,
    (3,),
)
par(
    L,
    620,
    "Measure a sample first. Use steel nuts and washers. A 2.5 mm washer or 3 mm magnet sits too high.",
    full,
    10.05,
    13,
    body,
    maxy=621,
)
sub(L, 646, "Load the AMS")
text(R, 645, "Bambu PLA Matte   /   Bambu PETG Basic", 9.7, "m", teal, "r")
for i, (role, colour, desc, qty) in enumerate(
    [
        ("Draft PLA", red, "Tests 01 and 02", "47 g for tests"),
        ("Light PLA", ivory, "Board and pieces", grams(total("ivory"))),
        ("Dark PLA", graphite, "Board and pieces", grams(total("black"))),
        ("PETG", blue, "Optional interface", grams(total("petg"))),
    ]
):
    w = (full - 15) / 4
    x = L + i * (w + 5)
    rect(x, 657, w, 65, grey)
    dot(x + 17, 673, 9.5, colour, rule if i == 1 else None)
    text(x + 17, 676.5, str(i + 1), 9.6, "b", ink if i == 1 else paper, "c")
    text(x + 33, 677, role, 10.6, "b", ink)
    text(x + 9, 695, desc, 9.3, "r", muted)
    text(x + 9, 712, qty, 10.3, "m", ink)
text(L, 742, "Open START HERE - Chess.3mf in Bambu Studio.", 11.1, "b", teal)
text(R, 742, f"Set only   /   {duration(total('seconds'))}", 10.1, "m", ink, "r")
par(
    L,
    759,
    "Choose P1S, 0.4 mm and Cool Plate SuperTack. Use Mapping to match materials. Keep the saved orientations, layer heights and 100% scale. Start with plates 01 and 02.",
    full,
    10.25,
    14.2,
    maxy=774,
)
text(
    L,
    790,
    "Estimates include PETG for the knights. Test 01 also uses about 3 g of a second PLA color.",
    9.25,
    "r",
    muted,
)
p.showPage()


page(2, "02    /    Plates 01 and 02", "Check the fit")
par(
    L,
    112,
    "Slice one plate at a time. In Preview, confirm the pause before the layer shown. Both tests seal the hardware inside, so use the same batch you plan to use for the set.",
    full,
    10.5,
    14.4,
    maxy=128,
)
rect(L, 143, full, 86, faint)
rect(L, 143, 2.4, 86, teal)
text(L + 12, 163, "At every pause", 12, "b", teal)
par(
    L + 12,
    181,
    "Wait for motion to stop. Nuts, washers and magnets may need a little pressure as tolerances vary. Press straight down until each insert is snug and flush against the pocket floor, below the rim. If it rocks or sticks up, stay paused. Keep clear of the hot nozzle. Remove hands and tools before resuming.",
    full - 24,
    10.35,
    14.5,
    body,
    maxy=219,
)
sub(L, 259, "Mark the same pole on every magnet", 16)
for i, (ttl, desc) in enumerate(
    [
        (
            "1    Mark the top",
            "Stack the discs. Dot the top face with a permanent marker and let it dry.",
        ),
        (
            "2    Slide one off",
            "Slide the marked disc sideways. Keep it dot up and the stack upright.",
        ),
        ("3    Repeat", "Mark the newly exposed face. Repeat until all 18 discs have a dot."),
    ]
):
    w = (full - 16) / 3
    x = L + i * (w + 8)
    rect(x, 273, w, 120, grey)
    u = x + w / 2 - 9
    for v in [314, 306, 298] if i == 0 else [314, 306]:
        disc(u, v, False)
    if i == 0:
        disc(u, 298, True)
        marker(u + 6, 296)
    elif i == 1:
        disc(u + 52, 293, True)
        arrow(u - 3, 289, u + 26, 289, teal, 1.3, 5)
    else:
        disc(u, 306, True)
        marker(u + 6, 304)
        disc(u + 55, 312, True)
    text(x + 10, 343, ttl, 10.5, "b", teal)
    par(x + 10, 359, desc, w - 19, 9.5, 12, body, maxy=384)
sub(L, 424, "01    Board joint", 16)
text(R, 423, f"Draft + any PLA    /    Before layer {pause(1)}", 10.35, "m", teal, "r")
testbed(L, 437, 261, 135)
joint(L + 18, 448, False)
joint(L + 143, 448, True)
x2 = L + 278
call(x2, 449, "One washer and one magnet per half")
par(
    x2,
    466,
    "Use any PLA for the second color (slot 3 by default). Keep the left dot up. Flip the right magnet so its dot faces the bed.",
    R - x2,
    10.1,
    13.55,
    maxy=504,
)
call(x2, 522, "Join the cooled halves")
par(
    x2,
    539,
    "Flip the socket left to right, like a page. Place it to the right of the tab. Slide together and check for a flush seam, attraction and no rattle.",
    R - x2,
    10.1,
    13.55,
    maxy=570,
)
sub(L, 603, "02    Weighted bases", 16)
text(R, 602, f"Draft PLA    /    Before layer {pause(2)}", 10.35, "m", teal, "r")
testbed(L, 616, 261, 110)
for dx, name, n, diam, flats in [
    (44, "Pawn", "M10", 30, 16.8),
    (128, "Rook", "M12", 36, 18.8),
    (215, "King", "M16", 39, 23.7),
]:
    xx, yy = L + dx, 656
    dot(xx, yy, diam * 0.87, red)
    dot(xx, yy, diam * 0.87 - 3, None, "#FA9990", 0.85)
    nut(xx, yy, flats * 0.97)
    text(xx, 701, name + "  /  " + n, 10, "b", ink, "c")
call(x2, 630, "Fit all three nuts at the same stop")
par(
    x2,
    648,
    "From left to right, fit M10, M12 and M16. Align the flats and press each nut past the three small ridges.",
    R - x2,
    10.15,
    14,
    maxy=678,
)
par(
    x2,
    700,
    "Resume to close the lids. Once cool, check for sealed tops, flat bases and no rattle.",
    R - x2,
    10.15,
    14,
    maxy=720,
)
linkSafety(742)
p.showPage()


page(3, "03    /    Plates 03 to 06", "Magnetic board")
par(
    L,
    113,
    "Print all four panels in Light and Dark PLA. Use a clean SuperTack plate for a similar finish on both sides and less warping. In Preview, check that the prime tower clears each panel.",
    full,
    10.45,
    14.4,
    maxy=131,
)
sub(L, 165, "8 washers and 4 magnets per panel", 16)
text(R, 164, f"Before layer {pause(3)}    /    All 12 inserts at once", 10.05, "m", teal, "r")
panel(L + 31, True, 213)
panel(R - 218, False, 213)
par(
    L,
    453,
    "Place one washer over each post. Start with all magnets dot up. Flip each magnet once for 03 and 06. Leave the dots up for 04 and 05. Press all inserts flat and below their rims before resuming.",
    full,
    10.4,
    14.3,
    maxy=470,
)
text(
    L,
    488,
    "In Filament view, the checks appear on the last three layers of 03 and 06 and the first three of 04 and 05.",
    9.55,
    "m",
    teal,
    limit=full,
)
line(L, 500, R, 500)
sub(L, 526, "Join the four panels")
text(R, 525, "View from the Light side", 10.1, "m", teal, "r")
x = L + 6
y = 540
for i, k, num in [(0, 0, 5), (1, 0, 6), (0, 1, 3), (1, 1, 4)]:
    grid(x + i * 112, y + k * 112, 26.5, num)
label(x + 109, y + 237, "Light side", muted, "c", 8.2)
x2 = L + 253
for yy, head, desc in [
    (
        553,
        "1    Position the tabs",
        "Let the panels cool flat. Keep 06 as printed. Rotate 03 by 180° on the table. Point the tabs inward.",
    ),
    (
        625,
        "2    Flip the sockets",
        "Turn 04 over front to back and 05 left to right. Lower them onto the tabs. All checks face up, with rounded corners on the outside.",
    ),
    (
        709,
        "3    Check the seams",
        "The near right square should be Light. If a joint repels, check the panel positions and magnet directions. Never force it.",
    ),
]:
    text(x2, yy, head, 11.3, "b", teal)
    par(x2, yy + 18, desc, R - x2, 10.5, 14.35, maxy=yy + 63)
p.showPage()


page(4, "04    /    Plates 07 to 12", "Weighted pieces")
par(
    L,
    112,
    "Print 07 to 09 in Light PLA and 10 to 12 in Dark PLA. Fit one nut per piece. Align the flats and press the nut all the way down, as in test 02.",
    full,
    10.5,
    14.4,
    maxy=130,
)
testbed(L, 145, 235, 167)
label(L + 117.5, 162, "07, 10    /    Rear of printer", muted, "c", 8.25)
for k in range(4):
    for i in range(3):
        xx = L + 37 + 53.5 * k
        yy = 190 + 42 * i
        dot(xx, yy, 17 if not i else 15, teal if not i else ivory, None if not i else muted)
        text(xx, yy + 3, "M12" if i == 0 else "M10", 9.4, "b", paper if not i else ink, "c")
x2 = L + 255
for yy, plate, ttl, desc in [
    (
        158,
        "07, 10",
        "Pawns, rooks and bishops",
        "Eight M10 nuts in the front two rows. Four M12 nuts in the rear row.",
    ),
    (
        214,
        "08, 11",
        "Knights",
        "One M12 in each base. Keep clear of the tree supports beside the knights.",
    ),
    (
        270,
        "09, 12",
        "King and queen",
        "One M16 in the king on the left and one M16 in the queen on the right.",
    ),
]:
    text(x2, yy, plate, 10.7, "b", teal)
    text(x2 + 46, yy, ttl, 11.1, "m", ink)
    par(x2, yy + 17, desc, R - x2, 10.15, 13.4, maxy=yy + 33)
sub(L, 346, "Under the knight’s chin")
text(R, 345, "Keep tree supports on for both options.", 9.9, "m", teal, "r")
diagram(
    L, 360, p, H, rect, grey, ivory, blueink, ink, darkteal, paper, dot, line, text, body, muted
)
text(x2, 373, "PETG interface (recommended)", 11, "b", blueink)
par(
    x2,
    390,
    "Only the contact layer uses PETG. Any color works. Keep the saved settings for a smoother chin.",
    R - x2,
    10.15,
    13.5,
    maxy=421,
)
text(x2, 440, "PLA only", 11, "b", teal)
par(
    x2,
    457,
    "The chin may feel slightly rougher than the rest of the piece. In Objects, select the knights on 08 and 11. Apply these Support settings to both.",
    R - x2,
    10.15,
    13.5,
    maxy=486,
)
for i, (k, v) in enumerate(
    [
        ("Support/raft interface", "Default"),
        ("Top Z distance", "0.20 mm"),
        ("Top interface spacing", "0.50 mm"),
    ]
):
    yy = 506 + i * 16.5
    line(x2, yy - 11, R, yy - 11)
    text(x2, yy, k, 9.6, "m", body)
    text(R, yy, v, 9.75, "b", teal, "r")
par(
    L,
    564,
    "Let the knights cool. Steady the neck and clip the branches in small sections. Peel away any PETG.",
    full,
    10.1,
    13.5,
    body,
    maxy=565,
)
sub(L, 598, "Pause checklist")
text(R, 597, "One stop per plate, before the layer shown.", 9.8, "m", teal, "r")
rows = [
    ("01", "Joint test", "2 washers + 2 magnets, left dot up and right dot down"),
    ("02", "Base test", "1 M10 + 1 M12 + 1 M16"),
    ("03, 06", "Board tabs", "8 washers + 4 magnets, dots DOWN"),
    ("04, 05", "Board sockets", "8 washers + 4 magnets, dots UP"),
    ("07, 10", "Pawns, rooks, bishops", "8 M10 + 4 M12"),
    ("08, 11", "Knights", "2 M12"),
    ("09, 12", "King and queen", "2 M16"),
]
vals = []
for group, subject, items in rows:
    ids = [int(i) for i in group.split(", ")]
    layers = {pause(i) for i in ids}
    assert len(layers) == 1
    vals.append((group, subject, str(layers.pop()), items))
table(
    610,
    columns([100, 218, 269], "clcl"),
    ["Plates", "Print", "Layer", "Insert on each plate"],
    vals,
    21.6,
    9.75,
    8.2,
    (0, 2),
    (2, 4),
)
p.showPage()
p.save()
reader = PdfReader(str(dest))
assert len(reader.pages) == tot
words = [" ".join(pg.extract_text().split()) for pg in reader.pages]
alltext = " ".join(words)
assert all(
    item in words[0]
    for item in [
        "START HERE - Chess.3mf",
        "official FIDE",
        "M12 hex nut 12 1 13",
        "Large M10 washer 32 2 34",
        "Axial disc magnet 16 2 18",
        duration(total("seconds")),
    ]
)
assert "Draft + any PLA" in words[1] and "pocket floor" in words[1] and "snug" in words[1]
assert "DOT DOWN" in words[2] and "DOT UP" in words[2]
assert "PLA only" in words[3] and "0.20 mm" in words[3] and "0.50 mm" in words[3]
assert all(
    token not in alltext.lower()
    for token in ("g-code", "gcode", "pre-sliced", "80 mm", "page 5", "page 6", "prime tower width")
)
assert all(len(page.get("/Annots", [])) >= 4 for page in reader.pages)
assert all(" ".join(row) in words[3] for row in vals)
assert sum(j[i]["count"] for i in range(7, 13)) == 32
print("Verified", len(reader.pages), "pages,", len(alltext.split()), "words and all 12 plates.")
