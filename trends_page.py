"""Trends: weight curve and entry, last 7 days of energy and protein, AI review."""
import datetime as dt
import json

import streamlit as st
import companions

import loader
import ui
from core import ask, summary


FOCUS = {
    "light": ("weight", "calories", "burned"),
    "power": ("protein", "carbs", "calories"),
    "balance": ("plate", "variety", "protein"),
    "nourish": ("water", "checks", "protein"),
    "dog": ("calories", "protein", "weight"),
}
LABEL = {
    "weight": ("体重", "Peso", "kg"), "calories": ("摄入热量", "Energía", "kcal"),
    "burned": ("运动消耗", "Ejercicio", "kcal"), "protein": ("蛋白质", "Proteína", "g"),
    "carbs": ("碳水", "Carbohidratos", "g"), "fat": ("脂肪", "Grasas", "g"),
    "plate": ("餐盘覆盖", "Grupos", "/5"), "variety": ("食材种类", "Variedad", ""),
    "water": ("饮水", "Agua", ""), "checks": ("每日打卡", "Hábitos", "/4"),
}


def daily(rows, weights, checks, protein_goal):
    from core import MEALS
    from nutrition import PLATE
    result = {}
    for r in rows:
        if r.get("removed"):
            continue
        d = result.setdefault(r["date"], {})
        if r["kind"] == "exercise":
            d["burned"] = d.get("burned", 0) + r.get("burned", 0)
        elif r["kind"] in MEALS:
            for field in ("calories","protein","carbs","fat"):
                d[field] = d.get(field,0) + r.get(field,0)
            d.setdefault("groups",set()).update(r.get("groups",[]))
            d.setdefault("keys",set()).update(r.get("keys",[]))
    for day, kg in weights.items():
        result.setdefault(day,{})["weight"] = kg
    for day in set(result) | set(checks):
        d = result.setdefault(day,{})
        groups = d.get("groups",set()) & set(PLATE)
        keys = d.get("keys",set())
        if groups:
            d["plate"] = len(groups)
        if keys:
            d["variety"] = len(keys)
        check = checks.get(day,{})
        if "water" in check:
            d["water"] = check["water"]
        if check or "protein" in d:
            items = check.get("items",[])
            flags = [d.get("protein",0)>=.8*(protein_goal or 1),
                     "dairy" in items or "dairy" in groups or any(k.startswith("tofu") or k=="soy_milk" for k in keys),
                     "veg" in items or {"veg","fruit"}<=groups, d.get("water",0)>=8]
            d["checks"] = sum(flags)
            d["flags"] = flags
    return result


def dashboard(ctx, pts):
    import altair as alt
    from home_page import PLATE_LABEL
    from nutrition import FOODS
    from plan_page import MEAL_NAMES
    tr, today, theme = ctx["tr"], ctx["today"], ctx["th_key"]
    primary = FOCUS.get(theme,FOCUS["dog"])
    choices = list(dict.fromkeys((*primary,"calories","protein","carbs","fat","weight","burned","plate","variety")))
    period = st.segmented_control(tr("统计周期","Período"),[7,14,30],default=7,
                                  format_func=lambda n:tr(f"近 {n} 天",f"{n} días"),key="trend_period") or 7
    dates = [(today-dt.timedelta(days=i)).isoformat() for i in reversed(range(period))]
    rows = [r for r in ctx["rows_all"].values() if r["date"] in dates and not r.get("removed")]
    checks = {}
    if theme=="nourish":
        col = ctx["root"].collection("checks")
        checks = {doc.id:doc.to_dict() for doc in col.order_by("__name__").start_at(
            [col.document(dates[0])]).end_at([col.document(dates[-1])]).stream()}
    pgoal = (ctx["profile"].get("macros") or {}).get("protein",80)
    data = daily(rows,pts,checks,pgoal)
    def name(k):
        return tr(*LABEL[k][:2])
    def fmt(k,v):
        if v is None:
            return "—"
        unit = tr("杯","vasos") if k=="water" else LABEL[k][2]
        return (f"{v:.1f}" if k in ("weight","protein","fat","carbs") else f"{v:.0f}")+" "+unit

    def series(k):
        return [(x,data[x][k]) for x in dates if k in data.get(x,{})]

    state = "track_"+theme
    active = st.session_state.get(state,primary[0])
    st.caption(tr("点指标切换图表 · 卡片显示最近一次记录","Tocá un indicador · Último registro"))
    cols = st.columns(3)
    for col,k in zip(cols,primary):
        values = series(k)
        date,v = values[-1] if values else (None,None)
        stamp = date[5:].replace("-","/") if date else tr("未记录","Sin datos")
        if col.button(f"{name(k)}  \n**{fmt(k,v)}**  \n{stamp}",type="primary" if k==active else "secondary",
                      key="trend_"+theme+k,use_container_width=True):
            st.session_state[state] = k
            st.rerun()
    extra = [k for k in choices if k not in primary]
    with st.popover(tr("更多指标","Más indicadores")):
        for k in extra:
            if st.button(name(k),key="extra_"+k):
                st.session_state[state] = k
                st.rerun()

    values = series(active)
    with st.container(border=True,key="card_trend"):
        st.markdown("**"+name(active)+"** · "+tr(f"记录 {len(values)}/{period} 天",f"{len(values)}/{period} días registrados"))
        if active in ("plate","variety"):
            st.caption(tr("仅统计识别到的食材，未分类的手填记录不计入。","Solo incluye ingredientes identificados."))
        if not values:
            st.info(tr("这段时间还没有该指标的记录。可换指标或扩大时间范围。","Sin datos. Probá otro indicador o período."))
            return
        mean = sum(v for _,v in values)/len(values)
        delta = values[-1][1]-values[0][1]
        caption = tr("记录日均值 ","Promedio registrado ")+f"{mean:.1f} "+(tr("杯","vasos") if active=="water" else LABEL[active][2])
        if len(values)>1:
            caption += tr("　·　首末变化 "," · Cambio ")+("+" if delta>0 else "")+fmt(active,delta)
        st.caption(caption)
        records = [{"day":x,"value":data.get(x,{}).get(active)} for x in dates]
        selection = alt.selection_point(name="picked", fields=["day"],toggle=False)
        color = ctx["T"]["main"]
        target = {"protein":pgoal,"calories":ctx["profile"].get("target")}.get(active)
        chart = alt.Chart(alt.Data(values=records)).encode(
            x=alt.X("day:O",title=None,axis=alt.Axis(labelExpr="slice(datum.label,5)",labelAngle=-45,
                values=dates[::max(1,period//7)])),
            y=alt.Y("value:Q",title=None,scale=alt.Scale(zero=active!="weight")),
            tooltip=[alt.Tooltip("day:O",title=tr("日期","Fecha")),alt.Tooltip("value:Q",title=name(active),format=".1f")])
        chart = (chart.mark_circle(size=110,color=color) if active=="weight" else
                 chart.mark_bar(color=color,cornerRadiusTopLeft=4,cornerRadiusTopRight=4)).add_params(selection)
        if target:
            chart += alt.Chart(alt.Data(values=[{"goal":target}])).mark_rule(color="#999999",strokeDash=[5,4]).encode(y="goal:Q")
            st.caption(tr("虚线为当前基础目标 ","Línea de meta base actual ")+fmt(active,target))
        key = f"trend_{theme}_{active}_{period}_{dates[-1]}"
        recorded = [x for x,_ in reversed(values)]
        def select_day():
            picks = st.session_state[key]["selection"]["picked"]
            if picks and isinstance(picks[0], dict) and picks[0].get("day") in recorded:
                st.session_state[key+"_day"] = picks[0]["day"]
        st.altair_chart(chart.properties(height=190),key=key,on_select=select_day,use_container_width=True)
        day = st.selectbox(tr("点图表或选日期查看明细","Tocá el gráfico o elegí una fecha"),recorded,key=key+"_day")
        d = data[day]
        st.markdown("**"+name(active)+" · "+fmt(active,d[active])+"**")
        if active=="plate":
            st.write(" · ".join(tr(*PLATE_LABEL[g]) for g in PLATE_LABEL if g in d["groups"]))
        elif active=="variety":
            st.write(" · ".join(FOODS[k][ctx["lang"]] for k in sorted(d["keys"]) if k in FOODS))
        elif active=="checks":
            labels = [name("protein"),tr("奶或豆制品","Lácteos o soja"),tr("蔬果","Frutas y verduras"),name("water")]
            st.write(" · ".join(("✓ " if ok else "○ ")+s for ok,s in zip(d["flags"],labels)))
        elif active not in ("weight","water"):
            labels = dict(MEAL_NAMES,exercise=("运动","Ejercicio"))
            for kind,label in labels.items():
                items = [r for r in rows if r["date"]==day and r["kind"]==kind and active in r]
                if items:
                    st.caption(tr(*label)+" · "+fmt(active,sum(r[active] for r in items)))
                    for r in items:
                        st.text(r["food"]+" · "+fmt(active,r[active]))


def render(ctx):
    tr, T, root, profile = ctx["tr"], ctx["T"], ctx["root"], ctx["profile"]
    today = ctx["today"]
    st.html(ui.head(tr("趋势", "Tendencias"), tr("看看这段时间吃得怎么样", "Cómo vienes comiendo"), companions.image(ctx["th_key"],ctx["me"]["role"]=="admin",tr)))

    # ---------- weight ----------
    pts = {doc.id: doc.to_dict().get("kg") for doc in ctx["weights"].stream()}
    pts = {k: v for k, v in pts.items() if v}
    dashboard(ctx, pts)
    with st.expander(tr("记录体重 · 最近 60 次","Registrar peso · Últimos 60 registros")):
        st.markdown(tr("**体重**", "**Peso**"))
        if len(pts) >= 2:
            dates = sorted(pts)[-60:]
            first, last = pts[dates[0]], pts[dates[-1]]
            st.caption(tr(f"最近 {len(dates)} 次记录：{first:.1f} → {last:.1f} kg（{last - first:+.1f}）",
                          f"Últimos {len(dates)} registros: {first:.1f} → {last:.1f} kg ({last - first:+.1f})"))
            st.line_chart({"date": dates, "kg": [pts[x] for x in dates]}, x="date", y="kg", color=T["main"], height=200)
        else:
            st.caption(tr("记两次以上体重就能看到曲线。", "Registra tu peso al menos dos veces para ver la curva."))
        with st.form("weight"):
            kg = st.number_input(tr("今天的体重 kg", "Peso de hoy (kg)"), 30., 300., float(profile["weight"]), step=.1)
            if st.form_submit_button(tr("保存体重（预算会跟着重算）", "Guardar peso (recalcula la meta)"), use_container_width=True):
                b, t, g, m = ctx["metrics"](profile["gender"], kg, profile["height"], profile["age"], profile["activity"], profile.get("goal", "减脂"))
                batch = ctx["db"].batch()
                batch.update(root, dict(weight=kg, bmr=b, tdee=t, target=g, macros=m))
                batch.set(ctx["weights"].document(today.isoformat()), dict(kg=kg))
                batch.commit()
                st.rerun()

    # ---------- last 7 days ----------
    lo = (today - dt.timedelta(days=6)).isoformat()
    hi = today.isoformat()
    rows = [r for r in ctx["rows_all"].values() if lo <= r["date"] <= hi]
    tot = summary(rows, lo, hi)
    # ---------- AI review ----------
    cfg, left = ctx["cfg"], ctx["ai_left"]()
    month_tot = summary(ctx["rows_all"].values(), today.replace(day=1).isoformat(), hi)
    with st.container(border=True, key="card_review"):
        st.markdown(tr("**AI 营养回顾**", "**Resumen con IA**"))
        st.caption(tr("只发送所选时段每天的营养合计给 ", "Solo se envían los totales diarios a ") + cfg.get("text", {}).get("provider", tr("未配置", "sin configurar"))
                   + tr("。没记录的天不等于没吃。", ". Un día sin registros no significa cero consumo."))
        c1, c2 = st.columns(2)
        for col, title, data in ((c1, tr("近 7 天", "7 días"), tot), (c2, tr("本月", "Este mes"), month_tot)):
            if col.button(title, key="review_" + title, disabled=not data or not cfg.get("text") or left <= 0, use_container_width=True):
                loading = st.empty()
                with loading:
                    st.html(loader.html(ctx["th_key"], [tr("汇总记录", "Reuniendo registros"), tr("分析趋势", "Analizando tendencias"), tr("写建议", "Escribiendo sugerencias")], admin=ctx["me"]["role"]=="admin"))
                try:
                    ctx["ai_spend"]()
                    report = ask(cfg, "仅按已记录的天数总结营养趋势，说明缺失和估算局限，不做诊断。请用" + tr("中文", "西班牙语") + "回答。每日千卡及蛋白质、碳水、脂肪克数：" + json.dumps(data))
                    loading.empty()
                    st.session_state.review_text = report
                except Exception:
                    loading.empty()
                    st.warning(tr("回顾暂不可用，饮食记录不受影响。", "El resumen no está disponible; tus registros no se ven afectados."))
        if st.session_state.get("review_text"):
            st.markdown(st.session_state.review_text)
