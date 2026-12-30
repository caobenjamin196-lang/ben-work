"""Build trilingual search candidates for review, never automatic nutrition matches."""
import csv
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
import usda_catalog as u

ROOT=Path(__file__).parent
LANGS=("zh","es","pt")
GROUPS=set("Beef Pork Chicken Turkey Veal Lamb Fish Beans Squash Potatoes Corn Peppers Cabbage Peas Mushrooms Broccoli Onions Asparagus Cauliflower Carrots Pumpkin Okra Soybeans Milk Yogurt Rice Pasta Apples Peaches Pears Pineapple Beverages Crustaceans Mollusks".split()) | {"Sweet potato","Lima beans"}


def terms():
    lex={}
    for line in (ROOT/"alias_terms.psv").read_text(encoding="utf8").splitlines():
        en,*names=line.split("|")
        if en in lex or len(names)!=3 or not all(names):
            raise ValueError(line)
        lex[en]=names
    for fat in (3,5,7,10,20,25,30):
        lex[f"{100-fat}% lean meat / {fat}% fat"]=[
            f"脂肪{fat}%",f"{fat}% de grasa",f"{fat}% de gordura"]
    return lex


def build(database, target, queue):
    db=sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        eligible=dict(db.execute("SELECT fdc,description FROM eligible_reference ORDER BY fdc"))
    finally:
        db.close()
    known={code for table in u.names().values() for groups in table.values()
           for group in groups for _,code in group}
    lex=terms()
    rows={}
    used=defaultdict(set)
    for code,english in eligible.items():
        pieces=english.split(", ")
        if ("kidney" in pieces and pieces[0]!="Beans") or ("brown" in pieces and pieces[0]!="Rice"):
            continue
        if code in known or pieces[0] not in GROUPS or not set(pieces)<=lex.keys():
            continue
        labels=[" · ".join(lex[x][n] for x in pieces) for n in range(3)]
        for label in labels:
            used[u.norm(label)].add(code)
        rows[code]=[english,*labels]
    accepted={}
    with queue.open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["fdc","description","zh","es","pt","status"])
        for code,english in eligible.items():
            if code in known:
                continue
            labels=rows.get(code,[english,"","",""])[1:]
            status="missing_terms"
            if code in rows:
                status="collision"
                if all(len(used[u.norm(label)])==1 and
                       all(u.key(label) not in table for table in u.names().values()) for label in labels):
                    status="candidate"
                    accepted[code]=rows[code]
            writer.writerow([code,english,*labels,status])
    with target.open("x",encoding="utf8") as f:
        json.dump(accepted,f,ensure_ascii=False,indent=1)
        f.write("\n")
    print(dict(generated=len(rows),candidates=len(accepted),collisions=len(rows)-len(accepted)))


if __name__=="__main__":
    build(*map(Path,sys.argv[1:]))
