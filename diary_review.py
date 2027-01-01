"""Offline review of one isolated snapshot. Never writes entries or adjusts targets."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from statistics import median

from personal_trial import MEALS, positive, unique, weekly

# Pilot thresholds for prompting, not clinical limits.
PROMPTS = {
    "conflict": ("同一餐既有记录又标了没吃，哪一项需要更正？", "Una comida figura registrada y omitida. ¿Cuál dato corregimos?"),
    "exercise": ("同一运动编号出现多次，是重复同步还是分段记录？", "Se repite el identificador de actividad. ¿Es una sincronización duplicada o son tramos?"),
    "portion": ("同款食物最近几次称重比估计重，下次要参考称重记录吗？", "Las últimas porciones pesadas superan las estimaciones. ¿Querés consultar los pesos?"),
    "oil": ("有几餐用油量还没确认，油已经包含在菜里了吗？", "Falta confirmar el aceite en varias comidas. ¿Ya está incluido?"),
    "sauce": ("有几餐酱料待确认，已经算在整份里了吗？", "¿Las salsas pendientes ya están incluidas en el plato?"),
    "drink": ("有几餐饮料待确认，是另记了还是没有喝？", "¿Registraste las bebidas aparte o no las tomaste?"),
    "weekend": ("周末未确认的餐次更多，要先核对最近一次吗？", "Hay más comidas sin confirmar los fines de semana. ¿Revisamos la última?"),
    "trend": ("近期体重趋势与先前预测有差异，要先核对称重条件和记录吗？", "El peso difiere del pronóstico. ¿Revisamos las condiciones de pesaje y los registros?"),
}


def review(rows, checks, weights, today, forecast=None, dismissed=()):
    """28 completed local days. Optional forecast predicts final 7-day median."""
    days = [(today-timedelta(days=i)) for i in range(28,0,-1)]
    dates = {str(d) for d in days}
    window = [r for r in rows if r["date"] in dates]
    clean = unique(window)
    week = weekly(window, checks, today)
    sessions, pairs, pending = (defaultdict(list), defaultdict(list), defaultdict(set))
    meals = set()
    for r in clean:
        if r.get("removed"):
            continue
        day, kind = r["date"], r["kind"]
        if kind == "exercise":
            sid = r.get("session_key")
            if isinstance(sid,str) and sid.strip() and positive(r.get("burned")):
                segment = r.get("segment_key")
                if type(segment) not in (int,str) or not str(segment).strip():
                    segment = None
                sessions[day,sid].append(segment)
            continue
        if kind not in (*MEALS,"snacks") or not positive(r.get("calories")):
            continue
        meals.add((day,kind))
        for item in ("oil","sauce","drink"):
            if r.get(item+"_status") == "pending" or (
                    item == "oil" and "oil_status" not in r and r.get("oil_unconfirmed") is True):
                pending[item].add(day)
        context = (r.get("product_key"),r.get("vessel_key"))
        if (all(isinstance(v,str) and v.strip() for v in context)
                and r.get("unit")=="g" and r.get("weighed_confirmed") is True
                and positive(r.get("estimate_g")) and positive(r.get("measured_g"))):
            pairs[context,day].append(Decimal(str(r["measured_g"]))/Decimal(str(r["estimate_g"])))

    evidence = {}
    known = [0,0]
    active = [set(),set()]
    complete = 0
    conflicts = 0
    for d in days:
        day = str(d)
        group = int(d.weekday() >= 5)
        skipped = ((checks or {}).get(day) or {}).get("skipped")
        if not isinstance(skipped,(list,tuple,set)):
            skipped = []
        recorded = {k for k in MEALS if (day,k) in meals}
        conflicts += len(recorded.intersection(skipped))
        resolved = recorded.union(k for k in MEALS if k in skipped)
        known[group] += len(resolved)
        if resolved:
            active[group].add(day)
        complete += int(len(resolved)==3 and bool(recorded))
    if conflicts:
        evidence["conflict"] = dict(slots=conflicts)
    # Distinct explicit source segments are legitimate. Unknown IDs stay reviewable.
    repeats = sum(len(parts)>1 and (None in parts or len(set(parts))<len(parts))
                  for parts in sessions.values())
    if repeats:
        evidence["exercise"] = dict(shared_session_keys=repeats)

    daily = defaultdict(list)
    for (key,day), values in pairs.items():
        daily[key].append((day,median(values)))
    for values in daily.values():
        recent = sorted(values)[-3:]
        if len(recent)==3 and all(ratio >= Decimal("1.15") for _,ratio in recent):
            evidence["portion"] = dict(days=3, median_ratio=float(round(median(v for _,v in recent),3)))
            break
    for item, unresolved in pending.items():
        if len(unresolved)>=2:
            evidence[item] = dict(days=len(unresolved))
    if len(active[0])>=15 and len(active[1])>=4 and 2*known[0]-5*known[1] >= 30:
        evidence["weekend"] = dict(weekday_known=known[0],weekend_known=known[1],
                                   weekday_slots=60,weekend_slots=24)

    # Require a prediction frozen before the target week. Never infer metabolism.
    if (forecast and forecast.get("end")==str(days[-1]) and
            forecast.get("issued")==str(days[-8]) and positive(forecast.get("median_kg"))
            and complete>=25 and not conflicts):
        values = [weights[str(d)] for d in days[-7:] if positive(weights.get(str(d)))]
        if len(values)>=5:
            expected = forecast["median_kg"]
            gap = median([Decimal(str(v)) for v in values])-Decimal(str(expected))
            if abs(gap)*100 >= Decimal(str(expected)):
                evidence["trend"] = dict(measurements=len(values), difference_kg=float(round(gap,2)))

    code = next((k for k in PROMPTS if k in evidence and k not in dismissed),None)
    week.pop("next_action")  # One prompt at most, including when dismissed.
    return dict(week=week, evidence=evidence,
                question=dict(code=code,zh=PROMPTS[code][0],es=PROMPTS[code][1]) if code else None)
