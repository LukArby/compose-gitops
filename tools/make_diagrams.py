#!/usr/bin/env python3
"""Generates docs/images/flow.svg and docs/images/flow.drawio from one description,
so the picture shown on GitHub and the editable draw.io source never drift apart.

    python3 tools/make_diagrams.py

Edit NODES and EDGES below, or open the .drawio file in draw.io for a one-off change
(then export it as SVG over flow.svg by hand).
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
W, H = 1200, 470
BG, PANEL, LINE, TEXT, MUTED = "#0a0e13", "#161b22", "#30363d", "#e6edf3", "#8b949e"
GREEN, CYAN, AMBER, RED = "#3fb950", "#56d4dd", "#d29922", "#f85149"

# id: (x, y, w, h, title, subtitle, accent)
NODES = {
    "renovate": (40, 80, 210, 86, "Renovate", "scheduled pipeline", CYAN),
    "mr": (315, 80, 210, 86, "Merge request", "grouped, labelled, reviewed", CYAN),
    "git": (590, 80, 210, 86, "Git main", "one repository per service", CYAN),
    "diff": (40, 290, 210, 86, "Diff + backup", "secrets masked, last 3 kept", AMBER),
    "up": (315, 290, 210, 86, "docker compose up", "on the target host", AMBER),
    "health": (590, 290, 210, 86, "Health check", "healthy, stable, no crash loop", AMBER),
    "ok": (960, 210, 200, 86, "Deployed", "job green, notification", GREEN),
    "rollback": (960, 356, 200, 86, "Rollback", "file restored, job red", RED),
}
# (from, to, label, route) route: "h" straight horizontal, "elbow" down-left-down, "diag" to the right
EDGES = [
    ("renovate", "mr", "", "h"),
    ("mr", "git", "merge", "h"),
    ("git", "diff", "deploy-compose.yml  -e apply=true", "elbow"),
    ("diff", "up", "", "h"),
    ("up", "health", "", "h"),
    ("health", "ok", "RESULT=OK", "diag"),
    ("health", "rollback", "RESULT=FAIL", "diag"),
]


def svg():
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-label="Flow: Renovate opens a merge request, the merge updates Git, the deploy playbook diffs, '
         f'backs up, runs docker compose up and checks health; healthy means deployed, unhealthy means rollback">',
         '<style>.f{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace}'
         f'.t{{font-size:19px;font-weight:700;fill:{TEXT}}}.s{{font-size:13px;fill:{MUTED}}}'
         f'.l{{font-size:13px;fill:{MUTED}}}.h{{font-size:14px;fill:{MUTED};letter-spacing:2px}}</style>',
         '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
         f'<path d="M0 0L10 5L0 10z" fill="{MUTED}"/></marker>'
         f'<pattern id="g" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#1c2430"/></pattern></defs>',
         f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/><rect width="{W}" height="{H}" rx="14" fill="url(#g)"/>',
         f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="none" stroke="{LINE}" stroke-width="2"/>',
         '<text x="40" y="50" class="f h">UPDATE</text><text x="170" y="266" class="f h">DEPLOY</text>']
    for a, b, label, route in EDGES:
        ax, ay, aw, ah = NODES[a][:4]
        bx, by, bw, bh = NODES[b][:4]
        if route == "h":
            x1, y1, x2, y2 = ax + aw, ay + ah / 2, bx, by + bh / 2
            d = f"M{x1} {y1}L{x2 - 3} {y2}"
            lx, ly = (x1 + x2) / 2, y1 - 9
        elif route == "elbow":
            x1, y1, x2, y2 = ax + aw / 2, ay + ah, bx + bw / 2, by
            mid = (y1 + y2) / 2 - 12
            d = f"M{x1} {y1}L{x1} {mid}L{x2} {mid}L{x2} {y2 - 3}"
            lx, ly = (x1 + x2) / 2, mid - 9
        else:
            x1, y1, x2, y2 = ax + aw, ay + ah / 2, bx, by + bh / 2
            d = f"M{x1} {y1}L{x1 + 45} {y1}L{x1 + 45} {y2}L{x2 - 3} {y2}"
            lx, ly = (x1 + 45 + x2) / 2 + 2, y2 - 9
        o.append(f'<path d="{d}" fill="none" stroke="{MUTED}" stroke-width="2" marker-end="url(#a)"/>')
        if label:
            o.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" class="f l">{escape(label)}</text>')
    for x, y, w, h, title, sub, color in NODES.values():
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{PANEL}" stroke="{LINE}" stroke-width="2"/>'
                 f'<rect x="{x}" y="{y + 10}" width="4" height="{h - 20}" fill="{color}"/>'
                 f'<text x="{x + 20}" y="{y + 38}" class="f t">{escape(title)}</text>'
                 f'<text x="{x + 20}" y="{y + 62}" class="f s">{escape(sub)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def drawio():
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for nid, (x, y, w, h, title, sub, color) in NODES.items():
        value = escape(f'<b>{title}</b><br><font color="{MUTED}" style="font-size:11px">{sub}</font>', {'"': "&quot;"})
        style = (f"rounded=1;whiteSpace=wrap;html=1;fillColor={PANEL};strokeColor={color};strokeWidth=2;"
                 f"fontColor={TEXT};fontFamily=Courier New;fontSize=15;align=left;spacingLeft=14;arcSize=12;")
        cells.append(f'<mxCell id="{nid}" value="{value}" style="{style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    for i, (a, b, label, _) in enumerate(EDGES):
        style = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor={MUTED};strokeWidth=2;"
                 f"fontColor={MUTED};fontFamily=Courier New;fontSize=11;labelBackgroundColor={BG};endArrow=block;")
        cells.append(f'<mxCell id="e{i}" value="{escape(label)}" style="{style}" edge="1" parent="1" source="{a}" target="{b}">'
                     '<mxGeometry relative="1" as="geometry"/></mxCell>')
    return ('<mxfile host="app.diagrams.net"><diagram name="flow" id="flow">'
            f'<mxGraphModel dx="1200" dy="700" grid="1" gridSize="10" page="1" pageWidth="{W}" pageHeight="{H}" background="{BG}">'
            "<root>" + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "flow.svg").write_text(svg(), encoding="utf-8")
    (OUT / "flow.drawio").write_text(drawio(), encoding="utf-8")
    print("written:", OUT / "flow.svg", OUT / "flow.drawio")
