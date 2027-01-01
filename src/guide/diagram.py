import json
from pathlib import Path
import manifold3d as md
from reportlab.lib.colors import HexColor as C

here = Path(__file__).parent.resolve()


def diagram(
    x, y, p, H, rect, grey, ivory, rust, ink, darkteal, paper, dot, line, text, body, muted
):
    strips = json.loads((here / "strips.json").read_text())
    rect(x, y, 235, 184, grey)
    sc = 1.96
    left = min(i[0] for i in strips["model"])
    right = max(i[2] for i in strips["support"])
    a = x + 58 - (left + right) * sc / 2
    b = y + 155

    def transform(u, v):
        return a + u * sc, b - v * sc

    # Merge visible extents of the sliced roads at each height. Keep individual tree branches.
    def graph(section, colour, outline=None, lw=0.3):
        path = p.beginPath()
        for loop in section.to_polygons():
            for i, (u, v) in enumerate(loop):
                X, Y = transform(u, v)
                (path.moveTo if i == 0 else path.lineTo)(X, H - Y)
            path.close()
        if colour:
            p.setFillColor(C(colour))
        if outline:
            p.setStrokeColor(C(outline))
            p.setLineWidth(lw)
        p.drawPath(path, stroke=int(bool(outline)), fill=int(bool(colour)), fillMode=1)

    def section(role):
        thick = 0.74 if role == "PETG" else 0.005
        return md.CrossSection(
            [
                [(l, max(lo - thick, 0)), (r, max(lo - thick, 0)), (r, hi + thick), (l, hi + thick)]
                for l, lo, r, hi in strips[role]
            ]
        ).simplify(0.088)

    model = section("model")
    tree = section("support")
    contact = section("PETG")
    p.saveState()
    p.setLineJoin(1)
    graph(tree, "#68B8AE", "#368F83", 0.36)
    graph(model, ivory, grey, 4.0)
    graph(model, ivory, "#948B7B", 0.58)
    graph(contact, rust)
    p.restoreState()

    def target(role, z):
        opts = [s for s in strips[role] if s[1] < z <= s[3]]
        if not opts:
            opts = [min(strips[role], key=lambda s: abs(s[3] - z))]
        lo, base, hi, top = max(opts, key=lambda s: s[2])
        return (lo + hi) / 2, (base + top) / 2

    for (u, v), h, label1, label2, col in [
        ((-4, 61), 24, "Knight", "Light or Dark PLA", ink),
        (target("PETG", 49.57), 67, "Contact layer", "Interface PETG", rust),
        (target("support", 22.24), 113, "Tree support", "Same PLA as knight", darkteal),
    ]:
        X, Y = transform(u, v)
        dot(X, Y, 2.1, col, paper, 0.55)
        line(X + 1, Y + 1, x + 117, y + h + 3, col, 0.72)
        line(x + 117, y + h + 3, x + 124, y + h + 3, col, 0.72)
        text(x + 129, y + h + 2, label1, 9.65, "b", col, limit=104)
        text(x + 129, y + h + 15, label2, 9.25, "r", body, limit=104)
    text(
        x + 117.5, y + 174, "SIDE VIEW    /    GAP AND CONTACT LAYER ENLARGED", 7.4, "b", muted, "c"
    )
