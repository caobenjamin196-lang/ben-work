"""Weekly meal plan page: profile portrait, preferences, 7-day plan with reasons, optional AI explanation."""
import datetime as dt

import streamlit as st
import companions

import dish_photos as P
import loader
import ui
import nutrition as N
import weekly as W
from core import summary
from themes import THEMES

WEEKDAYS = (("周一", "Lun"), ("周二", "Mar"), ("周三", "Mié"), ("周四", "Jue"), ("周五", "Vie"), ("周六", "Sáb"), ("周日", "Dom"))
MEAL_NAMES = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación")}
EXCLUDE = {"beef": ("牛肉", "Carne vacuna"), "pork": ("猪肉", "Cerdo"), "poultry": ("禽肉", "Aves"), "seafood": ("海鲜鱼类", "Pescados y mariscos"),
           "dairy": ("奶制品", "Lácteos"), "egg": ("鸡蛋", "Huevo"), "nuts": ("坚果花生", "Frutos secos"), "vegetarian": ("素食（不吃肉和海鲜）", "Vegetariano")}
CUISINE = {"auto": ("按所在地自动", "Según dónde vivo"), "cn": ("偏中餐", "Más comida china"), "uy": ("偏乌拉圭菜", "Más comida uruguaya"), "mix": ("都可以", "Me da igual")}


def _recent(entries, today):
    """Last 7 days: per-day totals, plus the plan dishes that were eaten (by source or by name)."""
    lo = (today - dt.timedelta(days=7)).isoformat()
    hi = (today - dt.timedelta(days=1)).isoformat()
    rows = [d.to_dict() for d in entries.where("date", ">=", lo).where("date", "<=", today.isoformat()).stream()]
    rows = [r for r in rows if not r.get("removed")]
    names = {}
    for d in W.DISH.values():
        names[d["zh"]] = names[d["es"].lower()] = d["key"]
    eaten = set()
    for r in rows:
        src = str(r.get("source", ""))
        if src.startswith("plan:"):
            eaten.add(src[5:])
        else:
            food = str(r.get("food", "")).split(" ×")[0].strip()
            k = names.get(food) or names.get(food.lower())
            if k:
                eaten.add(k)
    return summary(rows, lo, hi), eaten


def render(root, entries, profile, th_key, tr, lang, today, ai, photos=None, admin=False):
    """ai: dict(cfg, ask, left, spend) or None."""
    T = THEMES[th_key]
    es = lang == "es"
    photos = photos or {}
    start = W.week_start(today)
    plans = root.collection("plans")
    plan_ref = plans.document(start.isoformat())
    prefs = profile.get("plan_prefs", {"cuisine": "auto", "exclude": []})
    recent, eaten = _recent(entries, today)
    pt = W.portrait(profile, th_key, recent)

    if st.session_state.get("plan_dish"):
        return dish_detail(st.session_state.plan_dish, st.session_state.get("plan_factor", 1.0), st.session_state.get("plan_meal"),
                           entries, profile, th_key, tr, lang, today, photos)
    st.html(ui.head(tr("本周计划", "Plan de la semana"), f'{start.strftime("%m/%d")} – {(start + dt.timedelta(days=6)).strftime("%m/%d")}', companions.image(th_key,admin,tr)))

    # ---------- portrait ----------
    avg_k = f'{pt["avg_kcal"]:.0f}' if pt.get("avg_kcal") else "—"
    avg_p = f'{pt["avg_protein"]:.0f} g' if pt.get("avg_protein") else "—"
    pct = f' ({pt["avg_protein"] / max(pt["protein"], 1) * 100:.0f}%)' if pt.get("avg_protein") else ""
    goal_label = {"减脂": ("减脂", "Bajar grasa"), "增肌": ("增肌", "Ganar músculo")}.get(pt["goal"], ("均衡健康", "Salud equilibrada"))
    FOCUS = {"protein": ("多补蛋白质", "Más proteína"), "fat": ("少油", "Menos grasa"), "over": ("控制总热量", "Controlar calorías")}
    chips = [tr(*FOCUS[f]) for f in pt["focus"]] + ([tr("换换口味", "Más variedad")] if eaten else [])
    focus_html = (f'<div class="focus">{tr("本周调整重点", "En qué se enfoca esta semana")}：' + "".join(f"<span>{c}</span>" for c in chips) + "</div>") if chips else ""
    st.html(f'''<div class="portrait">
      <div class="ph">{tr("你的饮食画像", "Tu perfil alimentario")}</div>
      <div class="grid">
        <div><small>{tr("目标", "Objetivo")}</small><b>{tr(*goal_label)}</b></div>
        <div><small>{tr("每日热量", "Energía diaria")}</small><b>{pt["target"]:.0f} kcal</b></div>
        <div><small>{tr("每日蛋白质", "Proteína diaria")}</small><b>{pt["protein"]:.0f} g</b></div>
        <div><small>{tr("近 7 天记录", "Días registrados")}</small><b>{pt["days_logged"]} {tr("天", "días")}</b></div>
        <div><small>{tr("近 7 天平均热量", "Promedio kcal")}</small><b>{avg_k}</b></div>
        <div><small>{tr("近 7 天平均蛋白质", "Promedio proteína")}</small><b>{avg_p}{pct}</b></div>
      </div>{focus_html}</div>''')

    # ---------- preferences ----------
    with st.expander(tr("口味和忌口", "Gustos y restricciones"), expanded=st.session_state.pop("plan_prefs_open", False)):
        with st.form("plan_prefs"):
            cuisine = st.radio(tr("口味", "Cocina"), list(CUISINE), format_func=lambda k: tr(*CUISINE[k]), horizontal=True,
                               index=list(CUISINE).index(prefs.get("cuisine", "auto")))
            exclude = st.multiselect(tr("不吃的（可多选）", "No como (varias opciones)"), list(EXCLUDE), default=prefs.get("exclude", []),
                                     format_func=lambda k: tr(*EXCLUDE[k]))
            if st.form_submit_button(tr("保存并重新安排", "Guardar y rehacer el plan")):
                new = {"cuisine": cuisine, "exclude": exclude}
                root.update({"plan_prefs": new})
                plan_ref.delete()
                st.rerun()

    # ---------- plan (stored per week so it stays stable) ----------
    saved = plan_ref.get().to_dict()
    stale = (not saved or saved.get("prefs") != prefs or saved.get("theme") != th_key
             or saved.get("target") != pt["target"] or not set(saved.get("dish_keys", [])) <= set(W.DISH))
    if stale:
        seed = (saved or {}).get("seed", 0)
        days = W.build(profile, th_key, start, prefs, seed=seed, recent_days=recent, eaten=eaten)
        saved = dict(seed=seed, prefs=prefs, theme=th_key, target=pt["target"], days=days,
                     dish_keys=sorted({m["key"] for d in days for m in d["meals"].values()}))
        plan_ref.set(saved)
    days = saved["days"]

    c1, c2 = st.columns([1, 1])
    if c1.button(tr("换一套方案", "Otro plan"), use_container_width=True):
        seed = saved.get("seed", 0) + 1
        days = W.build(profile, th_key, start, prefs, seed=seed, recent_days=recent, eaten=eaten)
        plan_ref.set(dict(saved, seed=seed, days=days, ai_text=None,
                          dish_keys=sorted({m["key"] for d in days for m in d["meals"].values()})))
        st.rerun()

    # ---------- why ----------
    with st.container(border=True, key="card_why"):
        st.markdown(tr("**为什么这样安排**", "**Por qué este plan**"))
        for line in W.explain_week(days, pt, lang, eaten):
            st.markdown("• " + line)
        if saved.get("ai_text"):
            st.markdown(tr("**AI 详细讲解**", "**Explicación de la IA**"))
            st.markdown(saved["ai_text"])
        elif ai and ai["cfg"].get("text"):
            if c2.button(tr("AI 详细讲解", "Explicación con IA"), use_container_width=True, disabled=ai["left"] <= 0):
                box = st.empty()
                with box:
                    st.html(loader.html(th_key, [tr("读取你的画像", "Leyendo tu perfil"), tr("分析本周搭配", "Analizando el plan"),
                                                 tr("对照你的需求", "Comparando con tus necesidades"), tr("写讲解", "Escribiendo")],admin=admin))
                try:
                    ai["spend"]()
                    week = W.week_stats(days)
                    menu = "; ".join(f'{d["date"]}: ' + ", ".join(W.DISH[m["key"]]["zh"] for m in d["meals"].values()) for d in days)
                    prompt = (("请用中文" if not es else "Responde en español") +
                              "，以营养师的口吻，向用户解释下面这一周的饮食安排为什么适合他/她，说明关键营养素如何对应用户现阶段的需求，"
                              "给出 3 条执行小建议。300 字以内，不做医疗诊断，不提年龄。"
                              f"用户目标：{pt['goal'] or '均衡健康'}；每日热量目标 {pt['target']:.0f} kcal；蛋白质目标 {pt['protein']:.0f} g；"
                              f"近 7 天记录 {pt['days_logged']} 天" + (f"，平均 {pt['avg_kcal']:.0f} kcal、蛋白质 {pt['avg_protein']:.0f} g" if pt.get('avg_kcal') else "") +
                              f"。本周平均：{week['kcal']:.0f} kcal、蛋白质 {week['protein']:.0f} g、碳水 {week['carbs']:.0f} g、脂肪 {week['fat']:.0f} g、"
                              f"纤维 {week['fiber']:.0f} g、钙 {week['calcium']:.0f} mg、钠 {week['sodium']:.0f} mg。菜单：{menu}")
                    text = ai["ask"](ai["cfg"], prompt)
                    plan_ref.update({"ai_text": text[:3000]})
                    st.rerun()
                except Exception as e:
                    box.empty()
                    print(f"AI plan explanation failed: {type(e).__name__}", flush=True)
                    st.warning(tr("AI 讲解暂时不可用，请稍后再试。", "La explicación con IA no está disponible ahora."))
        st.caption(tr("以上为一般饮食建议，营养数据来自 USDA；有疾病或特殊情况请遵医嘱。",
                      "Sugerencias generales; datos nutricionales del USDA. Ante enfermedades o situaciones especiales, sigue a tu médico."))

    # ---------- days ----------
    labels = [f'{tr(*WEEKDAYS[i])} {dt.date.fromisoformat(d["date"]).strftime("%m/%d")}' + (" ●" if d["date"] == today.isoformat() else "")
              for i, d in enumerate(days)]
    tabs = st.tabs(labels)
    for i, (tab, d) in enumerate(zip(tabs, days)):
        with tab:
            t = d["totals"]
            st.caption(f'{t["kcal"]:.0f} / {pt["target"]:.0f} kcal · {tr("蛋白质","Proteína")} {t["protein"]:.0f} g · '
                       f'{tr("碳水","Carb.")} {t["carbs"]:.0f} g · {tr("脂肪","Grasas")} {t["fat"]:.0f} g · {tr("纤维","Fibra")} {t["fiber"]:.0f} g')
            for meal in W.MEALS:
                m = d["meals"].get(meal)
                if not m:
                    continue
                dish = W.DISH[m["key"]]
                n = m["n"]
                portion = f" ×{m['factor']:g}" if m["factor"] != 1 else ""
                reasons = "；".join(W.reasons_for_meal(m, lang)) if not es else "; ".join(W.reasons_for_meal(m, lang))
                with st.container(border=True, key=f"card_plan_{i}_{meal}"):
                    if m["key"] in photos:
                        st.html(f'<img class="dishphoto" loading="lazy" src="{photos[m["key"]]}" alt="{tr(dish["zh"], dish["es"])}">')
                    rec = P.RECIPES.get(m["key"])
                    mins = tr(f" · 约 {rec['minutes']} 分钟", f" · {rec['minutes']} min") if rec else ""
                    st.html(f'''<div style="display:flex;flex-direction:column;gap:3px">
                      <div style="font-size:.78rem;font-weight:600;color:{T["dark"] if not T.get("night") else T["main"]}">{tr(*MEAL_NAMES[meal])}{mins}{portion}</div>
                      <div style="font-size:1.05rem;font-weight:650;color:var(--ink)">{tr(dish["zh"], dish["es"])}</div>
                      <div class="num" style="font-size:.82rem;color:var(--muted)">{n["kcal"]:.0f} kcal · {tr("蛋白质","Proteína")} {n["protein"]:.0f} g · {tr("碳水","Carb.")} {n["carbs"]:.0f} g · {tr("脂肪","Grasas")} {n["fat"]:.0f} g</div>
                      <div style="font-size:.8rem;color:var(--muted);line-height:1.5">{reasons}</div></div>''')
                    if st.button(tr("看做法", "Ver receta"), key=f"open_{i}_{meal}", use_container_width=True):
                        st.session_state.plan_dish, st.session_state.plan_factor, st.session_state.plan_meal = m["key"], m["factor"], meal
                        st.rerun()
                    b1, b2 = st.columns([1, 1])
                    if b1.button(tr("换一道", "Cambiar"), key=f"swap_{i}_{meal}", use_container_width=True):
                        W.swap(days, i, meal, profile, th_key, prefs)
                        plan_ref.update({"days": days, "ai_text": None,
                                         "dish_keys": sorted({x["key"] for dd in days for x in dd["meals"].values()})})
                        st.rerun()
                    if d["date"] == today.isoformat() and b2.button(tr("记到今天", "Registrar hoy"), key=f"log_{i}_{meal}", use_container_width=True):
                        entries.document().create(dict(N.dish_entry(dish, n), food=tr(dish["zh"], dish["es"]) + portion, date=d["date"], kind=meal, source="plan:" + dish["key"],
                                                       created=dt.datetime.now(dt.timezone.utc).isoformat()))
                        st.toast(tr("已记到今天", "Registrado"))


def dish_detail(key, factor, meal, entries, profile, th_key, tr, lang, today, photos):
    """Full page for one dish: photo, nutrition, why, ingredients for this portion, steps."""
    es = lang == "es"
    T = THEMES[th_key]
    dish = W.DISH.get(key)
    if not dish:
        st.session_state.plan_dish = None
        return
    if st.button(tr("‹ 返回本周计划", "‹ Volver al plan"), key="dish_back"):
        for k in ("plan_dish", "plan_factor", "plan_meal"):
            st.session_state.pop(k, None)
        st.rerun()
    n = {k: v * factor for k, v in dish["n"].items()}
    rec = P.RECIPES.get(key) or {}
    if key in photos:
        st.html(f'<img class="dishphoto" src="{photos[key]}" alt="{tr(dish["zh"], dish["es"])}" style="border-radius:22px">')
    tags = {"highprotein": ("高蛋白", "Alta proteína"), "lowcal": ("低卡", "Liviano"), "soft": ("软烂好消化", "Suave"),
            "lowsalt": ("少盐", "Poca sal"), "veggie": ("素食", "Vegetariano"), "kid": ("孩子也爱吃", "Para niños")}
    chips = "".join(f'<span class="chip on">{tr(*tags[t])}</span>' for t in dish["tags"] if t in tags)
    if rec:
        mins = rec["minutes"]
        chips += f'<span class="chip">{tr(f"约 {mins} 分钟", f"{mins} min")}</span>'
    why = W.reasons_for_meal(dict(key=key, factor=factor, n=n), lang)
    st.html(f'''<div style="display:flex;flex-direction:column;gap:6px;margin:.4rem 0 .6rem">
      <div>{chips}</div>
      <div style="font-size:1.4rem;font-weight:650;color:var(--ink)">{tr(dish["zh"], dish["es"])}</div>
      <div style="font-size:.85rem;color:var(--muted)">{dish["es"] if not es else dish["zh"]}</div></div>
    <div class="hcard" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));text-align:center;padding:12px 6px">
      <div><b class="num" style="font-size:1.1rem">{n["kcal"]:.0f}</b><br><small class="muted">kcal</small></div>
      <div><b class="num" style="font-size:1.1rem">{n["protein"]:.0f} g</b><br><small class="muted">{tr("蛋白质", "Proteína")}</small></div>
      <div><b class="num" style="font-size:1.1rem">{n["carbs"]:.0f} g</b><br><small class="muted">{tr("碳水", "Carb.")}</small></div>
      <div><b class="num" style="font-size:1.1rem">{n["fat"]:.0f} g</b><br><small class="muted">{tr("脂肪", "Grasas")}</small></div></div>
    <div style="background:{T["soft"]};color:{T["dark"] if not T.get("night") else "#E0E7FF"};border-radius:16px;padding:12px 14px;margin:.7rem 0;font-size:.9rem;line-height:1.55">
      <b>{tr("为什么推荐给你：", "Por qué te lo sugerimos: ")}</b>{("；" if not es else "; ").join(why)}</div>''')
    ing = "".join(f'<span class="chip" style="font-size:.85rem;padding:5px 12px">{N.FOODS[k]["es" if es else "zh"]} {g * factor:.0f} g</span>'
                  for k, g in dish["ingredients"].items() if k in N.FOODS)
    st.html(f'<div style="font-weight:650;margin:.2rem 0 .4rem;color:var(--ink)">{tr("配料", "Ingredientes")} <span class="muted" style="font-weight:400;font-size:.8rem">· {tr("按这一份的量", "para esta porción")}</span></div><div>{ing}</div>')
    if rec:
        steps = rec["steps_es" if es else "steps_zh"]
        rows = "".join(f'<div style="display:flex;gap:10px;font-size:.95rem;line-height:1.55;color:var(--ink);margin:6px 0">'
                       f'<span style="width:22px;height:22px;border-radius:50%;background:var(--ink);color:var(--card);font-size:.75rem;font-weight:600;flex:none;display:flex;align-items:center;justify-content:center;margin-top:2px">{j}</span>{x}</div>'
                       for j, x in enumerate(steps, 1))
        st.html(f'<div style="font-weight:650;margin:.8rem 0 .3rem;color:var(--ink)">{tr("做法", "Preparación")}</div>{rows}'
                f'<div style="font-size:.85rem;color:var(--muted);margin-top:6px">{rec["tip_es" if es else "tip_zh"]}</div>')
    meal = meal or "lunch"
    if st.button(tr("记到今天", "Registrar hoy"), key="dish_log", type="primary", use_container_width=True):
        portion = f" ×{factor:g}" if factor != 1 else ""
        entries.document().create(dict(N.dish_entry(dish, n), food=tr(dish["zh"], dish["es"]) + portion, date=today.isoformat(), kind=meal,
                                       source="plan:" + key, created=dt.datetime.now(dt.timezone.utc).isoformat()))
        st.toast(tr("已记到今天", "Registrado"))
