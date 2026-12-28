"""What an Agent wrote down, seen by the person: decide about doubtful entries, and undo any change."""
import datetime as dt
from zoneinfo import ZoneInfo

import streamlit as st

import agent_ledger as ledger
import ahead
import quick
import reliability
import ui

SHOWN = 30


def waiting_query(root):
    return reliability.where(root.collection(ledger.WAITING), "state", "==", "waiting")


def waiting(ctx):
    try:
        found = [(doc.id, doc.to_dict()) for doc in ahead.rows("agent_waiting", waiting_query(ctx["root"]))]
    except Exception:
        return []           # home must open even when this cannot be read
    return sorted(found, key=lambda x: x[1].get("at", ""))


def _run(ctx, action, *args):
    try:
        return ledger.in_cloud(ctx["db"], ctx["root"], action, *args)
    except Exception:
        return "failed"


def _decide(ctx, key, accept):
    st.session_state.agent_said = _run(ctx, ledger.decide, key, accept)


def _restore(ctx, log_id):
    st.session_state.agent_said = _run(ctx, ledger.restore, log_id)


def said(tr):
    """What came of the last tap."""
    result = st.session_state.pop("agent_said", None)
    good = {"saved": ("已计入日记。", "Sumado al diario."), "rejected": ("没有计入。", "No se sumó."),
            "restored": ("已恢复成改之前的样子。", "Volvió a como estaba antes.")}
    bad = {"stale": ("这条记录后来又变过，这次修改已作废。", "El registro cambió después. Este cambio ya no vale."),
           "gone": ("这条已经处理过了。", "Ya estaba resuelto."),
           "changed": ("这条记录后来又改过，直接恢复会丢掉新内容。请到日记里修改。", "El registro cambió después; restaurarlo perdería lo nuevo. Editalo en el diario."),
           "failed": ("没有保存成功，请检查网络后再试。", "No se guardó. Revisá la conexión e intentá de nuevo.")}
    if result in good:
        st.success(tr(*good[result]))
    elif result in bad:
        st.warning(tr(*bad[result]))


def amount(row):
    return f'{row.get("burned", row.get("calories", 0)):,.0f} kcal'


def when(tr, row):
    names = dict(quick.NAMES, exercise=("运动", "Ejercicio"), snacks=("加餐", "Colación"))
    day = dt.date.fromisoformat(row["date"])
    return tr(f"{day.month}月{day.day}日", f"{day.day}/{day.month}") + " · " + tr(*names.get(row["kind"], ("", "")))


def cards(ctx, more=False):
    """The entries that wait. Nothing at all when there are none."""
    tr, items = ctx["tr"], waiting(ctx)
    said(tr)
    if not items:
        return 0
    with st.container(border=True, key="card_agent"):
        st.html(f'<div class="ht"><b>{tr(f"Agent 记了 {len(items)} 条，等你确认", f"El Agente anotó {len(items)}: falta tu confirmación")}</b></div>')
        st.caption(tr("确认前不计入今天的热量。", "No suman hasta que confirmes."))
        for key, item in items:
            row = item["entry"]
            title, text, before = when(tr, row), row["food"], item.get("before")
            if before:
                title = tr("想修改", "Quiere cambiar") + " · " + title
                text = f'{before["food"]} · {amount(before)} → {text}'
            st.html(f'<div class="qk"><b>{ui.escape(title)} <em class="num">{amount(row)}</em></b><span>{ui.escape(text)}</span></div>')
            for reason in item.get("reasons", [])[:4]:
                st.text("· " + reason)
            with st.container(horizontal=True, key="agent_row_" + key[-12:]):
                st.button(tr("确认计入", "Confirmar"), key="agent_yes_" + key, type="primary", on_click=_decide, args=(ctx, key, True))
                st.button(tr("不计入", "Descartar"), key="agent_no_" + key, on_click=_decide, args=(ctx, key, False))
        if more:
            st.button(tr("查看 Agent 的全部改动", "Ver todos los cambios del Agente"), key="agent_all", type="tertiary",
                      on_click=ui.turn, args=("me",), kwargs=dict(me_sub="agent"))
    return len(items)


OPS = {"add": ("新增", "Agregó"), "edit": ("修改", "Cambió"), "remove": ("删除", "Borró"), "confirm": ("你确认计入", "Confirmaste"),
       "reject": ("你没有计入", "Descartaste"), "restore": ("你恢复了旧内容", "Restauraste")}


def history(ctx):
    """The latest changes, each with what was there before."""
    from google.cloud.firestore import Query
    tr = ctx["tr"]
    try:
        logs = [(d.id, d.to_dict()) for d in ctx["root"].collection(ledger.LOG).order_by("at", direction=Query.DESCENDING).limit(SHOWN).stream()]
    except Exception:
        st.warning(tr("改动记录暂时读不到。", "No se pudieron leer los cambios."))
        return
    if not logs:
        st.info(tr("还没有 Agent 的记录。", "El Agente todavía no anotó nada."))
        return
    st.caption(tr(f"最近 {SHOWN} 条改动。恢复后，日记会回到那次改动之前。", f"Últimos {SHOWN} cambios. Al restaurar, el diario vuelve a como estaba antes."))
    with st.container(border=True, key="card_agent_log"):
        for key, log in logs:
            before, after = log.get("before"), log.get("after")
            row = after or before
            time = dt.datetime.fromisoformat(log["at"]).astimezone(ZoneInfo(ctx["zone"]))
            who = f'{time:%d/%m %H:%M} · {tr(*OPS.get(log["op"], ("", "")))}'
            text = log.get("food") or (row or {}).get("food", "")
            if log["op"] in ("edit", "restore") and before and after and not after.get("removed"):
                text = f'{before["food"]} · {amount(before)} → {after["food"]} · {amount(after)}'
            elif row and not log.get("food"):
                text = f'{when(tr, row)} · {text} · {amount(row)}'
            st.html(f'<div class="qk"><b>{ui.escape(who)}</b><span>{ui.escape(text)}</span></div>')
            if log["op"] != "reject" and not log.get("undone"):
                st.button(tr("撤回这次改动", "Deshacer este cambio"), key="agent_undo_" + key, type="tertiary", on_click=_restore, args=(ctx, key))
