"""Write the line icon set used across the app to static/ui/*.svg (1.75 stroke, 24 grid, original paths).

Icons are shown with CSS masks, so one file serves every color: see ui.icon().
"""
import pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / "static" / "ui"

ICONS = {
    "home": '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "calendar": '<rect x="3" y="4" width="18" height="17" rx="3"/><path d="M8 2v4M16 2v4M3 10h18"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "trend": '<path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 5-6"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    "camera": '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z"/><circle cx="12" cy="13" r="3.5"/>',
    "pen": '<path d="M4 20l1-4.5L16 4.5a2.5 2.5 0 0 1 3.5 3.5L8.5 19zM14 6.5l3.5 3.5"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
    "chevron": '<path d="m9 18 6-6-6-6"/>',
    "back": '<path d="m15 18-6-6 6-6"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "check": '<path d="m5 12 5 5L20 7"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "bowl": '<path d="M3 11h18a8 8 0 0 1-16 0"/><path d="M8 7c0-1 1-1 1-2M12 7c0-1 1-1 1-2M16 7c0-1 1-1 1-2"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "apple": '<path d="M12 7c-3-2-8-1-8 5 0 5 3.5 9 6 9 1 0 1.3-.4 2-.4s1 .4 2 .4c2.5 0 6-4 6-9 0-6-5-7-8-5z"/><path d="M12 7c0-2 1-4 3-4"/>',
    "run": '<circle cx="14" cy="4" r="2"/><path d="m6 21 4-6 3 2 1 4M8 10l3-3 4 2 3 3M11 7l-2 6"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    "shield": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
    "download": '<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
    "sliders": '<path d="M3 7h9M18 7h3M3 17h3M12 17h9"/><circle cx="15" cy="7" r="3"/><circle cx="9" cy="17" r="3"/>',
    "utensils": '<path d="M7 3v8a2 2 0 0 0 4 0V3M9 11v10M17 3c-2 0-3 2-3 6s1 5 3 5v7"/>',
    "child": '<circle cx="12" cy="13" r="8"/><path d="M12 5c0-2 2-3 3.5-2M9 12.5h.01M15 12.5h.01M9.5 16c1.5 1.2 3.5 1.2 5 0"/>',
    "scale": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M7 10.5a5.5 5.5 0 0 1 10 0zM12 10.5l1.6-2.2"/>',
    "flame": '<path d="M12 22c4 0 7-3 7-7 0-5-5-7-5-12-3 2-5 5-5 8-1-1-2-2-2-4-2 2-2 5-2 8 0 4 3 7 7 7z"/>',
    "dumbbell": '<path d="M6 7v10M3 9v6M18 7v10M21 9v6M6 12h12"/>',
    "sparkle": '<path d="M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/>',
    "logout": '<path d="M10 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h4M16 17l5-5-5-5M21 12H10"/>',
    "droplet": '<path d="M12 3s-6 7-6 11a6 6 0 0 0 12 0c0-4-6-11-6-11z"/>',
    "leaf": '<path d="M5 19C5 9 11 4 20 4c0 9-5 15-15 15z"/><path d="M5 19 13 11"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 15-6.7L21 8M21 3v5h-5M21 12a9 9 0 0 1-15 6.7L3 16M3 21v-5h5"/>',
    "milk": '<path d="M8 2h8M9 2v3l-2 3v13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V8l-2-3V2"/><path d="M7 12h10"/>',
    "grain": '<path d="M3 12h18a9 9 0 0 1-6 8H9a9 9 0 0 1-6-8zM5 12a7 7 0 0 1 14 0M10 8.6h.01M14 8.6h.01"/>',
    "fish": '<path d="M3 12c3-5 9-6 14-3l4-3v12l-4-3c-5 3-11 2-14-3z"/><path d="M8 11h.01"/>',
    "book": '<path d="M4 19V5a2 2 0 0 1 2-2h14v16H6a2 2 0 0 0-2 2zM20 19v2H6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "cup": '<path d="M4 9h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 10.5h1.5a2.5 2.5 0 0 1 0 5H17M8 3.5v2M12.5 3.5v2"/>',
    "walk": '<circle cx="12.5" cy="4" r="2"/><path d="M12 8.5l-1 6 3 2.5 1 4.5M11 14.5l-1.5 3L7 21.5M12 8.5l-3 1.5-1 3M12 8.5l2 3 3 1"/>',
    "bike": '<circle cx="5.5" cy="16.5" r="3.5"/><circle cx="18.5" cy="16.5" r="3.5"/><path d="M5.5 16.5 9 9.5h6l3.5 7M9 9.5l3 7 3-7M14 6.5h2.5M7.5 7h3"/>',
    "heart": '<path d="M12 20.5S3.5 15.5 3.5 9.2A4.7 4.7 0 0 1 12 6.6a4.7 4.7 0 0 1 8.5 2.6c0 6.3-8.5 11.3-8.5 11.3z"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/>',
    "undo": '<path d="M8 5 4 9l4 4M4 9h10a5.5 5.5 0 0 1 0 11h-3"/>',
    "swap": '<path d="M4 8h15M15 4l4 4-4 4M20 16H5M9 12l-4 4 4 4"/>',
    "repeat": '<path d="M4 11V9.5A3.5 3.5 0 0 1 7.5 6H20M17 3l3 3-3 3M20 13v1.5a3.5 3.5 0 0 1-3.5 3.5H4M7 21l-3-3 3-3"/>',
    "bulb": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.7 10.7c.6.5.9 1 .9 1.8h5.6c0-.8.3-1.3.9-1.8A6 6 0 0 0 12 3z"/>',
    "text": '<path d="M4 5h16v11H11l-4 4v-4H4zM8 9h8M8 12h5"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 8 8 5.5L20 8"/>',
    "ruler": '<rect x="2.5" y="8" width="19" height="8" rx="2"/><path d="M7 8v3M12 8v4M17 8v3"/>',
    "alert": '<path d="M12 3.5 2.5 20h19zM12 10v4M12 17h.01"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
}


# Solid versions for the selected tab. White details are cut out with a mask, so they stay see-through in CSS masks too.
FILLED = {
    "home_fill": ('<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/>', '<path d="M12 21v-5"/>'),
    "calendar_fill": ('<rect x="3" y="4" width="18" height="17" rx="3"/><path d="M8 2v4M16 2v4"/>', '<path d="M6.5 10.5h11"/>'),
    "trend_fill": ('<rect x="2.5" y="3" width="19" height="18" rx="4.5"/>', '<path d="m6.5 15 3.8-4 3 2.8L17.5 9"/>'),
    "user_fill": ('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0z"/>', ''),
    "heart_fill": (ICONS["heart"], ''),
}


def solid(shape, cut):
    head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke-linecap="round" stroke-linejoin="round">'
    return (f'{head}<mask id="c"><rect width="24" height="24" fill="#fff"/><g fill="none" stroke="#000" stroke-width="2">{cut}</g></mask>'
            f'<g mask="url(#c)" fill="#000" stroke="#000" stroke-width="1.75">{shape}</g></svg>')


def svg(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#000" '
            f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, body in ICONS.items():
        (OUT / f"{name}.svg").write_text(svg(body), encoding="utf-8")
    for name, (shape, cut) in FILLED.items():
        (OUT / f"{name}.svg").write_text(solid(shape, cut), encoding="utf-8")
    print(f"{len(ICONS) + len(FILLED)} icons -> {OUT}")


if __name__ == "__main__":
    main()
