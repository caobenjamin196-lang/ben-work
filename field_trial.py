"""Offline paired trial summary. Inputs belong outside the repository."""
import json
import math
import re
import sys
from statistics import mean


def require(valid):
    if not valid:
        raise ValueError("invalid anonymous trial")


def grams(x):
    return type(x) in (float,int) and 0 < x <= 10000


def aggregate(plan, outcomes, weights):
    # Each pair represents one participant and two distinct, comparable meals.
    require(plan and len(plan)%2 == 0)
    require(outcomes.keys() <= plan.keys() and weights.keys() <= plan.keys())
    arms = {"direct":[], "ask":[]}
    pairs = {}
    for key, assignment in plan.items():
        require(assignment.keys()=={"pair","arm","recent_g"})
        pair,arm,recent = (assignment[k] for k in ("pair","arm","recent_g"))
        require(isinstance(pair,str) and re.fullmatch("[A-Za-z0-9_-]{1,40}",pair))
        require(arm in arms and grams(recent))
        group = pairs.setdefault(pair,{})
        require(arm not in group)
        measured = weights.get(key,{}).get("weighed_g")
        if key in weights:
            require(weights[key].keys()=={"weighed_g"} and grams(measured))
        event = outcomes.get(key)
        status = "missing"
        error = seconds = edit = gain = None
        if event is not None:
            require(event.keys()=={"status","final_g","seconds"})
            status,final,seconds = (event[k] for k in ("status","final_g","seconds"))
            require(status in ("saved","abandoned","unanswered"))
            require(type(seconds) in (int,float) and 0 <= seconds <= 86400 and math.isfinite(seconds))
            if status=="saved":
                require(grams(final))
                edit = final != recent
                if measured is not None:
                    error = abs(final-measured)
                    gain = abs(recent-measured)-error
            else:
                require(final is None and (status!="unanswered" or arm=="ask"))
        group[arm] = error
        arms[arm].append((status,error,seconds,edit,gain))
    require(all(set(g)==set(arms) for g in pairs.values()))
    for pair in pairs:
        require(len({v["recent_g"] for v in plan.values() if v["pair"]==pair})==1)

    def avg(values):
        xs=[v for v in values if v is not None]
        return round(mean(xs),3) if xs else None

    def stats(rows):
        status,errors,times,edits,gains=zip(*rows)
        return dict(assigned=len(rows),saved=status.count("saved"),
                    missing=status.count("missing"),abandoned=status.count("abandoned"),
                    abandonment_per_assigned=round(status.count("abandoned")/len(rows),4),
                    saved_per_assigned=round(status.count("saved")/len(rows),4),
                    unanswered=status.count("unanswered"),edited=edits.count(True),
                    timed=sum(t is not None for t in times),mean_seconds=avg(times),
                    scored=sum(e is not None for e in errors),mae_g=avg(errors),
                    mean_error_reduction_g=avg(gains))
    # Never infer successful prompts for missing event rows.
    deltas=[g["direct"]-g["ask"] for g in pairs.values() if None not in g.values()]
    return dict(pairs=len(pairs),scored_pairs=len(deltas),paired_advantage_g=avg(deltas),
                prompts_shown=sum(r[0]!="missing" for r in arms["ask"]),
                **{k:stats(rows) for k,rows in arms.items()})


def strict(pairs):
    obj=dict(pairs)
    require(len(obj)==len(pairs))
    return obj


def load(path):
    data={}
    with open(path,encoding="utf8") as f:
        for line in f:
            row=json.loads(line,object_pairs_hook=strict)
            require(isinstance(row,dict))
            key=row.pop("id")
            require(isinstance(key,str) and re.fullmatch("[A-Za-z0-9_-]{1,40}",key) and key not in data)
            data[key]=row
    return data


if __name__=="__main__":
    try:
        require(len(sys.argv)==4)
        print(json.dumps(aggregate(*(load(p) for p in sys.argv[1:])),indent=2,allow_nan=False))
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        sys.exit("Invalid trial files. Check schema and assignment IDs locally.")
