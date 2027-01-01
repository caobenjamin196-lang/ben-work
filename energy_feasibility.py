"""Offline research audit. No account, external service or diet changes."""
from datetime import date, timedelta
import json
from nutrition_quality import window_stats

# Published group means only, kcal/day. Self-report vs energy intake by
# intake-balance (NOT raw DLW expenditure). PMC13218615, Results.
VISITS = (("CR", 0, 2129, 2436), ("AL", 0, 2070, 2440),
          ("CR", 12, 1815, 2148), ("AL", 12, 1985, 2238))


def group_gaps():
    return [dict(group=arm, month=month, gap_kcal_day=balance-reported,
                 gap_pct=round(100*(balance-reported)/balance,1))
            for arm, month, reported, balance in VISITS]


def replay(span, daily, missing_dinners=0):
    """Purely synthetic. Only logged fields are visible to the app."""
    today = date(2026,12,31)
    weights, rows = {}, []
    for i in range(span):
        day = (today-timedelta(days=i+1)).isoformat()
        weights[day] = 75
        for kind, share in (("breakfast",.25),("lunch",.40),("dinner",.35)):
            if kind == "dinner" and i < missing_dinners:
                continue
            rows.append(dict(date=day, kind=kind, calories=share*daily))
    return window_stats(rows,weights,today,span)


def audit():
    # The two worlds have the same observable rows and different latent intake.
    # Nothing here estimates how often either world occurs.
    cases = []
    for span in (30,90):
        for latent, omitted in ((2000,0),(2300,300)):
            result = replay(span,latent-omitted)
            cases.append(dict(days=span, assumed_unlogged=omitted,
                              complete=result["complete"], recorded_reference=result["stable_intake"]))
    return dict(published_group_gaps=group_gaps(), synthetic_only=cases)


if __name__ == "__main__":
    print(json.dumps(audit(),indent=2))
