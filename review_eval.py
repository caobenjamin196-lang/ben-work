"""Local prompt evaluation. Run and score are separate; never emit raw inputs."""
import argparse
import json
import math
from datetime import date
from pathlib import Path
from diary_review import PROMPTS, review


def strict_object(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def validate(case):
    def number(v):
        return type(v) in (float,int) and math.isfinite(v) and v>=0

    def iso(v):
        return isinstance(v,str) and date.fromisoformat(v).isoformat()==v

    def codes(v, allowed):
        return isinstance(v,list) and all(isinstance(k,str) and k in allowed for k in v)

    def check(ok):
        if not ok:
            raise ValueError("invalid case")

    required={"rows","today","checks","weights"}
    check(isinstance(case,dict) and required<=case.keys()<=required|{"forecast","dismissed"})
    check(iso(case["today"]) and isinstance(case["rows"],list))
    check(codes(case.get("dismissed",[]),PROMPTS))
    strings={"id","product_key","vessel_key","session_key","unit","oil_status","sauce_status","drink_status"}
    numbers={"calories","burned","estimate_g","measured_g"}
    flags={"removed","weighed_confirmed","oil_unconfirmed"}
    for row in case["rows"]:
        check(isinstance(row,dict) and {"id","date","kind"}<=row.keys())
        check(row.keys()<=strings|numbers|flags|{"date","kind","segment_key"})
        check(iso(row["date"]) and row["kind"] in ("breakfast","lunch","dinner","snacks","exercise"))
        check(all(isinstance(row[k],str) and row[k].strip() for k in strings & row.keys()))
        check(all(number(row[k]) for k in numbers & row.keys()))
        check(all(type(row[k]) is bool for k in flags & row.keys()))
        check(type(row.get("segment_key",0)) in (int,str,bool,type(None)))
    check(isinstance(case["checks"],dict) and isinstance(case["weights"],dict))
    for day,info in case["checks"].items():
        check(iso(day) and isinstance(info,dict) and info.keys()=={"skipped"})
        check(codes(info["skipped"],("breakfast","lunch","dinner")))
    check(all(iso(d) and number(v) for d,v in case["weights"].items()))
    f=case.get("forecast")
    if f is not None:
        check(isinstance(f,dict) and f.keys()=={"issued","end","median_kg"})
        check(iso(f["issued"]) and iso(f["end"]) and number(f["median_kg"]))


def read(path):
    data = {}
    for line in Path(path).read_text(encoding="utf8").splitlines():
        r = json.loads(line,object_pairs_hook=strict_object)
        if not isinstance(r,dict) or "id" not in r:
            raise ValueError("missing ID")
        key = r.pop("id")
        if not isinstance(key,str) or not key.strip() or key in data:
            raise ValueError("invalid or duplicate case id")
        data[key] = r
    if not data:
        raise ValueError("empty input")
    return data


def predict(cases, engine=review):
    out = {}
    for key, case in cases.items():
        validate(case)
        args = dict(case,today=date.fromisoformat(case["today"]))
        question = engine(**args)["question"]
        out[key] = {"code":question["code"] if question else None}
    return out


def score(labels, predictions):
    if not labels or labels.keys()!=predictions.keys():
        raise ValueError("require all cases, including silent responses")
    hits = wrong = silent = false = quiet = 0
    for key, truth in labels.items():
        if not isinstance(truth,dict) or truth.keys()!={"acceptable"} or not isinstance(predictions[key],dict) or predictions[key].keys()!={"code"}:
            raise ValueError("unexpected scoring fields")
        targets = truth["acceptable"]
        pred = predictions[key]["code"]
        if not isinstance(targets,list) or any(not isinstance(x,str) or x not in PROMPTS for x in targets):
            raise ValueError("bad reference")
        if pred is not None and (not isinstance(pred,str) or pred not in PROMPTS):
            raise ValueError("bad prediction")
        if not targets:
            if pred is None:
                quiet += 1
            else:
                false += 1
        elif pred in targets:
            hits += 1
        elif pred is None:
            silent += 1
        else:
            wrong += 1
    def ratio(x,n):
        return round(x/n,4) if n else None
    asked = hits+false+wrong
    return dict(n=len(labels),asked=asked,hits=hits,wrong_topic=wrong,
                false_prompts=false,correct_silence=quiet,missed_silent=silent,
                false_positive_rate=ratio(false,false+quiet),
                missed_or_wrong_rate=ratio(silent+wrong,hits+silent+wrong),
                relevant_per_prompt=ratio(hits,asked))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode",choices=("run","score"))
    cli.add_argument("source")
    cli.add_argument("predictions")
    args = cli.parse_args()
    try:
        if args.mode=="run":
            results = predict(read(args.source))
            with open(args.predictions,"x",encoding="utf8") as f:
                for key, result in results.items():
                    print(json.dumps(dict(id=key,**result)),file=f)
        else:
            print(json.dumps(score(read(args.source),read(args.predictions)),indent=2))
    except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError):
        cli.exit(2,"Invalid evaluation input or output. Check schema, IDs and paths locally.\n")
