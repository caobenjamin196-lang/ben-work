import base64, calendar, datetime as dt, hashlib, json, math, urllib.request
from zoneinfo import ZoneInfo

MEALS = dict(breakfast="早餐", lunch="午餐", dinner="晚餐", snacks="加餐")
FIELDS = ("calories","protein","carbs","fat")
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
def parse_json(raw):
    """Pull the first JSON object out of a model reply (tolerates fences and text around it)."""
    import re
    text=re.sub(r"```(?:json)?","",raw or "").strip()
    listed=re.search(r"\[\s*\{",text)
    start,end=text.find("{"),text.rfind("}")
    if start<0 or end<start: raise BadReply(f"no json, {len(text)} chars")
    try:
        if listed and listed.start()<start: return {"items":json.loads(text[listed.start():text.rfind("]")+1])}
        return json.loads(text[start:end+1])
    except json.JSONDecodeError as e:
        raise BadReply(f"broken json at {e.pos} of {len(text)} chars") from None

def num(v):
    """Accept 300, 300.5, "300", "300 g", "约300克" and ranges ("150-200 g" gives 175); reject anything else."""
    import re
    if type(v) in (int,float): return float(v)
    if isinstance(v,str):
        one=r"(\d+(?:\.\d+)?)\s*(?:g|gr|克|kcal|千卡|大卡)?"
        m=re.fullmatch(rf"\s*(?:约|大约|大概|aprox\.?|unos|~|≈)?\s*{one}\s*(?:(?:-|–|—|~|～|至|到|a)\s*{one})?\s*(?:左右)?\s*",v,re.I)
        if m: return (float(m[1])+float(m[2]))/2 if m[2] else float(m[1])
    raise ValueError("not a number")

class BadReply(ValueError):
    """The AI answered, but not with something we can use. The text says why and goes to the log: never put what the
    person ate or wrote in it."""

def ask(cfg,prompt,photos=(),send=None,json_mode=False):
    channel=cfg["vision" if photos else "text"]
    url=ENDPOINTS[channel["provider"]]
    content=[dict(type="text",text=prompt)]
    for b in photos:
        content.append(dict(type="image_url",image_url={"url":"data:image/jpeg;base64,"+base64.b64encode(b).decode()}))
    payload=dict(model=channel["model"],messages=[dict(role="user",content=content if photos else prompt)],max_tokens=4096)
    if json_mode: payload["response_format"]={"type":"json_object"}
    # DeepSeek thinks before answering unless told not to. The thinking uses up max_tokens too, and what is left for
    # the answer can be nothing at all.
    if channel["provider"]=="deepseek": payload["thinking"]={"type":"disabled"}
    req=urllib.request.Request(url,json.dumps(payload).encode(),{"Authorization":"Bearer "+channel["key"],"Content-Type":"application/json"})
    if send: return send(req)
    import time
    started = time.monotonic()
    reply = {}
    try:
        with urllib.request.urlopen(req,timeout=50) as res:
            reply = json.load(res)
        return answer(reply)
    finally:
        if cfg.get("_meter"):
            try:
                from nutrition_quality import usage_event
                cfg["_meter"](usage_event(channel, reply, bool(photos), time.monotonic()-started))
            except Exception:
                # Accounting must never cause an estimate to be retried or a meal to be lost.
                print("AI usage meter unavailable")

def answer(reply):
    """The text of a chat reply. An empty one is an error that says how the AI stopped."""
    choice=reply["choices"][0]; text=(choice["message"].get("content") or "").strip()
    if not text:
        used=reply.get("usage") or {}
        raise BadReply(f"empty answer, finish={choice.get('finish_reason')} out={used.get('completion_tokens')} "
                       f"thinking={(used.get('completion_tokens_details') or {}).get('reasoning_tokens')}")
    return text

