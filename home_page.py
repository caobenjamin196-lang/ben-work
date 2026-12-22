"""Today page: assembled from modules; each theme lists its own modules in THEMES[...]['home']."""
import datetime as dt

from html import escape

import streamlit as st

import companions
import evidence

from hydration import GOAL_ML, water_ml, estimated
import nutrition as N
import ui
from core import MEALS, FIELDS
from themes import THEMES, macro_balance

MEAL_ICON = {"breakfast": "cup", "lunch": "bowl", "dinner": "utensils", "snacks": "apple", "exercise": "run"}
PLATE_LABEL = {"grain": ("谷物主食", "Cereales"), "protein": ("优质蛋白", "Proteína"), "veg": ("蔬菜", "Verduras"),
               "fruit": ("水果", "Fruta"), "dairy": ("奶和奶制品", "Lácteos")}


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
def buddy(ctx, d):
    """Which companion to show, its mood, one short line, and whether it should jump for an entry just saved."""
    tr, saved = ctx["tr"], ctx.get("saved")
    past = ctx["day"] != ctx["today"].isoformat()
    mood = doudou_mood(d, 12 if past else ctx["hour"])
    if saved:
        mood = "cheer" if saved["kind"] == "exercise" else "eat"
        line = ui.saved_text(saved, tr)
    elif past:
        line = tr("这天吃了这些", "Esto comiste ese día") if d["consumed"] else tr("这天还没有记录", "Sin registros ese día")
    else:
        line = {"sleep": tr("早点休息，明天见", "A descansar, hasta mañana"),
                "worry": tr("今天多了一些，没关系，下一餐正常吃", "Hoy fue un poco más. No pasa nada, seguí normal"),
                "cheer": tr("动起来了，真棒！", "¡Muy bien ese ejercicio!"),
                "full": tr("今天吃得差不多了", "Ya casi completaste el día"),
                "eat": tr("吃得不错，继续保持", "Vas bien, seguí así"),
                "happy": tr("今天第一顿吃什么？", "¿Qué comemos primero hoy?")}[mood]
    src = companions.mood_path(companions.chosen(ctx["th_key"], ctx["profile"]), ctx["me"]["role"] == "admin", mood)
    return src, line, bool(saved)


def exercise_line(tr, d):
    if not d["burned"]:
        return ""
    return f'<div class="exn">{ui.icon("run")} ' + tr(
        f"运动消耗 {d['burned']:.0f} kcal，App 按 {d['share'] * 100:.0f}% 计入，当日预算 +{d['credited']:.0f}",
        f"Ejercicio {d['burned']:.0f} kcal · la app suma el {d['share'] * 100:.0f}% (+{d['credited']:.0f})") + "</div>"


def m_ring(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    over = d["remaining"] < 0
    total = d["target"] + d["credited"]
    src, line, jump = buddy(ctx, d)
    ring = ui.buddy_ring("ring" + ctx["day"], d["consumed"] / max(total, 1), src, "#C2410C" if over else T["dark"], ui.mix(T["main"], "#FFFFFF", .3), "#FFFFFF", jump=jump)
    mac = ctx["macros"]
    bars = "".join(
        f'<div>{tr(*lab)}<b class="num">{v:.0f} / {g} g</b><div class="mb"><i style="width:{min(v / max(g, 1) * 100, 100):.0f}%;background:{c}"></i></div></div>'
        for lab, v, g, c in ((("蛋白质", "Proteína"), d["p"], mac["protein"], "#C77412"),
                             (("碳水", "Carbos"), d["c"], mac["carbs"], "#2F6FD0"),
                             (("脂肪", "Grasas"), d["f"], mac["fat"], "#7A52CF")))
    st.html(f'''<div class="hero"><div class="top">{ring}
      <div style="min-width:0"><div class="lab">{tr("已超出", "Excedido") if over else tr("还能吃", "Disponibles")}</div>
        <div class="big num">{abs(d["remaining"]):,.0f}<small> kcal</small></div>
        <div class="sub num">{tr("已吃", "Comido")} {d["consumed"]:,.0f} / {total:,.0f}</div>
        <div class="say">{escape(line)}</div></div></div>
      <div class="macs">{bars}</div>{exercise_line(tr, d)}</div>''')


def m_protein(ctx, d):
    tr, T, root = ctx["tr"], ctx["T"], ctx["root"]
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
    goal = ctx["macros"]["protein"] or 1
    left = goal - d["p"]
    pct = min(max(d["p"] / goal, 0), 1)
    src, line, jump = buddy(ctx, d)
    ring = ui.buddy_ring("protein" + day, pct, src, T["main"], "#35326B", "#EEF0FF", jump=jump)
    st.html(f'''<div class="hero"><div class="top">{ring}
      <div style="min-width:0"><div class="lab">{tr("蛋白质还差", "Proteína por cubrir") if left > 0 else tr("蛋白质达标", "Proteína cumplida")}</div>
        <div class="big num">{max(left, 0):.0f}<small> g</small></div>
        <div class="sub num">{d["p"]:.0f} / {goal} g · {d["consumed"]:,.0f} / {d["target"] + d["credited"]:,.0f} kcal</div>
        <div class="say">{escape(line)}</div></div></div>{exercise_line(tr, d)}</div>''')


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
    tr, T = ctx["tr"], ctx["T"]
    have = [g for g in N.PLATE if g in d["groups"]]
    shades = ["#1D7FD1", "#2C8FE0", "#4DA3EA", "#6FB5EE", "#93C7F2"]
    segs, a = [], 0
    for i, g in enumerate(N.PLATE):
        col = shades[i] if g in have else "#C9DCEE"
        segs.append(f"{col} {a + 1}deg {a + 71}deg, #fff {a + 71}deg {a + 72}deg")
        a += 72
    missing = [tr(*PLATE_LABEL[g]) for g in N.PLATE if g not in have]
    title = tr("餐盘已集齐", "Plato completo") if not missing else tr(f"还差：{'、'.join(missing[:2])}", f"Te falta: {', '.join(missing[:2])}")
    legend = "".join(f'<div style="display:flex;gap:8px;align-items:center;{"" if g in have else "color:var(--muted)"}">'
                     f'<span style="width:10px;height:10px;border-radius:3px;{"background:" + shades[i] if g in have else "border:1.5px solid #94A3B8"}"></span>{tr(*PLATE_LABEL[g])}</div>'
                     for i, g in enumerate(N.PLATE))
    src, line, jump = buddy(ctx, d)
    st.html(f'''<div class="hero"><div class="top" style="gap:18px">
        <div class="anim-ring" style="width:148px;height:148px;flex:none;border-radius:50%;background:conic-gradient({", ".join(segs)});display:flex;align-items:center;justify-content:center">
          <div style="width:106px;height:106px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center">
            <img class="{"anim-jump" if jump else "anim-bob"}" src="app/static/{src}" alt="" style="width:92px;height:92px"></div></div>
        <div style="min-width:0"><div class="lab">{tr("今日餐盘", "Plato de hoy")} {len(have)}/5</div>
          <div style="font-size:1.12rem;font-weight:650;line-height:1.35;margin:2px 0 8px">{title}</div>
          <div style="display:grid;gap:4px;font-size:.84rem">{legend}</div></div></div>
      <div class="say">{escape(line)}</div>
      <div class="sub num" style="margin-top:4px">{tr("已吃", "Comido")} {d["consumed"]:,.0f} / {d["target"] + d["credited"]:,.0f} kcal</div></div>''')


def m_variety(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    keys = set()
    lo = (ctx["today"] - dt.timedelta(days=6)).isoformat()
    for r in ctx["rows_all"].values():
        if r["date"] >= lo:
            keys.update(r.get("keys", []))
    names = [N.FOODS[k]["es" if ctx["lang"] == "es" else "zh"].split("（")[0] for k in sorted(keys) if k in N.FOODS]
    pct = min(len(keys) / 25, 1)
    chips = "".join(f'<span class="chip">{n}</span>' for n in names[:8]) + (f'<span class="chip">+{len(names) - 8}</span>' if len(names) > 8 else "")
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr(f"近 7 天吃了 {len(keys)} 种食物", f"{len(keys)} alimentos en 7 días")}</b><span>{tr("建议每周 25 种以上", "Ideal: 25+ por semana")}</span></div>
      <div style="height:8px;border-radius:9px;background:#EEF3F8;overflow:hidden"><div style="width:{pct * 100:.0f}%;height:8px;border-radius:9px;background:{T["main"]}"></div></div>
      <div style="margin-top:10px">{chips or '<span class="muted" style="font-size:.85rem">' + tr("用 AI 识别或推荐菜记几餐，这里会自动统计。", "Registra comidas con la IA o las sugerencias para ver la variedad.") + "</span>"}</div></div>''')


def m_checks(ctx, d):
    tr, T, root, day = ctx["tr"], ctx["T"], ctx["root"], ctx["day"]
    doc = root.collection("checks").document(day)
    saved = ctx["day_checks"] if "day_checks" in ctx else (doc.get().to_dict() or {})
    items = set(saved.get("items", []))
    water = water_ml(saved) or 0
    protein_ok = d["p"] >= 0.8 * (ctx["macros"]["protein"] or 1)
    dairy_ok = "dairy" in items or "dairy" in d["groups"] or any(k.startswith("tofu") or k == "soy_milk" for r in d["rows"].values() for k in r.get("keys", []))
    veg_ok = "veg" in items or ("veg" in d["groups"] and "fruit" in d["groups"])
    tiles = [("protein", tr("蛋白质", "Proteína"), protein_ok, tr("已吃够", "Suficiente") if protein_ok else tr("下一餐加个蛋或鱼", "Suma huevo o pescado")),
             ("dairy", tr("钙（奶或豆制品）", "Calcio (lácteos o soja)"), dairy_ok, tr("已吃够", "Suficiente") if dairy_ok else tr("还差一杯奶", "Falta un vaso de leche")),
             ("veg", tr("蔬菜水果", "Frutas y verduras"), veg_ok, tr("已吃够", "Suficiente") if veg_ok else tr("加一份蔬菜或水果", "Suma fruta o verdura"))]
    def tile(lab, ok, note):
        return (f'<div style="background:var(--card);border-radius:22px;padding:16px;border:2px solid {T["main"] if ok else "#E7E5E4"};display:flex;flex-direction:column;gap:8px;height:100%;box-sizing:border-box">'
                f'<div class="{"anim-pop" if ok else ""}" style="width:34px;height:34px;border-radius:50%;box-sizing:border-box;{"background:" + T["main"] if ok else "border:2px dashed #A8A29E"};display:flex;align-items:center;justify-content:center;color:#fff">{ui.icon("check") if ok else ""}</div>'
                f'<b style="font-size:1.2rem">{lab}</b><span style="font-size:1rem;color:var(--muted)">{note}</span></div>')
    done = protein_ok + dairy_ok + veg_ok + (water >= GOAL_ML)
    src, line, jump = buddy(ctx, d)
    st.html(f'<div class="hero" style="margin-bottom:12px"><div class="top"><img class="{"anim-jump" if jump else "anim-bob"}" src="app/static/{src}" alt="" style="width:96px;height:96px;flex:none">'
            f'<div><div style="font-size:1.4rem;font-weight:650">{tr("四项已完成", "Cuatro hábitos completos") if done == 4 else tr(f"饮食打卡 {done}/4", f"Hábitos del día {done}/4")}</div>'
            f'<div style="font-size:1.05rem;margin-top:4px">{escape(line)}</div></div></div></div>'
            f'<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px">{"".join(tile(*t[1:]) for t in tiles[:2])}</div>')
    with st.container(key="checkrow"):
        left, right = st.columns(2)
        left.html(tile(*tiles[2][1:]))
        with right, st.container(key="watertile"):
            full = water >= GOAL_ML
            st.html(f'<div style="display:flex;flex-direction:column;gap:6px"><span style="font-size:1.5rem;color:{T["main"]};line-height:1">{ui.icon("droplet")}</span>'
                    f'<b style="font-size:1.2rem">{tr("喝水", "Agua")}</b><span class="num" style="font-size:1rem;color:var(--muted)">{water} / {GOAL_ML} mL{" · " + tr("已喝够", "Listo") if full else ""}</span></div>')
            if day == ctx["today"].isoformat() and st.button("+250 mL", key="quick_add_water_tile", use_container_width=True):
                doc.set({"water_ml": water + 250}, merge=True)
                st.rerun()
    manual = {"dairy": tr("喝了奶/吃了豆制品", "Tomé lácteos/soja"), "veg": tr("吃了蔬菜水果", "Comí frutas y verduras")}
    with st.popover(tr("手动打勾", "Marcar"), use_container_width=True):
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
    tr, T = ctx["tr"], ctx["T"]
    mood = doudou_mood(d, ctx["hour"])
    rem = d["remaining"]
    said = {"sleep": tr("呼……明天也要好好吃饭哦。", "Zzz… mañana también comemos bien."),
            "worry": tr(f"汪……今天多吃了 {abs(rem):.0f} kcal，明天我们一起调整。", f"Guau… hoy te pasaste {abs(rem):.0f} kcal. Mañana lo ajustamos juntos."),
            "cheer": tr(f"汪！运动真棒，今天还能吃 {rem:.0f} kcal。", f"¡Guau! Bien el ejercicio. Te quedan {rem:.0f} kcal."),
            "full": tr("吃饱啦，今天刚刚好！", "¡Panza llena, justo lo necesario!"),
            "eat": tr(f"汪！还给你留了 {rem:.0f} kcal。", f"¡Guau! Te quedan {rem:.0f} kcal."),
            "happy": tr("汪！今天第一顿吃什么？", "¡Guau! ¿Qué comemos primero hoy?")}[mood]
    pct = min(max(d["consumed"] / max(d["target"] + d["credited"], 1), 0), 1)
    if ctx["day"] != ctx["today"].isoformat():
        said = tr(f"这天记录了 {d['consumed']:.0f} kcal。", f"Registraste {d['consumed']:.0f} kcal ese día.") if d["rows"] else tr("这天还没有记录。","Sin registros ese día.")
    saved = ctx.get("saved")
    if saved:
        mood, said = ("cheer" if saved["kind"] == "exercise" else "eat"), tr("汪！", "¡Guau! ") + ui.saved_text(saved, tr)
    img = "doudou_" + mood
    st.html(f'''<div style="display:flex;align-items:center;gap:6px;min-height:220px">
      <div style="width:min(40vw,180px);flex:none;display:flex;flex-direction:column;align-items:center">
        <img class="{"anim-jump" if saved else "anim-bob"}" src="app/static/doudou/{img}.svg" alt="" style="width:100%;height:auto;aspect-ratio:1">
        <div style="width:110px;height:12px;border-radius:999px;background:#C9A57A;opacity:.28;margin-top:-10px"></div></div>
      <div style="flex:1;display:flex;flex-direction:column;gap:12px">
        <div style="background:var(--card);border-radius:18px 18px 18px 4px;padding:12px 14px;font-size:.98rem;line-height:1.5;font-weight:600">{said}</div>
        <div style="display:flex;gap:10px;align-items:center">
          <div class="anim-ring" style="width:56px;height:56px;border-radius:50%;background:conic-gradient({T["main"]} {pct * 360:.0f}deg,#EFE2CE 0deg);display:flex;align-items:center;justify-content:center">
            <div class="num" style="width:42px;height:42px;border-radius:50%;background:#FBF7F1;display:flex;align-items:center;justify-content:center;font-size:.72rem;font-weight:700">{pct * 100:.0f}%</div></div>
          <div style="font-size:.8rem;color:var(--muted)">{(tr("已超出","Exceso") if rem < 0 else tr("剩余额度","Disponibles"))}<br><b class="num" style="font-size:1.15rem;color:var(--ink)">{abs(rem):,.0f} kcal</b></div></div></div></div>
    <div class="hcard" style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));text-align:center;padding:12px">
      <div><b class="num">{d["target"]:,.0f}</b><br><small class="muted">{tr("预算", "Meta")}</small></div>
      <div><b class="num">{d["consumed"]:,.0f}</b><br><small class="muted">{tr("已吃", "Comido")}</small></div>
      <div><b class="num">+{d["credited"]:.0f}</b><br><small class="muted">{tr("运动计入", "Ejercicio")}</small></div></div>''')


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
    dots = "".join(f'<div style="display:flex;flex-direction:column;align-items:center;gap:4px;font-size:.7rem;color:var(--muted)">'
                   f'<span style="width:28px;height:28px;border-radius:50%;background:{T["main"] if x.isoformat() in logged else "#F6E3C3"}"></span>{wd[x.weekday()][0]}</div>'
                   for x in days)
    line = (tr("今天早餐吃得很好，豆豆也想要一口。", "Buen desayuno hoy; Dodo también quiere un poquito.") if d["by_meal"]["breakfast"]
            else tr("豆豆在等你的第一顿饭。", "Dodo espera tu primera comida."))
    if ctx["day"] != ctx["today"].isoformat():
        line = tr("圆点标出近七天有记录的日期。","Los puntos indican los días con registros de la última semana.")
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr("豆豆心情日记", "Diario de Dodo")}</b><span>{tr(f"连续 {streak} 天", f"{streak} días seguidos")}</span></div>
      <div style="display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px">{dots}</div>
      <div style="margin-top:10px;font-size:.9rem;color:var(--ink)">“{line}”</div></div>''')


def m_weight(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    pts = sorted((doc.id, doc.to_dict().get("kg")) for doc in ctx["weights"].stream())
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


def m_next(ctx, d):
    tr, T = ctx["tr"], ctx["T"]
    if ctx["day"] != ctx["today"].isoformat():
        return
    meal, tomorrow = next_meal(ctx["hour"], d["by_meal"], d["remaining"])
    if not meal:
        return
    budget = ctx["profile"]["target"] if tomorrow else d["remaining"]
    recs = N.recommend(ctx["th_key"], meal, budget,
                       ctx["macros"]["protein"] - (0 if tomorrow else d["p"]), {} if tomorrow else dict(protein=d["p"], carbs=d["c"], fat=d["f"]), ctx["zone"], k=4)
    if not recs:
        return
    seen = f"next_i_{ctx['day']}_{meal}"
    dish = recs[st.session_state.get(seen, 0) % len(recs)]
    n = dish["n"]
    photo = ctx["photos"].get(dish["key"])
    pic = f'<img src="{photo}" alt="">' if photo else ""
    meal_name = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación")}[meal]
    if tomorrow:
        head_txt = tr("明早可以吃", "Para mañana en el desayuno")
    else:
        head_txt = tr(meal_name[0] + "推荐", "Sugerencia de " + meal_name[1].lower()) + " · " + evidence.meal_fit(tr, budget, n["kcal"], ctx["macros"]["protein"] - d["p"], n["protein"])
    st.html(f'''<div class="dishcard">{pic}<div><div class="k">{head_txt}</div>
      <div class="n">{tr(dish["zh"], dish["es"])}</div>
      <div class="d num">{tr("约", "≈")} {n["kcal"]:.0f} kcal · {tr("蛋白质", "proteína")} {n["protein"]:.0f} g · USDA SR28</div></div></div>''')
    with st.container(key="meal_actions"):
        cols = st.columns(2 if tomorrow else [1, 1, 1.35])
    if cols[0].button(tr("看做法", "Receta"), key="next_recipe", use_container_width=True):
        ui.go("plan", plan_dish=dish["key"], plan_factor=1.0, plan_meal=meal)
    if cols[1].button(tr("换一道", "Cambiar"), key="next_swap", use_container_width=True, disabled=len(recs) < 2):
        st.session_state[seen] = st.session_state.get(seen, 0) + 1
        st.rerun()
    if tomorrow:
        return
    if cols[2].button(tr("记入" + meal_name[0], "Registrar"), key=f"next_log_{meal}_{dish['key']}", use_container_width=True, type="primary"):
        save_entry(ctx, dict(N.dish_entry(dish, n), food=tr(dish["zh"], dish["es"]), date=ctx["day"], kind=meal,
                             source="dish:" + dish["key"], created=dt.datetime.now(dt.timezone.utc).isoformat()))
        st.rerun()


# modules shown in full for a theme; the rest fold away
OPEN = {"power": ("permeal",), "balance": ("variety",)}
MODULES = dict(ring=m_ring, protein=m_protein, permeal=m_permeal, sources=m_sources, plate=m_plate, variety=m_variety,
               checks=m_checks, doudou=m_doudou, diary=m_diary, weight=m_weight, meals=m_meals, next=m_next)


def render(ctx, d):
    from trends_page import quick_log
    day = ctx["day"]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(ctx["weights"].document(day).get)
        checks = ctx["root"].collection("checks").document(day).get().to_dict() or {}
        weight = (pending.result().to_dict() or {}).get("kg")
    ctx["day_checks"] = checks
    water = water_ml(checks)
    if estimated(checks):
        st.caption(ctx["tr"]("旧饮水记录按每杯 250 mL 估算，可修改总量。","Registro estimado a 250 mL por vaso. Podés editar el total."))
    theme,tr=ctx["th_key"],ctx["tr"]
    modules=THEMES[theme].get("home") or ["ring","meals","next"]
    options=("next",*(m for m in modules[1:] if m!="next"))
    opened=("meals","next",*OPEN.get(theme,()))
    ctx["saved"]=ui.take_saved(day)
    if ctx["saved"]:
        ui.show_top()
    names={"next":("下一餐","Próxima comida"),"meals":("今日明细","Registros"),
           "permeal":("分餐蛋白质","Proteína por comida"),"sources":("蛋白质来源","Fuentes de proteína"),
           "weight":("体重变化","Peso"),"diary":("记录天数","Constancia"),"variety":("食材种类","Variedad")}
    visible=ctx["profile"].get("home_"+theme, list(options))
    MODULES[modules[0]](ctx,d)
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
