"""Offline, synthetic-only weekly quality and personal portion pilot."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite
from statistics import mean, median

from nutrition_quality import window_stats

MEALS = dict(breakfast="早餐", lunch="午餐", dinner="晚餐")


def positive(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def unique(rows):
    seen = {}
    for r in rows:
        key = r["id"]
        if not isinstance(key, str) or not key.strip():
            raise ValueError("missing id")
        if key in seen and (seen[key] != r or any(type(v) is not type(seen[key][k]) for k,v in r.items())):
            raise ValueError("resolve conflicting versions")
        seen[key] = r
    return list(seen.values())


def weekly(rows, checks, today):
    """One isolated account snapshot, local dates and stable event IDs."""
    days = [(today-timedelta(days=i)).isoformat() for i in range(7,0,-1)]
    rows = [r for r in rows if r["date"] in days and r["kind"] in (*MEALS,"snacks")]
    clean = unique(rows)
    stats = window_stats(clean, {}, today, 7, checks)
    seen = {(r["date"],r["kind"]) for r in clean
            if not r.get("removed") and positive(r.get("calories"))}
    counts, gaps = Counter(), []
    for day in days:
        skipped = ((checks or {}).get(day) or {}).get("skipped")
        if not isinstance(skipped,(list,tuple,set)):
            skipped = []
        for meal in MEALS:
            if (day,meal) in seen:
                counts["logged"] += 1
                counts["conflicts"] += int(meal in skipped)
            elif meal in skipped:
                counts["skipped"] += 1
            else:
                gaps.append((day,meal))
    action = "本周正餐状态均已注明。"
    if counts["conflicts"]:
        action = "同一餐既有记录又标记没吃，请先核对。"
    elif gaps:
        day, meal = gaps[-1]
        action = f"{day} 的{MEALS[meal]}吃了吗？可以补记或确认跳过。"
    return dict(logged=counts["logged"], skipped=counts["skipped"], unknown=len(gaps),
                conflicts=counts["conflicts"], repeats=len(rows)-len(clean),
                complete_days=stats["complete"], next_action=action,
                mean_kcal=None if counts["conflicts"] else stats["mean"])


@dataclass(frozen=True)
class Measure:
    id: str
    day: date
    account: str
    food: str  # product and preparation state
    vessel: str  # container and fill level
    amount: float
    unit: str = "g"
    confirmed: bool = True
    weighed: bool = True
    removed: bool = False


def predict(history, *, account, food, vessel, day, default_g):
    if not positive(default_g) or not all(isinstance(k,str) and k.strip() for k in (account,food,vessel)):
        raise ValueError("invalid context")
    rows = unique([vars(m) for m in history if m.account == account and m.day < day])
    eligible = [r for r in rows if r["food"] == food and r["vessel"] == vessel
                and r["unit"] == "g" and r["confirmed"] is True and r["weighed"] is True
                and r["removed"] is False and positive(r["amount"])
                and day-r["day"] <= timedelta(days=60)]
    dates = sorted({r["day"] for r in eligible})[-5:]
    daily = [median(r["amount"] for r in eligible if r["day"] == d) for d in dates]
    reason = "too_few_days"
    if len(daily) >= 3:
        reason = "stable" if max(daily)-min(daily) <= .2*median(daily) else "variable"
    return dict(default=default_g, recent=daily[-1] if daily else default_g,
                personal=median(daily) if reason == "stable" else default_g,
                days=len(dates), ask=reason != "stable", reason=reason)


def compare(history, trials):
    """Only earlier measurements inform predictions. Include fallbacks in overall error."""
    history = list(history)
    seen = {(m.account,m.id) for m in history}
    errors = {k:[] for k in ("default","recent","personal")}
    accepted = {k:[] for k in errors}
    asks = 0
    for m, default, kcal100 in trials:
        key = (m.account,m.id)
        if (key in seen or not m.id.strip() or m.unit != "g" or not positive(m.amount)
                or m.removed is not False or m.weighed is not True or m.confirmed is not True or not positive(kcal100)):
            raise ValueError("need independent weighed targets")
        seen.add(key)
        result = predict(history, account=m.account, food=m.food, vessel=m.vessel,
                         day=m.day, default_g=default)
        asks += result["ask"]
        for k in errors:
            delta = abs(result[k]-m.amount)
            errors[k].append((delta,delta*kcal100/100,delta > .1*m.amount))
            if not result["ask"]:
                accepted[k].append(errors[k][-1])

    def metrics(rows):
        if not rows:
            return None
        grams, energy, large = zip(*rows)
        return dict(mae_g=round(mean(grams),2), mae_kcal=round(mean(energy),2), over_10pct=sum(large))
    n = len(errors["default"])
    return dict(n=n, suggested_checks=asks, personal_coverage=(n-asks)/n if n else None,
                matched_suggestions={k:metrics(v) for k,v in accepted.items()},
                **{k:metrics(v) for k,v in errors.items()})


def demo():
    start = date(2026,12,21)
    rows = [dict(id=f"{i}-{k}", date=str(start+timedelta(days=i)),kind=k,calories=500)
            for i in range(7) for k in MEALS if i<5 or k!="dinner"]
    checks = {str(start+timedelta(days=5)):dict(skipped=["dinner"])}
    report = weekly(rows+rows[:1],checks,start+timedelta(days=7))
    history, trials = [], []
    for j,(series,actual) in enumerate([([195,200,208],201),([105,110,115],116),
            ([120,180,240],235),([170,170],172),([150,155,150],190),([210,215,205],140)]):
        for i,g in enumerate(series):
            history.append(Measure(str(i),start+timedelta(days=i),str(j),"grain-cooked","A",g))
        target = Measure("holdout",start+timedelta(days=6),str(j),"grain-cooked","B" if j==5 else "A",actual)
        trials.append((target,150,130))
    return report, compare(history,trials)


if __name__ == "__main__":
    week, score = demo()
    print("模拟周报 · 仅用于验证程序")
    print("正餐已记 {logged}，确认跳过 {skipped}，待核实 {unknown}，重复事件已过滤 {repeats}。".format(**week))
    print("完整记录 {complete_days} 天。{next_action}".format(**week))
    print(score)
