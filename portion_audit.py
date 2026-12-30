"""Score independent net weights by anonymous sample id. No network or journal access."""
import csv
import json
import math
import statistics
import sys


def read(path,fields):
    rows={}
    with open(path,encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=fields:
            raise ValueError("unexpected schema")
        for r in reader:
            if not r["id"] or r["id"] in rows or None in r:
                raise ValueError("blank or duplicate ID / extra columns")
            rows[r["id"]]=r
    return rows


def weight(x):
    g=float(x)
    if not math.isfinite(g) or not 0<g<=10000:
        raise ValueError("invalid net grams")
    return g


def evaluate(truth,predictions):
    ref=read(truth,["id","market","basis","measured_g"])
    pred=read(predictions,["id","estimated_g"])
    if pred.keys()-ref.keys():
        raise ValueError("unknown prediction")
    groups={"all":[]}
    for k,r in ref.items():
        if r["basis"]!="weighed_edible" or r["market"] not in "CN UY AR MX CO BR CL VE PE".split():
            raise ValueError("expected independently weighed edible mass and supported country")
        actual=weight(r["measured_g"])
        raw=pred.get(k,{}).get("estimated_g","")
        pair=(actual,weight(raw) if raw else None)
        groups["all"].append(pair)
        groups.setdefault(r["market"],[]).append(pair)
    def summary(rows):
        pairs=[(a,b) for a,b in rows if b is not None]
        return dict(total=len(rows),matched=len(pairs),missing=len(rows)-len(pairs),
                    coverage=len(pairs)/len(rows) if rows else None,
                    mae_g=statistics.mean(abs(a-b) for a,b in pairs) if pairs else None,
                    bias_g=statistics.mean(b-a for a,b in pairs) if pairs else None,
                    mape_pct=statistics.mean(abs(a-b)/a*100 for a,b in pairs) if pairs else None)
    return {k:summary(v) for k,v in groups.items()}


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),indent=2,allow_nan=False))
