"""Generate tiled, low-contrast background patterns (original artwork) into static/bg/.
Run: python tools/make_backgrounds.py
"""
import os
import random
import cairosvg

OUT = os.path.join(os.path.dirname(__file__), "..", "static", "bg")
S = 260  # tile size


def tile(bg, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}"><rect width="{S}" height="{S}" fill="{bg}"/>{body}</svg>'


def scatter(n, seed, draw):
    rnd = random.Random(seed)
    out, pts = [], []
    while len(pts) < n:
        x, y = rnd.uniform(20, S - 20), rnd.uniform(20, S - 20)
        if all((x - a) ** 2 + (y - b) ** 2 > 55 ** 2 for a, b in pts):
            pts.append((x, y))
            out.append(draw(x, y, rnd.uniform(-30, 30), rnd.uniform(0.8, 1.2)))
    return "".join(out)


def g(x, y, r, s, inner):
    return f'<g transform="translate({x:.0f} {y:.0f}) rotate({r:.0f}) scale({s:.2f})">{inner}</g>'


PAW = ('<ellipse cx="0" cy="3" rx="7" ry="5.5"/><circle cx="-7" cy="-5" r="2.8"/><circle cx="-2.4" cy="-9" r="2.8"/>'
       '<circle cx="2.6" cy="-9" r="2.8"/><circle cx="7.2" cy="-5" r="2.8"/>')
BONE = '<path d="M-10 -2 H10 M-10 2 H10" stroke-width="4"/><circle cx="-12" cy="-3" r="3.4"/><circle cx="-12" cy="3" r="3.4"/><circle cx="12" cy="-3" r="3.4"/><circle cx="12" cy="3" r="3.4"/>'
LEAF = '<path d="M-10 10 C-12 -6 0 -14 12 -12 C12 2 4 12 -10 10 Z"/><path d="M-10 10 L6 -6" fill="none" stroke-width="1.6"/>'
SPARK = '<path d="M0 -8 L2 -2 L8 0 L2 2 L0 8 L-2 2 L-8 0 L-2 -2 Z"/>'
DUMB = '<path d="M-8 0 H8" stroke-width="3"/><rect x="-13" y="-6" width="5" height="12" rx="1.5"/><rect x="8" y="-6" width="5" height="12" rx="1.5"/>'
DOT = '<circle cx="0" cy="0" r="3"/>'
WAVE = '<path d="M-14 0 Q-7 -6 0 0 T14 0" fill="none" stroke-width="2.4"/>'
SUN = '<circle cx="0" cy="0" r="6"/><path d="M0 -12 V-9 M0 9 V12 M-12 0 H-9 M9 0 H12 M-8.5 -8.5 L-6.5 -6.5 M6.5 6.5 L8.5 8.5 M-8.5 8.5 L-6.5 6.5 M6.5 -6.5 L8.5 -8.5" fill="none" stroke-width="2"/>'
HEART = '<path d="M0 8 C-12 0 -10 -10 -4 -10 C-1 -10 0 -7 0 -6 C0 -7 1 -10 4 -10 C10 -10 12 0 0 8 Z"/>'
STAR = '<path d="M0 -10 L2.9 -3.1 L10 -3.1 L4.3 1.4 L6.4 8.5 L0 4.2 L-6.4 8.5 L-4.3 1.4 L-10 -3.1 L-2.9 -3.1 Z"/>'
BALLOON = '<ellipse cx="0" cy="-4" rx="7" ry="9"/><path d="M0 5 Q3 10 0 16" fill="none" stroke-width="1.4"/>'

PATTERNS = {
    "dog": ("#fbf6ef", [(PAW, "#efd9bf", None), (BONE, "#f3e4d1", "#f3e4d1")]),
    "light": ("#f2faf6", [(LEAF, "#d3efe2", "#bfe7d4"), (SPARK, "#dff4ea", None)]),
    "power": ("#f4f4fb", [(DUMB, "#e1e2f7", "#d5d7f4"), (DOT, "#e8e9f8", None)]),
    "balance": ("#f1f8fc", [(WAVE, "none", "#d2e9f6"), (DOT, "#dcedf7", None)]),
    "nourish": ("#fdf8ef", [(SUN, "#f8e3bd", "#f8e3bd"), (HEART, "#f7e7cc", None)]),
    "kids": ("#fbf6fb", [(STAR, "#f6dcec", None), (BALLOON, "#dcecf8", "#dcecf8"), (HEART, "#fde6d8", None)]),
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for i, (name, (bg, shapes)) in enumerate(PATTERNS.items()):
        body = ""
        for j, (shape, fill, stroke) in enumerate(shapes):
            style = f'fill="{fill}"' + (f' stroke="{stroke}"' if stroke else "")
            body += scatter(5 if j == 0 else 4, i * 10 + j, lambda x, y, r, s: g(x, y, r, s, f"<g {style}>{shape}</g>"))
        cairosvg.svg2png(bytestring=tile(bg, body).encode(), write_to=os.path.join(OUT, f"{name}.png"))
    print(sorted(os.listdir(OUT)))
