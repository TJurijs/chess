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

here = Path(__file__).resolve().parent
src = here
renders = here
out = here.parents[1] / "build"
out.mkdir(parents=True, exist_ok=True)
dest = out / "Chess - Print guide.pdf"
data = json.loads((src / "summary.json").read_text(encoding="utf-8-sig"))
j = {int(x["id"]): x for x in data}
assert sorted(j) == list(range(1, 13))
testlight = bool(j[1]["ivory"])
testrole = "Light" if testlight else "Dark"
testkey = "ivory" if testlight else "black"
assert j[1][testkey] > 0 and j[1]["red"] > 0 and not j[1].get("petg", 0)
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


def z(i, k=0):
    return f"{float(j[i]['heights'][k]):.2f}"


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
tot = 6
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
graphite = "#1B2529"
silver = "#BDD1D6"
rust = "#B44520"
warm = "#FFF2E8"
red = "#B83635"
p = Canvas(str(dest), pagesize=A4, pageCompression=1)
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
    for q, name in enumerate(["Kit", "Setup", "Tests", "Board", "Pieces", "List"], 1):
        x = 218 + q * 46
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


def boardstep(n, x, y, title, msg, w, stop):
    circle(x + 10, y - 3, 9.3, n)
    text(x + 30, y, title, 11.3, "b", ink, limit=w - 32)
    return par(x + 30, y + 17, msg, w - 30, 10.3, 14.2, body, maxy=stop)


def testbed(x, y, w, h):
    rect(x, y, w, h, grey)
    text(x + w / 2, y + h - 8, "FRONT   /   PRINTER DOOR", 7.4, "b", muted, "c")


def call(x, y, txt):
    text(x, y, txt, 10.5, "b", teal)


def card(x, y, w, n, role, material, uses, c, dark=False):
    rect(x, y, w, 81, grey)
    dot(x + 20, y + 20, 10.5, c, rule if not dark else None)
    text(x + 20, y + 23.4, n, 9.9, "b", paper if dark else ink, "c")
    text(x + 37, y + 24, role, 12, "b", ink)
    text(x + 10, y + 47, material, 9.8, "m", body)
    text(x + 10, y + 66, uses, 9.4, "r", muted)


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


page(1, "01    /    What you need", "Forma chess")
text(R, 84, "Print & assembly guide", 14, "it", teal, "r")
picture("Set", L, 98, full, 292, 0.605)
text(
    L,
    405,
    "460 × 460 × 8.8 mm board   /   55 mm squares   /   95 mm king   /   32 pieces",
    11.4,
    "m",
    ink,
)
par(
    L,
    430,
    "Four magnetic panels form the board. Steel washers give the panels weight, and a hex nut steadies each piece. Start with two small prints to check your hardware before making the set.",
    full,
    10.6,
    14.5,
    maxy=448,
)
sub(L, 479, "Hardware shopping list")
text(R, 478, "Buy the total to include both tests.", 9.8, "m", teal, "r")
table(
    492,
    columns([168, 215, 261, 311], "lcccl"),
    ["Hardware", "Set", "Tests", "Total", "Target size in mm"],
    [
        ("M10 hex nut", "16", "1", "17", "16.8 across flats × 7.7 high"),
        ("M12 hex nut", "12", "1", "13", "18.8 across flats × 9.5 high"),
        ("M16 hex nut", "4", "1", "5", "23.7 across flats × 12.4 high"),
        ("M10 flat washer", "32", "2", "34", "29.8 outer × 10.5 inner × 2.3 thick"),
        ("Axial disc magnet", "16", "2", "18", "8 diameter × 2.6 thick"),
    ],
    22.5,
    9.9,
    8.15,
    (3,),
)
par(
    L,
    648,
    "Measure before printing. Nut width is the distance between two opposite flat faces. Sizes vary by supplier. Use large steel washers and discs with poles on the flat faces. A 2.5 mm washer or 3 mm disc sits too high.",
    full,
    10.1,
    13.8,
    maxy=676,
)
rect(L, 688, full, 60, faint)
for off, val, t in [
    (14, grams(total("ivory")), "Light PLA"),
    (149, grams(total("black")), "Dark PLA"),
    (279, grams(total("petg")), "Interface PETG"),
    (398, duration(total("seconds")), "Print time"),
]:
    text(L + off, 715, val, 16.9, "serif", darkteal, limit=120)
    label(L + off, 734, t, teal)
par(
    L,
    765,
    "Estimates include supports and purging for plates 03 to 12. Allow extra for both tests, pauses and retries.",
    full,
    9.7,
    13.3,
    muted,
    maxy=766,
)
jump(L, 785, "Set up the printer on page 2", 2)
jump(L + 302, 785, "Find all 12 plates on page 6", 6)
p.showPage()


page(2, "02    /    Printer setup", "Before the first print")
for yy, name, action in [
    (
        114,
        "PRINT",
        "Open the pre-sliced file for a P1S with a 0.4 mm nozzle, AMS and SuperTack. No changes needed.",
    ),
    (
        133,
        "START HERE",
        "Open the editable project in Bambu Studio. Before slicing plate 11, see page 5.",
    ),
]:
    text(L, yy, name, 10.4, "b", teal)
    text(L + 79, yy, action, 10.25, "r", body, limit=full - 79)

sub(L, 168, "Match the four project filaments")
text(R, 167, "Load the AMS in this order.", 9.2, "r", muted, "r")
w = (full - 21) / 4
for k, (name, material, uses, c, d) in enumerate(
    [
        ("Draft", "Bambu PLA Matte", "Tests 01 and 02", red, True),
        (
            "Light",
            "Bambu PLA Matte",
            "01, 03 to 09" if testlight else "Plates 03 to 09",
            ivory,
            False,
        ),
        (
            "Dark",
            "Bambu PLA Matte",
            "03 to 06, 10 to 12" if testlight else "01, 03 to 06, 10 to 12",
            graphite,
            True,
        ),
        ("Interface", "Bambu PETG Basic", "Knights 08 and 11", graphite, True),
    ]
):
    card(L + k * (w + 7), 184, w, k + 1, name, material, uses, c, d)
par(
    L,
    286,
    "When syncing the AMS, choose Mapping. Direct Override replaces the project list. In Send Print Job, check the material in each slot. Dark PLA and Interface PETG may look identical.",
    full,
    10.3,
    14.25,
    maxy=317,
)
par(
    L,
    327,
    f"Plate 01 uses Draft and {testrole}. Plate 02 uses Draft alone. Reserve PETG for the thin support interface on plates 08 and 11. Only PLA touches the build plate.",
    full,
    10.3,
    14.25,
    maxy=345,
)

line(L, 360, R, 360)
sub(L, 390, "Why we recommend Cool Plate SuperTack", 16)
jump(
    R - 104,
    389,
    "Bambu Lab plate care",
    "https://bambu-lab-uk.myshopify.com/products/bambu-cool-plate-supertack",
    105,
)
par(
    L,
    413,
    "Two panels print with the checks against the plate and two with the checks facing up. SuperTack gives the underside a fine matte texture that helps the two finishes look alike. Its grip also helps keep the large panels flat as they cool, reducing corner lift and warping.",
    full,
    10.4,
    14.45,
    maxy=444,
)
par(
    L,
    466,
    "Select Cool Plate SuperTack in Studio and fit the same plate to the printer. The project uses 45 °C for PLA and turns the auxiliary fan off during printing. Keep the plate clean and dry. Use water and mild detergent to remove grease. Avoid solvents.",
    full,
    10.4,
    14.45,
    maxy=496,
)

line(L, 512, R, 512)
sub(L, 542, "One pause on every plate")
par(
    L,
    566,
    "Studio may flag modified G-code. The project changes the pause command to lower the bed by 80 mm for access and return it on resume. Keep this setting in the project. Use only the saved pauses.",
    full,
    10.35,
    14.2,
    maxy=584,
)
boardstep(
    1,
    L,
    612,
    "Check Preview before sending",
    "In START HERE, keep the saved positions, adaptive layers and 100% scale, then choose Slice plate. In either file, check the pause against page 6 and lay out the inserts.",
    full,
    647,
)
boardstep(
    2,
    L,
    674,
    "Wait for the bed to stop",
    "Stay clear of the hot nozzle. Seat each insert flat and below its rim. If any metal rocks, moves freely or sticks up, keep the print paused until you correct the fit.",
    full,
    709,
)
boardstep(
    3,
    L,
    736,
    "Clear your hands and tools, then press Resume",
    "Leave the axes alone. The printer raises the bed and finishes the open rim before covering the metal. Watch the first passes for loose strands or a lifted insert.",
    full,
    773,
)
p.showPage()


page(3, "03    /    Plates 01 and 02", "Check the fit")
par(
    L,
    113,
    "Both tests seal the hardware inside. Use the same batch of nuts, washers and magnets you plan to use for the full set. All diagrams show the printer door at the bottom.",
    full,
    10.45,
    14.4,
    maxy=130,
)
sub(L, 159, "Mark the same pole on every magnet", 15.8)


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


for i, (ttl, desc) in enumerate(
    [
        (
            "1    Dot the top",
            "Stack the discs so they attract. Mark the top face with a permanent marker. Let it dry.",
        ),
        (
            "2    Slide one off",
            "Slide the marked disc sideways. Keep the stack upright and the loose disc dot up.",
        ),
        (
            "3    Mark and repeat",
            "Dot the next exposed face. Repeat for all 18 discs. Each dot now marks the same pole.",
        ),
    ]
):
    w = (full - 16) / 3
    x = L + i * (w + 8)
    rect(x, 173, w, 125, grey)
    u = x + w / 2 - 9
    for v in [215, 207, 199] if i == 0 else [215, 207]:
        disc(u, v, False)
    if i == 0:
        disc(u, 199, True)
        marker(u + 6, 197)
    elif i == 1:
        disc(u + 52, 194, True)
        arrow(u - 3, 190, u + 26, 190, teal, 1.3, 5)
    else:
        disc(u, 207, True)
        marker(u + 6, 205)
        disc(u + 55, 213, True)
    text(x + 10, 244, ttl, 10.45, "b", teal)
    par(x + 10, 260, desc, w - 19, 9.5, 12.25, body, maxy=289)
sub(L, 330, "01    Small board joint", 16)
text(R, 329, "Before layer 21    /    2 washers + 2 magnets", 10.15, "m", teal, "r")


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
    text(x + w / 2, y + 97, "Tab  /  dot DOWN" if tab else "Socket  /  dot UP", 10.2, "b", ink, "c")


testbed(L, 344, 261, 139)
joint(L + 18, 356, False)
joint(L + 143, 356, True)
x2 = L + 278
call(x2, 357, "Insert one washer in each half")
par(
    x2,
    375,
    "Press the discs in flat. Leave the left dot visible. Flip the right disc once so the dot faces the bed. Check all four inserts and resume.",
    R - x2,
    10.15,
    13.7,
    maxy=419,
)
call(x2, 434, "Join the cooled halves")
par(
    x2,
    451,
    "Keep the tab pointing right. Turn the socket over like a book page, left to right. Move it to the right of the tab and slide the halves together.",
    R - x2,
    10.15,
    13.7,
    maxy=481,
)
par(
    L,
    506,
    "Look for a flush seam, alternating squares and print lines running the same way. Shake gently to check for rattles. If the parts repel, recheck the socket flip and the marking method before printing the board.",
    full,
    10.1,
    13.8,
    maxy=537,
)
line(L, 546, R, 546)
sub(L, 576, "02    Three weighted bases", 16)
text(R, 575, "Before layer 121    /    1 of each nut size", 10.15, "m", teal, "r")
testbed(L, 593, 261, 116)
for dx, name, n, diam, flats in [
    (44, "Pawn", "M10", 30, 16.8),
    (128, "Rook", "M12", 36, 18.8),
    (215, "King", "M16", 39, 23.7),
]:
    xx, yy = L + dx, 634
    dot(xx, yy, diam * 0.87, red)
    dot(xx, yy, diam * 0.87 - 3, None, "#FA9990", 0.85)
    nut(xx, yy, flats * 0.97)
    text(xx, 678, name + "  /  " + n, 10.1, "b", ink, "c")
call(x2, 606, "Insert all three nuts at one pause")
par(
    x2,
    624,
    "From left to right, use M10, M12 and M16. Match the flat sides. Press each nut straight down past the three small ridges until it sits below the rim.",
    R - x2,
    10.2,
    13.75,
    maxy=666,
)
par(
    x2,
    688,
    "Resume and let the lids close. Once cool, check for sealed tops, flat bottoms and no rattle.",
    R - x2,
    10.2,
    13.75,
    maxy=718,
)
linkSafety(735)
p.showPage()


page(4, "04    /    Plates 03 to 06", "Magnetic board")
par(
    L,
    113,
    "Print plates 03 to 06 once each. Keep the saved orientations. In Preview, choose Filament. Look for checks on the last three layers of 03 and 06 and the first three of 04 and 05. No supports are needed.",
    full,
    10.4,
    14.4,
    maxy=131,
)
sub(L, 161, "Eight washers and four discs per panel", 15.4)
text(R, 160, f"Before layer {pause(3)}   /   Z {z(3)} mm", 10.1, "m", teal, "r")


def panel(x, tab):
    w = 194
    y = 210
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


panel(L + 31, True)
panel(R - 218, False)
par(
    L,
    447,
    "Fit one large M10 washer per post. Start with all dots up. For 03 and 06, flip each disc once. For 04 and 05, leave the dots up. Lay all four discs flat. Check all 12 inserts sit below their rims. The front bar collects excess PLA.",
    full,
    10.05,
    13.2,
    maxy=479,
)
line(L, 485, R, 485)
sub(L, 515, "Assembly from the Light side")


def grid(x, y, s, n):
    for i in range(4):
        for k in range(4):
            rect(x + i * s, y + k * s, s + 0.12, s + 0.12, ivory if (i + k) % 2 == 0 else graphite)
    dot(x + 2 * s, y + 2 * s, 14, teal, paper, 1.6)
    text(x + 2 * s, y + 2 * s + 3.8, f"{n:02}", 11, "b", paper, "c")


x = L + 8
y = 535
for i, k, num in [(0, 0, 5), (1, 0, 6), (0, 1, 3), (1, 1, 4)]:
    grid(x + i * 112, y + k * 112, 26.5, num)
label(x + 109, y + 237, "Light side", muted, "c", 8.1)
x2 = L + 258
for yy, head, desc in [
    (
        546,
        "1    Position the tab panels",
        "Let each panel cool flat. Keep 06 as printed. Rotate 03 a half turn on the table. Place them as shown, with the tabs pointing inward.",
    ),
    (
        630,
        "2    Turn the sockets over",
        "Turn 04 over front to back. Turn 05 over left to right. Lower them onto the tabs. All checks now face up and the rounded corners point out.",
    ),
    (
        715,
        "3    Check the seams",
        "The near right square should be Light. Check that the print lines run left to right. If the magnets repel, check the panel positions before trying again.",
    ),
]:
    text(x2, yy, head, 11.25, "b", teal)
    par(x2, yy + 17, desc, R - x2, 10.15, 13.65, maxy=yy + 59)
p.showPage()


page(5, "05    /    Plates 07 to 12", "Weighted pieces")
par(
    L,
    113,
    "Print 07 to 09 in Light and 10 to 12 in Dark. Each side has 16 pieces. The Dark pieces use 3% gyroid infill to save PLA. Seat one nut in each piece, as on plate 02, before pressing Resume.",
    full,
    10.5,
    14.4,
    maxy=130,
)
x = L
y = 148
testbed(x, y, 235, 174)
label(x + 117.5, y + 18, "07, 10    /    Rear of printer", muted, "c", 8.25)
for k in range(4):
    for i in range(3):
        xx = x + 37 + 53.5 * k
        yy = y + 48 + 43 * i
        dot(xx, yy, 17 if not i else 15, teal if not i else ivory, None if not i else muted)
        text(xx, yy + 3, "M12" if i == 0 else "M10", 9.4, "b", paper if not i else ink, "c")
x2 = L + 258
for i, (plate, ttl, desc) in enumerate(
    [
        (
            "07, 10",
            "Pawns, rooks and bishops",
            "Use eight M10 nuts in the two front rows. The rear row takes four M12 nuts, with the rooks at the ends.",
        ),
        (
            "08, 11",
            "Knights",
            "Insert one M12 per knight. Keep your fingers clear of the tree support beside each base.",
        ),
        (
            "09, 12",
            "King and queen",
            "Use two M16 nuts per plate. Fit one in the king on the left and one in the queen on the right.",
        ),
    ]
):
    yy = 161 + i * 60
    text(x2, yy, plate, 10.7, "b", teal)
    text(x2 + 48, yy, ttl, 11.1, "m", ink)
    par(x2, yy + 17, desc, R - x2, 10.05, 13.2, maxy=yy + 43.5)
line(L, 342, R, 342)


sub(L, 373, "Tree supports on plates 08 and 11")
from diagram import diagram

diagram(L, 388, p, H, rect, grey, ivory, rust, ink, darkteal, paper, dot, line, text, body, muted)
text(x2, 399, "Each knight prints in one piece.", 11, "b", teal)
par(
    x2,
    418,
    "A PLA tree rises from the build plate, clear of the chest. Each tip has one dense PETG layer under the chin. Keep the saved purge settings. PRINT already includes a smaller prime tower on plate 11.",
    R - x2,
    10.25,
    13.95,
    maxy=474,
)
text(x2, 496, "Let the print cool before removal.", 11, "b", teal)
par(
    x2,
    515,
    "Steady the neck. Use flush cutters to clip the branches in small sections, away from the chest. Gently peel the PETG from the chin. Avoid pulling on the muzzle or ears.",
    R - x2,
    10.25,
    13.95,
    maxy=571,
)
rect(L, 584, full, 69, faint)
rect(L, 584, 2.4, 69, teal)
text(L + 13, 602, "Only if you re-slice plate 11 in START HERE", 10.6, "b", teal)
text(R - 13, 602, "Keep the 55 mm default for all other plates.", 9.35, "m", darkteal, "r")
for yy, n, s in [
    (
        622,
        1,
        "Set Prime tower width to 28 mm, Infill gap to 100% and tower line width to 0.42 mm. Leave Rib wall off.",
    ),
    (
        640,
        2,
        "Slice and send only plate 11. Close without saving. Reopen START HERE before slicing any other plate.",
    ),
]:
    text(L + 13, yy, n, 10.05, "b", teal)
    text(L + 28, yy, s, 9.95, "r", body, limit=full - 38)
sub(L, 682, "Finished sizes")
text(R, 681, "Millimetres, excluding optional felt", 9.4, "r", muted, "r")
table(
    694,
    columns([161, 226, 291, 358, 425, 489], "lcccccc"),
    ["Measure", "King", "Queen", "Bishop", "Knight", "Rook", "Pawn"],
    [
        ("Height", "95", "84", "77", "74", "61", "56"),
        ("Base diameter", "39", "37", "34", "33", "36", "30"),
    ],
    20.5,
    10,
    8.65,
)
par(
    L,
    773,
    "Check that each base sits flat. Add thin adhesive felt if desired. Put a light square at each player’s near right corner. Place the Light queen on a light square and the Dark queen on a dark square.",
    full,
    9.85,
    13.3,
    maxy=787,
)
p.showPage()


page(6, "06    /    Quick reference", "Print checklist")
par(
    L,
    113,
    "Tick each plate after it cools. Each plate pauses once, just before the layer shown. Put all the listed hardware in at that stop. Use the plate numbers to find the prints in Bambu Studio.",
    full,
    10.55,
    14.4,
    maxy=130,
)
sub(L, 163, "Inserts by plate")
text(R, 162, "Layers apply to the saved settings.", 9.35, "m", muted, "r")
jobs = [
    ("Joint test", "Draft + " + testrole, "2 washers + 2 discs  (see p. 3)"),
    ("Base test", "Draft", "1 M10 + 1 M12 + 1 M16"),
    ("Lower left", "Light + Dark", "8 washers + 4 discs, dots DOWN"),
    ("Lower right", "Light + Dark", "8 washers + 4 discs, dots UP"),
    ("Upper left", "Light + Dark", "8 washers + 4 discs, dots UP"),
    ("Upper right", "Light + Dark", "8 washers + 4 discs, dots DOWN"),
    ("Pawns, rooks, bishops", "Light", "8 M10 + 4 M12"),
    ("Knights", "Light + PETG", "2 M12"),
    ("King and queen", "Light", "2 M16"),
    ("Pawns, rooks, bishops", "Dark", "8 M10 + 4 M12"),
    ("Knights", "Dark + PETG", "2 M12"),
    ("King and queen", "Dark", "2 M16"),
]
vals = []
for n, (name, spool, items) in enumerate(jobs, 1):
    h, m = divmod(round(j[n]["seconds"] / 60), 60)
    vals.append(["", f"{n:02}", name, spool, f"{h}h {m:02}m", str(pause(n)), items])
table(
    178,
    columns([53, 83, 191, 268, 323, 369], "cclcccl"),
    ["", "ID", "Print", "Filament", "Time", "Layer", "Insert at the pause"],
    vals,
    24.5,
    9.45,
    8.1,
    (1, 5),
    (2, 6, 9),
)
for k in range(12):
    rect(L + 6, 200 + k * 24.5 + 7.5, 9.5, 9.5, paper, muted, 0.65)
par(
    L,
    511,
    "Only the knight supports use PETG at the contact layer. M10, M12 and M16 refer to hex nuts. Use large M10 flat washers and 8 × 2.6 mm disc magnets marked as shown on page 3.",
    full,
    9.85,
    13.65,
    muted,
    maxy=527,
)
sub(L, 558, "Filament and time")
text(
    R,
    557,
    "PRINT times exclude pauses and are rounded to the nearest minute.",
    9.35,
    "r",
    muted,
    "r",
)


def gsum(key, ids):
    return f"{total(key, ids):.1f} g"


def row(ids, name, fil):
    return [name, fil, duration(total("seconds", ids))]


groups = [
    row([1], "01    Joint test", f"{j[1]['red']:.1f} g Draft + {j[1][testkey]:.1f} g {testrole}"),
    row([2], "02    Base test", f"{j[2]['red']:.1f} g Draft"),
    row(
        range(3, 7),
        "03 to 06    Board",
        f"{gsum('ivory', range(3, 7))} Light + {gsum('black', range(3, 7))} Dark",
    ),
    row(
        range(7, 10),
        "07 to 09    Light pieces",
        gsum("ivory", range(7, 10)) + " Light + " + gsum("petg", [8]) + " PETG",
    ),
    row(
        range(10, 13),
        "10 to 12    Dark pieces",
        gsum("black", range(10, 13)) + " Dark + " + gsum("petg", [11]) + " PETG",
    ),
]
table(
    573,
    columns([192, 414], "llr"),
    ["Group", "Filament", "Print time"],
    groups,
    22.5,
    9.9,
    8.1,
    (2,),
    (2,),
)
note(
    725,
    58,
    "Before pressing Resume",
    "Check that every insert is seated below its rim and every magnet dot faces the correct way. Keep hands and tools clear. The bed returns automatically.",
)
p.showPage()
p.save()
reader = PdfReader(str(dest))
assert len(reader.pages) == tot
words = [" ".join(pg.extract_text().split()) for pg in reader.pages]
alltext = " ".join(words)
assert all(
    s not in alltext.lower().split()
    for s in [
        "ivory",
        "black",
        "red",
        "silver",
        "hold",
        "later",
        "future",
        "spare",
        "iteration",
        "tuning",
        "prototype",
    ]
    if s != "hold"
)
assert all(
    s not in alltext.lower()
    for s in ["fit 4", "on hold", "w10", "tune the", "test later", "two queens", "extra queen"]
)
assert "M16 hex nut 4 1 5" in words[0] and "M10 flat washer 32 2 34" in words[0]
assert "80 mm" in words[1] and "SuperTack" in words[1] and "permanent marker" in words[2]
assert "DOT DOWN" in words[3] and "DOT UP" in words[3]
assert all(
    a in words[0]
    for a in [
        grams(total("ivory")),
        grams(total("black")),
        grams(total("petg")),
        duration(total("seconds")),
    ]
)
assert [i for i in j if j[i]["support"]] == [8, 11]
assert all(a not in alltext for a in ("Draft A ", "Draft B ", "PLA Basic"))
assert all(a in words[1] for a in ("PETG Basic", "Interface", "Mapping"))
assert all(
    s in words[4]
    for s in ("smaller prime tower", "flush cutters", "branches", "Tree supports", "3% gyroid")
)
assert all(s in words[1] for s in ("PRINT", "START HERE", "pre-sliced"))
assert all(
    s in words[4]
    for s in (
        "55 mm default",
        "Prime tower width to 28 mm",
        "Infill gap to 100%",
        "tower line width to 0.42 mm",
        "Rib wall off",
        "Close without saving",
        "Reopen START HERE",
    )
)
assert sum(j[i]["count"] for i in range(7, 13)) == 32
for i, (task, spool, _) in enumerate(jobs, 1):
    h, m = divmod(round(j[i]["seconds"] / 60), 60)
    assert f"{i:02} {task} {spool} {h}h {m:02}m {pause(i)}" in words[-1], words[-1]
assert all(len(page.get("/Annots", [])) >= 6 for page in reader.pages)
print(dest, "Verified", len(reader.pages), "pages.")
