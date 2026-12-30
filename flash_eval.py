"""Public calibration cases only. Offline by default. Never write to the diary.
python flash_eval.py [--flash ingredient|brand] [--ledger costs.json]
--flash explicitly uses an existing DEEPSEEK_API_KEY, no retries or fallback.
"""
import argparse
import json
import math
import os
import statistics
from pathlib import Path
from core import ask, parse_json
from label_eval import costs

# 2026-12-28. Hand transcribed separately from the app's food tables.
# FDA values are rounded reference portions, not exact analyses of individual foods.
FDA="https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/"
FRUIT=FDA+"raw-fruits-poster-text-version-accessible-version"
VEG=FDA+"nutrition-information-raw-vegetables"
# ID, query, edible grams, kcal, protein, carbs, fat, evidence.
CASES=(
    ("F01","生苹果",242,130,1,34,0,FRUIT),
    ("F02","banana crua",126,110,1,30,0,FRUIT),
    ("F03","uvas frescas",126,90,0,23,0,FRUIT),
    ("F04","生猕猴桃",148,90,1,20,1,FRUIT),
    ("F05","naranja fresca",154,80,1,19,0,FRUIT),
    ("F06","pera crua",166,100,1,26,0,FRUIT),
    ("V01","生西兰花",148,45,4,8,0.5,VEG),
    ("V02","zanahoria cruda",78,30,1,7,0,VEG),
    ("V03","couve-flor crua",99,25,2,5,0,VEG),
    ("V04","生芦笋",93,20,2,4,0,VEG),
    ("V05","pepino crudo",99,10,1,2,0,VEG),
    ("V06","aipo cru",110,15,0,4,0,VEG),
    ("B01","Conaprole Yogur Griego sin azúcar sabor natural (Uruguay)",170,169,11,14,7.7,
     "https://www.conaprole.uy/producto/yogur-griego-sin-azucar/"),
    ("B02","Schneck Panceta ahumada (Uruguay, 8 fetas)",40,103,7.9,0,7.9,
     "https://www.schneck.com.uy/productos/detalle/pancetaAhumada30"),
    ("B03","Schneck Salame Milán (Uruguay, 8 fetas)",40,193,5.4,0,19,
     "https://www.schneck.com.uy/productos/detalle/salameMilan65"),
)
FIELDS=("kcal","protein","carbs","fat")


def prompt(case):
    if len(case)>8:
        return ("按指定市场与规格估计实际摄入的整份营养，serving 表示标准份。返回 JSON，"
                "kcal 为千卡，protein、carbs、fat 为克。配方不明填 null，不用其他市场数据替代。"
                f"市场及商品 {case[1]}，实际用量 {case[2]} {case[8]}。")
    return ("只估计以下食物指定可食重量的营养。果蔬为生重。品牌配方不明时请留空，不用通用食品替代。"
            "返回 JSON，kcal 为整份千卡，protein、carbs、fat 为整份克数，未知填 null。"
            f"食物 {case[1]}，可食重量 {case[2]} g。")


def score(case,answer):
    result={"id":case[0],"complete":False}
    if not isinstance(answer,dict):
        return result
    for k,want in zip(FIELDS,case[3:7]):
        if want is None:
            continue
        value=answer.get(k)
        if type(value) not in (float,int) or not 0<=value<=50000 or not math.isfinite(value):
            continue
        result[k+"_error"]=round(value-want,5)
        if k=="kcal":
            result["ape"]=abs(value-want)*100/want
    result["complete"]=all(k+"_error" in result for k in FIELDS)
    return result


def summary(rows):
    errors=[r["ape"] for r in rows if "ape" in r]
    stats={"attempted":len(rows),"complete":sum(r["complete"] for r in rows),
           "kcal_count":len(errors),"mape_pct":statistics.mean(errors) if errors else None,
           "within_10pct":sum(e<=10 for e in errors)}
    for key in FIELDS:
        values=[abs(r[key+"_error"]) for r in rows if key+"_error" in r]
        stats[key+"_mae"]=statistics.mean(values) if values else None
        stats[key+"_count"]=len(values)
    return stats


def evaluate(group,channel,ledger,send=ask):
    events,rows=[],[]
    if group not in ("ingredient","brand","market") or channel["provider"]!="deepseek" or channel["model"]!="deepseek-flash":
        raise ValueError("Flash evaluation only")
    from market_reference import cases
    for case in (cases() if group=="market" else CASES):
        if group!="market" and (group=="brand") != case[0].startswith("B"):
            continue
        before=len(events)
        try:
            answer=parse_json(send(dict(text=channel,_meter=events.append),prompt(case),json_mode=True))
        except Exception:
            answer=None
        if len(events)==before:
            events.append({})
        rows.append(score(case,answer))
    totals=summary(rows)
    if group=="market":
        totals["full_reference_count"]=sum(None not in c[3:7] for c in cases())
        totals["markets"]={m:summary([r for r,c in zip(rows,cases()) if c[1][:2]==m])
                           for m in sorted({c[1][:2] for c in cases()})}
    return dict(group=group,requested=channel["model"],
                returned=sorted({str(e.get("returned_model") or "unknown") for e in events}),
                scores=rows,metrics=totals,cost=costs(events,ledger,accepted=totals["complete"]))


def offline():
    """Retrieval diagnostic. Never substitute the first result for a reviewed match."""
    import usda_catalog as usda
    for case in CASES:
        hits=usda.search(case[1],1)
        yield dict(id=case[0],query=case[1],candidate=hits[0]["name"] if hits else None)


# Explicit reviewed food identities. These IDs do not supply the FDA target values.
REFERENCES=dict(zip([c[0] for c in CASES[:12]],
                    "171688 173944 174683 168153 169097 169118 170379 170393 169986 168389 168409 169988".split()))


def baseline():
    """Compare SR Legacy per-100-g conversions to rounded FDA portions, not to a model."""
    import usda_catalog as usda
    rows=[]
    for c in CASES:
        if c[0] in REFERENCES:
            key=REFERENCES[c[0]]
            f=usda.product(key)
            prediction={k:v*c[2]/100 for k,v in zip(FIELDS,f["values"])}
            rows.append(dict(score(c,prediction),fdc=key,name=f["name"]))
    return dict(source="USDA SR Legacy vs FDA, not Flash",scores=rows,metrics=summary(rows))


def dish_probes():
    """Exploratory only. A candidate may be a correct match, manual review is required."""
    import usda_catalog as usda
    output={}
    for line in Path(__file__).with_name("eval_dishes.txt").read_text(encoding="utf8").splitlines():
        market,items=line.split(" ",1)
        examples=items.split("|")
        hits=[]
        for name in examples:
            results=usda.search(name,1,market=market)
            if results:
                hits.append({"query":name,"candidate":results[0]["name"],"id":results[0]["query"]})
        output[market]={"queries":len(examples),"review":hits,"empty":len(examples)-len(hits)}
    return output


def replay_photos():
    """Inject one controlled read error per field. No model or image accuracy claim."""
    import label_photos as lp
    variants=("control","swap_unit","energy_x10","fat_plus_one","omit_protein")
    groups={k:[] for k in variants}
    for key,columns in lp.ANSWERS.items():
        base,unit,kcal,kj,p,c,f=columns[0]
        original=dict(base=base,unit=unit,energy=kcal if kcal is not None else kj,
                      energy_unit="kcal" if kcal is not None else "kJ",protein=p,carbs=c,fat=f)
        groups["control"].append(lp.score(key,original))
        groups["swap_unit"].append(lp.score(key,dict(original,unit="ml" if unit=="g" else "g")))
        if original["energy"]:
            groups["energy_x10"].append(lp.score(key,dict(original,energy=original["energy"]*10)))
        if f is not None:
            groups["fat_plus_one"].append(lp.score(key,dict(original,fat=f+1)))
        groups["omit_protein"].append(lp.score(key,dict(original,protein=None)))
    return {k:lp.totals(rows) for k,rows in groups.items()}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--baseline",action="store_true")
    mode.add_argument("--photo-replay",action="store_true")
    mode.add_argument("--dishes",action="store_true")
    mode.add_argument("--flash",choices=["ingredient","brand","market"])
    cli.add_argument("--ledger",type=Path)
    args=cli.parse_args()
    if args.flash:
        if not os.environ.get("DEEPSEEK_API_KEY"):
            cli.error("No existing API key. No requests made.")
        ledger=json.loads(args.ledger.read_text()) if args.ledger else {}
        costs([],ledger)
        report=evaluate(args.flash,dict(provider="deepseek",model="deepseek-flash",key=os.environ["DEEPSEEK_API_KEY"]),ledger)
    elif args.photo_replay:
        report=replay_photos()
    else:
        report=baseline() if args.baseline else dish_probes() if args.dishes else list(offline())
    print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
