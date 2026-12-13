"""Produce a visual proof of the LTspice drawings, one per cell family."""

from collections import defaultdict
from math import atan2, pi
from html import escape
from common import OUT, write
from build_stdcells import SYMS, family, cells


def proof(path):
    parts = []
    pins = []
    for l in path.read_text().splitlines():
        op, *a = l.split()
        if op == "LINE":
            x, y, u, v = a[1:]
            parts.append(f'<path d="M{x} {y}L{u} {v}"/>')
        elif op in ("RECTANGLE", "CIRCLE", "ARC"):
            x, y, u, v, *ends = map(int, a[1:])
            cx, cy = (u + x) / 2, (y + v) / 2
            rx, ry = abs(x - u) / 2, abs(y - v) / 2
            if op == "RECTANGLE":
                parts.append(f'<rect x="{min(x,u)}" y="{min(y,v)}" width="{2*rx}" height="{2*ry}"/>')
            elif op == "CIRCLE":
                parts.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/>')
            else:
                sx, sy, ex, ey = ends
                angle = (atan2(cy - ey, ex - cx) - atan2(cy - sy, sx - cx)) % (2 * pi)
                parts.append(f'<path d="M{sx} {sy} A{rx} {ry} 0 {int(angle>pi)} 0 {ex} {ey}"/>')
        elif op == "TEXT":
            x, y, align, size, *text = a
            anchor = {"Left": "start", "Center": "middle", "Right": "end"}[align]
            parts.append(
                f'<text x="{x}" y="{int(y)+3}" text-anchor="{anchor}" font-size="{9+int(size)}" stroke="none" fill="#25425b">{escape(" ".join(text))}</text>'
            )
        elif op == "PIN":
            x, y = map(int, a[:2])
            pins.append((x, y))
            parts.append(f'<circle cx="{x}" cy="{y}" r="2.2" fill="#00867c" stroke="none"/>')
    ys = [y for x, y in pins]
    return (
        parts,
        (min(x for x, y in pins) + max(x for x, y in pins)) / 2,
        (min(ys) + max(ys)) / 2,
        max(ys) - min(ys),
    )


def main():
    groups = defaultdict(list)
    for n in cells():
        groups[family(n)].append(n)
    cols = 4
    width = cols * 252 + 40
    order = sorted(groups, key=lambda k: (k.startswith(("df", "sd", "dlh", "dll", "lgcp", "slgcp")), k))
    y = 88
    body = []
    for i in range(0, len(order), cols):
        batch = order[i : i + cols]
        rows = [proof(SYMS / (groups[k][0] + ".asy")) for k in batch]
        h = max(148, 78 + max(row[3] for row in rows))
        for col, (k, (items, cx, cy, span)) in enumerate(zip(batch, rows)):
            x = col * 252 + 146
            body += [
                f'<text x="{x}" y="{y+18}" font-size="13" font-weight="bold" fill="#126e6c" text-anchor="middle">{k.upper()}</text>',
                f'<g transform="translate({x-cx} {y+h/2+10-cy})" stroke="#16334b" fill="none" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round">',
                *items,
                "</g>",
            ]
        y += h
        body.append(f'<path d="M24 {y}H{width-24}" stroke="#cddce2"/>')
    p = OUT / "validation/stdcells/symbols.svg"
    write(
        p,
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{y+20}" viewBox="0 0 {width} {y+20}" font-family="Arial,sans-serif">',
            '<rect width="100%" height="100%" fill="#ffffff"/>',
            '<text x="32" y="39" font-size="23" font-weight="bold" fill="#16334b">IHP SG13G2  /  LTspice standard cells</text>',
            f'<text x="32" y="65" fill="#47637b" font-size="14">{len(groups)} families   &#183;   {len(cells())} cells   &#183;   Teal dots mark schematic pins   &#183;   Supply pins are explicit</text>',
            *body,
            "</svg>",
        ],
    )
    print(p)


if __name__ == "__main__":
    main()
