"""Opt-in sidecar for the diary. Never starts from Streamlit."""
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
from typing import Literal
from uuid import UUID
from fastapi import FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
import nutrition
import core

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)

class LabelQuery(Strict):
    query: str = Field(min_length=2, max_length=120)
    amount: float = Field(gt=0, le=3000)
    unit: Literal["g", "ml", "serving"]
    personal: bool = False
    external: bool = False
    market: Literal["CN","UY","AR","MX","BR","CO","PE","CL"] | None = None


def lookup_label(store, uid, request):
    from label_eval import CATALOG
    from personal_foods import barcode, identity, portion
    name = " ".join(request.query.split())
    numeric = re.fullmatch(r"[0-9 -]+", name)
    try:
        code = barcode(name) if numeric else ""
        if numeric and not code:
            raise ValueError
    except ValueError:
        raise HTTPException(422, "Invalid barcode") from None

    def calculate(product, source, url=None):
        info = dict(name=product["name"], source=source, unit=product["unit"],
                    base=product["base"], url=url, market=product.get("market"))
        if product["unit"] != request.unit:
            return dict(info, status="unit_mismatch")
        return dict(info, status="matched", amount=request.amount,
                    record=portion(product, request.amount))

    if request.personal:
        if not hasattr(store, "personal_label"):
            raise HTTPException(503, "Personal library unavailable")
        key = identity(dict(name=name, barcode=code))
        try:
            product = store.personal_label(uid, key)
            if product is not None:
                if identity(product) != key:
                    raise ValueError
                return calculate(product, "user_confirmed")
        except Exception:
            raise HTTPException(503, "Personal label could not be verified") from None
    if request.external:
        if not code:
            raise HTTPException(422,"External lookup requires a valid barcode")
        import barcode_preview as off
        from food_markets import restrict
        item=restrict(off.fetch(code),request.market)
        if item["status"]=="preview":
            if item["unit"]!=request.unit:
                item["status"]="unit_mismatch"
            else:
                item["portion"]=off.portion(item,request.amount,request.unit)
                item["amount"]=request.amount
                item["requires_package_check"]=True
        return item
    import usda_catalog as usda
    ref=re.fullmatch(r"fdc:(\d+)",name,re.I)
    if ref:
        food=usda.product(ref[1])
        if food is None:
            return dict(status="not_found",candidates=[])
        if request.unit=="g" and food["values"][0]*request.amount/100 < 0.05:
            return dict(status="zero_energy",name=food["name"],url=food["url"])
        return calculate(food,"USDA SR Legacy",food["url"])
    candidates = []
    for label in CATALOG:
        if request.market and label.market != request.market:
            continue
        product = label.title
        aliases = [product.casefold(), (label.brand + " " + label.zh).casefold(), (label.brand+label.zh).casefold()]
        if name.casefold() in aliases:
            return calculate(dict(name=product, unit=label.unit, base=label.base,
                                  values=label.values,market=label.market), "manufacturer", label.url)
        if any(name.casefold() in alias for alias in aliases):
            candidates.append(dict(name=product, zh=label.zh, unit=label.unit, market=label.market))
    if not candidates and not code:
        candidates=usda.search(name,market=request.market)
    return dict(status="clarify" if candidates else "not_found", candidates=candidates)


class Ingredient(Strict):
    name: str = Field(min_length=1, max_length=80)
    key: str = Field(default="", max_length=80)
    grams: float = Field(gt=0, le=3000)
    kcal: float | None = Field(default=None, ge=0, le=5000)
    protein: float | None = Field(default=None, ge=0, le=1000)
    carbs: float | None = Field(default=None, ge=0, le=1000)
    fat: float | None = Field(default=None, ge=0, le=1000)

class Meal(Strict):
    description: str = Field(min_length=1, max_length=400)
    items: list[Ingredient] = Field(min_length=1, max_length=40)
    lang: Literal["zh","es"] = "zh"

class MealEntry(Meal):
    day: dt.date
    kind: Literal["breakfast","lunch","dinner","snacks"]
    request_id: UUID
    reviewed: bool = False

class Exercise(Strict):
    day: dt.date
    request_id: UUID
    activity: str = Field(min_length=1, max_length=200)
    burned: float = Field(gt=0, le=5000)

def check_day(day):
    """From a year back to tomorrow in UTC: every time zone's today fits."""
    today = dt.datetime.now(dt.timezone.utc).date()
    if not today-dt.timedelta(days=366) <= day <= today+dt.timedelta(days=1):
        raise HTTPException(422, "Date must be within the past year, up to today")


def preview(meal):
    data, warnings = nutrition.review_foods(meal.model_dump(),meal.description,meal.lang)
    for i in data["items"]:
        if i["key"] not in nutrition.FOODS:
            if any(i.get(k) is None for k in ("kcal","protein","carbs","fat")):      # 0 is a value: diet drinks
                raise HTTPException(422,"Provide serving kcal and macros for unmatched foods")
            if not i["kcal"] and 4*(i["protein"]+i["carbs"])+9*i["fat"]>10:
                raise HTTPException(422,"Zero kcal does not fit the macros")
            warnings.append("核对估算份量及营养值" if meal.lang=="zh" else "Revisá la estimación")
    skipped=[]
    try:
        result, matched, count = nutrition.from_ai(data,meal.lang,skipped=skipped)
        core.validate(result)
    except (ValueError,KeyError,TypeError):
        raise HTTPException(422,"Invalid food estimate") from None
    if skipped or count!=len(meal.items):
        raise HTTPException(422,"Incomplete estimate")
    return dict(record=result,matched=matched,count=count,review=list(dict.fromkeys(warnings)),notes=data.get("notes",[]))

class Revision(Strict):
    request_id: UUID
    expected_version: int = Field(ge=1)
    replacement: MealEntry | Exercise | None


def change(row, agent, edit, replacement):
    if not row or row.get("agent_id") != agent or row.get("origin") != "agent":
        raise HTTPException(404, "Agent entry not found")
    version = row.get("agent_version", 1)
    tag = hashlib.sha256(edit.model_dump_json().encode()).hexdigest()
    if row.get("agent_change") == tag:
        return row
    if version != edit.expected_version or row.get("removed"):
        raise HTTPException(409, "Stale revision or removed entry")
    if replacement is None:
        new = dict(row, removed=True)
    else:
        if (replacement["kind"] == "exercise") != (row["kind"] == "exercise"):
            raise HTTPException(409, "Cannot change entry type")
        new = dict(replacement, origin="agent", agent_id=agent, created=row["created"],
                   agent_request=row["agent_request"])
    return dict(new, agent_version=version+1, agent_change=tag,
                agent_updated=dt.datetime.now(dt.timezone.utc).isoformat())


class Demo:
    def __init__(self,path):
        self.path=path
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS entries(uid TEXT,id TEXT,day TEXT,data TEXT,PRIMARY KEY(uid,id))")
    def create(self,uid,key,row):
        with sqlite3.connect(self.path) as db:
            if db.execute("INSERT OR IGNORE INTO entries VALUES(?,?,?,?)",(uid,key,row["date"],json.dumps(row))).rowcount:
                return None
            return json.loads(db.execute("SELECT data FROM entries WHERE uid=? AND id=?",(uid,key)).fetchone()[0])
    def revise(self, uid, key, transform):
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("SELECT data FROM entries WHERE uid=? AND id=?", (uid,key)).fetchone()
            new = transform(json.loads(result[0]) if result else None)
            db.execute("UPDATE entries SET day=?,data=? WHERE uid=? AND id=?",
                       (new["date"],json.dumps(new),uid,key))
            return new
    def rows(self,uid,day):
        with sqlite3.connect(self.path) as db:
            return [json.loads(r[0]) for r in db.execute("SELECT data FROM entries WHERE uid=? AND day=?",(uid,day))]

class Firestore:
    def __init__(self):
        from google.cloud import firestore
        self.db=firestore.Client(project=os.environ["AGENT_PROJECT"],database=os.environ["AGENT_DATABASE"])
    def personal_label(self, uid, key):
        return (self.db.collection("nutrition_v2").document(uid)
                .collection("personal_foods").document(key).get().to_dict())

    def entries(self,uid):
        return self.db.collection("nutrition_v2").document(uid).collection("entries")
    def create(self,uid,key,row):
        from google.api_core.exceptions import AlreadyExists
        ref=self.entries(uid).document(key)
        try:
            ref.create(row)
        except AlreadyExists:
            old=ref.get().to_dict()
            if not old:
                raise HTTPException(409,"Retry after concurrent change")
            return old
    def revise(self, uid, key, transform):
        from google.cloud import firestore
        ref = self.entries(uid).document(key)
        @firestore.transactional
        def update(tx):
            current = ref.get(transaction=tx).to_dict()
            new = transform(current)
            tx.set(ref, new)
            return new
        return update(self.db.transaction())
    def rows(self,uid,day):
        return [d.to_dict() for d in self.entries(uid).where("date","==",day).stream()]

def make_app(store, grants):
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({"detail":"Invalid fields or values"},status_code=422)
    def identity(header,scope):
        token=(header or "").removeprefix("Bearer ")
        digest=hashlib.sha256(token.encode()).hexdigest()
        grant=grants.get(digest)
        if not header or not header.startswith("Bearer ") or len(token)<32 or not grant:
            raise HTTPException(401,"Invalid credential")
        if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(grant["expires"]):
            raise HTTPException(401,"Expired")
        if scope not in grant["scopes"]:
            raise HTTPException(403,"Scope required")
        return grant
    def save(g,entry,row):
        check_day(entry.day)
        key="agent_"+hashlib.sha256((g["agent"]+":"+str(entry.request_id)).encode()).hexdigest()
        fingerprint=hashlib.sha256(entry.model_dump_json().encode()).hexdigest()
        row.update(date=entry.day.isoformat(),created=dt.datetime.now(dt.timezone.utc).isoformat(),
                   origin="agent",agent_id=g["agent"],agent_request=fingerprint)
        old=store.create(g["uid"],key,row)
        if old is not None and (old.get("agent_request")!=fingerprint or old.get("removed")):
            raise HTTPException(409,"Request ID conflict or removed entry")
        return {"id":key,"created":old is None,"version":(old or {}).get("agent_version",1)}
    @app.post("/v1/labels/lookup")
    def lookup(request:LabelQuery, authorization:str=Header(default="")):
        if request.external:
            identity(authorization,"barcode:external")
        grant=identity(authorization,"labels:read" if request.personal else "preview")
        try:
            return lookup_label(store, grant["uid"], request)
        except ValueError:
            raise HTTPException(422, "Portion outside supported range") from None

    @app.post("/v1/preview")
    def estimate(meal:Meal,authorization:str=Header(default="")):
        identity(authorization,"preview")
        return preview(meal)
    @app.post("/v1/meals")
    def meals(entry:MealEntry,authorization:str=Header(default="")):
        g=identity(authorization,"meals:write")
        result=preview(entry)
        if result["review"] and not entry.reviewed:
            raise HTTPException(409,result["review"])
        return save(g,entry,dict(result["record"],kind=entry.kind,agent_reviewed=entry.reviewed))
    @app.post("/v1/exercise")
    def exercise(entry:Exercise,authorization:str=Header(default="")):
        g=identity(authorization,"exercise:write")
        return save(g,entry,dict(food=entry.activity,burned=entry.burned,kind="exercise"))
    @app.post("/v1/revise")
    def revise(edit:Revision, authorization:str=Header(default="")):
        entry = edit.replacement
        g = identity(authorization, "entries:undo" if entry is None else "entries:edit")
        key = "agent_"+hashlib.sha256((g["agent"]+":"+str(edit.request_id)).encode()).hexdigest()
        replacement = None
        if entry is not None:
            if entry.request_id != edit.request_id:
                raise HTTPException(422,"Keep the original request ID")
            check_day(entry.day)
            if isinstance(entry, MealEntry):
                identity(authorization,"meals:write")
                result = preview(entry)
                if result["review"] and not entry.reviewed:
                    raise HTTPException(409,result["review"])
                replacement = dict(result["record"], kind=entry.kind, agent_reviewed=entry.reviewed)
            else:
                identity(authorization,"exercise:write")
                replacement = dict(food=entry.activity,burned=entry.burned,kind="exercise")
            replacement["date"] = entry.day.isoformat()
        new = store.revise(g["uid"],key,lambda row: change(row,g["agent"],edit,replacement))
        return dict(id=key,version=new["agent_version"],removed=bool(new.get("removed")))

    @app.get("/v1/summary/{day}")
    def summary(day:dt.date,authorization:str=Header(default="")):
        g=identity(authorization,"summary:read")
        rows=[r for r in store.rows(g["uid"],day.isoformat()) if not r.get("removed")]
        out={k:round(sum(r.get(k,0) for r in rows if r.get("kind") in core.MEALS),1) for k in core.FIELDS}
        out["burned"]=round(sum(r.get("burned",0) for r in rows if r.get("kind")=="exercise"),1)
        return dict(day=day,count=len(rows),**out)
    @app.get("/v1/range/{start}/{end}")
    def period(start:dt.date,end:dt.date,authorization:str=Header(default="")):
        identity(authorization,"summary:read")
        span = (end-start).days + 1
        if not 1 <= span <= 31:
            raise HTTPException(422,"Choose 1 to 31 days")
        days = [summary(start+dt.timedelta(days=i),authorization) for i in range(span)]
        totals = {k:round(sum(d[k] for d in days),1) for k in (*core.FIELDS,"burned")}
        return dict(days=days, totals=totals, days_with_entries=sum(d["count"]>0 for d in days),
                    days_with_meals=sum(d["calories"]>0 for d in days))
    return app

def configured():
    grants=json.loads(os.environ["AGENT_GRANTS"])
    for key,g in grants.items():
        if not (re.fullmatch("[0-9a-f]{64}",key) and all(re.fullmatch("[A-Za-z0-9_-]{1,128}",g[k]) for k in ("uid","agent"))
                and dt.datetime.fromisoformat(g["expires"]).tzinfo and isinstance(g["scopes"],list)):
            raise ValueError("Invalid agent configuration")
    mode=os.environ.get("AGENT_STORE","demo")
    if mode not in ("demo","firestore"):
        raise ValueError("Unknown store")
    return make_app(Firestore() if mode=="firestore" else Demo(os.environ["AGENT_DEMO_DB"]),grants)
