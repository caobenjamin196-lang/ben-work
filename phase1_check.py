"""Offline first-pass screen. No model calls, diary access, or release approval."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from food_markets import MARKETS
import usda_catalog as usda

PROBES = Path(__file__).with_name("phase1_probes.txt")


def load(raw):
    """Market|query|English USDA tokens separated by spaces or /|kcal range, or 无."""
    rows, seen, counts = [], set(), Counter()
    for i,line in enumerate(raw.decode("utf-8-sig").splitlines(),1):
        fields = [x.strip() for x in line.split("|")]
        if len(fields) not in (3,4):
            raise ValueError(f"bad column count at line {i}")
        market,query,cues = fields[:3]
        key = usda.norm(query)
        if market not in MARKETS or not key or key in seen or len(query)>160:
            raise ValueError(f"bad market, empty or duplicate query at line {i}")
        seen.add(key)
        gold = None
        if cues != "无":
            if len(fields)!=4 or not re.fullmatch(r"[a-zA-Z0-9 /]+",cues):
                raise ValueError(f"bad cues at line {i}")
            tokens = set(usda.norm(cues).split())
            if not tokens or not re.fullmatch(r"[0-9]+(?:[.][0-9]+)?-[0-9]+(?:[.][0-9]+)?",fields[3]):
                raise ValueError(f"bad range at line {i}")
            lo,hi = map(float,fields[3].split("-"))
            if not 0<=lo<=hi<=1000:
                raise ValueError(f"invalid bounds at line {i}")
            gold = {code for code,(_,v,name,_) in usda.index().items()
                    if lo<=v[0]<=hi and tokens<=set(name.split())}
            if not gold:
                raise ValueError(f"no USDA reference at line {i}")
        elif len(fields)!=3:
            raise ValueError(f"unexpected negative range at line {i}")
        counts[market,gold is None]+=1
        rows.append((i,market,query,gold))
    if any(counts[m,False]!=17 or counts[m,True]!=3 for m in MARKETS):
        raise ValueError("expected 17 ingredients and 3 negatives per market")
    return rows


def summarize(rows):
    counts=Counter(r["result"] for r in rows)
    positives=sum(counts[k] for k in ("first","later","wrong","empty"))
    hit=counts["first"]+counts["later"]
    wrong=counts["wrong"]
    return dict(positive=positives,top1=counts["first"],top5=hit,empty=counts["empty"],
                wrong_nonempty=wrong,negative_empty=counts["abstain"],negative_false=counts["substitute"],
                top5_pct=round(hit*100/positives,2),wrong_pct=round(wrong*100/positives,2),
                retrieval_target_met=hit*100>=85*positives and wrong*100<=5*positives)


def evaluate(raw,search=usda.search):
    rows=[]
    for i,market,q,gold in load(raw):
        hits=[r["query"] for r in search(q,5,market=market)[:5]]
        if gold is None:
            outcome="substitute" if hits else "abstain"
        else:
            rank=next((n for n,h in enumerate(hits,1) if h.startswith("FDC:") and h[4:] in gold),None)
            outcome="first" if rank==1 else "later" if rank else "wrong" if hits else "empty"
        rows.append(dict(line=i,market=market,result=outcome))
    markets={m:summarize([r for r in rows if r["market"]==m]) for m in MARKETS}
    return dict(dataset_sha256=hashlib.sha256(raw).hexdigest(),scope="offline_screen_only",
                totals=summarize(rows),markets=markets,
                review=[r for r in rows if r["result"] in ("wrong","empty","substitute","later")])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probes",type=Path,nargs="?",default=PROBES)
    opts=parser.parse_args()
    print(json.dumps(evaluate(opts.probes.read_bytes()),indent=2))
