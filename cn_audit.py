"""Validate read-only coverage and emit a deduplicated gap list."""
import csv
import json
from collections import Counter
from cn_index import INDEX, SPECIAL, FOOD, Query, lookup


def run():
    gaps=Counter()
    names=set()
    paired=0
    total=0
    count=0
    with open("coverage.csv","w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["菜名","版本","来源","原料克数","缺少营养映射","需手填重量","确认后可算"])
        for d,items in INDEX.items():
            for i,r in items.items():
                total+=1
                gaps.update(r["missing"])
                paired+=len(r["sources"])==2
                q=Query(dish=d,variant=i,grams=r["grams"],oil_g=0,sugar_g=0,fraction=1.,checked=True,net_oil_confirmed=True)
                ok=lookup(q)["status"]=="estimate"
                if ok:
                    names.add(d)
                    count+=1
                w.writerow([d,i,"".join(r["sources"])," / ".join(f"{x} {g}" for x,g in r["grams"].items()),
                            "、".join(r["missing"]),"、".join(sorted(SPECIAL.keys()&r["grams"].keys())),int(ok)])
    return dict(source_names=len(INDEX),variants=total,shared_by_both=paired,proxy_names=len(FOOD),
                computable_names=len(names),computable_variants=count,missing_by_variant=gaps.most_common())


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
