"""Synthetic-only paired comparisons. No model calls, personal inputs or target updates."""
from datetime import date, timedelta
from statistics import mean, median
import json

from diary_review import review, MEALS
from portion_stress import cases, evaluate
from personal_trial import positive


def portions():
    # New deterministic paths, same generator as the original stress test.
    out = evaluate(cases(n=125, seed=20270102))
    total = out["all"]
    return dict(total=total, by_scenario=out["groups"],
                extra_rule_checks=total["checks"],
                mae_gain_g=round(total["recent"]["mae_g"]-total["personal"]["mae_g"], 2),
                rule_beats_recent=total["wins"] > total["losses"] and
                total["personal"]["mae_g"] < total["recent"]["mae_g"])


def weekly(days):
    values = [x for x in days if positive(x)]
    return median(values) if len(values) >= 5 else None


def freeze(past):
    """Use only the prior three weeks. All methods abstain on the same incomplete windows."""
    if len(past) != 21:
        raise ValueError("expected 21 days")
    a,b,c = (weekly(past[i:i+7]) for i in (0,7,14))
    if None in (a,b,c):
        return None
    return dict(last=c, linear=2*c-b, smoothed=c+(c-a)/2)


def backtest(series):
    if len(series) < 28 or len(series)%7:
        raise ValueError("expected four or more full calendar weeks")
    errors = {key:[] for key in ("last","linear","smoothed")}
    refused = missing = flags = paired_flags = 0
    for t in range(21,len(series),7):
        forecasts = freeze(series[t-21:t])
        target = weekly(series[t:t+7])
        refused += forecasts is None
        missing += target is None
        if forecasts is None or target is None:
            continue
        for k,v in forecasts.items():
            errors[k].append(abs(v-target))
        # Exercise actual read-only prompt with synthetic complete meals.
        today = date(2026,1,1)+timedelta(days=t+7)
        day = lambda i: str(today-timedelta(days=i))
        rows = [dict(date=day(i), id=f"{i}-{m}", kind=m, calories=500)
                for i in range(1,29) for m in MEALS]
        weights = {day(i):series[t+7-i] for i in range(1,8)}
        f = dict(issued=day(8),end=day(1),median_kg=forecasts["smoothed"])
        flags += "trend" in review(rows,{},weights,today,forecast=f)["evidence"]
        paired_flags += "trend" in review(rows[:15],{},weights,today,forecast=f)["evidence"]
    n = len(series)//7-3
    def metrics(values):
        if not values:
            return None
        return dict(mae_kg=round(mean(values),4),
                    within_half_kg=round(mean(v<=.5+1e-10 for v in values),4))
    return dict(windows=n, scored=len(errors["last"]), refused=refused, missing=missing,
                refusal_rate=round(refused/n,4), flags=flags, sparse_diary_flags=paired_flags,
                metrics={k:metrics(v) for k,v in errors.items()})


def scenarios():
    weeks = range(16)
    for name,levels in dict(flat=[75]*16, drift=[75-i*.2 for i in weeks],
                            reversal=[75-abs(8-i)*.3 for i in weeks],
                            shock=[75+int(i==8)*2 for i in weeks],
                            gaps=[None if i in (4,11) else 75 for i in weeks]).items():
        yield name, [None if v is None else round(v+j*.02,3) for v in levels for j in range(-3,4)]


if __name__ == "__main__":
    print(json.dumps(dict(synthetic=True, portions=portions(),
                          trends={k:backtest(v) for k,v in scenarios()}), indent=2))
