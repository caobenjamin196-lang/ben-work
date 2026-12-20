"""Generate theme icons (PNG) into static/icons/. Run: python tools/make_icons.py

Original line-style artwork made for this app (mascot "豆豆": floppy brown ears,
brown patch over one eye). Not based on any existing character.
"""
import os
import cairosvg

OUT = os.path.join(os.path.dirname(__file__), "..", "static", "icons")

THEMES = {
    "dog":     dict(main="#d9893f", soft="#fdf1e4", dark="#7a4312"),
    "light":   dict(main="#10b981", soft="#e7f8f1", dark="#065f46"),
    "power":   dict(main="#6366f1", soft="#eef0ff", dark="#3730a3"),
    "balance": dict(main="#0ea5e9", soft="#e6f5fd", dark="#075985"),
    "nourish": dict(main="#f59e0b", soft="#fff4e0", dark="#92400e"),
    "kids":    dict(main="#ec6fa8", soft="#fdebf4", dark="#9d2a62"),
}

INK = "#2b2b2b"


def svg(body, size=64):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 64 64" '
            f'fill="none" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def mascot(c, mood="happy"):
    mouth = ('<path d="M28 43 Q32 47 36 43" stroke="{ink}" stroke-width="2.4"/>'
             '<path d="M31 45 Q32 49 33 45" fill="#f28b8b" stroke="{ink}" stroke-width="1.4"/>')
    if mood == "eat":
        mouth = '<ellipse cx="32" cy="44.5" rx="3.2" ry="2.6" fill="{ink}"/>'
    if mood == "sleep":
        mouth = '<path d="M29 44 Q32 45.5 35 44" stroke="{ink}" stroke-width="2.2"/>'
    eyes = ('<circle cx="25.5" cy="32" r="2.3" fill="{ink}"/><circle cx="38.5" cy="32" r="2.3" fill="{ink}"/>'
            if mood != "sleep" else
            '<path d="M23 32 Q25.5 34 28 32" stroke="{ink}" stroke-width="2.2"/><path d="M36 32 Q38.5 34 41 32" stroke="{ink}" stroke-width="2.2"/>')
    body = f"""
      <path d="M17 25 C8 23 5 38 10 46 C13 50 18 47 19 40" fill="{c['main']}" stroke="{INK}" stroke-width="2.6"/>
      <path d="M47 25 C56 23 59 38 54 46 C51 50 46 47 45 40" fill="{c['main']}" stroke="{INK}" stroke-width="2.6"/>
      <ellipse cx="32" cy="35" rx="16.5" ry="15" fill="#ffffff" stroke="{INK}" stroke-width="2.6"/>
      <ellipse cx="38.8" cy="31.5" rx="5.6" ry="4.8" fill="{c['soft']}" stroke="{c['main']}" stroke-width="1.2"/>
      {eyes}
      <ellipse cx="32" cy="39.2" rx="3.1" ry="2.3" fill="{INK}"/>
      {mouth}
      <path d="M22 49 Q32 54 42 49" stroke="{c['main']}" stroke-width="3"/>
      <circle cx="32" cy="53" r="2.4" fill="{c['main']}" stroke="{INK}" stroke-width="1.2"/>
    """
    return svg(body.replace("{ink}", INK))


def paw(c, x=50, y=52, s=1.0):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="{c["main"]}">'
            '<ellipse cx="0" cy="2" rx="4" ry="3.2"/><circle cx="-4" cy="-3" r="1.6"/><circle cx="-1.3" cy="-5" r="1.6"/>'
            '<circle cx="1.5" cy="-5" r="1.6"/><circle cx="4.2" cy="-3" r="1.6"/></g>')


def meal(kind, c, with_paw=False):
    d, m, s = c["dark"], c["main"], c["soft"]
    shapes = {
        # toast slice
        "breakfast": f'<path d="M16 50 V28 C10 26 10 14 20 13 H44 C54 14 54 26 48 28 V50 Z" fill="{s}" stroke="{d}" stroke-width="3"/>'
                     f'<path d="M22 30 Q32 25 42 30" stroke="{m}" stroke-width="3"/><circle cx="27" cy="39" r="2" fill="{m}"/><circle cx="37" cy="41" r="2" fill="{m}"/>',
        # rice bowl with chopsticks
        "lunch": f'<path d="M40 10 L54 24 M46 8 L58 20" stroke="{d}" stroke-width="3"/>'
                 f'<path d="M12 32 H52 C52 44 44 52 32 52 C20 52 12 44 12 32 Z" fill="{s}" stroke="{d}" stroke-width="3"/>'
                 f'<path d="M16 32 C18 24 46 24 48 32" fill="#ffffff" stroke="{d}" stroke-width="3"/><path d="M26 55 H38" stroke="{d}" stroke-width="3"/>',
        # plate with fork
        "dinner": f'<circle cx="34" cy="34" r="19" fill="{s}" stroke="{d}" stroke-width="3"/><circle cx="34" cy="34" r="11" stroke="{m}" stroke-width="3"/>'
                  f'<path d="M9 14 V26 M6 14 V22 Q9 27 12 22 V14 M9 26 V52" stroke="{d}" stroke-width="3"/>',
        # apple
        "snacks": f'<path d="M32 22 C24 15 12 20 13 34 C14 46 23 54 32 50 C41 54 50 46 51 34 C52 20 40 15 32 22 Z" fill="{s}" stroke="{d}" stroke-width="3"/>'
                  f'<path d="M32 22 C32 16 34 12 37 10" stroke="{d}" stroke-width="3"/><path d="M35 15 C40 9 47 11 46 14 C42 17 38 17 35 15 Z" fill="{m}" stroke="{d}" stroke-width="2"/>',
        # running shoe
        "exercise": f'<path d="M8 40 C8 30 14 26 20 24 L26 30 L34 28 C40 34 50 34 56 38 C58 42 57 46 52 46 H12 C9 46 8 44 8 40 Z" fill="{s}" stroke="{d}" stroke-width="3"/>'
                    f'<path d="M24 34 L28 31 M30 36 L34 33" stroke="{m}" stroke-width="3"/><path d="M8 48 H56" stroke="{d}" stroke-width="3"/>',
    }
    return svg(shapes[kind] + (paw(c) if with_paw else ""))


def logo(theme, c):
    d, m, s = c["dark"], c["main"], c["soft"]
    bodies = {
        "light": f'<path d="M14 50 C12 26 30 12 52 12 C52 34 40 52 14 50 Z" fill="{s}" stroke="{d}" stroke-width="3"/>'
                 f'<path d="M14 50 C24 40 32 32 42 22" stroke="{m}" stroke-width="3"/>',
        "power": f'<path d="M20 32 H44" stroke="{d}" stroke-width="4"/>'
                 f'<rect x="10" y="20" width="8" height="24" rx="3" fill="{m}" stroke="{d}" stroke-width="3"/>'
                 f'<rect x="46" y="20" width="8" height="24" rx="3" fill="{m}" stroke="{d}" stroke-width="3"/>'
                 f'<path d="M6 27 V37 M58 27 V37" stroke="{d}" stroke-width="3"/>',
        "balance": f'<path d="M32 12 V50 M20 52 H44 M14 20 H50" stroke="{d}" stroke-width="3"/>'
                   f'<path d="M14 20 L7 36 H21 Z" fill="{s}" stroke="{d}" stroke-width="3"/>'
                   f'<path d="M50 20 L43 36 H57 Z" fill="{s}" stroke="{d}" stroke-width="3"/><circle cx="32" cy="12" r="3" fill="{m}"/>',
        "kids": f'<rect x="22" y="22" width="20" height="34" rx="8" fill="{s}" stroke="{d}" stroke-width="3"/>'
                f'<path d="M24 22 H40 L37 14 H27 Z" fill="{m}" stroke="{d}" stroke-width="3"/><path d="M30 14 C30 8 34 8 34 14" stroke="{d}" stroke-width="3"/>'
                f'<path d="M26 34 H32 M26 42 H32 M26 50 H32" stroke="{m}" stroke-width="2.6"/>',
        "nourish": f'<circle cx="32" cy="22" r="9" fill="{s}" stroke="{m}" stroke-width="3"/>'
                   f'<path d="M32 6 V9 M18 12 L20 14 M46 12 L44 14 M14 22 H17 M47 22 H50" stroke="{m}" stroke-width="3"/>'
                   f'<path d="M10 36 H54 C54 48 44 56 32 56 C20 56 10 48 10 36 Z" fill="{s}" stroke="{d}" stroke-width="3"/>',
    }
    return svg(bodies[theme])


def write(name, svg_text, size=128):
    cairosvg.svg2png(bytestring=svg_text.encode(), write_to=os.path.join(OUT, name), output_width=size, output_height=size)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for theme, c in THEMES.items():
        for kind in ("breakfast", "lunch", "dinner", "snacks", "exercise"):
            write(f"{theme}_{kind}.png", meal(kind, c, with_paw=(theme == "dog")))
        if theme == "dog":
            for mood in ("happy", "eat", "sleep"):
                write(f"dog_mascot_{mood}.png", mascot(c, mood), 192)
            write("dog_logo.png", mascot(c), 192)
        else:
            write(f"{theme}_logo.png", logo(theme, c), 192)
    print(sorted(os.listdir(OUT)))
