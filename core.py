import base64, calendar, datetime as dt, hashlib, json, math, urllib.request
from zoneinfo import ZoneInfo

MEALS = dict(breakfast="早餐", lunch="午餐", dinner="晚餐", snacks="加餐")
FIELDS = ("calories","protein","carbs","fat")
def account(issuer, subject, bindings):
    if not issuer or not subject:
        raise ValueError
    uid = hashlib.sha256(json.dumps([issuer,subject]).encode()).hexdigest()
    name = bindings.get(uid)
    if not name or "/" in name or list(bindings.values()).count(name)!=1:
        raise PermissionError(uid)
    return uid,name

def local_day(zone,now=None):
    return (now or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo(zone)).date()

def month(day):
    return day.replace(day=1).isoformat(),day.replace(day=calendar.monthrange(day.year,day.month)[1]).isoformat()

def legacy_days(data):
    for date,row in data.items():
        if not isinstance(row,dict): continue
        for k in MEALS:
            meal=row.get(k)
            if meal and meal.get("food")!="解析失败" and (meal.get("calories") or meal.get("food") or meal.get("text")):
                yield dict(date=date,kind=k,food=meal.get("food") or meal.get("text",""),**{f:meal.get(f,0) for f in FIELDS})
        ex=row.get("exercise")
        if ex and ex.get("burned_calories"):
            yield dict(date=date,kind="exercise",food=ex.get("text","运动"),burned=ex["burned_calories"])

def summary(rows,lo,hi):
    result={}
    for r in rows:
        if lo<=r["date"]<=hi and r["kind"] in MEALS:
            total=result.setdefault(r["date"],dict.fromkeys(FIELDS,0))
            for f in FIELDS: total[f]+=r[f]
    return result

def validate(r,exercise=False):
    if not isinstance(r,dict) or not isinstance(r.get("food"),str) or not r["food"].strip(): raise ValueError
    out={"food":r["food"].strip()[:400]}
    for f in (("burned",) if exercise else FIELDS):
        v=r[f]
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=50000: raise ValueError
        out[f]=round(v,1)
    if not out.get("burned",out.get("calories")): raise ValueError
    return out

ENDPOINTS={"deepseek":"https://api.deepseek.com/chat/completions",
           "qwen":"https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"}
def ask(cfg,prompt,photos=(),send=None):
    channel=cfg["vision" if photos else "text"]
    url=ENDPOINTS[channel["provider"]]
    content=[dict(type="text",text=prompt)]
    for b in photos:
        content.append(dict(type="image_url",image_url={"url":"data:image/jpeg;base64,"+base64.b64encode(b).decode()}))
    payload=dict(model=channel["model"],messages=[dict(role="user",content=content if photos else prompt)],max_tokens=4096)
    req=urllib.request.Request(url,json.dumps(payload).encode(),{"Authorization":"Bearer "+channel["key"],"Content-Type":"application/json"})
    if send: return send(req)
    with urllib.request.urlopen(req,timeout=50) as res:
        return json.load(res)["choices"][0]["message"]["content"].strip()
