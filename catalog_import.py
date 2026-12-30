"""Offline staging only. No network, no production database."""
import argparse
import csv
import json
import re
import sqlite3
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from food_markets import MARKETS

FIELDS = "market brand name pack gtin version base unit energy energy_unit protein carbs fat source license grade verified".split()
SCHEMA = """
CREATE TABLE IF NOT EXISTS batches(
 id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, reversed TEXT);
CREATE TABLE IF NOT EXISTS entries(
 batch INTEGER NOT NULL REFERENCES batches(id), line INTEGER NOT NULL,
 market TEXT, sku TEXT, version TEXT, original TEXT NOT NULL, normalized TEXT,
 status TEXT NOT NULL, reason TEXT, PRIMARY KEY(batch,line));
CREATE UNIQUE INDEX IF NOT EXISTS one_version ON entries(market,sku,version)
 WHERE status='accepted';
CREATE INDEX IF NOT EXISTS history ON entries(market,sku,version DESC);
CREATE VIEW IF NOT EXISTS current_candidates AS
 SELECT e.* FROM entries e WHERE status='accepted' AND NOT EXISTS
 (SELECT 1 FROM entries v WHERE v.market=e.market AND v.sku=e.sku
 AND v.status='accepted' AND v.version>e.version);
"""


def connect(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def clean(value):
    if not isinstance(value, str) or len(value)>500:
        raise ValueError("text")
    return " ".join(unicodedata.normalize("NFKC",value).split())


def gtin(value):
    code = clean(value).replace(" ","").replace("-","")
    if not code:
        return ""
    if (len(code) not in (8,12,13,14) or not re.fullmatch("[0-9]+",code)
            or len(set(code))==1 or sum(int(d)*(1 if i%2==0 else 3)
                                       for i,d in enumerate(code[::-1]))%10):
        raise ValueError("gtin")
    return code.zfill(14)


def normalize(row):
    if not isinstance(row,dict) or set(row)!=set(FIELDS):
        raise ValueError("columns")
    def number(k):
        v=str(row[k]).strip().replace(",",".")
        if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6})?",v):
            raise ValueError(k)
        return float(v)
    market=clean(row["market"]).upper()
    if market not in MARKETS:
        raise ValueError("market")
    code=gtin("" if row["gtin"] is None else row["gtin"])
    names=[clean(row[k]).casefold() for k in ("brand","name","pack")]
    if not all(names):
        raise ValueError("identity")
    sku="gtin:"+code if code else "text:"+json.dumps(names,ensure_ascii=False)
    version,verified=[date.fromisoformat(clean(row[k])) for k in ("version","verified")]
    if version>verified or verified>date.today():
        raise ValueError("dates")
    url=urlsplit(clean(row["source"]))
    if url.scheme!="https" or not url.hostname or url.username or clean(row["license"]).casefold() in ("", "unknown", "pending", "未核实"):
        raise ValueError("source")
    if row["grade"] not in ("A","B"):
        raise ValueError("manual review")
    unit=clean(row["unit"]).lower()
    eu=clean(row["energy_unit"]).lower()
    if unit not in ("g","ml","serving") or eu not in ("kj","kcal"):
        raise ValueError("units")
    base,kcal,p,c,f=map(number,("base","energy","protein","carbs","fat"))
    if eu=="kj":
        kcal/=4.184
    if not 0.01<=base<=3000 or (unit=="serving" and base!=1):
        raise ValueError("basis")
    if unit!="serving" and (kcal>12*base or p+c+f>base*(1 if unit=="g" else 1.5)+1.5):
        raise ValueError("range")
    if unit=="serving" and (kcal>12000 or p+c+f>3000):
        raise ValueError("serving range")
    if abs(4*(p+c)+9*f-kcal)>max(8,.22*kcal):
        raise ValueError("energy mismatch")
    scale=(1 if unit=="serving" else 100)/base
    data=dict(zip(("kcal","protein","carbs","fat"),[round(x*scale,6) for x in (kcal,p,c,f)]))
    data.update(unit=unit,basis=1 if unit=="serving" else 100,identity=names)
    return market,sku,version.isoformat(),json.dumps(data,ensure_ascii=False)


def ingest(db, rows):
    counts=dict(accepted=0,duplicate=0,quarantine=0)
    with db:
        batch=db.execute("INSERT INTO batches DEFAULT VALUES").lastrowid
        for line,row in enumerate(rows,1):
            raw=json.dumps(row,ensure_ascii=False,default=str,allow_nan=False)
            market=sku=version=data=reason=None
            try:
                market,sku,version,data=normalize(row)
                old=db.execute("SELECT normalized FROM entries WHERE market=? AND sku=? AND version=? AND status='accepted'",
                               (market,sku,version)).fetchone()
                if old and old[0]!=data:
                    raise ValueError("conflicting version")
                status="duplicate" if old else "accepted"
            except ValueError as err:
                status,reason="quarantine",str(err)
            db.execute("INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?)",
                       (batch,line,market,sku,version,raw,data,status,reason))
            counts[status]+=1
    return dict(batch=batch,**counts)


def undo(db,batch):
    with db:
        if not db.execute("UPDATE batches SET reversed=CURRENT_TIMESTAMP WHERE id=? AND reversed IS NULL",
                          (batch,)).rowcount:
            raise ValueError("unknown or reversed batch")
        db.execute("UPDATE entries SET status='reversed' WHERE batch=? AND status='accepted'",(batch,))


def records(path):
    if path.suffix.lower()==".xlsx":
        from openpyxl import load_workbook
        book=load_workbook(path,read_only=True,data_only=False)
        try:
            rows=book.active.values
            header=next(rows,())
            if sorted(header)!=sorted(FIELDS):
                raise ValueError("header")
            for values in rows:
                yield dict(zip(header,values))
        finally:
            book.close()
        return
    with path.open(encoding="utf-8-sig",newline="") as f:
        if path.suffix.lower()==".csv":
            reader=csv.DictReader(f,strict=True)
            if sorted(reader.fieldnames or [])!=sorted(FIELDS):
                raise ValueError("header")
            yield from reader
        elif path.suffix.lower()==".jsonl":
            for line in f:
                yield json.loads(line)
        elif path.suffix.lower()==".json":
            data=json.load(f)
            if not isinstance(data,list):
                raise ValueError("expected array")
            yield from data
        else:
            raise ValueError("format")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--load",type=Path)
    mode.add_argument("--undo",type=int)
    args=parser.parse_args()
    db=connect(args.database)
    try:
        if args.load:
            print(json.dumps(ingest(db,records(args.load))))
        else:
            undo(db,args.undo)
            print("Reversed",args.undo)
    finally:
        db.close()
