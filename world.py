"""The six home worlds. Each theme has its own scene, and shows progress with its own object:
garden pots, a loaded barbell, a five-part plate, lit windows, a sticker book (kids_page) and Doudou's bowl.
Scenes and objects are files from tools/make_art.py; everything that changes with the data is plain HTML and CSS."""
from html import escape

import ui
from themes import THEMES

ART = "app/static/art/"


def img(name, w, extra="", cls="", alt=""):
    return f'<img class="{cls}" src="{ART}{name}.svg" alt="{escape(alt)}" style="width:{w}px;height:auto;{extra}">'


def actor(src, w, extra="", fresh=""):
    """The companion. fresh: a new value makes the browser play a one-time action again."""
    return f'<img src="app/static/{src}{"?t=" + str(fresh) if fresh else ""}" alt="" style="width:{w}px;height:{w}px;{extra}">'


def scene(theme, height, body):
    return f'<div class="world w-{theme}" style="height:{height}px">{body}</div>'


def bubble(text, style="", tail="left"):
    return f'<div class="bubble {tail}" style="{style}">{escape(text)}</div>'


def garden(tr, d, macros, actor_html, line, stage):
    pots = ""
    for i, (label, v, g) in enumerate(((tr("蛋白质", "Proteína"), d["p"], macros["protein"]), (tr("碳水", "Carbos"), d["c"], macros["carbs"]), (tr("脂肪", "Grasas"), d["f"], macros["fat"]))):
        level = min(int(v / max(g, 1) * 5 + (.5 if v else 0)), 5)
        pots += (f'<div class="pot">{img(f"sprig_{level}", 84, "display:block;margin-bottom:-6px", "grow")}{img(f"pot_{i}", 52, "display:block")}'
                 f'<b class="fig">{v:.0f}<small> / {g} g</small></b><span>{label}</span></div>')
    over, total = d["remaining"] < 0, d["target"] + d["credited"]
    top = scene("light", 252, bubble(line, "left:33%;right:14px;top:2px") + f'<div class="who" style="left:2px;bottom:4px">{actor_html}</div>'
                + f'<div style="position:absolute;right:6%;bottom:16px">{img(f"flower_{stage}", 108, "display:block", "grow")}</div>')
    return top + (f'''<div class="hcard overlap"><div class="rowline"><span><span class="lab">{tr("已超出", "Excedido") if over else tr("还能吃", "Disponibles")}</span>
      <b class="fig huge">{abs(d["remaining"]):,.0f}</b><span class="lab">kcal</span></span><span class="lab">{tr("已吃", "Comido")} {d["consumed"]:,.0f} / {total:,.0f}</span></div>
      <div class="pots">{pots}</div>''')


PLATE_COLORS = (("#FF8A3D", "#DB6A20"), ("#FFD25E", "#DDA92F"), ("#8F80FF", "#6A59E8"), ("#4FD1C5", "#2FA89D"), ("#FF7A93", "#DB546E"), ("#A4E05A", "#7DBB33"))


def gym(tr, d, goal, actor_html, line):
    left, n = goal - d["p"], min(int(d["p"] / goal * 6 + 1e-6), 6)
    disks = "".join(f'<i class="disk{"" if i < n else " off"}" style="height:{62 - i * 4}px;--a:{a};--b:{b}"></i>' for i, (a, b) in enumerate(PLATE_COLORS))
    return (scene("power", 262, f'<div class="who" style="left:50%;bottom:2px;transform:translateX(-50%)">{actor_html}</div>')
            + f'''<div class="board"><div class="rowline"><span class="lab">{tr("蛋白质还差", "Proteína por cubrir") if left > 0 else tr("蛋白质达标", "Proteína cumplida")}</span>
      <b class="fig huge">{max(left, 0):.0f}<small> g</small></b></div><div class="bar">{disks}</div>
      <div class="note">{tr(f"装满 6 片就达标 · 已装 {n} 片，{d['p']:.0f} / {goal} g", f"Seis discos = meta · Llevás {n}, {d['p']:.0f} / {goal} g")}</div>
      <div class="note">{escape(line)} · {d["consumed"]:,.0f} / {d["target"] + d["credited"]:,.0f} kcal</div>''')


WELLS = (("grain", "rice"), ("protein", "chicken"), ("dairy", "milk"), ("veg", "broccoli"), ("fruit", "apple"))


def table(tr, d, have, labels, actor_html, line):
    wells = "".join(f'<div class="well{" on" if g in have else ""}">{img(("food_" if g in have else "ghost_") + f, 46, "display:block")}<span>{escape(labels[g])}</span></div>' for g, f in WELLS)
    return (scene("balance", 214, f'<div class="who" style="left:-4px;bottom:-14px">{actor_html}</div>' + bubble(line, "left:48%;right:14px;top:56px"))
            + f'''<div class="plate" role="img" aria-label="{len(have)}/5">{wells}</div>
      <div class="platecap">{tr("已吃", "Comido")} <b class="fig">{d["consumed"]:,.0f}</b> / {d["target"] + d["credited"]:,.0f} kcal · {tr("餐盘", "Plato")} {len(have)}/5</div>''')


def porch(actor_html, title, line):
    return (scene("nourish", 236, f'<div class="who" style="left:50%;bottom:4px;transform:translateX(-50%)">{actor_html}</div>')
            + f'<div class="bigline"><b>{escape(title)}</b><span>{escape(line)}</span></div>')


def window(name, note, ok, food):
    mark = f'<span class="tick anim-pop">{ui.icon("check")}</span>' if ok else ""
    return f'<div class="window{" on" if ok else ""}"><div class="rowline">{img("food_" + food, 46)}{mark}</div><div><b>{escape(name)}</b><span>{escape(note)}</span></div></div>'


def yard(tr, d, actor_html, line, level):
    left = d["remaining"]
    return (scene("dog", 262, f'<div style="position:absolute;right:6px;bottom:52px">{img("house", 132, "display:block")}</div>' + bubble(line, "left:14px;right:32%;top:0")
                  + f'<div class="who" style="left:-8px;bottom:10px">{actor_html}</div><div style="position:absolute;right:21%;bottom:22px">{img(f"bowl_{level}", 112, "display:block")}</div>')
            + f'''<div class="hcard overlap trio"><div><b class="fig">{d["target"]:,.0f}</b><span>{tr("预算", "Meta")}</span></div><div><b class="fig">{d["consumed"]:,.0f}</b><span>{tr("已吃", "Comido")}</span></div>
      <div><b class="fig">+{d["credited"]:.0f}</b><span>{tr("运动计入", "Ejercicio")}</span></div><div><b class="fig">{abs(left):,.0f}</b><span>{tr("已超出", "Exceso") if left < 0 else tr("碗里还有", "En el plato")}</span></div></div>''')


def moment(theme, src, title, sub, fresh):
    """Goal reached: the companion takes the stage for a second and a half. It never blocks taps."""
    T = THEMES[theme]
    return (f'<div class="moment" role="status" style="--ray:{T["main"]}"><div class="rays"></div><div class="inner">{actor(src, 260, "", fresh)}'
            f'<b>{escape(title)}</b><span>{escape(sub)}</span></div></div>')
