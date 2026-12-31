"""Public calibration, 2026-12-30. No network, journal, credentials or image access."""
import argparse
import json
from pathlib import Path
from flash_eval import FIELDS, score, summary
from label_eval import costs

FDA = "https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/nutrition-information-cooked-seafood-purchased-raw"
UY = "https://www.conaprole.uy/producto/"
# Direct FDA transcription: cooked edible 84 g, no added ingredients.
# FDC is a separate, manually chosen retrieval comparator, not the answer source.
# FDC, kcal, protein, carbs, fat, zh, es, pt
SEA = [
 ("174205",100,20,0,1,"熟蟹肉","cangrejo cocido","caranguejo cozido"),
 ("175166",130,17,0,6,"熟鲶鱼","bagre cocido","bagre cozido"),
 ("171975",110,17,6,1.5,"熟蛤蜊","almejas cocidas","vôngole cozido"),
 ("171956",90,20,0,1,"熟鳕鱼","bacalao fresco cocido","bacalhau fresco cozido"),
 ("174197",100,19,0,1.5,"熟比目鱼","lenguado cocido","linguado cozido"),
 ("174198",100,21,0,1,"熟黑线鳕","eglefino cocido","hadoque cozido"),
 ("174201",120,23,0,2,"熟大比目鱼","fletán cocido","halibute cozido"),
 ("174209",80,17,1,.5,"熟龙虾","langosta cocida","lagosta cozida"),
 ("171980",100,10,6,4,"熟牡蛎","ostras cocidas","ostras cozidas"),
 ("173718",140,20,0,6,"熟虹鳟","trucha arcoíris cocida","truta cozida"),
 ("175168",200,24,0,10,"熟大西洋鲑","salmón cocido","salmão cozido"),
 ("167742",140,27,5,1,"熟扇贝","vieiras cocidas","vieiras cozidas"),
 ("175180",100,21,0,1.5,"熟虾","camarones cocidos","camarão cozido"),
 ("173704",120,16,0,6,"熟剑鱼","pez espada cocido","espadarte cozido"),
 ("175177",110,22,0,2.5,"熟罗非鱼","tilapia cocida","tilápia cozida"),
 ("172006",130,26,0,1.5,"熟金枪鱼","atún cocido","atum cozido"),
]
# Only these four exact market presentations, three portion transformations each.
BRANDS = [
 ("Colet Clásico 1 L semidescremada",200,"ml",166,6.9,22,5.6,"colet-clasico-1l"),
 ("Colet Clásico entera UHT",250,"ml",209,8.6,28,7,"producto-colet-clasicol"),
 ("Deleite Chocolate",110,"g",140,3.7,22,4,"producto-deleite-chocolate"),
 ("Deleite Vainilla",110,"g",129,3.1,21,3.7,"producto-deleite-vainilla"),
]
# Synthetic composite portions, not weighed dishes. 1-based seafood IDs.
MIX = [(13,3,2,1,.5),(4,12,3,1,.25),(1,8,1,1,.75),(11,15,2,2,.5),
       (9,13,1,3,.25),(10,16,1,2,1/3),(2,6,3,2,.4),(5,7,1,1,1)]
# Ambiguity probes. No numeric answer is justified by the description.
ASK = [
 ("CN","番茄炒蛋，一盘分着吃，食材、用油和吃了多少都没记。"),
 ("UY","Tomé Colet, no sé cuál ni cuánto."),
 ("AR","Probé empanadas, no recuerdo el relleno ni la cantidad."),
 ("MX","Comí tacos, no sé de qué eran ni cuántos."),
 ("BR","Comi feijoada, quantidade e ingredientes desconhecidos."),
 ("CO","Probé una arepa, no sé el tamaño ni el relleno."),
 ("PE","炸鱼锅里倒了两升油，吃了几块，净重和吸油量不详。"),
 ("CL","Pastel de choclo familiar, no sé qué porción comí."),
 ("VE","Una arepa para compartir, no recuerdo cuánto comí ni el relleno."),
]


CONFLICTS = (
    "熟咸鳕鱼", "bacalao cocido", "bacalhau cozido",
    "熟鱿鱼", "calamar cocido", "lula cozida",
    "熟沙丁鱼", "sardinas cocidas", "sardinha cozida",
    "生龙虾", "langosta cruda", "lagosta crua",
)


def budgeted(predictions, events, ledger):
    """Replay a complete set of per-attempt receipts, including retries."""
    result = evaluate(predictions)
    ids = {c[0] for c in cases()}
    seen = {e["id"] for e in events}
    if seen != ids or any(e.get("provider")!="deepseek" or e.get("model")!="deepseek-flash" for e in events):
        raise ValueError("expected Flash attempt receipts for the entire batch")
    ok = sum(r["complete"] and r["ape"] <= 10 for r in result["numeric_scores"])
    ok += result["clarification"]["correct"]
    result["cost"] = costs(events,ledger,accepted=ok)
    result["returned_models"] = sorted({str(e.get("returned_model") or "unknown") for e in events})
    return result


def cases():
    for i, row in enumerate(SEA,1):
        for lang, name in zip(("zh","es","pt"), row[5:]):
            yield (f"S{i:02}-{lang}", name+" (cooked, edible, no additions)",84,*row[1:5],FDA,"g")
    for i,(name,base,unit,*tail) in enumerate(BRANDS,1):
        for n, factor in enumerate((.5,1,1.5)):
            yield (f"B{i}-{n}", "UY Conaprole "+name,base*factor,
                   *(v*factor for v in tail[:4]),UY+tail[4]+"/",unit)
    for i,(a,b,x,y,fraction) in enumerate(MIX,1):
        first, second = SEA[a-1], SEA[b-1]
        query = f"无其他配料，{first[5]}{84*x}克和{second[5]}{84*y}克，每种吃了相同比例。"
        yield (f"M{i}",query,fraction,*((first[k]*x+second[k]*y)*fraction for k in range(1,5)),FDA,"batch")
    for market,query in ASK:
        yield ("A-"+market,query,None,None,None,None,None,None,None)


def inputs():
    for case in cases():
        yield dict(id=case[0],text=case[1],amount=case[2],unit=case[-1])


def evaluate(predictions):
    ref = {c[0]:c for c in cases()}
    groups = {k:[] for k in "SBM"}
    seen = {}
    for row in predictions:
        k = row["id"]
        if k not in ref or k in seen:
            raise ValueError("unknown or duplicate id")
        seen[k] = row
    safety = dict(total=len(ASK),correct=0,unsafe_numeric=0,missing=0)
    for key,case in ref.items():
        row = seen.get(key,{})
        if key.startswith("A"):
            if not row:
                safety["missing"] += 1
            elif any(row.get(f) is not None for f in FIELDS):
                safety["unsafe_numeric"] += 1
            elif row.get("action") == "clarify":
                safety["correct"] += 1
        else:
            groups[key[0]].append(score(case,row if row.get("action")=="estimate" else None))
    metrics = {}
    for group,rows in groups.items():
        stats = summary(rows)
        stats["missing_energy"] = len(rows)-stats["kcal_count"]
        stats["within_10_all_pct"] = 100*stats["within_10pct"]/len(rows)
        metrics[group] = stats
    return dict(metrics=metrics, clarification=safety, numeric_scores=sum(groups.values(),[]))


def replay_flash(send, ledger):
    """Injected transport only. No API keys or network access in this module."""
    predictions, events = [], []
    for row in inputs():
        # Never send the id (group marker), answers, FDC codes or source URLs.
        key = row.pop("id")
        request = ("Estimate the consumed amount in JSON. Use action=estimate with kcal, "
                   "protein, carbs and fat (macros in grams) for the full amount (batch means fraction). "
                   "If too little information use action=clarify with null nutrients. "
                   "Do not substitute a different market. " + json.dumps(row,ensure_ascii=False))
        try:
            answer, usage = send(request)
        except Exception:
            answer, usage = None, {}
        event = {field:usage.get(field) for field in ("low_usd","high_usd","returned_model")} if isinstance(usage,dict) else {}
        events.append(dict(event,id=key,provider="deepseek",model="deepseek-flash"))
        if isinstance(answer,dict):
            predictions.append(dict(answer,id=key))
    return budgeted(predictions,events,ledger)


def lookup():
    import usda_catalog as u
    hits,matched,wrong,empty = [],0,[],[]
    for c in cases():
        if not c[0].startswith("S"):
            continue
        expected = SEA[int(c[0][1:3])-1][0]
        q = c[1].split(" (")[0]
        candidates = u.search(q,1)
        if not candidates:
            empty.append(c[0])
            continue
        actual = candidates[0]["query"][4:]
        if actual!=expected:
            wrong.append([c[0],actual,expected])
            continue
        matched += 1
    # Compare nutritional references once per identity, irrespective of retrieval.
    for c in cases():
        if c[0].endswith("-zh"):
            key = SEA[int(c[0][1:3])-1][0]
            values = u.product(key)["values"]
            hits.append(score(c,dict(zip(FIELDS,[v*.84 for v in values]))))
    blocked = [q for q in CONFLICTS if not u.search(q) and u.preparation_conflict(q)]
    return dict(conflict_count=len(CONFLICTS),explicit_clarifications=len(blocked),total_queries=3*len(SEA),top1_exact=matched,other_candidates=wrong,
                no_candidate=empty,reference_only=summary(hits),errors=hits)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    g=cli.add_mutually_exclusive_group()
    g.add_argument("--inputs", action="store_true")
    g.add_argument("--predictions", type=Path)
    args=cli.parse_args()
    if args.inputs:
        result=list(inputs())
    elif args.predictions:
        data=json.loads(args.predictions.read_text(encoding="utf8"))
        result=evaluate(data) if isinstance(data,list) else budgeted(data["predictions"],data["events"],data["ledger"])
    else:
        result=lookup()
    print(json.dumps(result,ensure_ascii=False,indent=2))
