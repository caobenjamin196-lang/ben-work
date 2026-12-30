"""Direct dictionary links only. Does not measure free-text recall."""
import argparse
import csv
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
import usda_catalog as u


def audit(path, output):
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        eligible=dict(db.execute("SELECT fdc,description FROM eligible_reference ORDER BY fdc"))
    finally:
        db.close()
    coverage={}
    missing=defaultdict(list)
    for lang,table in u.names().items():
        ids=set()
        for groups in table.values():
            for group in groups:
                ids.update(code for state,code in group)
        coverage[lang]=dict(keys=len(table),linked=len(ids & eligible.keys()))
        for code in eligible.keys()-ids:
            missing[code].append(lang)
    with output.open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["fdc","USDA description","missing_languages","reviewed_zh","reviewed_es","reviewed_pt"])
        for code in sorted(missing):
            writer.writerow([code,eligible[code],",".join(missing[code]),"","",""])
    return dict(eligible=len(eligible),coverage=coverage,needs_review=len(missing))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    print(json.dumps(audit(args.database,args.output),indent=2))
