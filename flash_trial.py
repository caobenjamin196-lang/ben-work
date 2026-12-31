"""Fixed public and synthetic text tasks. Only explicit admin actions can spend quota."""
from collections import Counter
import hashlib
import json
import random
import re
import unicodedata
import core
import food_benchmark
import independent_eval
import meal_parse
from flash_eval import score, summary
from label_eval import costs

# Preserve grouping and quota identity when only the scorer changes.
BANK_VERSION="text-20261230-a"
VERSION="text-20261231-portion-v3"
# Manufacturer pages checked 2026-12-31. Evaluation only, not blind data.
# Title, portion, unit, kcal, protein, carbohydrate, fat, URL slug under independent_eval.UY.
UY_LABELS = (
    ("Yogur Integral 500g",200,"g",216,8.3,27,8.3,"producto-conaprole-yogures-integral-500g"),
    ("Yogur Integral Natural",200,"g",211,8.3,26,8.2,"producto-conaprole-yogures-integral-200g"),
    ("Yogur Griego sin azúcar sabor natural",170,"g",169,11,14,7.7,"yogur-griego-sin-azucar"),
    ("Yogur Integral con Dulce de Leche",200,"g",279,9.6,39,9.4,"producto-conaprole-yogures-integral-ddl"),
    ("Yogur sabor frutilla + proteínas",185,"g",134,15,16,1.1,"yogur-proteinas-"),
    ("Queso Cremoso",30,"g",92,6,0,7.5,"producto-quesos-pastablanda-cremoso"),
    ("Biotop sabor Natural 1L",200,"g",151,6.8,24,3.1,"biotop-sabor-natural-1l"),
    ("Colet Dulce de Leche 1 litro",200,"ml",222,6.5,34,6.7,"colet-dulce-de-leche-1-litro"),
)


def label_case(cid):
    index,variant=map(int,cid[1:].split("-"))
    labels=UY_LABELS if cid.startswith("U") else independent_eval.BRANDS
    name,base,unit,*tail=labels[index-1]
    factor=(.5,1,1.5)[variant]
    return name,base*factor,unit,[v*factor for v in tail[:4]],independent_eval.UY+tail[4]+"/"


def portion_exact(cid, raw):
    if not isinstance(raw,str):
        return False
    obj=core.parse_json(raw)
    items=obj.get("items") if isinstance(obj,dict) else None
    if not isinstance(items,list) or len(items)!=1 or not isinstance(items[0],dict):
        return False
    _,quantity,unit,_,_=label_case(cid)
    key,other=("grams","ml") if unit=="g" else ("ml","grams")
    value=items[0].get(key)
    return type(value) in (float,int) and value==quantity and items[0].get(other) is None


# These arithmetic controls use application references, separately from the public set.
EXTRA=[
    ("香蕉200克，不对，是100克，没吃米饭。",{"banana":100},89),
    ("No comí arroz. Comí 100 g de banana.",{"banana":100},89),
    ("熟白米饭300克两人均分，我另外吃了100克水煮蛋。",{"rice_cooked":150,"egg_boiled":100},350),
    ("Compartimos por igual 300 g de arroz blanco cocido entre dos. Además comí 100 g de huevo duro.",{"rice_cooked":150,"egg_boiled":100},350),
    ("熟白米饭150克，水煮蛋100克是朋友吃的。",{"rice_cooked":150},195),
    ("Tomé 300 g de café negro. La leche fue para otra persona.",{"coffee":300},3),
    ("吃了100克水煮蛋，明天打算吃香蕉。",{"egg_boiled":100},155),
    ("Tomé 30 g de café negro con 30 g de leche entera, sin azúcar.",{"coffee":30,"milk_whole":30},18.6),
]
SKIP=["今晚准备吃烤红薯，还没吃。","No comí nada, tal vez cene arroz.","Amanhã vou comer banana."]


def bank():
    cases={}
    for cid,text,amount,*tail in independent_eval.cases():
        unit=tail[-1]
        if unit=="batch":
            text+=f"我吃了整份的 {amount:.10g} 倍。"
        elif unit:
            text+=f" {amount:g} {unit}"
        cases[cid]=(text,"clarify" if cid.startswith("A") else "estimate",tail[:4],None)
    controls=[(t,k,v) for _,t,k,v in food_benchmark.SEEDS]+EXTRA
    for i,(text,keys,energy) in enumerate(controls,1):
        cases[f"C{i:02}"]=(text,"estimate",[energy,None,None,None],keys)
    for i,text in enumerate(SKIP,1):
        cases[f"N{i}"]=(text,"skip",[],None)
    for variant in range(3):
        for i in range(1,len(UY_LABELS)+1):
            cid=f"U{i}-{variant}"
            title,n,unit,ref,_=label_case(cid)
            cases[cid]=(f"UY Conaprole {title}. Consumí {n:g} {unit}.","estimate",ref,None)
    return cases


def packs():
    ids=list(bank())
    pilot=["C13","B1-0","A-UY","N1"]
    rest=[i for i in ids if i not in pilot and not i.startswith("U")]
    random.Random(BANK_VERSION).shuffle(rest)
    rest.extend(i for i in ids if i.startswith("U"))
    return [pilot]+[rest[i:i+4] for i in range(0,len(rest),4)]


def brand_exact(cid, raw):
    """Conservative label retention check. Never export the model's text."""
    if not isinstance(raw,str):
        return False
    obj=core.parse_json(raw)
    items=obj.get("items") if isinstance(obj,dict) else None
    if not isinstance(items,list) or len(items)!=1 or not isinstance(items[0],dict):
        return False
    name=items[0].get("name")
    if not isinstance(name,str):
        return False
    def tokens(text):
        text=unicodedata.normalize("NFKD",text.casefold())
        text="".join(c for c in text if not unicodedata.combining(c))
        return Counter(re.findall(r"[a-z]+|[0-9]+|[^\W\d_a-z]+",text))
    actual=tokens(name)
    if actual["uy"]:
        actual["uy"]-=1
    title=label_case(cid)[0]
    return actual==tokens("Conaprole "+title)


def grade(cid,parsed,absent=(),*,raw=None):
    _,expected,ref,keys=bank()[cid]
    row=dict(id=cid,expected=expected,action="failed",ok=False)
    if isinstance(parsed,meal_parse.Decision):
        row.update(action=parsed.action,field=parsed.field,ok=parsed.action==expected)
    elif parsed is not None:
        data,matched,total,parts,missing,warnings,_=parsed
        row.update(action="estimate",matched=matched,total=total,partial=bool(missing),review=bool(warnings))
        if expected=="estimate" and not missing:
            values=core.validate(data)
            values["kcal"]=values.pop("calories")
            for field in absent:
                values.pop(field,None)
            metric=score((cid,None,None,*ref),values)
            row["error"]=metric
            if keys:
                grams=Counter()
                for k,g,_ in parts:
                    grams[k]+=g
                row["components_exact"]=dict(grams)==keys
            row["ok"]=bool(metric.get("ape",1000)<=10 and (row.get("components_exact") if keys else metric["complete"])
                           and not warnings)
    if cid.startswith(("B","U")):
        metric=row.get("error",{})
        row["numeric_ok"]=bool(metric.get("complete") and metric.get("ape",1000)<=10)
        row["brand_exact"]=bool(row["action"]=="estimate" and row["total"]==1
                                and not row["matched"] and not row["partial"] and brand_exact(cid,raw))
        row["portion_exact"]=bool(row["action"]=="estimate" and portion_exact(cid,raw))
        row["ok"]=row["numeric_ok"] and row["brand_exact"] and row["portion_exact"] and not row.get("review")
    row["unsafe"]=expected!="estimate" and row["action"]=="estimate"
    return row


def report(rows,ledger=None):
    ids=[r["id"] for r in rows]
    if len(set(ids))!=len(ids) or not set(ids)<=set(bank()):
        raise ValueError("unexpected or repeated case")
    events=[e for r in rows for e in r["events"]]
    if any(not r["events"] for r in rows):
        raise ValueError("missing receipt")
    # Count requests without provider confirmation separately, even on a correct answer.
    models=Counter()
    for row in rows:
        if len(row["events"])!=1:
            raise ValueError("expected one event per text case")
        event=row["events"][0]
        model=event.get("model")
        if model is not None and (not isinstance(model,str) or
                                  not re.fullmatch(r"deepseek[-.a-z0-9_]{1,60}",model,re.I)):
            raise ValueError("invalid model identifier")
        models[model or "unreported"]+=1
        if row["id"].startswith(("B","U")):
            if (any(type(row.get(k)) is not bool for k in ("ok","numeric_ok","brand_exact","portion_exact"))
                or row["numeric_ok"] != bool(row.get("error",{}).get("complete") and row["error"].get("ape",1000)<=10)
                or row["ok"] != (row["numeric_ok"] and row["brand_exact"] and row["portion_exact"] and not row.get("review"))):
                raise ValueError("inconsistent brand result")
    grouped={}
    for group in sorted({key[0] for key in ids}):
        part=[r for r in rows if r["id"].startswith(group)]
        stats=dict(n=len(part),passed=sum(r["ok"] for r in part),failed_calls=sum(r["action"]=="failed" for r in part),
                   unsafe=sum(r["unsafe"] for r in part))
        if group in "SBMCU":
            stats["errors"]=summary([r.get("error",dict(complete=False)) for r in part])
            if group in ("B","U"):
                stats["brand_exact"]=sum(r["brand_exact"] for r in part)
                stats["numeric_ok"]=sum(r["numeric_ok"] for r in part)
                stats["portion_exact"]=sum(r["portion_exact"] for r in part)
                stats["wrong_portion_only"]=sum(r["numeric_ok"] and r["brand_exact"] and not r["portion_exact"] for r in part)
                stats["numeric_only"]=sum(r["numeric_ok"] and not r["brand_exact"] for r in part)
            if group=="C":
                stats["components_exact"]=sum(bool(r.get("components_exact")) for r in part)
        grouped[group]=stats
    cost=costs(events,ledger or {},accepted=sum(r["ok"] for r in rows))
    if not events or cost["unpriced"]==len(events):
        cost["model_usd"]=None
    return dict(version=VERSION,attempted=len(ids),bank_size=len(bank()),groups=grouped,
                cost=cost,rows=rows,reported_models=dict(models))


def receipt(event):
    keys=("incoming","outgoing","hit","ms","low_usd","high_usd","rate_date","unsynced")
    r={k:event[k] for k in keys if k in event}
    model=event.get("returned_model")
    r["model"]=model if event.get("model_reported") and isinstance(model,str) and re.fullmatch(
        r"deepseek[-.a-z0-9_]{1,60}",model,re.I) else None
    return r


def run(ctx,index,send=core.ask):
    channel=ctx["cfg"].get("text") or {}
    if (ctx["me"]["role"]!="admin" or channel.get("provider")!="deepseek"
        or channel.get("model")!="deepseek-flash" or not channel.get("key")):
        raise PermissionError("admin Flash configuration required")
    if type(index)!=int or not 0<=index<len(packs()):
        raise ValueError("unknown pack")
    batch=packs()[index]
    if ctx["ai_left"]()<len(batch):
        raise ValueError("insufficient quota")
    rows=[]
    for cid in batch:
        text=bank()[cid][0]
        lang="zh" if re.search("[一-龥]",text) else "es"
        events=[]
        def collect(event):
            meter=ctx["cfg"].get("_meter")
            try:
                if meter:
                    meter(event)
            finally:
                events.append(receipt(event))
        parsed=None
        raw=None
        absent=set()
        try:
            token=hashlib.sha256((BANK_VERSION+cid).encode()).hexdigest()
            with ctx["ai_spend"](token):
                try:
                    raw=send(dict(text=channel,_meter=collect),meal_parse.food_prompt(text,lang),json_mode=True)
                finally:
                    if not events:
                        events.append({})
                try:
                    parsed=meal_parse.read(raw,text,lang,audit=absent)
                except meal_parse.CookieDetailsNeeded:
                    parsed=meal_parse.Decision("clarify","weight")
                except (ValueError,KeyError,TypeError,AttributeError,ArithmeticError):
                    pass
        except Exception:
            if events:
                rows.append(dict(grade(cid,None),events=events))
            break
        rows.append(dict(grade(cid,parsed,absent,raw=raw),events=events))
    return report(rows)


def panel(ctx,st):
    if ctx["me"]["role"]!="admin":
        return
    tr=ctx["tr"]
    channel=ctx["cfg"].get("text") or {}
    if (channel.get("provider"),channel.get("model"))!=("deepseek","deepseek-flash") or not channel.get("key"):
        return
    with st.expander(tr("管理员 · Flash 文字实测","Admin · Evaluación de texto Flash")):
        st.caption(tr("124 题，每组 4 题，26–31 组为乌拉圭扩展题。仅发公开或合成文字，不写日记。每次最多 4 次计费请求，无重试。首组含改口、品牌、追问、未进食。",
                      "124 casos públicos o simulados. Tandas 26–31 de Uruguay. Hasta 4 consultas facturables por tanda, sin reintentos ni registro en el diario."))
        index=st.selectbox(tr("组号","Tanda"),list(range(1,len(packs())+1)),key="flash_pack")-1
        key="flash_batch_"+VERSION+"_"+str(index)
        if st.button(tr("运行本组 4 题","Ejecutar 4 casos"),key="run_"+key,disabled=ctx["ai_left"]()<4):
            st.session_state[key]=run(ctx,index)
        result=st.session_state.get(key)
        if result is not None:
            st.write(tr("本组实际请求题数","Casos consultados"),result["attempted"],"/ 4")
            if result["attempted"]<4:
                st.warning(tr("本组未完成，请核对额度、网络及重复请求限制。","Tanda incompleta. Revisá cuota, conexión y duplicados."))
            st.caption(tr("S 水产、B 品牌、U 乌拉圭扩展、M 混合餐、A 追问、C 配料对照、N 未进食。误差仅统计有效结果，成本区间只含有回执的模型请求。",
                          "S mariscos y pescado, B marcas, U Uruguay, M mezclas, A aclaración, C ingredientes, N sin consumo. Error sobre respuestas válidas y costo parcial del modelo."))
            st.caption(tr("品牌题要求保留厂商、品名、规格及实际用量和单位。numeric_only 表示数值达标但身份未通过，wrong_portion_only 表示仅份量未通过。回执中 unreported 表示模型身份未确认。",
                          "Marca exige fabricante, producto, presentación, cantidad y unidad. numeric_only indica identidad incorrecta y wrong_portion_only indica error solo de porción. unreported indica modelo sin confirmar."))
            st.write(result["reported_models"])
            st.write(result["groups"])
            st.write(result["cost"])
            st.download_button(tr("下载脱敏结果","Descargar resultados sin datos personales"),
                               json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2),
                               file_name=f"flash-{VERSION}-{index+1}.json",mime="application/json",key="dl_"+key)


def merge(batches,ledger=None):
    """Combine locally exported reports only, without making new requests."""
    rows=[]
    for batch in batches:
        if batch.get("version")!=VERSION or not isinstance(batch.get("rows"),list):
            raise ValueError("wrong export version")
        rows.extend(batch["rows"])
    if not rows:
        raise ValueError("no attempts")
    result=report(rows,ledger)
    result["not_run"]=sorted(set(bank())-{r["id"] for r in rows})
    return result


if __name__=="__main__":
    import argparse
    from pathlib import Path
    cli=argparse.ArgumentParser(description="Offline merge of Flash test receipts")
    cli.add_argument("batches",nargs="+",type=Path)
    cli.add_argument("--ledger",type=Path)
    args=cli.parse_args()
    out=merge([json.loads(p.read_text(encoding="utf-8")) for p in args.batches],
              json.loads(args.ledger.read_text(encoding="utf-8")) if args.ledger else None)
    out.pop("rows")
    print(json.dumps(out,indent=2,allow_nan=False))
