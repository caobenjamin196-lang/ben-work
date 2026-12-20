"""Weekly meal plan page: profile portrait, preferences, 7-day plan with reasons, optional AI explanation."""
import datetime as dt

import streamlit as st

import dish_photos as P
import loader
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


def render(root, entries, profile, th_key, tr, lang, today, ai, photos=None):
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

    st.html(f'''<div class="pagehead"><img src="app/static/icons/{th_key}_lunch.png" alt="">
      <div><div class="pt">{tr("本周饮食推荐", "Plan de la semana")}</div>
      <div class="ps">{start.strftime("%m/%d")} – {(start + dt.timedelta(days=6)).strftime("%m/%d")} · {tr(T["zh"], T["es"])}</div></div></div>''')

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
    with st.expander(tr("🍴 口味和忌口", "🍴 Gustos y restricciones")):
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
    if c1.button(tr("🔄 换一套方案", "🔄 Otro plan"), use_container_width=True):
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
            if c2.button(tr("🤖 AI 详细讲解", "🤖 Explicación con IA"), use_container_width=True, disabled=ai["left"] <= 0):
                box = st.empty()
                with box:
                    st.html(loader.html(th_key, [tr("读取你的画像", "Leyendo tu perfil"), tr("分析本周搭配", "Analizando el plan"),
                                                 tr("对照你的需求", "Comparando con tus necesidades"), tr("写讲解", "Escribiendo")]))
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
                    print(f"AI plan explanation failed: {type(e).__name__}: {str(e)[:120]}", flush=True)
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
                    st.html(f'''<div class="mealrow"><img src="app/static/icons/{th_key}_{meal}.png" alt="">
                      <div><div class="mn">{tr(*MEAL_NAMES[meal])} · {tr(dish["zh"], dish["es"])}{portion}</div>
                      <div class="mv">{n["kcal"]:.0f} kcal · {tr("蛋白质","Proteína")} {n["protein"]:.0f} g · {tr("碳水","Carb.")} {n["carbs"]:.0f} g · {tr("脂肪","Grasas")} {n["fat"]:.0f} g</div>
                      <div class="mr">{reasons}</div></div></div>''')
                    rec = P.RECIPES.get(m["key"])
                    if rec:
                        with st.expander(tr(f"📖 做法 · 约 {rec['minutes']} 分钟", f"📖 Receta · {rec['minutes']} min")):
                            f = m["factor"]
                            ing = "、" if not es else ", "
                            st.markdown("**" + tr("配料（按这份的量）", "Ingredientes (para esta porción)") + "**  \n" + ing.join(
                                f'{N.FOODS[k]["es" if es else "zh"]} {g * f:.0f} g' for k, g in dish["ingredients"].items() if k in N.FOODS))
                            steps = rec["steps_es" if es else "steps_zh"]
                            st.markdown("\n".join(f"{j}. {x}" for j, x in enumerate(steps, 1)))
                            st.caption("💡 " + rec["tip_es" if es else "tip_zh"])
                    b1, b2 = st.columns([1, 1])
                    if b1.button(tr("换一道", "Cambiar"), key=f"swap_{i}_{meal}", use_container_width=True):
                        W.swap(days, i, meal, profile, th_key, prefs)
                        plan_ref.update({"days": days, "ai_text": None,
                                         "dish_keys": sorted({x["key"] for dd in days for x in dd["meals"].values()})})
                        st.rerun()
                    if d["date"] == today.isoformat() and b2.button(tr("记到今天", "Registrar hoy"), key=f"log_{i}_{meal}", use_container_width=True):
                        entries.document().create(dict(food=tr(dish["zh"], dish["es"]) + portion, calories=n["kcal"], protein=n["protein"],
                                                       carbs=n["carbs"], fat=n["fat"], date=d["date"], kind=meal, source="plan:" + dish["key"],
                                                       created=dt.datetime.now(dt.timezone.utc).isoformat()))
                        st.toast(tr("已记到今天", "Registrado"))
