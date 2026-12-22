"""The screen shown while the AI works: the companion looks at food passing by, and the steps tick off one by one.
Pure CSS, so it keeps moving while Python waits. It covers the page (see stage.busy)."""
import companions
from themes import THEMES, WORLDS

FOODS = ("tomato", "egg", "broccoli", "fish", "rice", "carrot", "bread", "chicken")


def html(th_key, steps, step_seconds=1.6, admin=False, profile=None, lang="zh"):
    t, w, night = THEMES.get(th_key, THEMES["light"]), WORLDS.get(th_key, WORLDS["light"]), th_key == "power"
    hero = companions.pose(companions.identity(companions.chosen(th_key, profile), admin), admin, "scan")
    card, ink, muted = ("#1E1942", "#F4F2FF", "#A9A3D6") if night else ("#FFFFFF", "#0F172A", "#64748B")
    accent = t["main"] if night else t["dark"]
    n = len(steps)
    # each step lights up in turn and is ticked when the next one starts; the last one keeps pulsing until the answer is here
    rows = "".join(
        f'<li style="animation-delay:{i * step_seconds:.1f}s"><b><i style="animation-delay:{i * step_seconds:.1f}s"></i>'
        + (f'<s style="animation-delay:{(i + 1) * step_seconds:.1f}s">✓</s>' if i < n - 1 else "") + f'</b>{s}</li>' for i, s in enumerate(steps))
    belt = "".join(f'<img src="app/static/art/food_{k}.svg" alt="">' for k in FOODS)
    title, wait = ("Un momento…", "Ya casi está. No cierres la página.") if lang == "es" else ("正在帮你看…", "马上就好，先别关掉页面")
    return f"""<style>
    .think {{ position:fixed; inset:0; z-index:1500; display:flex; align-items:center; justify-content:center; padding:20px 20px 60px; box-sizing:border-box;
      background:{'rgba(9,6,28,.72)' if night else 'rgba(20,45,45,.38)'}; -webkit-backdrop-filter:blur(5px); backdrop-filter:blur(5px); animation:think-in .22s ease-out both; }}
    .think .sheet {{ width:min(340px,100%); overflow:hidden; background:{card}; color:{ink}; border-radius:{'20px' if night else w['card'].split()[0]}; animation:think-up .34s cubic-bezier(.2,1.2,.4,1) both; }}
    .think .view {{ position:relative; height:196px; overflow:hidden; background:{w['sky']} url(app/static/art/scene_{th_key}.svg) center bottom/auto 250px repeat-x; }}
    .think .looker {{ position:absolute; left:50%; bottom:26px; width:158px; height:158px; margin-left:-79px; z-index:1; }}
    .think .belt {{ position:absolute; left:0; bottom:8px; z-index:2; display:flex; width:max-content; animation:belt 14s linear infinite; }}
    .think .belt img {{ width:38px; height:38px; margin-right:30px; }}
    .think .text {{ padding:18px 22px 22px; }}
    .think h4 {{ margin:0; padding:0; font-size:1.2rem; font-weight:800; color:{ink}; }} .think p {{ margin:2px 0 14px; font-size:.85rem; color:{muted} !important; }}
    .think ul {{ list-style:none; margin:0; padding:0; display:grid; gap:9px; }}
    .think li {{ display:flex; align-items:center; gap:10px; margin:0; font-size:.98rem; font-weight:600; color:{ink}; opacity:.38; animation:lit .3s ease forwards; }}
    .think li b {{ position:relative; width:22px; height:22px; flex:none; border-radius:50%; background:{'#3A3078' if night else t['soft']}; }}
    .think li i {{ position:absolute; inset:6px; border-radius:50%; background:{accent}; transform:scale(0); animation:pulse .9s ease-in-out infinite; }}
    .think li s {{ position:absolute; inset:0; display:flex; align-items:center; justify-content:center; border-radius:50%; background:{accent}; color:#fff; font-size:.8rem; font-weight:800; text-decoration:none; transform:scale(0); animation:tick .3s cubic-bezier(.2,1.6,.4,1) forwards; }}
    @keyframes think-in {{ from {{ opacity:0 }} }} @keyframes think-up {{ from {{ transform:translateY(26px) scale(.94); opacity:0 }} }}
    @keyframes lit {{ to {{ opacity:1 }} }} @keyframes tick {{ to {{ transform:none }} }}
    @keyframes pulse {{ 0%,100% {{ transform:scale(.55) }} 50% {{ transform:scale(1) }} }}
    @keyframes belt {{ to {{ transform:translateX(-50%) }} }}
    @media (prefers-reduced-motion: reduce) {{ .think .belt, .think li i {{ animation:none; }} .think li i {{ transform:scale(.8); }} .think, .think .sheet {{ animation:none; }} }}
    </style>
    <div class="think" role="status" aria-live="polite"><div class="sheet">
      <div class="view"><img class="looker" src="app/static/{hero}" alt=""><div class="belt">{belt}{belt}</div></div>
      <div class="text"><h4>{title}</h4><p>{wait}</p><ul>{rows}</ul></div></div></div>"""
