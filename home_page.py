"""Today page: assembled from modules; each theme lists its own modules in THEMES[...]['home']."""
import datetime as dt

from html import escape

import streamlit as st

import companions
import ahead
import evidence
import world

from hydration import CUP_ML, GOAL_ML, water_ml, estimated
import nutrition as N
import ui
from core import MEALS, FIELDS
from themes import THEMES, macro_balance

MEAL_ICON = {"breakfast": "cup", "lunch": "bowl", "dinner": "utensils", "snacks": "apple", "exercise": "run"}
MEAL_NAME = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación")}
PLATE_LABEL = {"grain": ("谷物主食", "Cereales"), "protein": ("优质蛋白", "Proteína"), "veg": ("蔬菜", "Verduras"),
               "fruit": ("水果", "Fruta"), "dairy": ("奶和奶制品", "Lácteos")}


import budgets
from budgets import credit
from reliability import save_entry


def day_data(rows_all, day, profile, target):
    """Totals for one day. rows_all: {id: entry} (removed ones already filtered out)."""
    rows = {k: r for k, r in rows_all.items() if r["date"] == day}
    tot = {f: sum(r.get(f, 0) for r in rows.values() if r["kind"] in MEALS) for f in FIELDS}
    burned, share, credited = credit(rows.values(),profile.get("goal"))
    groups = set()
    for r in rows.values():
        groups.update(r.get("groups", []))
    by_meal = {m: [r for r in rows.values() if r["kind"] == m] for m in (*MEALS, "exercise")}
    return dict(rows=rows, consumed=tot["calories"], p=tot["protein"], c=tot["carbs"], f=tot["fat"], burned=burned,
                share=share, credited=credited, target=target, remaining=target - tot["calories"] + credited,
                groups=groups, by_meal=by_meal)


def next_meal(hour, by_meal, remaining=0):
    """What to suggest next. Only looks forward from the current time: a skipped meal is never suggested later.
    Returns (meal, tomorrow) or (None, False) when nothing makes sense."""
    if hour < 10:
        ahead = ["breakfast", "lunch"]
    elif hour < 15:
        ahead = ["lunch", "dinner"]
    elif hour < 21:
        ahead = ["dinner", "snacks"]
    else:
        ahead = ["snacks"] if remaining >= 150 and hour < 23 else []
    for m in ahead:
        if not by_meal.get(m):
            return m, False
    if hour >= 15:              # dinner time or later and nothing sensible left today: suggest tomorrow's breakfast
        return "breakfast", True
    return None, False


# ---------------------------------------------------------------- modules
def buddy(ctx, d, size, line=None, done=False, **extra):
    """The companion playing the action that fits right now, and its line. line: what to say on an ordinary day."""
    tr, saved = ctx["tr"], ctx.get("saved")
    past = ctx["day"] != ctx["today"].isoformat()
    mood = doudou_mood(d, 12 if past else ctx["hour"])
    if done and mood not in ("worry", "sleep"):
        mood = "full"
    if saved:
        mood = {"exercise": "train", "water": "drink"}.get(saved["kind"], "eat")
        line = ui.saved_text(saved, tr)
    elif past:
        line = tr("这天吃了这些", "Esto comiste ese día") if d["consumed"] else tr("这天还没有记录", "Sin registros ese día")
    elif mood in ("sleep", "worry") or not line:
        line = {"sleep": tr("早点休息，明天见", "A descansar, hasta mañana"),
                "worry": tr("今天多了一些，没关系，下一餐照常吃", "Hoy fue un poco más. No pasa nada, seguí normal"),
                "cheer": tr("动起来了，真棒！", "¡Muy bien ese ejercicio!"),
                "full": tr("今天吃得刚刚好", "Hoy comiste justo lo necesario"),
                "eat": tr("吃得不错，继续保持", "Vas bien, seguí así"),
                "happy": tr("今天第一顿吃什么？", "¿Qué comemos primero hoy?")}[mood]
    src = companions.pose(companions.chosen(ctx["th_key"], ctx["profile"]), ctx["me"]["role"] == "admin", mood)
    return world.actor(src, size, fresh=ctx.get("fresh", "")), line


def exercise_line(tr, d):
    if not d["burned"]:
        return ""
    return f'<div class="exn">{ui.icon("run")} ' + tr(
        f"运动消耗 {d['burned']:.0f} kcal，App 按 {d['share'] * 100:.0f}% 计入，当日预算 +{d['credited']:.0f}",
        f"Ejercicio {d['burned']:.0f} kcal · la app suma el {d['share'] * 100:.0f}% (+{d['credited']:.0f})") + "</div>"


def m_ring(ctx, d):
    tr = ctx["tr"]
    meals = sum(bool(d["by_meal"][m]) for m in ("breakfast", "lunch", "dinner"))
    grow = (tr("记一餐，种子就发芽", "Registrá una comida y brota"), tr("发芽啦，再记一餐会长高", "¡Brotó! Otra comida y crece"),
            tr("长出花苞了", "Ya tiene un pimpollo"), tr("小花开了！", "¡Floreció!"))[meals]
    who, line = buddy(ctx, d, 212, grow)
    st.html(world.garden(tr, d, ctx["macros"], who, line, meals) + exercise_line(tr, d) + "</div>")


def training_toggle(ctx):
    tr, root = ctx["tr"], ctx["root"]
    day = ctx["day"]
    training = ctx["profile"].get("training_days")
    if training is None:
        training = [ctx["profile"]["train_day"]] if ctx["profile"].get("train_day") else []
    train = day in training
    new = st.toggle(tr("训练日", "Entrenamiento"), value=train, key="train" + day,
                    help=tr("标记训练日不会加餐。请单独记录运动，系统只补偿一次。", "La marca no suma calorías. Registrá el ejercicio una sola vez."))
    if new != train:
        from google.cloud import firestore as fs
        if "training_days" in ctx["profile"]:
            change = fs.ArrayUnion([day]) if new else fs.ArrayRemove([day])
        else:
            change = sorted(set(training+[day]) if new else set(training)-{day})
        root.update({"training_days":change})
        st.rerun()


def m_protein(ctx, d):
    tr = ctx["tr"]
    goal = ctx["macros"]["protein"] or 1
    left = goal - d["p"]
    who, line = buddy(ctx, d, 262, done=left <= 0)
    st.html(world.gym(tr, d, goal, who, line) + exercise_line(tr, d) + "</div>")
    training_toggle(ctx)


def m_sets(ctx, d):
    """Meals as training sets: what was eaten and how much protein each one brought."""
    tr = ctx["tr"]
    from weekly import SPLIT
    goal, rows, n = ctx["macros"]["protein"] or 1, "", 0
    for m, ratio in SPLIT.items():
        items = d["by_meal"][m]
        if m == "snacks" and not items:
            continue
        n += 1
        got = sum(r.get("protein", 0) for r in items)
        what = " + ".join(ui.escape(ui.plain(r["food"])[:18]) for r in items) if items else tr(f"建议约 {goal * ratio:.0f} g", f"Sugerido: {goal * ratio:.0f} g")
        rows += (f'<div class="set{" done" if items else ""}"><b class="fig">{n}</b><div><b>{tr(*MEAL_NAME[m])}</b><span>{what}</span></div>'
                 f'<b class="fig">{f"{got:.0f} g" if items else "—"}</b><i>{ui.icon("check") if items else ""}</i></div>')
    for r in d["by_meal"]["exercise"]:
        rows += (f'<div class="set done"><b class="fig">{ui.icon("run")}</b><div><b>{tr("运动", "Ejercicio")}</b><span>{ui.escape(ui.plain(r["food"])[:24])}</span></div>'
                 f'<b class="fig">{r.get("burned", 0):.0f}<small> kcal</small></b><i>{ui.icon("check")}</i></div>')
    st.html(f'<div class="sets"><div class="ht"><b>{tr("今天的组数", "Series de hoy")}</b><span>{tr("每餐的蛋白质", "Proteína por comida")}</span></div>{rows}</div>')


def m_permeal(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    from weekly import SPLIT
    goal = ctx["macros"]["protein"] or 1
    vals = [(tr(*lab), sum(r.get("protein", 0) for r in d["by_meal"][m])) for m, lab in
            (("breakfast", ("早", "Des.")), ("lunch", ("午", "Alm.")), ("dinner", ("晚", "Cena")), ("snacks", ("加餐", "Col.")))]
    top = max([goal * max(SPLIT.values())] + [v for _, v in vals])
    bars = "".join(
        f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;justify-content:flex-end;height:120px">'
        f'<span class="num" style="font-size:.78rem;font-weight:600;color:var(--ink)">{v:.0f}</span>'
        f'<div style="width:100%;height:{max(v / top * 90, 4):.0f}px;border-radius:8px;background:{T["main"] if v >= goal * ratio * .8 else "#4F46E5"}"></div>'
        f'<span style="font-size:.75rem;color:var(--muted)">{lab} · {goal*ratio:.0f}g</span></div>' for (lab, v),ratio in zip(vals,SPLIT.values()))
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr("各餐蛋白质", "Proteína por comida")}</b><span>{tr("下方为各餐参考量", "Meta debajo de cada barra")}</span></div>
      <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px">{bars}</div></div>''')


def m_sources(ctx, d):
    tr = ctx["tr"]
    items = sorted(((r.get("protein", 0), r["food"]) for r in d["rows"].values() if r["kind"] in MEALS and r.get("protein", 0) > 0), reverse=True)[:3]
    if not items:
        st.caption(tr("记录含蛋白质的餐食后在这里查看。","Aparecerá al registrar alimentos con proteína."))
        return
    rows = "".join(f'<div style="display:flex;justify-content:space-between;padding:9px 0;border-top:1px solid var(--line);font-size:.9rem">'
                   f'<span>{i + 1} {food[:24]}</span><b class="num">{p:.0f} g</b></div>' for i, (p, food) in enumerate(items))
    st.html(f'<div class="hcard"><div class="ht"><b>{tr("蛋白质来源", "Fuentes de proteína")}</b></div>{rows}</div>')


def m_plate(ctx, d):
    tr = ctx["tr"]
    have = [g for g in N.PLATE if g in d["groups"]]
    missing = [tr(*PLATE_LABEL[g]) for g in N.PLATE if g not in have]
    said = (tr("五格都满了，真漂亮！", "¡Plato completo, qué lindo!") if not missing else tr("今天想先放哪一格？", "¿Qué ponemos primero?") if not have
            else tr(f"还差{'和'.join(missing[:2])}", f"Falta: {' y '.join(m.lower() for m in missing[:2])}"))
    who, line = buddy(ctx, d, 208, said, done=not missing)
    short = {"grain": tr("主食", "Cereal"), "protein": tr("蛋白质", "Proteína"), "dairy": tr("奶", "Lácteos"), "veg": tr("蔬菜", "Verdura"), "fruit": tr("水果", "Fruta")}
    st.html(world.table(tr, d, have, short, who, line) + (f'<div class="platecap">{exercise_line(tr, d)}</div>' if d["burned"] else ""))


def m_variety(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    keys = set()
    lo = (ctx["today"] - dt.timedelta(days=6)).isoformat()
    for r in ctx["rows_all"].values():
        if r["date"] >= lo:
            keys.update(r.get("keys", []))
    known = sorted((k for k in keys if k in N.FOODS), key=lambda k: (food_art(k) is None, k))
    stamps = ""
    for k in known[:9]:
        name, art = N.FOODS[k]["es" if ctx["lang"] == "es" else "zh"].split("（")[0].split("/")[0], food_art(k)
        mark = world.img("food_" + art, 30, "display:block") if art else f"<b>{ui.escape(name[:1].upper())}</b>"
        stamps += f'<div class="stamp"><i>{mark}</i><span>{ui.escape(name)}</span></div>'
    pct = min(len(keys) / 25, 1)
    more = f'<div class="stamp"><i><b class="fig">+{len(known) - 9}</b></i><span>{tr("更多", "más")}</span></div>' if len(known) > 9 else ""
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr("食材图鉴", "Álbum de alimentos")}</b><span>{tr("近 7 天", "7 días")} <b class="fig">{len(keys)}</b> / 25 {tr("种", "")}</span></div>
      <div class="track"><i style="width:{pct * 100:.0f}%;background:{T["main"]}"></i></div>
      <div class="stamps">{stamps + more or '<span class="muted" style="font-size:.85rem;grid-column:1/-1">' + tr("用 AI 识别或推荐菜记几餐，这里会自动收集。", "Registra comidas con la IA o las sugerencias para completar el álbum.") + "</span>"}</div></div>''')


def habits(ctx, d, checks):
    """Protein, dairy or soy, vegetables and fruit: which are covered, by logged food or ticked by hand."""
    items = set(checks.get("items", []))
    soy = any(k.startswith("tofu") or k == "soy_milk" for r in d["rows"].values() for k in r.get("keys", []))
    return (d["p"] >= .8 * (ctx["macros"]["protein"] or 1), "dairy" in items or "dairy" in d["groups"] or soy,
            "veg" in items or {"veg", "fruit"} <= d["groups"])


def m_checks(ctx, d):
    tr, T, root, day = ctx["tr"], ctx["T"], ctx["root"], ctx["day"]
    doc = root.collection("checks").document(day)
    saved = ctx["day_checks"] if "day_checks" in ctx else (doc.get().to_dict() or {})
    items = set(saved.get("items", []))
    water = water_ml(saved) or 0
    protein_ok, dairy_ok, veg_ok = habits(ctx, d, saved)
    tiles = [("protein", tr("蛋白质", "Proteína"), protein_ok, tr("已吃够", "Suficiente") if protein_ok else tr("下一餐加个蛋或鱼", "Suma huevo o pescado")),
             ("dairy", tr("钙（奶或豆制品）", "Calcio (lácteos o soja)"), dairy_ok, tr("已吃够", "Suficiente") if dairy_ok else tr("还差一杯奶", "Falta un vaso de leche")),
             ("veg", tr("蔬菜水果", "Frutas y verduras"), veg_ok, tr("已吃够", "Suficiente") if veg_ok else tr("加一份蔬菜或水果", "Suma fruta o verdura"))]
    done = protein_ok + dairy_ok + veg_ok + (water >= GOAL_ML)
    title = tr("四扇窗都亮了！", "¡Las cuatro ventanas encendidas!") if done == 4 else tr(f"今天亮了 {done} 扇窗", f"Ventanas encendidas: {done} de 4")
    who, line = buddy(ctx, d, 226, tr("慢慢来，吃好每一餐", "Con calma, una comida a la vez"), done=done == 4)
    st.html(world.porch(who, title, line))
    today = day == ctx["today"].isoformat()
    with st.container(key="windows"):
        cells = st.columns(2)
        cells[0].html(world.window(tiles[0][1], tiles[0][3], tiles[0][2], "fish"))
        cells[1].html(world.window(tr("奶和豆制品", "Lácteos o soja"), tiles[1][3], tiles[1][2], "milk"))
        cells = st.columns(2)
        cells[0].html(world.window(tiles[2][1], tiles[2][3], tiles[2][2], "apple"))
        cups = max(-(-(GOAL_ML - water) // CUP_ML), 0)
        cells[1].html(world.window(tr("喝水", "Agua"), tr("喝够了", "Listo") if not cups else tr(f"还差 {cups} 杯", f"Faltan {cups} vasos"), water >= GOAL_ML, "water"))
    if today:
        with st.container(key="bigactions"):
            left, right = st.columns([1.7, 1])
        if left.button(tr("我吃好了", "Ya comí"), key="nourish_log", type="primary", width="stretch"):
            ui.go("rec")
        if right.button(tr("一杯水", "Un vaso"), key="quick_add_water_tile", width="stretch"):
            doc.set({"water_ml": water + CUP_ML}, merge=True)
            st.session_state["just_saved"] = dict(kind="water", date=day, ml=CUP_ML, food="")
            st.rerun()
    manual = {"dairy": tr("喝了奶/吃了豆制品", "Tomé lácteos/soja"), "veg": tr("吃了蔬菜水果", "Comí frutas y verduras")}
    with st.popover(tr("没记录的，手动点亮", "Encender a mano"), width="stretch"):
        picked = st.pills(tr("没拍照记录的，可以在这里打勾", "Si no lo registraste, márcalo aquí"), list(manual), format_func=manual.get,
                          selection_mode="multi", default=[k for k in items if k in manual], key="checks" + day)
        if sorted(picked) != sorted(k for k in items if k in manual):
            doc.set({"items": sorted(picked)}, merge=True)
            st.rerun()


def doudou_mood(d, hour):
    if hour >= 22 or hour < 5:
        return "sleep"
    if d["remaining"] < 0:
        return "worry"
    if d["burned"] > 0:
        return "cheer"
    if d["consumed"] >= 0.9 * (d["target"] + d.get("credited",0)):
        return "full"
    if d["consumed"] > 0:
        return "eat"
    return "happy"


def m_doudou(ctx, d):
    tr, rem = ctx["tr"], d["remaining"]
    said = tr("汪！今天第一顿吃什么？", "¡Guau! ¿Qué comemos primero?") if not d["consumed"] else tr(f"汪！碗里还有 {max(rem, 0):.0f} kcal", f"¡Guau! Quedan {max(rem, 0):.0f} kcal")
    who, line = buddy(ctx, d, 232, said)
    level = 0 if rem <= 0 else max(1, min(4, round(rem / max(d["target"] + d["credited"], 1) * 4)))
    st.html(world.yard(tr, d, who, line, level) + (f'<div class="platecap">{exercise_line(tr, d)}</div>' if d["burned"] else ""))


def m_diary(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    days = [ctx["today"] - dt.timedelta(days=i) for i in range(6, -1, -1)]
    logged = {r["date"] for r in ctx["rows_all"].values()}
    streak = 0
    for i in range(0, 60):
        if (ctx["today"] - dt.timedelta(days=i)).isoformat() in logged:
            streak += 1
        elif i:
            break
    wd = ui.WEEKDAYS
    paws = "".join(f'<div><i class="paw" style="background:{T["main"] if x.isoformat() in logged else "#E3CFAF"}"></i>{tr(*wd[x.weekday()])}</div>' for x in days)
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr("这周的小脚印", "Huellitas de la semana")}</b><span>{tr(f"连续 {streak} 天", f"{streak} días seguidos")}</span></div><div class="paws">{paws}</div></div>''')


def m_weight(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    pts = sorted((doc.id, doc.to_dict().get("kg")) for doc in ahead.rows("weights", ctx["weights"]))
    pts = [(k, v) for k, v in pts if v][-7:]
    if len(pts) < 2:
        st.caption(tr("记录两次体重后可查看变化。","Registrá dos mediciones para ver el cambio."))
        return
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    span = max(hi - lo, 0.4)
    bars = "".join(f'<div style="display:flex;flex-direction:column;align-items:center;gap:4px;justify-content:flex-end;height:90px">'
                   f'<span class="num" style="font-size:.7rem;color:var(--muted)">{v:.1f}</span>'
                   f'<div style="width:60%;height:{12 + (v - lo) / span * 50:.0f}px;border-radius:6px;background:{T["main"]}"></div></div>' for _, v in pts)
    diff = pts[-1][1] - pts[0][1]
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr("体重变化", "Peso")}</b><span class="num">{diff:+.1f} kg</span></div>
      <div style="display:grid;grid-template-columns:repeat({len(pts)},minmax(0,1fr));gap:6px">{bars}</div></div>''')


def m_meals(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    names = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación"), "exercise": ("运动", "Ejercicio")}
    if not d["rows"]:
        st.caption(tr("还没有饮食记录。点底部「记录」添加第一餐。","Sin registros. Tocá Registrar para agregar una comida."))
        return
    rows = ""
    for m in (*MEALS, "exercise"):
        items = d["by_meal"][m]
        if not items:
            continue
        kcal = sum(r.get("burned" if m == "exercise" else "calories", 0) for r in items)
        photo = next((ctx["photos"][k] for k in (str(r.get("source", "")).partition(":")[2] for r in items) if k in ctx["photos"]), None)
        lead = (f'<img class="thumb" src="{photo}" alt="">' if photo else
                f'<div style="width:44px;height:44px;flex:none;border-radius:13px;background:{T["soft"]};color:{T["dark"]};'
                f'display:flex;align-items:center;justify-content:center;font-size:1.2rem">{ui.icon(MEAL_ICON[m])}</div>')
        desc = " · ".join(ui.escape(ui.plain(r["food"])[:18]) for r in items) if items else tr("还没记", "Sin registrar")
        rows += (f'<div style="display:flex;align-items:center;gap:12px;padding:11px 0;border-top:1px solid var(--line)">'
                 f'{lead}'
                 f'<div style="flex:1;min-width:0"><div style="font-weight:600">{tr(*names[m])}</div>'
                 f'<div style="font-size:.8rem;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{desc}</div></div>'
                 f'<b class="num">{("−" if m == "exercise" else "") + format(kcal, ",.0f") if items else ""}</b></div>')
    empty = [tr(*names[m]) for m in MEALS if not d["by_meal"][m]]
    if empty:
        rows += (f'<div style="border-top:1px solid var(--line);padding-top:11px;font-size:.85rem;color:var(--muted)">'
                 f'{tr("还没记：", "Sin registrar: ")}{tr("、", ", ").join(empty)}</div>')
    st.html(f'<div class="hcard" style="padding-top:12px"><div class="ht" style="margin-bottom:4px"><b>{tr("饮食明细", "Comidas registradas")}</b></div>{rows}</div>')


def week_plan(ctx):
    import plan_page
    try:
        return plan_page.this_week(ctx["root"], ctx["entries"], ctx["profile"], ctx["th_key"], ctx["today"], ctx["rows_all"].values())
    except Exception as e:          # the suggestion must never take the home page down
        import logging
        logging.getLogger("nutrition").warning("week plan on home: %s", type(e).__name__)
        return None


def planned(week, day):
    return next((x["meals"] for x in week or () if x["date"] == day), {})


def put_plan_first(recs, item, room=None):
    """Suggestions with the planned dish first. room: calories left when they matter; a planned dish well above it goes last.
    Returns (suggestions, the planned dish if it was too much)."""
    import weekly
    dish = weekly.DISH.get(item["key"]) if item and not item.get("skip") else None
    if not dish:
        return recs, None
    mine = dict(dish, n=dict(dish["n"], **item["n"]), factor=item["factor"], planned=True)
    rest = [r for r in recs if r["key"] != dish["key"]]
    if room is not None and mine["n"]["kcal"] > max(room, 0) + 80 and rest and rest[0]["n"]["kcal"] < mine["n"]["kcal"]:
        return rest + [mine], mine
    return [mine] + rest, None


def m_next(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    if ctx["day"] != ctx["today"].isoformat():
        return
    week = week_plan(ctx)
    skipped = {m: 1 for m, x in planned(week, ctx["day"]).items() if x.get("skip")}
    meal, tomorrow = next_meal(ctx["hour"], {**d["by_meal"], **skipped}, d["remaining"])
    if not meal:
        return
    budget = ctx["profile"]["target"] if tomorrow else d["remaining"]
    from_plan = planned(week, (ctx["today"] + dt.timedelta(days=int(tomorrow))).isoformat()).get(meal)
    recs = N.recommend(ctx["th_key"], meal, budget,
                       ctx["macros"]["protein"] - (0 if tomorrow else d["p"]), {} if tomorrow else dict(protein=d["p"], carbs=d["c"], fat=d["f"]), ctx["zone"], k=4, exclude=N.excluded(ctx["profile"]))
    # the weekly plan speaks first, so home and plan show the same dish
    recs, over = put_plan_first(recs, from_plan, budget if ctx["th_key"] in ("light", "dog") else None)
    if not recs:
        return
    seen = f"next_i_{ctx['day']}_{meal}"
    dish = recs[st.session_state.get(seen, 0) % len(recs)]
    n, factor = dish["n"], dish.get("factor", 1.0)
    size = " · " + tr(f"{factor:g} 份", f"{factor:g} porciones") if factor != 1 else ""
    photo = ctx["photos"].get(dish["key"])
    pic = f'<img src="{photo}" alt="">' if photo else ""
    meal_name = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación")}[meal]
    if tomorrow:
        head_txt = tr("明早计划", "Tu desayuno de mañana") if dish.get("planned") else tr("明早可以吃", "Para mañana en el desayuno")
    else:
        head_txt = (tr(meal_name[0] + "计划", "Tu plan · " + meal_name[1]) if dish.get("planned") else tr(meal_name[0] + "推荐", "Sugerencia de " + meal_name[1].lower())) + " · " + evidence.meal_fit(tr, budget, n["kcal"], ctx["macros"]["protein"] - d["p"], n["protein"])
    st.html(f'''<div class="dishcard">{pic}<div><div class="k">{head_txt}</div>
      <div class="n">{tr(dish["zh"], dish["es"])}</div>
      <div class="d num">{tr("约", "≈")} {n["kcal"]:.0f} kcal · {tr("蛋白质", "proteína")} {n["protein"]:.0f} g{size}</div></div></div>''')
    if over and not dish.get("planned"):
        st.caption(tr(f"计划里是「{over['zh']}」，约 {over['n']['kcal']:.0f} kcal，超出今天剩下的，先推荐轻一点的。",
                      f"El plan tenía «{over['es']}» (~{over['n']['kcal']:.0f} kcal), más de lo que te queda hoy. Va algo más liviano."))
    if not tomorrow:
        # stays at the bottom of the screen until the page is scrolled to its place under the dish
        with st.container(key="nextlog"):
            log = st.button(f'{tr("记入" + meal_name[0], "Registrar " + meal_name[1].lower())} · {tr(dish["zh"], dish["es"])}',
                            key=f"next_log_{meal}_{dish['key']}", width="stretch", type="primary")
    with st.container(key="meal_actions"):
        cols = st.columns(2)
    if cols[0].button(tr("看做法", "Receta"), key="next_recipe", width="stretch"):
        ui.go("plan", plan_from="today", plan_dish=dish["key"], plan_factor=factor, plan_meal=meal)
    if cols[1].button(tr("换一道", "Cambiar"), key="next_swap", width="stretch", disabled=len(recs) < 2):
        st.session_state[seen] = st.session_state.get(seen, 0) + 1
        st.rerun()
    if tomorrow:
        return
    if log:
        save_entry(ctx, dict(N.dish_entry(dish, n), food=tr(dish["zh"], dish["es"]) + (f" ×{factor:g}" if factor != 1 else ""), date=ctx["day"], kind=meal,
                             source=("plan:" if dish.get("planned") else "dish:") + dish["key"], created=dt.datetime.now(dt.timezone.utc).isoformat()))
        st.rerun()


# modules shown in full for a theme; the rest fold away
OPEN = {"power": ("sets",), "balance": ("variety",), "dog": ("diary",)}
MODULES = dict(ring=m_ring, protein=m_protein, sets=m_sets, permeal=m_permeal, sources=m_sources, plate=m_plate, variety=m_variety,
               checks=m_checks, doudou=m_doudou, diary=m_diary, weight=m_weight, meals=m_meals, next=m_next)


def food_art(key):
    """Picture for a database food, or None. A near miss (an apple for a banana) would be wrong, so those get a letter."""
    words = set(key.split("_"))
    if words & {"salmon", "tuna", "hake"}:
        return "fish"
    return next((n for n in ("rice", "bread", "egg", "chicken", "broccoli", "carrot", "apple", "milk", "tomato", "potato") if n in words and not words & {"sweet", "soy", "coconut", "powder", "noodles", "flour", "chips", "crumbs", "glutinous"}), None)


def reached(ctx, d, checks):
    """Has this day met what its world is about?"""
    theme = ctx["th_key"]
    if theme == "power":
        return d["p"] >= (ctx["macros"]["protein"] or 1)
    if theme == "balance":
        return all(g in d["groups"] for g in N.PLATE)
    if theme == "nourish":
        return all(habits(ctx, d, checks)) and (water_ml(checks) or 0) >= GOAL_ML
    total = d["target"] + d["credited"]
    return d["remaining"] >= 0 and d["consumed"] >= .9 * total


def just_reached(ctx, d, checks):
    """True when today's goal was open the last time home was shown and is met now. At most once a day, wherever the entry was made."""
    if ctx["day"] != ctx["today"].isoformat():
        return False
    key, now = f"goal_{ctx['day']}_{ctx['th_key']}", reached(ctx, d, checks)
    before = st.session_state.get(key)
    if before != "done":
        st.session_state[key] = "done" if now else "open"
    return now and before == "open"


def show_moment(ctx, d):
    tr, theme = ctx["tr"], ctx["th_key"]
    title, sub = {"power": (tr("今天的组数完成！", "¡Series completas!"), tr(f"蛋白质 {d['p']:.0f} g 达标", f"Proteína: {d['p']:.0f} g")),
                  "balance": (tr("餐盘集齐了！", "¡Plato completo!"), tr("主食、蛋白质、奶、蔬菜、水果都有了", "Hoy comiste de los cinco grupos")),
                  "nourish": (tr("四扇窗都亮了！", "¡Cuatro ventanas encendidas!"), tr("今天吃得真好", "Hoy comiste muy bien"))}.get(
        theme, (tr("今天刚刚好！", "¡Justo lo necesario!"), tr(f"吃了 {d['consumed']:,.0f} kcal，正合适", f"{d['consumed']:,.0f} kcal, ideal")))
    src = companions.pose(companions.chosen(theme, ctx["profile"]), ctx["me"]["role"] == "admin", "cheer")
    st.html(world.moment(theme, src, title, sub, ctx["day"]))


def render(ctx, d):
    from trends_page import quick_log
    day = ctx["day"]
    checks = ahead.get(ctx["root"].collection("checks").document(day)).to_dict() or {}
    weight = (ahead.get(ctx["weights"].document(day)).to_dict() or {}).get("kg")
    ctx["day_checks"] = checks
    water = water_ml(checks)
    theme,tr=ctx["th_key"],ctx["tr"]
    modules=THEMES[theme].get("home") or ["ring","meals","next"]
    options=("next",*(m for m in modules[1:] if m!="next"))
    opened=("meals","next",*OPEN.get(theme,()))
    ctx["saved"]=ui.take_saved(day)
    if ctx["saved"]:
        ui.show_top()
        ctx["fresh"]=st.session_state["play"]=st.session_state.get("play",0)+1    # lets one-time actions play again
    names={"next":("下一餐","Próxima comida"),"meals":("今日明细","Registros"),
           "sets":("今天的组数","Series de hoy"),"permeal":("分餐蛋白质","Proteína por comida"),"sources":("蛋白质来源","Fuentes de proteína"),
           "weight":("体重变化","Peso"),"diary":("记录天数","Constancia"),"variety":("食材种类","Variedad")}
    visible=ctx["profile"].get("home_"+theme, list(options))
    if theme=="power" and "permeal" in visible and "sets" not in visible:      # layouts saved before the gym
        visible=["sets" if k=="permeal" else k for k in visible if k!="meals"]
    with ctx.get("hero_slot") or st.container():
        MODULES[modules[0]](ctx,d)
        if just_reached(ctx,d,checks):
            show_moment(ctx,d)
    if budgets.held(ctx["profile"]) == "under":
        st.info(budgets.held_note(tr, ctx["profile"]))
    if estimated(checks):
        st.caption(tr("旧饮水记录按每杯 250 mL 估算，可修改总量。","Registro estimado a 250 mL por vaso. Podés editar el total."))
    def shortcuts():
        quick_log(ctx, dt.date.fromisoformat(day), dict(weight=weight, water=water), water_tile=theme=="nourish")
    ordered = list(dict.fromkeys(k for k in visible if k in options))
    if ordered[:1] != ["next"] or ctx["day"] != ctx["today"].isoformat():
        shortcuts()
        shortcuts = None
    for name in ordered:
        if name in opened:
            MODULES[name](ctx,d)
        else:
            with st.expander(tr(*names[name])):
                MODULES[name](ctx,d)
        if shortcuts:            # right under the next meal, so its buttons stay on the first screen
            shortcuts()
            shortcuts = None
    with st.expander(tr("自定义首页","Personalizar inicio")):
        with st.form("home_settings_"+theme):
            selected=st.multiselect(tr("按显示顺序选择模块","Elegí las secciones en orden"),options,default=ordered,
                                    format_func={k:tr(*names[k]) for k in options}.get)
            if st.form_submit_button(tr("保存布局","Guardar diseño")):
                if selected == ordered:
                    st.caption(tr("布局未变","Sin cambios"))
                    return
                ctx["root"].update({"home_"+theme:selected})
                st.rerun()
