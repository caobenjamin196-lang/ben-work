"""Weekly meal plan page: profile portrait, preferences, 7-day plan with reasons, optional AI explanation."""
import datetime as dt

from html import escape
import streamlit as st
import ahead
import companions
import reliability
import budgets

import dish_photos as P
import loader
import stage
import ui
import nutrition as N
import weekly as W
from core import summary
from themes import THEMES

WEEKDAYS = (("周一", "Lun"), ("周二", "Mar"), ("周三", "Mié"), ("周四", "Jue"), ("周五", "Vie"), ("周六", "Sáb"), ("周日", "Dom"))
MEAL_NAMES = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación")}
EXCLUDE = {"beef": ("牛肉", "Carne vacuna"), "pork": ("猪肉", "Cerdo"), "lamb": ("羊肉", "Cordero"), "poultry": ("禽肉", "Aves"), "seafood": ("海鲜鱼类", "Pescados y mariscos"),
           "dairy": ("奶制品", "Lácteos"), "egg": ("鸡蛋", "Huevo"), "nuts": ("坚果花生", "Frutos secos"), "vegetarian": ("素食（不吃肉和海鲜）", "Vegetariano")}
CUISINE = {"auto": ("按所在地自动", "Según dónde vivo"), "cn": ("偏中餐", "Más comida china"), "uy": ("偏乌拉圭菜", "Más comida uruguaya"), "mix": ("都可以", "Me da igual")}


def _recent(entries, today):
    """Last 7 days: per-day totals, plus the plan dishes that were eaten (by source or by name)."""
    lo = (today - dt.timedelta(days=7)).isoformat()
    hi = (today - dt.timedelta(days=1)).isoformat()
    rows = [d.to_dict() for d in ahead.rows(*reliability.between(entries, lo, today.isoformat()))]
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


NO_PREFS = {"cuisine": "auto", "exclude": []}


def plan_doc(days, seed, prefs, theme, target):
    for day in days:
        W.recount(day)
    return dict(days=days, seed=seed, prefs=prefs, theme=theme, target=target,
                ai_text=None, dish_keys=sorted({m["key"] for d in days for m in d["meals"].values()}))


def this_week(root, entries, profile, th_key, today, rows_all=None):
    """This week's plan for pages that only want to show it (home). Makes or refreshes it like the plan page would.
    None when it cannot be had right now: the caller then falls back to a plain suggestion."""
    from google.cloud import firestore
    from google.api_core.exceptions import AlreadyExists, FailedPrecondition
    start = W.week_start(today)
    now = today.isoformat()
    ref = root.collection("plans").document(start.isoformat())
    prefs = profile.get("plan_prefs", NO_PREFS)
    snap = ahead.get(ref)
    saved = snap.to_dict() or {}
    target = float(profile.get("target", 1800))
    if not W.is_stale(saved, prefs, th_key, target, now, {(now, r["kind"]) for r in rows_all or () if r["date"] == now}):
        return saved["days"]
    recent, eaten = _recent(entries, today)
    rows = [doc.to_dict() for doc in ahead.rows(*reliability.between(entries, start.isoformat(), (start + dt.timedelta(days=6)).isoformat()))]
    occupied = {(r["date"], r["kind"]) for r in rows if not r.get("removed") and r["kind"] in W.MEALS}
    seed = saved.get("seed", 0)
    fresh = W.build(profile, th_key, start, prefs, seed=seed, recent_days=recent, eaten=eaten)
    days = W.merge_days(saved.get("days", []), fresh, [d["date"] for d in fresh if d["date"] >= now], occupied, prefs)
    data = plan_doc(days, seed, prefs, th_key, target)
    try:
        if snap.exists:
            ref.update(data, option=firestore.LastUpdateOption(snap.update_time))
        else:
            ref.create(data)
    except (AlreadyExists, FailedPrecondition):
        return None                 # changed on another device just now
    return days


def prefs_form(root, prefs, tr):
    """Cuisine and restrictions. Used here and in the profile. True once saved."""
    with st.form("plan_prefs"):
        cuisine = st.radio(tr("口味", "Cocina"), list(CUISINE), format_func={k: tr(*v) for k,v in CUISINE.items()}.get, horizontal=True,
                           index=list(CUISINE).index(prefs.get("cuisine", "auto")))
        exclude = exclude_picker(tr, prefs.get("exclude", []))
        st.caption(tr("新忌口会替换计划里冲突的菜，已记录的不变。", "Las restricciones nuevas cambian los platos incompatibles del plan. Lo registrado no se toca."))
        if st.form_submit_button(tr("保存并重新安排", "Guardar y rehacer el plan"), type="primary", width="stretch"):
            root.update({"plan_prefs": {"cuisine": cuisine, "exclude": exclude}})
            return True
    return False


def exclude_picker(tr, current=(), **kw):
    chosen = st.multiselect(tr("不吃的（可多选）", "No como (varias opciones)"), list(EXCLUDE), default=[x for x in current if x in EXCLUDE],
                            format_func={k: tr(*v) for k,v in EXCLUDE.items()}.get, placeholder=tr("没有就不用选", "Dejalo vacío si comés de todo"), **kw)
    st.caption(tr("推荐和计划都会避开。按主要食材筛选，查不到酱料和加工食品里的微量成分，过敏的人请再看配料表。",
                  "Se evitan en sugerencias y plan. El filtro usa los ingredientes principales, no trazas en salsas o procesados. Si tenés alergia, revisá la etiqueta."))
    return chosen


def _hour(profile):
    import qa_local
    return qa_local.clock(profile.get("timezone") or "Asia/Shanghai").hour


def meal_order(hour, logged_by):
    """Meals still open, the coming one first; earlier meals nobody logged go last (they can still be filled in)."""
    start = 0 if hour < 10 else 1 if hour < 15 else 2 if hour < 21 else 3
    open_meals = [m for m in W.MEALS if not logged_by.get(m)]
    return [m for m in open_meals if W.MEALS.index(m) >= start] + [m for m in open_meals if W.MEALS.index(m) < start]


def record_once(ref, item, today):
    from google.cloud import firestore
    from google.api_core.exceptions import AlreadyExists
    if item["date"] != today:
        raise ValueError("only today can be recorded")
    snapshot = ref.get()
    if not snapshot.exists:
        return ref.create(item)
    elif snapshot.to_dict().get("removed"):
        return ref.update(dict(item, removed=False), option=firestore.LastUpdateOption(snapshot.update_time))
    else:
        raise AlreadyExists("already logged")


def servings(tr, f):
    return tr(f"{f:g} 份", f"{f:g} porciones" if f != 1 else "1 porción")


def restore_edit(before, current, occupied):
    for prior, day in zip(before, current):
        for meal, m in day["meals"].items():
            if (day["date"], meal) in occupied:
                prior["meals"][meal] = m
    return before


def distinct_scopes(days, i, now, occupied):
    available = [d["date"] for d in days if d["date"] >= now and any(
        not (m.get("locked") or m.get("skip") or (d["date"], k) in occupied)
        for k,m in d["meals"].items())]
    selected = days[i]["date"]
    scopes = {}
    for idx, scope in [(0,[x for x in available if x==selected]),
                       (2,available),(1,[x for x in available if x>=selected])]:
        if scope and scope not in scopes.values():
            scopes[idx] = scope
    return scopes


def render(root, entries, profile, th_key, tr, lang, today, ai, photos=None, admin=False):
    """ai: dict(cfg, ask, left, spend) or None."""
    T = THEMES[th_key]
    es = lang == "es"
    photos = photos or {}
    from copy import deepcopy
    from google.cloud import firestore
    from google.api_core.exceptions import AlreadyExists, FailedPrecondition

    ss = st.session_state
    def conflict():
        st.warning(tr("计划已更新，请刷新后重试。","El plan cambió. Actualizá la página."))
        st.stop()

    if ss.get("plan_dish"):
        return dish_detail(ss.plan_dish, ss.get("plan_factor", 1.0), ss.get("plan_meal"),
                           entries, profile, th_key, tr, lang, today, photos)
    if st.button(tr("返回灵感","Volver a la idea"), key="plan_back"):
        ui.go("idea")
    offset = ss.get("week_offset", 0)
    start = W.week_start(today) + dt.timedelta(weeks=offset)
    end = start + dt.timedelta(days=6)
    now = today.isoformat()
    plan_ref = root.collection("plans").document(start.isoformat())
    prefs = profile.get("plan_prefs", NO_PREFS)
    recent, eaten = _recent(entries, today)
    pt = W.portrait(profile, th_key, recent)
    snap = ahead.get(plan_ref)
    saved = snap.to_dict() or {}
    docs = ahead.rows(*reliability.between(entries, start.isoformat(), end.isoformat()))
    rows = [doc.to_dict() for doc in docs]
    all_rows = [r for r in rows if not r.get("removed")]
    rows = [r for r in all_rows if r["kind"] in W.MEALS]
    occupied = {(r["date"], r["kind"]) for r in rows}
    actual = summary(rows, start.isoformat(), end.isoformat())
    old = deepcopy(saved.get("days", []))
    seed = saved.get("seed", 0)
    def persist(days, undo=True):
        data = plan_doc(days, seed, prefs, th_key, pt["target"])
        try:
            if snap.exists:
                result = plan_ref.update(data, option=firestore.LastUpdateOption(snap.update_time))
            else:
                result = plan_ref.create(data)
        except (AlreadyExists, FailedPrecondition):
            conflict()
        ss.plan_undo = (start, result.update_time, old) if undo else None
        st.rerun()

    def rebuild(dates):
        fresh = W.build(profile, th_key, start, prefs, seed=seed, recent_days=recent, eaten=eaten)
        return W.merge_days(old, fresh, dates, occupied, prefs)

    title = [tr("本周计划","Esta semana"), tr("下周计划","Próxima semana"), tr("上周计划","Semana anterior")][offset]
    heading = st.empty()
    def draw_heading(note=""):
        heading.html(ui.head(title, f"{start:%m/%d} – {end:%m/%d}"+note, companions.image(companions.chosen(th_key,profile),admin,tr,76,"wave")))
    draw_heading()
    saved_now = ui.take_saved(now)
    if saved_now:
        ui.saved_card(saved_now, companions.pose(companions.chosen(th_key,profile),admin,"eat"), tr)
    with st.container(horizontal=True, key="weekjump"):
        for k, name in [(-1,tr("上周","Anterior")), (0,tr("今天","Hoy")), (1,tr("下周","Próxima"))]:
            if st.button(name, key=f"week{k}", disabled=k==offset and (k!=0 or ss.get("plan_date",now)==now), type="primary" if offset==k else "secondary"):
                ss.week_offset = k
                ss.pop("plan_date", None)
                ss.week_switch = ss.get("week_switch",0)+1
                st.rerun()
    if offset < 0 and not old:
        st.info(tr("上周没有保存计划。","No hay plan para la semana anterior."))
        return
    dates = [(start+dt.timedelta(days=j)).isoformat() for j in range(7)]
    if offset >= 0 and W.is_stale(saved, prefs, th_key, pt["target"], now, occupied):
        persist(rebuild([x for x in dates if x >= now]), False)
    days = saved["days"]
    completed = [sum((d["date"], k) in occupied for k in d["meals"]) for d in days]
    count = sum(len(d["meals"]) for d in days)
    draw_heading(" · "+tr("已记录","Registradas")+f" {sum(completed)}/{count}")
    labels = {j: tr(*WEEKDAYS[j])+"\n"+str(int(x[-2:]))+("✓" if completed[j] and completed[j]==len(days[j]["meals"]) else "·" if completed[j] else "") for j,x in enumerate(dates)}
    default = dates.index(ss.plan_date) if ss.get("plan_date") in dates else (today.weekday() if offset==0 else 0)
    with st.container(key="weekstrip"):
        picked = st.segmented_control("day", range(7), format_func=labels.get, default=default,
                                      key="pick_"+dates[0]+str(ss.get("week_switch",0)), label_visibility="collapsed")
    i = default if picked is None else picked
    d = days[i]
    date = ss.plan_date = d["date"]
    t = d["totals"]
    budget = budgets.total(profile,date,all_rows)
    a = actual.get(date, {})
    eaten_kcal = a.get("calories",0)
    # goals are the same numbers as on the home page; what the plan adds up to is a separate line
    st.html(f'''<div class="daysum"><div class="r"><span>{tr("已吃","Consumido")} <b class="num">{eaten_kcal:,.0f}</b> / {budget:,.0f} kcal</span>
      <span>{tr("蛋白质","Proteína")} <b class="num">{a.get("protein",0):.0f}</b> / {pt["protein"]:.0f} g</span></div>
      <div class="m"><i style="width:{min(100,100*eaten_kcal/max(1,budget)):.0f}%"></i></div>
      <div class="p num">{tr("这天的计划共","El plan suma")} {t["kcal"]:,.0f} kcal · {tr("蛋白质","proteína")} {t["protein"]:.0f} g</div></div>''')
    undo = ss.get("plan_undo")
    if undo and undo[:2] == (start, snap.update_time):
        if st.button(tr("撤销上次计划调整","Deshacer último cambio"),key="planundo",type="tertiary"):
            persist(restore_edit(undo[2],old,occupied),False)
    fav = profile.get("favorite_dishes", [])
    if not d["meals"] and date not in actual:
        st.info(tr("暂无匹配餐食，请检查忌口。","Sin opciones. Revisá tus preferencias."))
    logged_by = {meal: [r for r in rows if r["date"] == date and r["kind"] == meal] for meal in W.MEALS}
    order = meal_order(_hour(profile) if date == now else 0, logged_by)
    for place, meal in enumerate(order):
        slot = f"{date}_{meal}"
        m = d["meals"].get(meal)
        if not m or m["key"] not in W.DISH:
            continue
        dish = W.DISH[m["key"]]
        n = m["n"]
        portion = " · "+servings(tr, m["factor"]) if m["factor"] != 1 else ""
        reasons = "；".join(W.reasons_for_meal(m, lang)) if not es else "; ".join(W.reasons_for_meal(m, lang))
        with st.container(border=True, key=f"card_plan_{i}_{meal}"):
            if m["key"] in photos:
                st.html(f'<img class="dishphoto" loading="lazy" src="{photos[m["key"]]}" alt="{tr(dish["zh"], dish["es"])}">')
            rec = P.RECIPES.get(m["key"])
            mins = tr(f" · 约 {rec['minutes']} 分钟", f" · {rec['minutes']} min") if rec else ""
            st.html(f'''<div style="display:flex;flex-direction:column;gap:3px">
              <div style="font-size:.78rem;font-weight:600;color:{T["dark"]}">{f'<span class="nexttag">{tr("下一餐","Próxima")}</span>' if place == 0 and date == now else ""}{tr(*MEAL_NAMES[meal])}{mins}{portion}</div>
              <div style="font-size:1.05rem;font-weight:650;color:var(--ink)">{tr(dish["zh"], dish["es"])}</div>
              <div class="num" style="font-size:.82rem;color:var(--muted)">{n["kcal"]:.0f} kcal · {tr("蛋白质","Proteína")} {n["protein"]:.0f} g · {tr("碳水","Carb.")} {n["carbs"]:.0f} g · {tr("脂肪","Grasas")} {n["fat"]:.0f} g</div>
              <div style="font-size:.8rem;color:var(--muted);line-height:1.5">{reasons}</div></div>''')
            key = m["key"]
            ident = f"{slot}_{key}_{m['factor']}"
            locked = m.get("locked",False)
            editable = date>=now and not m.get("skip")
            log = partial = False
            ratio = 1.
            if date==now and editable:
                log = st.button(tr("按计划吃完","Comí lo planeado"),key="log_"+ident,type="primary",width="stretch")
            with st.container(key="planacts_"+slot, horizontal=True):
                if st.button(tr("做法","Receta"), key="open_"+slot):
                    ss.plan_dish, ss.plan_factor, ss.plan_meal = key, m["factor"], meal
                    st.rerun()
                if editable and not locked and st.button(tr("换菜","Cambiar"),key="swap_"+ident):
                    ss.swap_slot = None if ss.get("swap_slot")==ident else ident
                    st.rerun()
                with st.popover(tr("更多","Más")):
                    if st.button(tr("取消收藏","Quitar favorito") if key in fav else tr("收藏","Favorito"), key=("unfav_" if key in fav else "fav_")+slot, width="stretch"):
                        change = firestore.ArrayRemove if key in fav else firestore.ArrayUnion
                        root.update({"favorite_dishes":change([key])})
                        st.rerun()
                    if editable:
                        if st.button(tr("解锁这道菜","Desbloquear plato") if locked else tr("锁定这道菜","Fijar plato"), key="lock_"+slot, width="stretch",
                                     help=tr("锁定后重新安排计划时不会被换掉","No cambia al reorganizar el plan")):
                            m["locked"] = not locked
                            persist(days)
                        if not locked:
                            f = st.number_input(tr("计划份数","Porciones"),0.1,5.,float(m["factor"]),0.1,key="portion_"+ident)
                            preview = W.portion(key,f)
                            st.caption(f'{preview["n"]["kcal"]:.0f} kcal · {tr("当日合计","Total diario")} {t["kcal"]-n["kcal"]+preview["n"]["kcal"]:.0f} kcal')
                            if st.button(tr("应用份数","Aplicar porciones"),key="apply_"+ident,disabled=abs(f-m["factor"])<1e-6,width="stretch"):
                                d["meals"][meal] = preview
                                persist(days)
                    if date==now and editable:
                        st.markdown(tr("**实际吃得不同**","**Comí algo distinto**"))
                        ratio = st.number_input(tr("吃了计划的 %","% consumido"),1,300,50,5,key="pct_"+ident)/100
                        partial = st.button(tr("按比例记录","Guardar porcentaje"),key="partial_"+ident,width="stretch")
                        if st.button(tr("吃了其他食物","Comí otra cosa"),key="other_"+slot,width="stretch"):
                            ui.go("rec",daysel=now,far_day=None,rec_kind=meal)
                        if st.button(tr("跳过本餐","Omitir"),key="skip_"+slot,width="stretch"):
                            m["skip"] = True
                            persist(days)
            if date < now:
                continue
            if m.get("skip"):
                if st.button(tr("已跳过 · 恢复","Omitida · Restaurar"),key="resume_"+slot):
                    m.pop("skip")
                    persist(days)
                continue
            if not locked and ss.get("swap_slot")==ident:
                sorts = dict(score=tr("推荐","Sugerencias"),protein=tr("高蛋白","Proteína"),light=tr("低热量","Menos kcal"),favorite=tr("收藏优先","Favoritos"))
                order = st.radio(tr("优先选择","Orden"),list(sorts),format_func=sorts.get,horizontal=True,key="order_"+slot)
                options = W.candidates(days,i,meal,profile,th_key,prefs,order,fav)
                if not options:
                    st.info(tr("没有符合忌口的其他菜品。","No hay otras opciones compatibles."))
                for alt in options:
                    k = alt["key"]
                    v = alt["n"]
                    label = tr(W.DISH[k]["zh"],W.DISH[k]["es"]) + (tr("（已收藏）"," (favorito)") if k in fav else "")
                    if st.button(f'{label} · {v["kcal"]:.0f} kcal ({v["kcal"]-n["kcal"]:+.0f}) · {tr("蛋白质","Proteína")} {v["protein"]:.0f} g',key="alt_"+ident+k,width="stretch"):
                        d["meals"][meal] = alt
                        ss.pop("swap_slot",None)
                        persist(days)
            if date==now:
                if log or partial:
                    f = round(m["factor"]*(1 if log else ratio),4)
                    item = dict(N.dish_entry(dish,W._scaled(dish,f)),food=tr(dish["zh"],dish["es"])+f" ×{f:g}",
                                date=date,kind=meal,source="plan:"+key,created=dt.datetime.now(dt.timezone.utc).isoformat())
                    try:
                        result = record_once(entries.document("plan_"+slot),item,now)
                        ss.last_logged = (slot, result.update_time)
                        ss.just_saved = {k:item[k] for k in ("food","kind","date","calories")}
                    except (AlreadyExists, FailedPrecondition):
                        conflict()
                    st.rerun()

    done = [meal for meal in W.MEALS if logged_by[meal]]
    if done:
        with st.container(border=True, key=f"card_plan_{i}_done"):
            st.markdown(tr("**已记录**","**Registrado**"))
            for meal in done:
                slot, logged = f"{date}_{meal}", logged_by[meal]
                totals = summary(logged, date, date)[date]
                with st.container(horizontal=True, key="donerow_"+slot, vertical_alignment="center"):
                    st.html(f'''<div class="donerow"><div class="t">{ui.icon("check")}</div><div class="f">{tr(*MEAL_NAMES[meal])}
                      <b>{escape(" + ".join(row["food"] for row in logged))}</b>
                      {totals["calories"]:.0f} kcal · {tr("蛋白质","Proteína")} {totals["protein"]:.0f} g</div></div>''')
                    if date==now and st.button(tr("修改","Editar"),key="edit_"+slot,type="tertiary"):
                        ui.go("rec", daysel=now, far_day=None, rec_kind=meal)
                last = ss.get("last_logged")
                if date==now and last and last[0]==slot and st.button(tr("撤销打卡","Deshacer registro"),key="unlog_"+slot,type="tertiary"):
                    try:
                        entries.document("plan_"+slot).update({"removed":True},option=firestore.LastUpdateOption(last[1]))
                    except FailedPrecondition:
                        ss.pop("last_logged",None)
                        conflict()
                    ss.pop("last_logged",None)
                    st.rerun()

    with st.expander(tr("我的收藏","Favoritos")):
        if not fav:
            st.caption(tr("在餐卡的「更多」里可以收藏菜谱。","Guardá recetas desde Más en cada plato."))
        for key in dict.fromkeys(fav):
            if key not in W.DISH:
                continue
            dish = W.DISH[key]
            with st.container(horizontal=True):
                if W._allowed(dish,prefs.get("exclude",[])):
                    if st.button(tr(dish["zh"],dish["es"]),key="recipe_"+key):
                        ss.plan_dish, ss.plan_factor, ss.plan_meal = key, 1., None
                        st.rerun()
                else:
                    st.caption(tr("与忌口冲突 · ","Restricción · ")+tr(dish["zh"],dish["es"]))
                if st.button(tr("移除","Quitar"),key="remove_"+key):
                    root.update({"favorite_dishes":firestore.ArrayRemove([key])})
                    st.rerun()
    if offset >= 0:
        with st.expander(tr("重新安排计划","Reorganizar plan")):
            st.caption(tr("保留过去、已记录、锁定及跳过的餐食。","Se conservan las comidas pasadas, registradas, fijadas y omitidas."))
            scopes = distinct_scopes(days,i,now,occupied)
            labels = [tr("仅选中日","Solo este día"),tr("从选中日开始","Desde este día"),tr("本周剩余" if offset==0 else "整周","Días restantes" if offset==0 else "Semana completa")]
            if not scopes:
                st.caption(tr("没有可重排的餐次。","No hay comidas disponibles para reorganizar."))
            for idx,scope in sorted(scopes.items()):
                if st.button(labels[idx]+f" · {len(scope)} "+tr("天","días"),key=f"redo{idx}"):
                    seed += 1
                    persist(rebuild(scope))
        # ---------- preferences ----------
        with st.expander(tr("口味和忌口", "Gustos y restricciones")):
            if prefs_form(root, prefs, tr):
                st.rerun()
    with st.expander(tr("饮食画像与安排原因","Perfil y motivos del plan")):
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

        # ---------- why ----------
        with st.container(border=True, key="card_why"):
            st.markdown(tr("**为什么这样安排**", "**Por qué este plan**"))
            for line in W.explain_week(days, pt, lang, eaten):
                st.markdown("• " + line)
            if saved.get("ai_text"):
                st.markdown(tr("**AI 详细讲解**", "**Explicación de la IA**"))
                st.markdown(saved["ai_text"])
            elif ai and ai["cfg"].get("text"):
                if st.button(tr("AI 详细讲解", "Explicación con IA"), width="stretch", disabled=ai["left"] <= 0):
                    stage.busy(loader.html(th_key, [tr("读取你的画像", "Leyendo tu perfil"), tr("分析本周搭配", "Analizando el plan"),
                                                    tr("对照你的需求", "Comparando con tus necesidades"), tr("写讲解", "Escribiendo")], admin=admin, profile=profile, lang=lang))
                    try:
                        week = W.week_stats(days)
                        menu = "; ".join(f'{d["date"]}: ' + ", ".join(W.DISH[m["key"]]["zh"] for m in d["meals"].values()) for d in days)
                        prompt = (("请用中文" if not es else "Responde en español") +
                                  "，以营养师的口吻，向用户解释下面这一周的饮食安排为什么适合他/她，说明关键营养素如何对应用户现阶段的需求，"
                                  "给出 3 条执行小建议。300 字以内，不做医疗诊断，不提年龄。"
                                  f"用户目标：{pt['goal'] or '均衡健康'}；每日热量目标 {pt['target']:.0f} kcal；蛋白质目标 {pt['protein']:.0f} g；"
                                  f"近 7 天记录 {pt['days_logged']} 天" + (f"，平均 {pt['avg_kcal']:.0f} kcal、蛋白质 {pt['avg_protein']:.0f} g" if pt.get('avg_kcal') else "") +
                                  f"。本周平均：{week['kcal']:.0f} kcal、蛋白质 {week['protein']:.0f} g、碳水 {week['carbs']:.0f} g、脂肪 {week['fat']:.0f} g、"
                                  f"纤维 {week['fiber']:.0f} g、钙 {week['calcium']:.0f} mg、钠 {week['sodium']:.0f} mg。菜单：{menu}")
                        with ai["spend"](reliability.fingerprint("plan",prompt)):
                            text = ai["ask"](ai["cfg"], prompt)
                            if not text.strip():
                                raise ValueError("empty")
                        plan_ref.update({"ai_text": text[:3000]}, option=firestore.LastUpdateOption(snap.update_time))
                        st.rerun()
                    except Exception as e:
                        stage.idle()
                        print(f"AI plan explanation failed: {type(e).__name__}", flush=True)
                        st.warning(tr("AI 讲解暂时不可用，请稍后再试。", "La explicación con IA no está disponible ahora."))
            st.caption(tr("以上为一般饮食建议，营养数据来自 USDA；有疾病或特殊情况请遵医嘱。",
                          "Sugerencias generales; datos nutricionales del USDA. Ante enfermedades o situaciones especiales, sigue a tu médico."))



def dish_detail(key, factor, meal, entries, profile, th_key, tr, lang, today, photos, actions=None, note=""):
    """Full page for one dish: photo, nutrition, why, ingredients for this portion, steps.
    actions: draws the buttons under the numbers. The page that passes it has its own way back."""
    es = lang == "es"
    T = THEMES[th_key]
    dish = W.DISH.get(key)
    if not dish:
        st.session_state.plan_dish = None
        return
    if not actions and st.button(tr("返回本周计划", "Volver al plan"), key="dish_back"):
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
      <div><b class="num" style="font-size:1.1rem">{n["fat"]:.0f} g</b><br><small class="muted">{tr("脂肪", "Grasas")}</small></div></div>'''
            + (f'<div style="font-size:.85rem;color:var(--muted);margin-top:.5rem">{note}</div>' if note else ""))
    if actions:
        actions()
    st.html(f'''<div style="background:{T["soft"]};color:{T["dark"] if not T.get("night") else "#E0E7FF"};border-radius:16px;padding:12px 14px;margin:.7rem 0;font-size:.9rem;line-height:1.55">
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
