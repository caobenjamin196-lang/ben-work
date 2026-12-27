"""Trends: weight curve and entry, last 7 days of energy and protein, AI review."""
import datetime as dt
import json
from hydration import water_ml, GOAL_ML, estimated

import streamlit as st
import ahead
import companions
import reliability
import budgets

import loader
import quick
import stage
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
    "water": ("饮水", "Agua", "mL"), "checks": ("每日打卡", "Hábitos", "/4"),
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
        if water_ml(check) is not None:
            d["water"] = water_ml(check)
        if set(check) - {"skipped"} or "protein" in d:
            items = check.get("items",[])
            flags = [d.get("protein",0)>=.8*(protein_goal or 1),
                     "dairy" in items or "dairy" in groups or any(k.startswith("tofu") or k=="soy_milk" for k in keys),
                     "veg" in items or {"veg","fruit"}<=groups, d.get("water",0)>=GOAL_ML]
            d["checks"] = sum(flags)
            d["flags"] = flags
    return result


def gaps(data, dates, field):
    recorded = [d for d in dates if field in data.get(d,{})]
    if not recorded:
        return None, []
    return recorded[-1], [d for d in dates if recorded[0]<d<dates[-1] and field not in data.get(d,{})]


def save_measure(ctx, field, day, value):
    root = ctx["root"]
    if field=="water":
        root.collection("checks").document(day).set({"water_ml":value},merge=True)
        return
    batch = ctx["db"].batch()
    if day == ctx["today"].isoformat():
        p = ctx["profile"]
        b,t,g,m = ctx["metrics"](p["gender"],value,p["height"],p["age"],p["activity"],p.get("goal","减脂"))
        batch.update(root,dict(weight=value,bmr=b,tdee=t,target=g,macros=m))
    batch.set(ctx["weights"].document(day),dict(kg=value),merge=True)
    batch.commit()


def add_water(ctx, day, water, cheer):
    """on_click: one glass more."""
    try:
        save_measure(ctx,"water",day,water+250)
    except Exception:
        ui.say(ctx["tr"]("没能保存，请刷新后再试。","No se pudo guardar. Actualizá y probá de nuevo."))
        return
    if cheer:
        st.session_state["just_saved"]=dict(kind="water",date=day,ml=250,food="")


def manual(ctx, data, dates, field, label):
    tr = ctx["tr"]
    last, missing = gaps(data,dates,field)
    today = dates[-1]
    if last != today:
        hint = tr("今天未记","Sin registro hoy")
        if last:
            n = (dt.date.fromisoformat(today)-dt.date.fromisoformat(last)).days
            hint += tr(f" · 上次记录在 {n} 天前",f" · Último registro hace {n} día(s)")
        st.caption(label+" · "+hint)
    if missing:
        st.caption(tr("中间未记 · ","Sin registrar · ")+", ".join(d[5:] for d in missing))


def quick_log(ctx, day, values, water_tile=False):
    """Weight and water shortcuts. water_tile: the page already shows the water total, so only offer to correct it."""
    tr = ctx["tr"]
    stamp = day.isoformat()
    state = "quick_measure"
    with st.container(border=True, key="card_quick_measure"):
        with st.container(horizontal=True):
            for field,unit in (("weight","kg"),("water","mL")):
                val = values.get(field)
                if field=="weight":
                    title = tr("＋ 记体重","Anotar peso") if val is None else tr("体重","Peso")
                else:
                    title = tr("＋ 记饮水","Anotar agua") if val is None else tr("饮水","Agua")
                if field=="water" and water_tile:
                    title, val = tr("修改饮水","Editar agua"), None
                suffix = "" if val is None else f" · {val:g} {unit}"
                if st.button(f"{title}{suffix}",key="quick_"+field,width="stretch"):
                    choice = (field,stamp)
                    st.session_state[state] = None if st.session_state.get(state)==choice else choice
            if day==ctx["today"] and not water_tile:
                st.button("+250 mL",key="quick_add_water",on_click=add_water,args=(ctx,stamp,values.get("water") or 0,st.session_state.get("nav")=="today"))
        selected = st.session_state.get(state)
        if not selected or selected[1]!=stamp:
            return
        field = selected[0]
        date = st.date_input(tr("记录日期 · 可补填","Fecha del registro"),day,max_value=ctx["today"],
                             key="quickdate_"+field+stamp).isoformat()
        val = values.get(field)
        if date!=stamp:
            ref = ctx["weights"] if field=="weight" else ctx["root"].collection("checks")
            record = ref.document(date).get().to_dict() or {}
            val = record.get("kg") if field=="weight" else water_ml(record)
            if field=="water" and estimated(record):
                st.caption(tr("旧记录按每杯 250 mL 估算","Estimación de 250 mL por vaso"))
        key = f"quickval_{field}_{date}_{val}"
        with st.form("quickform_"+key):
            if field=="weight":
                value = st.number_input(tr("体重 kg","Peso kg"),30.,300.,float(val) if val else None,step=.1,key=key)
                st.caption(tr("今天的体重会更新预算，补填过去只更新历史曲线。","Solo el peso de hoy recalcula tu meta."))
            else:
                value = st.number_input(tr("当天饮水总量（mL）","Agua total del día (mL)"),0,None,val,step=50,key=key)
            if st.form_submit_button(tr("保存记录","Guardar"),type="primary",width="stretch"):
                if value is None:
                    st.warning(tr("请先输入数值。","Ingresá un valor."))
                else:
                    save_measure(ctx,field,date,value)
                    st.session_state.pop(state,None)
                    st.rerun()


def dashboard(ctx, pts):
    import altair as alt
    from home_page import PLATE_LABEL
    from nutrition import FOODS
    from plan_page import MEAL_NAMES
    tr, today, theme = ctx["tr"], ctx["today"], ctx["th_key"]
    primary = FOCUS.get(theme,FOCUS["dog"])
    choices = list(dict.fromkeys((*primary,"calories","protein","carbs","fat","weight","burned","plate","variety")))
    saved=ctx["profile"].get("pins_"+theme,[])
    if isinstance(saved,list) and len(saved)==3 and all(k in choices for k in saved) and len(set(saved))==3:
        primary=saved
    quick_slot = st.container()
    period = st.segmented_control(tr("统计周期","Período"),[7,14,30],default=7,
                                  format_func={n:tr(f"近 {n} 天",f"{n} días") for n in (7,14,30)}.get,key="trend_period") or 7
    dates = [(today-dt.timedelta(days=i)).isoformat() for i in reversed(range(period))]
    rows = [r for r in ctx["rows_all"].values() if r["date"] in dates and not r.get("removed")]
    checks = {doc.id: doc.to_dict() for doc in ahead.rows(*reliability.days(ctx["root"].collection("checks"),(today-dt.timedelta(days=29)).isoformat(),dates[-1]))}
    ctx["range_checks"] = checks
    pgoal = (ctx["profile"].get("macros") or {}).get("protein",80)
    if any(estimated(c) for c in checks.values()):
        st.caption(tr("旧饮水记录按每杯 250 mL 估算。","Se estiman 250 mL por vaso en registros anteriores."))
    checks = {k:v for k,v in checks.items() if k in dates}
    data = daily(rows,pts,checks,pgoal)
    with quick_slot:
        quick_log(ctx,today,data.get(dates[-1],{}))
    def name(k):
        return tr(*LABEL[k][:2])
    def fmt(k,v):
        if v is None:
            return "—"
        unit = "mL" if k=="water" else LABEL[k][2]
        return (f"{v:.1f}" if k in ("weight","protein","fat","carbs") else f"{v:.0f}")+" "+unit

    def series(k):
        return [(x,data[x][k]) for x in dates if k in data.get(x,{})]

    state = "track_"+theme
    active = st.session_state.get(state,primary[0])
    st.caption(tr("最近记录 · 点指标看趋势","Último registro · Tocá para ver la tendencia"))
    with st.container(key="indicators"):
        cols = st.columns(3)
    for col,k in zip(cols,primary):
        values = series(k)
        date,v = values[-1] if values else (None,None)
        stamp = tr(date[5:].replace("-","/"),date[8:]+"/"+date[5:7]) if date else tr("未记录","Sin datos")
        if k in ("weight","water"):
            stamp = tr("今天已记","Hoy") if date==dates[-1] else (stamp if date else tr("待记录","Pendiente"))
        else:
            if date==dates[-1]:
                stamp = tr("今日同步","Hoy")
        col.button(f"{name(k)}  \n**{fmt(k,v).strip()}**  \n{stamp}",type="primary" if k==active else "secondary",
                   key="trend_"+theme+k,disabled=k==active,width="stretch",on_click=ui.put,kwargs={state:k})
    extra = [k for k in choices if k not in primary]
    with st.popover(tr("更多指标与置顶","Más indicadores y favoritos")):
        with st.form("pin_form_"+theme):
            pins=st.multiselect(tr("按顺序选择 3 项置顶","Elegí 3 en orden"),choices,default=list(primary),max_selections=3,format_func={k:name(k) for k in choices}.get)
            if st.form_submit_button(tr("保存置顶","Guardar favoritos")):
                if len(pins)!=3:
                    st.warning(tr("请选择三项。","Elegí tres."))
                else:
                    if pins != list(primary):
                        ctx["root"].update({"pins_"+theme:pins})
                    st.session_state[state]=pins[0]
                    st.rerun()
        st.caption(tr("临时查看","Ver sin fijar"))
        for k in extra:
            if st.button(name(k),key="extra_"+k,disabled=k==active):
                st.session_state[state] = k
                st.rerun()

    if active in ("weight","water"):
        manual(ctx,data,dates,active,name(active))
    elif active=="burned":
        st.caption(tr("自动同步运动记录，休息日无需填写。","Se sincroniza con el ejercicio. No hace falta registrar el descanso."))
        if st.button(tr("记录运动","Registrar ejercicio")):
            ui.go("rec",daysel=dates[-1],far_day=None,rec_kind="exercise")
    elif active=="checks":
        st.caption(tr("饮食自动计入蛋白质、奶豆和蔬果，饮水需手动记录。","Las comidas actualizan proteína, lácteos o soja y frutas y verduras. El agua se registra aparte."))
        manual(ctx,data,dates,"water",name("water"))
    else:
        st.caption(tr("自动同步实际饮食，修改或删除记录后重新计算。","Se actualiza al registrar, editar o eliminar comidas."))
    values = series(active)
    with st.container(border=True,key="card_trend"):
        st.markdown("**"+name(active)+"** · "+tr(f"记录 {len(values)}/{period} 天",f"{len(values)}/{period} días registrados"))
        if active in ("plate","variety"):
            st.caption(tr("包含能匹配食物库的手填食材，无法识别的部分不计入。","Solo incluye ingredientes identificados."))
        if not values:
            if active in ("weight","water"):
                return
            st.info(tr("这段时间还没有该指标的记录。可换指标或扩大时间范围。","Sin datos. Probá otro indicador o período."))
            return
        whole = set(quick.complete(rows,checks,dates[:-1],quick.habit(ctx["rows_all"].values(),dates[-1]) or ("lunch","dinner")))
        fair = [v for x,v in values if x in whole] if active in ("calories","protein","carbs","fat") else []
        mean = sum(fair)/len(fair) if fair else sum(v for _,v in values)/len(values)
        delta = values[-1][1]-values[0][1]
        caption = (tr(f"记全的 {len(fair)} 天日均 ",f"Promedio de {len(fair)} días completos ") if fair else tr("记录日均值 ","Promedio registrado "))+f"{mean:.1f} "+("mL" if active=="water" else LABEL[active][2])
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
        if active=="weight":
            chart = alt.Chart(alt.Data(values=[r for r in records if r["value"] is not None])).mark_line(color=color,strokeWidth=2.5,opacity=.45).encode(
                x=alt.X("day:O",title=None),y=alt.Y("value:Q",title=None,scale=alt.Scale(zero=False))) + chart
        if target:
            chart += alt.Chart(alt.Data(values=[{"goal":target}])).mark_rule(color="#999999",strokeDash=[5,4]).encode(y="goal:Q")
            st.caption(tr("虚线为当前基础目标 ","Línea de meta base actual ")+fmt(active,target))
        key = f"trend_{theme}_{active}_{period}_{dates[-1]}"
        recorded = [x for x,_ in reversed(values)]
        def select_day():
            picks = st.session_state[key]["selection"]["picked"]
            if picks and isinstance(picks[0], dict) and picks[0].get("day") in recorded:
                st.session_state[key+"_day"] = picks[0]["day"]
        night = ctx["T"].get("night")
        chart = chart.properties(height=190,background="transparent").configure_axis(
            labelColor="#A5A9C9" if night else "#526070",gridColor="#2A2860" if night else "#E2E8F0",domainColor="#3B3870" if night else "#CBD5E1",tickColor="#3B3870" if night else "#CBD5E1")
        st.altair_chart(chart,key=key,on_select=select_day,width="stretch")
        day = st.selectbox(tr("点图表或选日期查看明细","Tocá el gráfico o elegí una fecha"),recorded,key=key+"_day")
        d = data[day]
        if active=="calories" and ctx["profile"].get("target"):
            budget = budgets.total(ctx["profile"],day,rows)
            st.caption(tr(f"按当前目标及当天记录计算预算 {budget} kcal",f"Meta actual ajustada a ese día {budget} kcal"))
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
    st.html(ui.head(tr("趋势", "Tendencias"), tr("看看这段时间吃得怎么样", "Cómo vienes comiendo"), companions.image(companions.chosen(ctx["th_key"],profile),ctx["me"]["role"]=="admin",tr,76,"scan")))

    # ---------- weight ----------
    pts = {doc.id: doc.to_dict().get("kg") for doc in ahead.rows("weights", ctx["weights"])}
    pts = {k: v for k, v in pts.items() if v}
    dashboard(ctx, pts)
    import nutrition_quality as quality
    if quality.enabled("rolling"):
        with st.expander(tr("7 / 30 / 90 天 · 记录完整度与体重趋势", "7 / 30 / 90 días · Cobertura y peso")):
            st.caption(tr("截至昨天。三餐均已记录或明确标为「没吃」，且至少有一笔饮食，才纳入均值。加餐计入。不足两天不显示均值，缺记不计为零。", "Hasta ayer. Se requieren tres comidas registradas o marcadas como omitidas y al menos una ingesta. Incluye colaciones. Mínimo dos días."))
            if st.button(tr("计算三个周期", "Calcular los tres períodos"),key="quality_windows"):
                try:
                    lo = (today-dt.timedelta(days=90)).isoformat()
                    hi = (today-dt.timedelta(days=1)).isoformat()
                    _, query = reliability.between(ctx["entries"],lo,hi)
                    rows = [doc.to_dict() for doc in query.stream()]
                    _, check_query = reliability.days(root.collection("checks"),lo,hi)
                    period_checks = {doc.id:doc.to_dict() for doc in check_query.stream()}
                except Exception:
                    st.warning(tr("近期记录暂时无法读取。", "No se pudo consultar el historial."))
                else:
                    for n in quality.WINDOWS:
                        v=quality.window_stats(rows,pts,today,n,period_checks)
                        avg=str(v["mean"]) if v["mean"] is not None else "—"
                        st.markdown(tr(f"**{n} 天** · 有饮食 {v['logged']} 天 · 完整 {v['complete']} 天（含主动跳餐 {v['skipped_days']} 天） · 完整日均值 {avg} kcal · 称重 {v['weigh_ins']} 天",
                                       f"**{n} días** · Con comidas {v['logged']} · Completos {v['complete']} (con omisiones declaradas {v['skipped_days']}) · Media en días completos {avg} kcal · Pesajes {v['weigh_ins']}"))
                        if v["change"] is not None:
                            st.caption(tr("首尾两周各自的体重中位数之差", "Cambio de mediana entre primera y última semana")+f" {v['change']:+.2f} kg")
                        if v["stable_intake"]:
                            st.caption(tr("体重相对稳定期的记录摄入参考", "Ingesta registrada en período estable")+f" {avg} kcal/d")
                    st.caption(tr("此处只比较记录，不测量代谢或更改目标。三餐不规律时均值可能有偏差。", "No mide el metabolismo ni cambia metas. El promedio puede tener sesgo con horarios irregulares."))
    with st.expander(tr("体重历史 · 最近 60 次","Historial de peso · Últimos 60 registros")):
        st.markdown(tr("**体重**", "**Peso**"))
        if len(pts) >= 2:
            dates = sorted(pts)[-60:]
            first, last = pts[dates[0]], pts[dates[-1]]
            st.caption(tr(f"最近 {len(dates)} 次记录：{first:.1f} → {last:.1f} kg（{last - first:+.1f}）",
                          f"Últimos {len(dates)} registros: {first:.1f} → {last:.1f} kg ({last - first:+.1f})"))
            st.line_chart({"date": dates, "kg": [pts[x] for x in dates]}, x="date", y="kg", color=T["main"], height=200)
        else:
            st.caption(tr("记两次以上体重就能看到曲线。", "Registra tu peso al menos dos veces para ver la curva."))

    # ---------- how the logging itself goes ----------
    recent = {(today - dt.timedelta(days=i)).isoformat() for i in range(7)}
    good, entries_n, tapped = quick.share(ctx["rows_all"].values(), recent)
    if entries_n:
        st.html(f'''<div class="hcard"><div class="ht"><b>{tr("记录习惯", "Cómo registrás")}</b><span>{tr("近 7 天", "7 días")}</span></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;text-align:center;gap:8px"><div><b class="fig" style="font-size:1.35rem">{good}<small> / 7</small></b><br><small class="muted">{tr("记满两餐的天数", "días con dos comidas o más")}</small></div>
          <div><b class="fig" style="font-size:1.35rem">{tapped}<small> / {entries_n}</small></b><br><small class="muted">{tr("条是一键记的", "con un toque")}</small></div></div></div>''')
    # ---------- AI review of the period chosen at the top ----------
    cfg, left = ctx["cfg"], ctx["ai_left"]()
    span = st.session_state.get("trend_period") or 7
    lo, hi = (today - dt.timedelta(days=span - 1)).isoformat(), today.isoformat()
    data = summary([r for r in ctx["rows_all"].values() if lo <= r["date"] <= hi], lo, hi)
    dates = [(today - dt.timedelta(days=i)).isoformat() for i in range(span)]
    whole = set(quick.complete(ctx["rows_all"].values(), ctx.get("range_checks", {}), dates, quick.habit(ctx["rows_all"].values(), hi) or ("lunch", "dinner")))
    data = {k: dict(v, partial=True) if k not in whole else v for k, v in data.items()}
    span_name = tr(f"近 {span} 天", f"{span} días")
    with st.container(border=True, key="card_review"):
        st.markdown(tr("**AI 营养回顾**", "**Resumen con IA**"))
        st.caption(tr("跟着上面选的时段走。只发送每天的营养合计给 ", "Usa el período elegido arriba. Solo se envían los totales diarios a ") + cfg.get("text", {}).get("provider", tr("未配置", "sin configurar"))
                   + tr("。没记录的天不等于没吃。", ". Un día sin registros no significa cero consumo."))
        if st.button(tr("总结", "Resumir ") + span_name, key="review_go", disabled=not data or not cfg.get("text") or left <= 0, width="stretch"):
            stage.busy(loader.html(ctx["th_key"], [tr("汇总记录", "Reuniendo registros"), tr("分析趋势", "Analizando tendencias"), tr("写建议", "Escribiendo sugerencias")], admin=ctx["me"]["role"]=="admin", profile=profile, lang=ctx["lang"]))
            try:
                with ctx["ai_spend"](reliability.fingerprint("review",data,ctx["lang"])):
                    report = ask(cfg, "仅按已记录的天数总结营养趋势，说明缺失和估算局限，不做诊断。partial 为 true 的日子只记了部分餐次，不要当成吃得少。请用" + tr("中文", "西班牙语") + "回答。每日千卡及蛋白质、碳水、脂肪克数：" + json.dumps(data))
                    if not report.strip():
                        raise ValueError("empty")
                stage.idle()
                st.session_state.review_text = report
                st.session_state.review_span = span_name
            except Exception:
                stage.idle()
                st.warning(tr("回顾暂不可用，饮食记录不受影响。", "El resumen no está disponible; tus registros no se ven afectados."))
        if not data:
            st.caption(tr("这段时间还没有饮食记录。", "Todavía no hay registros en este período."))
        if st.session_state.get("review_text"):
            st.markdown("**"+st.session_state.get("review_span", span_name)+"**")
            st.markdown(st.session_state.review_text)

