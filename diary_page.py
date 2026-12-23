"""日记: one week at a time. See which days are complete, open a day, fill what is missing."""
import datetime as dt
from html import escape

import streamlit as st

import ahead
import budgets
import companions
import quick
import reliability
import ui
from core import MEALS, summary
from hydration import water_ml


def week_start(day):
    return day - dt.timedelta(days=day.weekday())


def spans(ss, today):
    """What this page reads: the shown week, and the two weeks before it to know which meals are usual."""
    start = week_start(today) + dt.timedelta(weeks=min(ss.get("diary_week", 0), 0))
    end = min(start + dt.timedelta(days=6), today)
    return start, end


def render(ctx):
    tr, ss, today, root = ctx["tr"], st.session_state, ctx["today"], ctx["root"]
    lang_es = ctx["lang"] == "es"
    start, end = spans(ss, today)
    low, high = (start - dt.timedelta(days=14)).isoformat(), end.isoformat()
    docs = {doc.id: doc.to_dict() for doc in ahead.rows(*reliability.between(ctx["entries"], low, high))}
    rows = {k: r for k, r in docs.items() if not r.get("removed")}
    checks = {doc.id: doc.to_dict() for doc in ahead.rows(*reliability.days(root.collection("checks"), start.isoformat(), high))}
    now = today.isoformat()
    dates = [(start + dt.timedelta(days=i)).isoformat() for i in range(7)]
    past = [d for d in dates if d < now]

    month = tr(f"{start.year}年{start.month}月", f"{start:%m/%Y}")
    st.html(ui.head(tr("日记", "Diario"), month, companions.image(companions.chosen(ctx["th_key"], ctx["profile"]), ctx["me"]["role"] == "admin", tr, 76, "scan")))
    with st.container(horizontal=True, key="weekjump"):
        if st.button(tr("上一周", "Anterior"), key="diary_prev"):
            ss.diary_week = ss.get("diary_week", 0) - 1
            ss.pop("diary_day", None)
            st.rerun()
        if ss.get("diary_week", 0) < 0:
            if st.button(tr("下一周", "Siguiente"), key="diary_next"):
                ss.diary_week = min(ss.get("diary_week", 0) + 1, 0)
                ss.pop("diary_day", None)
                st.rerun()
            if st.button(tr("回到本周", "Esta semana"), key="diary_now"):
                ss.diary_week = 0
                ss.pop("diary_day", None)
                st.rerun()

    # what counts as a whole day follows this person: someone who never logs breakfast is not marked incomplete for it
    expected = quick.habit(rows.values(), (end + dt.timedelta(days=1)).isoformat()) or ("lunch", "dinner")
    whole = set(quick.complete(rows.values(), checks, [d for d in dates if d <= now], expected))
    some = {r["date"] for r in rows.values()}
    labels = {d: f"{tr('周', '')}{ui.WEEKDAYS[i][1 if lang_es else 0]}\n{int(d[-2:])}" + ("✓" if d in whole else "·" if d in some else "") for i, d in enumerate(dates)}
    if ss.get("diary_day") not in dates:
        # an earlier week opens on its latest day with something to fill in
        ss.diary_day = now if now in dates else next((d for d in reversed(dates) if d in some and d not in whole), dates[-1])
    with st.container(key="weekstrip"):
        day = st.segmented_control("day", dates, format_func=labels.get, default=ss.diary_day, key=f"dd_{dates[0]}_{ss.get('week_switch', 0)}", label_visibility="collapsed") or ss.diary_day
    ss.diary_day = day

    tot = summary([r for r in rows.values() if r["date"] in past], dates[0], dates[-1])
    done = [d for d in past if d in whole and tot.get(d)]
    if done:
        mean = sum(tot[d]["calories"] for d in done) / len(done)
        note = tr(f"记全了 {len(done)} 天，这几天平均 {mean:,.0f} kcal", f"{len(done)} días completos, promedio {mean:,.0f} kcal")
        part = len([d for d in past if d in some and d not in whole])
        if part:
            note += tr(f" · 另有 {part} 天没记全", f" · {part} incompletos")
        st.caption(note)
    if day > now:
        st.info(tr("这一天还没到。", "Ese día todavía no llegó."))
        return
    one_day(ctx, day, [(k, r) for k, r in rows.items() if r["date"] == day], checks.get(day) or {}, day in whole)


def one_day(ctx, day, items, check, whole):
    tr, now = ctx["tr"], ctx["today"].isoformat()
    rows = [r for _, r in items]
    t = summary(rows, day, day).get(day, {})
    budget = budgets.total(ctx["profile"], day, rows)
    date = dt.date.fromisoformat(day)
    name = tr(f"{date.month}月{date.day}日", f"{date.day}/{date.month}") + (tr(" · 今天", " · hoy") if day == now else "")
    eaten, protein = t.get("calories", 0), t.get("protein", 0)
    st.html(f'''<div class="daysum"><div class="r"><b>{name}</b><span>{tr("记全了", "Completo") if whole else ""}</span></div>
      <div class="r" style="margin-top:4px"><span>{tr("已吃", "Consumido")} <b class="num">{eaten:,.0f}</b> / {budget:,.0f} kcal</span>
      <span>{tr("蛋白质", "Proteína")} <b class="num">{protein:.0f}</b> / {ctx["macros"]["protein"]} g</span></div>
      <div class="m"><i style="width:{min(100, 100 * eaten / max(1, budget)):.0f}%"></i></div></div>''')
    skipped = check.get("skipped", [])
    over = {m for m in quick.MAIN if day < now or ctx["hour"] >= quick.OVER[m]}
    with st.container(border=True, key="card_diary"):
        for m in MEALS:
            got = [r for r in rows if r["kind"] == m]
            if not got and m == "snacks":
                continue
            with st.container(key=f"gap_d_{m}", horizontal=True, vertical_alignment="center"):
                title = tr(*quick.NAMES[m])
                if got:
                    st.html(f'<div class="qk"><b>{title} <em class="num">{sum(r.get("calories", 0) for r in got):,.0f} kcal</em></b><span>{escape(quick.title(got, 80))}</span></div>')
                    if st.button(tr("修改", "Editar"), key=f"dy_edit_{day}_{m}", type="tertiary"):
                        ui.go("rec", daysel=day if near(ctx, day) else None, far_day=None if near(ctx, day) else day, rec_kind=m)
                elif m in skipped:
                    st.html(f'<div class="qk"><b>{title}</b><span>{tr("没吃", "No comió")}</span></div>')
                    if st.button(tr("撤销", "Deshacer"), key=f"dy_unskip_{day}_{m}", type="tertiary"):
                        quick.mark_skipped(ctx["root"], day, m, False)
                        st.rerun()
                else:
                    st.html(f'<div class="qk"><b>{title}</b><span>{tr("没有记录", "Sin registro") if m in over else tr("还没记", "Sin registrar") if m == quick.meal_now(ctx["hour"]) else tr("还没到", "Todavía no")}</span></div>')
                    if st.button(tr("补记", "Completar") if m in over else tr("记录", "Registrar"), key=f"dy_add_{day}_{m}"):
                        ui.go("rec", daysel=day if near(ctx, day) else None, far_day=None if near(ctx, day) else day, rec_kind=m)
                    if m in over and st.button(tr("没吃", "No comí"), key=f"dy_skip_{day}_{m}"):
                        quick.mark_skipped(ctx["root"], day, m)
                        st.rerun()
        for r in rows:
            if r["kind"] == "exercise":
                st.html(f'<div class="qk" style="padding:6px 0"><b>{tr("运动", "Ejercicio")} <em class="num">{r.get("burned", 0):.0f} kcal</em></b><span>{escape(ui.plain(r["food"]))}</span></div>')
        water = water_ml(check)
        if water:
            st.html(f'<div class="qk" style="padding:6px 0"><b>{tr("饮水", "Agua")} <em class="num">{water:,} mL</em></b></div>')


def near(ctx, day):
    """The day picker on the record page has buttons for the last seven days; older days travel separately."""
    return (ctx["today"] - dt.date.fromisoformat(day)).days <= 6
