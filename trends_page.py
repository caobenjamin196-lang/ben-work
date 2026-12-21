"""Trends: weight curve and entry, last 7 days of energy and protein, AI review."""
import datetime as dt
import json

import streamlit as st
import companions

import loader
import ui
from core import ask, summary


def render(ctx):
    tr, T, root, profile = ctx["tr"], ctx["T"], ctx["root"], ctx["profile"]
    today = ctx["today"]
    night = bool(T.get("night"))
    st.html(ui.head(tr("趋势", "Tendencias"), tr("看看这段时间吃得怎么样", "Cómo vienes comiendo"), companions.image(ctx["th_key"],ctx["me"]["role"]=="admin",tr)))

    # ---------- weight ----------
    pts = {doc.id: doc.to_dict().get("kg") for doc in ctx["weights"].stream()}
    pts = {k: v for k, v in pts.items() if v}
    with st.container(border=True, key="card_weight"):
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
    days = [today - dt.timedelta(days=i) for i in range(6, -1, -1)]
    target = profile.get("target", 1800)
    pgoal = (profile.get("macros") or {}).get("protein", 80) or 1
    top = max([target * 1.25] + [v["calories"] for v in tot.values()])
    wd = ui.WEEKDAYS
    es = ctx["lang"] == "es"
    bars = ""
    for x in days:
        v = tot.get(x.isoformat(), {})
        k = v.get("calories", 0)
        p = v.get("protein", 0)
        over = k > target * 1.05
        col = "#DC2626" if over else T["main"]
        bars += (f'<div style="display:flex;flex-direction:column;align-items:center;gap:4px;justify-content:flex-end;height:150px">'
                 f'<span class="num" style="font-size:.68rem;color:var(--muted)">{k:,.0f}</span>'
                 f'<div style="width:70%;height:{max(k / top * 110, 3 if k else 2):.0f}px;border-radius:7px;background:{col if k else "var(--line)"}"></div>'
                 f'<span style="width:8px;height:8px;border-radius:50%;background:{T["main"] if p >= .8 * pgoal else "var(--line)"}"></span>'
                 f'<span style="font-size:.72rem;color:var(--muted)">{wd[x.weekday()][1 if es else 0]}</span></div>')
    line = 100 - target / top * 110 / 150 * 100
    logged = [tot[x.isoformat()] for x in days if x.isoformat() in tot]
    avg = sum(v["calories"] for v in logged) / len(logged) if logged else 0
    avgp = sum(v["protein"] for v in logged) / len(logged) if logged else 0
    st.html(f'''<div class="hcard"><div class="ht"><b>{tr("近 7 天", "Últimos 7 días")}</b><span>{tr(f"记了 {len(logged)} 天", f"{len(logged)} días registrados")}</span></div>
      <div style="position:relative"><div style="position:absolute;left:0;right:0;top:{line:.0f}%;border-top:1.5px dashed var(--muted);opacity:.5"></div>
      <div style="display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:6px">{bars}</div></div>
      <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:12px;font-size:.82rem;color:var(--muted)">
        <div>{tr("平均热量", "Promedio de energía")}<br><b class="num" style="font-size:1.1rem;color:var(--ink)">{avg:,.0f} / {target:,.0f}</b></div>
        <div>{tr("平均蛋白质", "Promedio de proteína")}<br><b class="num" style="font-size:1.1rem;color:var(--ink)">{avgp:.0f} / {pgoal} g</b></div></div>
      <div style="font-size:.75rem;color:var(--muted);margin-top:8px">{tr("虚线是每日预算；圆点亮起表示当天蛋白质达到目标的 80%。没记录的天不算在平均里。", "La línea es tu meta diaria; el punto se enciende si llegaste al 80% de proteína. Los días sin registros no cuentan.")}</div></div>''')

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
