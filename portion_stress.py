"""Synthetic stress test of d40613a, not a clinical or real-user benchmark."""
from datetime import date, timedelta
from random import Random
from statistics import mean
import json

from personal_trial import Measure, predict

GROUPS = ("stable", "one_off", "new_habit", "drift", "sparse", "new_bowl", "first", "surprise")
METHODS = ("default", "recent", "personal")
DAY = date(2026, 12, 29)


def cases(n=100, seed=20270101):
    """Pair identical prior histories across scenarios with different future outcomes."""
    rng = Random(seed)
    for i in range(n):
        default = rng.choice([80, 150, 220, 300])
        base = default * rng.uniform(.7, 1.4)
        kcal100 = rng.choice([45, 105, 170, 260])
        shift = rng.choice([-.35, .35])
        noise = [rng.uniform(.94, 1.06) for _ in range(6)]
        for group in GROUPS:
            sequence = [1.] * 6
            if group in ("one_off", "new_habit"):
                sequence[4] += shift
            if group in ("new_habit", "surprise", "new_bowl"):
                sequence[5] += shift
            if group == "drift":
                sequence = [1 + shift*j/5 for j in range(6)]
            grams = [round(base*x*z, 1) for x,z in zip(sequence,noise)]
            start = {"first":5, "sparse":3}.get(group,0)
            history = [Measure(str(j),DAY-timedelta(days=5-j),str(i),"meal","A",grams[j])
                       for j in range(start,5)]
            target = Measure("later",DAY,str(i),"meal","B" if group=="new_bowl" else "A",grams[5])
            yield group, history, target, default, kcal100


def evaluate(rows):
    results = []
    for group, history, target, default, density in rows:
        if any(r.day >= target.day or r.id == target.id for r in history):
            raise ValueError("history must precede holdout")
        p = predict(history, account=target.account,food=target.food,vessel=target.vessel,
                    day=target.day,default_g=default)
        errors = {k:abs(p[k]-target.amount) for k in METHODS}
        results.append((group,p["ask"],target.amount,density,errors))

    def summary(items):
        if not items:
            return None
        scores = {}
        for method in METHODS:
            scores[method] = dict(
                mae_g=round(mean(e[method] for *_,e in items),2),
                mae_kcal=round(mean(e[method]*d/100 for *_,d,e in items),2),
                over_10pct=sum(e[method] > a*.1+1e-9 for _,_,a,_,e in items))
        diff = [round(e["personal"]-e["recent"],8) for *_,e in items]
        return dict(n=len(items), checks=sum(x[1] for x in items),
                    wins=sum(x<0 for x in diff), ties=diff.count(0), losses=sum(x>0 for x in diff),
                    **scores)

    return dict(all=summary(results), suggested=summary([r for r in results if not r[1]]),
                fallback=summary([r for r in results if r[1]]),
                groups={g:summary([r for r in results if r[0]==g]) for g in GROUPS})


if __name__ == "__main__":
    print(json.dumps(evaluate(cases()),indent=2))
