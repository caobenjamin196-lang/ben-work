"""Themed "working on it" animation shown while the AI is busy. Pure CSS, so it keeps moving while Python waits."""
from themes import THEMES
import companions

def html(th_key, steps, step_seconds=1.6, admin=False, profile=None):
    t = THEMES.get(th_key, THEMES["light"])
    avatar = companions.identity(companions.chosen(th_key,profile),admin)
    hero = companions.pose(avatar,admin,"scan")
    n = len(steps)
    cycle = step_seconds * n
    # each step lights up in turn and then stays ticked
    step_html = "".join(
        f'<li style="animation-delay:{i * step_seconds:.1f}s"><b style="animation-delay:{(i + 1) * step_seconds:.1f}s">✓</b>{s}</li>'
        for i, s in enumerate(steps))
    trail = "".join(
        f'<img src="app/static/art/food_{k}.svg" style="animation-delay:{i * 0.35:.2f}s" alt="">'
        for i, k in enumerate(("tomato", "egg", "broccoli", "fish", "rice")))
    return f"""<style>
    @keyframes hop {{ 0%,100% {{ transform: translateY(0) }} 40% {{ transform: translateY(-14px) rotate(-4deg) }} 60% {{ transform: translateY(-14px) rotate(4deg) }} }}
    @keyframes sway {{ 0%,100% {{ transform: rotate(-12deg) translateY(0) }} 50% {{ transform: rotate(12deg) translateY(-8px) }} }}
    @keyframes lift {{ 0%,100% {{ transform: translateY(6px) scale(1) }} 50% {{ transform: translateY(-12px) scale(1.06) }} }}
    @keyframes tilt {{ 0%,100% {{ transform: rotate(-10deg) }} 50% {{ transform: rotate(10deg) }} }}
    @keyframes glow {{ 0%,100% {{ transform: scale(1); filter: drop-shadow(0 0 0 {t["main"]}) }} 50% {{ transform: scale(1.08); filter: drop-shadow(0 0 10px {t["main"]}) }} }}
    @keyframes bob {{ 0%,100% {{ transform: translateY(0); opacity:.55 }} 50% {{ transform: translateY(-6px); opacity:1 }} }}
    @keyframes on {{ to {{ color:{t["dark"]}; opacity:1 }} }}
    @keyframes tick {{ to {{ opacity:1 }} }}
    @keyframes run {{ from {{ width: 4% }} to {{ width: 92% }} }}
    .think {{ background:var(--card,#fff); color:var(--ink); border-radius:20px; padding:16px 18px; box-shadow:0 4px 20px rgba(15,23,42,.08); border:1.5px solid {t["soft"]}; }}
    .think .row {{ display:flex; align-items:center; gap:16px; }}
    .think .hero {{ width:112px; height:112px; margin:-8px; padding:0; background:none; border-radius:0; }}
    .think ul {{ list-style:none; margin:0; padding:0; display:grid; gap:4px; font-size:.86rem; }}
    .think li {{ color:#94a3b8; opacity:.6; animation:on .3s ease forwards; animation-play-state:running; }}
    .think li b {{ display:inline-block; width:1.2em; color:{t["main"]}; opacity:0; animation:tick .2s ease forwards; }}
    .think .trail {{ display:flex; gap:8px; margin-top:12px; }}
    .think .trail img {{ width:26px; height:26px; animation:bob 1.4s ease-in-out infinite; }}
    .think .bar {{ height:6px; background:{t["soft"]}; border-radius:99px; overflow:hidden; margin-top:12px; }}
    .think .bar i {{ display:block; height:100%; background:{t["main"]}; border-radius:99px; animation:run {cycle + 4:.1f}s cubic-bezier(.2,.7,.3,1) forwards; }}
    @media (prefers-reduced-motion: reduce) {{ .think .hero, .think .trail img {{ animation:none !important; }} }}
    </style>
    <div class="think" role="status" aria-live="polite">
      <div class="row"><img class="hero" src="app/static/{hero}" alt=""><ul>{step_html}</ul></div>
      <div class="trail">{trail}</div>
      <div class="bar"><i></i></div>
    </div>"""
