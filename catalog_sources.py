"""Read-only source inputs. Build a new isolated review database, never a diary."""
import argparse
import gzip
import hashlib
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path

import usda_catalog as usda
from food_markets import MARKETS
from market_reference import ROWS

DIGEST = "9f67236b468a26456ae877b927770e53dd42ec6bf6c5fa962a3f7d4d5d24bfdb"
ROOT = Path(__file__).resolve().parent
FIELDS = ("kcal", "protein", "carbs", "fat")
DDL = """
CREATE TABLE source_info(release TEXT PRIMARY KEY, sha256 TEXT, url TEXT, license TEXT);
CREATE TABLE reference_food(
 fdc TEXT PRIMARY KEY, ndb TEXT UNIQUE NOT NULL, description TEXT NOT NULL,
 kcal REAL, protein REAL, carbs REAL, fat REAL, review TEXT, source TEXT NOT NULL);
CREATE TABLE legacy_review(
 food_key TEXT PRIMARY KEY, ndb TEXT, fdc TEXT REFERENCES reference_food,
 name TEXT, old_description TEXT, old_values TEXT, differences TEXT);
CREATE INDEX legacy_fdc ON legacy_review(fdc);
CREATE VIEW eligible_reference AS
 SELECT * FROM reference_food f WHERE review IS NULL AND NOT EXISTS
 (SELECT 1 FROM legacy_review l WHERE l.fdc=f.fdc AND l.differences!='');
"""


def ndb_key(value):
    if not isinstance(value, str) or not value.isascii() or not value.isdigit():
        raise ValueError("invalid NDB identifier")
    return str(int(value))


def reason(values):
    if not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in values):
        return "missing_or_invalid"
    kcal,p,c,f = values
    if kcal>930 or max(p,c,f)>100 or p+c+f>101.5:
        return "range"
    if abs(4*(p+c)+9*f-kcal)>max(8,.22*kcal):
        return "energy_review"
    return None


def populate(db, rows, old):
    db.execute("INSERT INTO source_info VALUES(?,?,?,?)",
               ("USDA SR Legacy 2018-04", DIGEST, usda.SOURCE, "CC0-1.0"))
    for fdc,ndb,name,kcal,p,c,f in rows:
        if not fdc.isascii() or not fdc.isdigit() or not name.strip():
            raise ValueError("invalid reference identity")
        vals=(kcal,p,c,f)
        db.execute("INSERT INTO reference_food VALUES(?,?,?,?,?,?,?,?,?)",
                   (fdc,ndb_key(ndb),name,*vals,reason(vals),
                    f"https://fdc.nal.usda.gov/food-details/{fdc}/nutrients"))
    for item in old:
        ndb=ndb_key(item["ndb"])
        match=db.execute("SELECT fdc,description,kcal,protein,carbs,fat FROM reference_food WHERE ndb=?",
                         (ndb,)).fetchone()
        vals=[item[field] for field in FIELDS]
        differences=["unmatched"]
        if match:
            differences=[k for k,x,y in zip(FIELDS,vals,match[2:]) if x!=y]
            if usda.norm(item["usda"])!=usda.norm(match[1]):
                differences.append("description")
        db.execute("INSERT INTO legacy_review VALUES(?,?,?,?,?,?,?)",
                   (item["key"],item["ndb"],match[0] if match else None,item["zh"],
                    item["usda"],json.dumps(vals),",".join(differences)))


def report(db):
    def count(table):
        return db.execute("SELECT count(*) FROM "+table).fetchone()[0]
    markets={}
    for market in MARKETS:
        refs=[r for r in ROWS if r[0]==market]
        markets[market]=dict(calibration=len(refs),complete=sum(None not in r[5:9] for r in refs),
                             linked=sum(r[-1].startswith("https://") for r in refs),
                             released_skus=0)
    return dict(source_rows=count("reference_food"),eligible=count("eligible_reference"),
                excluded=count("reference_food")-count("eligible_reference"),
                source_checks=dict(db.execute("SELECT review,count(*) FROM reference_food WHERE review IS NOT NULL GROUP BY review")),
                legacy=count("legacy_review"),matched=count("legacy_review WHERE fdc IS NOT NULL"),
                differing=count("legacy_review WHERE differences!=''"),
                differences=dict(Counter(k for r, in db.execute("SELECT differences FROM legacy_review")
                                         for k in r.split(",") if k)),
                kcal_review=list(db.execute("""SELECT name,l.ndb,old_description,description,
                    old_values,kcal FROM legacy_review l JOIN reference_food f ON l.fdc=f.fdc
                    WHERE differences LIKE '%kcal%' ORDER BY food_key""")),
                manufacturer_review=markets)


def build(path):
    data=usda.FILE.read_bytes()
    if hashlib.sha256(data).hexdigest()!=DIGEST:
        raise ValueError("unreviewed snapshot")
    rows=json.loads(gzip.decompress(data))
    old=json.loads((ROOT/"data/foods.json").read_text(encoding="utf8"))["foods"]
    with path.open("xb"):
        pass
    try:
        db=sqlite3.connect(path)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(DDL)
            with db:
                populate(db,rows,old)
                return report(db)
        finally:
            db.close()
    except Exception:
        path.unlink(missing_ok=True)
        raise


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    print(json.dumps(build(cli.parse_args().output),ensure_ascii=False,indent=2))
