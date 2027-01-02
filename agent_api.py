"""Opt-in sidecar for the diary. Never starts from Streamlit."""
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from collections import defaultdict, deque
from typing import Literal
from uuid import UUID
from fastapi import FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
import agent_ledger as ledger
import recipe_preview as recipes
import home_dish
import cn_index
import latam_recipes
import regional_catalog
import chain_menu
import nutrition
import nutrition_quality as quality
import core

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)

class LabelQuery(Strict):
    query: str = Field(min_length=2, max_length=120)
    amount: float = Field(gt=0, le=3000)
    unit: Literal["g", "ml", "serving"]
    personal: bool = False
    external: bool = False
    market: Literal["CN","UY","AR","MX","BR","CO","PE","CL","VE"] | None = None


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
                for k in ("base","values","portion"):
                    item.pop(k,None)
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
    from portion_query import parse
    parsed=parse(name)
    if parsed and not candidates:
        if "reason" in parsed:
            return dict(status="clarify",candidates=[],**parsed)
        if request.unit!="g" or request.amount!=parsed["edible_g"]:
            return dict(status="clarify",reason="weight_conflict",candidates=[],**parsed)
        if question:=usda.product_question(parsed["food"]):
            return dict(status="clarify",candidates=[],reason=question[0],**parsed)
        return dict(status="clarify",candidates=usda.search(parsed["food"],market=request.market),
                    **parsed)
    if not candidates and not code:
        if question:=usda.product_question(name):
            return dict(status="clarify",candidates=[],reason=question[0])
        candidates=usda.search(name,market=request.market)
        if not candidates and (reason:=usda.preparation_reason(name,request.market)):
            return dict(status="clarify", candidates=[], reason=reason)
        if not candidates and usda.cut_candidates(name)==[]:
            return dict(status="clarify", candidates=[], reason="check_cut_preparation_or_fat")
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
    reviewed: bool = False      # older Agents send it. It decides nothing: only the person can confirm, in the app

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
        if nutrition.cookie_needs_details(i):
            raise HTTPException(422, "请提供巧克力饼干的总克重和整份营养值，或注明具体品种。" if meal.lang=="zh" else
                                "Indicá gramos totales y nutrientes de la porción o la variedad de galleta de chocolate.")
        if i["key"] not in nutrition.FOODS:
            if any(i.get(k) is None for k in ("kcal","protein","carbs","fat")):      # 0 is a value: diet drinks
                raise HTTPException(422,"Provide serving kcal and macros for unmatched foods")
            if not i["kcal"] and 4*(i["protein"]+i["carbs"])+9*i["fat"]>10:
                raise HTTPException(422,"Zero kcal does not fit the macros")
            if not i["kcal"] and nutrition.zero_drink(i["name"]):
                continue
            warnings.append("核对估算份量及营养值" if meal.lang=="zh" else "Revisá la estimación")
    skipped=[]
    try:
        result, matched, count = nutrition.from_ai(data,meal.lang,skipped=skipped)
        core.validate(result)
    except (ValueError,KeyError,TypeError):
        raise HTTPException(422,"Invalid food estimate") from None
    if skipped or count!=len(meal.items):
        raise HTTPException(422,"Incomplete estimate")
    return dict(record=result,matched=matched,count=count,
                quality=quality.meal_evidence(matched,count,review=bool(warnings)),review=list(dict.fromkeys(warnings)),notes=data.get("notes",[]))

class Revision(Strict):
    request_id: UUID
    expected_version: int = Field(ge=1)
    replacement: MealEntry | Exercise | None


class Demo:
    """A throwaway diary in SQLite, with the same collections as the cloud."""
    def __init__(self,path):
        self.path=path
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS docs(uid TEXT,col TEXT,id TEXT,data TEXT,PRIMARY KEY(uid,col,id))")
    def atomic(self,uid,action,*args):
        with sqlite3.connect(self.path,timeout=30) as db:
            db.execute("BEGIN IMMEDIATE")
            class Tx:
                def get(_,col,key):
                    row=db.execute("SELECT data FROM docs WHERE uid=? AND col=? AND id=?",(uid,col,key)).fetchone()
                    return json.loads(row[0]) if row else None
                def put(_,col,key,data):
                    db.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?,?)",(uid,col,key,json.dumps(data)))
                def drop(_,col,key):
                    db.execute("DELETE FROM docs WHERE uid=? AND col=? AND id=?",(uid,col,key))
            return action(Tx(),*args)
    def _all(self,uid,col):
        with sqlite3.connect(self.path) as db:
            return [json.loads(r[0]) for r in db.execute("SELECT data FROM docs WHERE uid=? AND col=?",(uid,col))]
    def rows(self,uid,day):
        return [r for r in self._all(uid,ledger.ENTRIES) if r["date"]==day]
    def waiting(self,uid):
        return [r["entry"] for r in self._all(uid,ledger.WAITING) if r["state"]=="waiting"]

class Firestore:
    def __init__(self,db=None):
        from google.cloud import firestore
        self.db=db or firestore.Client(project=os.environ["AGENT_PROJECT"],database=os.environ["AGENT_DATABASE"])
    def root(self,uid):
        return self.db.collection("nutrition_v2").document(uid)
    def require_diary(self, uid):
        # A partial recursive deletion can leave child documents readable.
        if not self.root(uid).get().exists:
            raise ledger.Refused(403, "This diary does not exist")

    def personal_label(self, uid, key):
        return self.root(uid).collection("personal_foods").document(key).get().to_dict()
    def atomic(self,uid,action,*args):
        try:
            def alive(tx,*args):
                if not self.root(uid).get(transaction=tx.transaction).exists:       # deleted accounts stay deleted
                    raise ledger.Refused(403,"This diary does not exist")
                return action(tx,*args)
            return ledger.in_cloud(self.db,self.root(uid),alive,*args)
        except ValueError:          # the transaction gave up after several tries
            raise HTTPException(503,"Busy, retry with the same request ID") from None
    def _where(self,uid,col,field,value):
        from google.cloud.firestore_v1.base_query import FieldFilter
        return [d.to_dict() for d in self.root(uid).collection(col).where(filter=FieldFilter(field,"==",value)).stream()]
    def rows(self,uid,day):
        return self._where(uid,ledger.ENTRIES,"date",day)
    def waiting(self,uid):
        return [r["entry"] for r in self._where(uid,ledger.WAITING,"state","waiting")]


class Guard:
    """Before anything is parsed: no oversized bodies, and no more than so many requests a minute per credential.
    Unknown credentials share one allowance, so guessing them is slow and does not slow down a real one.
    Counted in this process. Several instances need a shared counter in front."""
    def __init__(self,app,grants,per_minute,max_body):
        self.app,self.grants,self.per_minute,self.max_body=app,grants,per_minute,max_body
        self.seen,self.lock=defaultdict(deque),threading.Lock()
    def allowed(self,headers):
        token=headers.get(b"authorization",b"").removeprefix(b"Bearer ")
        digest=hashlib.sha256(token).hexdigest()
        now=time.monotonic()
        with self.lock:
            times=self.seen[digest if digest in self.grants else ""]
            while times and now-times[0]>=60:
                times.popleft()
            if len(times)>=self.per_minute:
                return max(1,round(60-(now-times[0])))
            times.append(now)
        return 0
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        headers=dict(scope["headers"])
        wait=self.allowed(headers)
        if wait:
            return await JSONResponse({"detail":"Too many requests"},429,{"Retry-After":str(wait)})(scope,receive,send)
        length=headers.get(b"content-length",b"0")
        body=b""
        too_big=not length.isdigit() or int(length)>self.max_body
        while not too_big:          # the announced length may be missing or wrong
            message=await receive()
            body+=message.get("body",b"")
            too_big=len(body)>self.max_body
            if not message.get("more_body"):
                break
        if too_big:
            return await JSONResponse({"detail":"Request too large"},413,{"Connection":"close"})(scope,receive,send)
        sent=False
        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent=True
            return {"type":"http.request","body":body,"more_body":False}
        await self.app(scope,replay,send)

def check_revocation(path, digest):
    if path is None:
        return
    try:
        with open(path, "rb") as source:
            raw = source.read(65537)
        if len(raw) > 65536:
            raise ValueError
        denied = json.loads(raw.decode("ascii"))
        if not isinstance(denied, list) or any(
                not isinstance(item, str) or not re.fullmatch("[0-9a-f]{64}", item)
                for item in denied):
            raise ValueError
    except (OSError, ValueError, RecursionError):
        raise HTTPException(503, "Authorization unavailable") from None
    if digest in denied:
        raise HTTPException(401, "Invalid credential")


def make_app(store, grants, per_minute=60, max_body=100_000, *, revoked_file=None):
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(Guard,grants=grants,per_minute=per_minute,max_body=max_body)
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({"detail":"Invalid fields or values"},status_code=422)
    @app.exception_handler(ledger.Refused)
    async def refused(request,exc):
        return JSONResponse({"detail":exc.detail},status_code=exc.code)
    def identity(header,scope):
        token=(header or "").removeprefix("Bearer ")
        digest=hashlib.sha256(token.encode()).hexdigest()
        grant=grants.get(digest)
        if not header or not header.startswith("Bearer ") or len(token)<32 or not grant:
            raise HTTPException(401,"Invalid credential")
        check_revocation(revoked_file, digest)
        if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(grant["expires"]):
            raise HTTPException(401,"Expired")
        if scope not in grant["scopes"]:
            raise HTTPException(403,"Scope required")
        if scope in ("summary:read", "labels:read") and isinstance(store, Firestore):
            store.require_diary(grant["uid"])
        return grant
    def key_of(g,request_id):
        return "agent_"+hashlib.sha256((g["agent"]+":"+str(request_id)).encode()).hexdigest()
    def doubts(g,reasons,zh=True):
        """Why the person has to look first. A grant can ask for that on every entry."""
        if reasons or g.get("confirm")!="all":
            return reasons
        return ["按你的设置，每条都要确认" if zh else "Pediste confirmar cada registro"]
    def save(g,entry,row,reasons):
        check_day(entry.day)
        fingerprint=hashlib.sha256(entry.model_dump_json(exclude={"reviewed"}).encode()).hexdigest()
        row.update(date=entry.day.isoformat(),created=ledger.stamp(),origin="agent",agent_id=g["agent"],agent_request=fingerprint)
        key=key_of(g,entry.request_id)
        # Keep the agent-specific edit key, but reserve the operation across assistants.
        operation=hashlib.sha256(str(entry.request_id).encode()).hexdigest()
        return dict(store.atomic(g["uid"],ledger.submit_once,operation,key,row,reasons),id=key)
    @app.post("/v1/labels/lookup")
    def lookup(request:LabelQuery, authorization:str=Header(default="")):
        if request.external:
            identity(authorization,"barcode:external")
        grant=identity(authorization,"labels:read" if request.personal else "preview")
        try:
            return quality.with_quality(lookup_label(store, grant["uid"], request), "label")
        except ValueError:
            raise HTTPException(422, "Portion outside supported range") from None

    @app.post("/v1/latam/brand/preview")
    def brand_serving(request:chain_menu.Serving,authorization:str=Header(default="")):
        identity(authorization,"preview")
        return quality.with_quality(chain_menu.preview(request), "chain")

    @app.post("/v1/latam/catalog/preview")
    def catalog_preview(request:regional_catalog.Entry,authorization:str=Header(default="")):
        identity(authorization,"preview")
        try:
            return quality.with_quality(regional_catalog.preview(request))
        except ValueError:
            raise HTTPException(422,"Check evidence, ingredients or quantities") from None

    @app.post("/v1/latam/preview")
    def regional_preview(request:latam_recipes.Request,authorization:str=Header(default="")):
        identity(authorization,"preview")
        try:
            return quality.with_quality(latam_recipes.preview(request))
        except ValueError:
            raise HTTPException(422,"Invalid ingredients or amounts") from None

    @app.post("/v1/home-dishes/reference")
    def guide_reference(request:cn_index.Query,authorization:str=Header(default="")):
        identity(authorization,"preview")
        try:
            return quality.with_quality(cn_index.lookup(request))
        except ValueError:
            raise HTTPException(422,"Invalid variant or quantities") from None

    @app.post("/v1/home-dishes/preview")
    def home_estimate(request:home_dish.Dish,authorization:str=Header(default="")):
        identity(authorization,"preview")
        return quality.with_quality(home_dish.preview(request))

    @app.post("/v1/recipes/preview")
    def recipe_estimate(recipe:recipes.Recipe,authorization:str=Header(default="")):
        identity(authorization,"preview")
        return quality.with_quality(recipes.preview(recipe))

    @app.post("/v1/drinks/preview")
    def drink_estimate(drink:recipes.Drink,authorization:str=Header(default="")):
        identity(authorization,"preview")
        return quality.with_quality(drink.result(), "drink")

    @app.post("/v1/preview")
    def estimate(meal:Meal,authorization:str=Header(default="")):
        identity(authorization,"preview")
        return preview(meal)
    @app.post("/v1/meals")
    def meals(entry:MealEntry,authorization:str=Header(default="")):
        g=identity(authorization,"meals:write")
        result=preview(entry)
        return dict(save(g,entry,dict(result["record"],kind=entry.kind),doubts(g,result["review"],entry.lang=="zh")),notes=result["notes"])
    @app.post("/v1/exercise")
    def exercise(entry:Exercise,authorization:str=Header(default="")):
        g=identity(authorization,"exercise:write")
        return save(g,entry,dict(food=entry.activity,burned=entry.burned,kind="exercise"),doubts(g,[]))
    @app.post("/v1/revise")
    def revise(edit:Revision, authorization:str=Header(default="")):
        entry = edit.replacement
        g = identity(authorization, "entries:undo" if entry is None else "entries:edit")
        replacement, reasons = None, []
        if entry is not None:
            if entry.request_id != edit.request_id:
                raise HTTPException(422,"Keep the original request ID")
            check_day(entry.day)
            if isinstance(entry, MealEntry):
                identity(authorization,"meals:write")
                result = preview(entry)
                reasons = doubts(g,result["review"],entry.lang=="zh")
                replacement = dict(result["record"], kind=entry.kind)
            else:
                identity(authorization,"exercise:write")
                reasons = doubts(g,[])
                replacement = dict(food=entry.activity,burned=entry.burned,kind="exercise")
            replacement["date"] = entry.day.isoformat()
        tag = hashlib.sha256(edit.model_dump_json(exclude={"replacement":{"reviewed"}} if isinstance(entry,MealEntry) else None).encode()).hexdigest()
        key = key_of(g,edit.request_id)
        return dict(store.atomic(g["uid"],ledger.revise,key,g["agent"],tag,edit.expected_version,replacement,reasons),id=key)

    def total(uid,day,waiting):
        rows=[r for r in store.rows(uid,day.isoformat()) if not r.get("removed")]
        out={k:round(sum(r.get(k,0) for r in rows if r.get("kind") in core.MEALS),1) for k in core.FIELDS}
        out["burned"]=round(sum(r.get("burned",0) for r in rows if r.get("kind")=="exercise"),1)
        # waiting entries are told apart and never part of a total
        return dict(day=day,count=len(rows),pending=sum(r["date"]==day.isoformat() for r in waiting),**out)
    @app.get("/v1/summary/{day}")
    def summary(day:dt.date,authorization:str=Header(default="")):
        g=identity(authorization,"summary:read")
        return total(g["uid"],day,store.waiting(g["uid"]))
    @app.get("/v1/range/{start}/{end}")
    def period(start:dt.date,end:dt.date,authorization:str=Header(default="")):
        g=identity(authorization,"summary:read")
        span = (end-start).days + 1
        if not 1 <= span <= 31:
            raise HTTPException(422,"Choose 1 to 31 days")
        waiting = store.waiting(g["uid"])
        days = [total(g["uid"],start+dt.timedelta(days=i),waiting) for i in range(span)]
        totals = {k:round(sum(d[k] for d in days),1) for k in (*core.FIELDS,"burned")}
        return dict(days=days, totals=totals, days_with_entries=sum(d["count"]>0 for d in days),
                    days_with_meals=sum(d["calories"]>0 for d in days), pending=sum(d["pending"] for d in days))
    return app

def configured():
    grants=json.loads(os.environ["AGENT_GRANTS"])
    for key,g in grants.items():
        if not (re.fullmatch("[0-9a-f]{64}",key) and all(re.fullmatch("[A-Za-z0-9_-]{1,128}",g[k]) for k in ("uid","agent"))
                and dt.datetime.fromisoformat(g["expires"]).tzinfo and isinstance(g["scopes"],list)
                and g.get("confirm","doubt") in ("doubt","all")):
            raise ValueError("Invalid agent configuration")
    mode=os.environ.get("AGENT_STORE","demo")
    if mode not in ("demo","firestore"):
        raise ValueError("Unknown store")
    rate=int(os.environ.get("AGENT_PER_MINUTE","60"))
    if not 1<=rate<=600:
        raise ValueError("Invalid rate")
    return make_app(Firestore() if mode=="firestore" else Demo(os.environ["AGENT_DEMO_DB"]),grants,per_minute=rate,
                    revoked_file=os.environ.get("AGENT_REVOKED_FILE"))
