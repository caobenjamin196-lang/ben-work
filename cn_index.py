"""Exact source lookup and read-only, explicitly chosen reference calculations."""
import csv
import meal_questions as mq
from cooking import Label100, RULES, FRIED, LABELS, ES, label_panel
from typing import Literal
import hashlib
import re
from collections import defaultdict
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field
from cn_library import RAW, SOURCES, product

FILE=Path(__file__).with_name("cn_index.psv")
EXCLUDE=set("普洱茶 无花果茶 玉米须茶 葡萄 西芹 去骨猪大排 带壳牡蛎 蒸泥金针菇".split())


def extract(texts):
    unique=defaultdict(set)
    for source,text in texts.items():
        text=re.sub(r"\s","",text)
        for dish,body in re.findall(r"([一-鿿]{2,14})（([^（）]{1,110})）",text):
            if dish in EXCLUDE or not re.fullmatch(r"[一-鿿]+\d+g(?:，[一-鿿]+\d+g)*",body):
                continue
            items=sorted((x,int(g)) for x,g in re.findall(r"([一-鿿]+)(\d+)g",body))
            if len(dict(items))!=len(items) or not all(0<g<=1000 for x,g in items):
                continue
            unique[dish," ".join(f"{x}:{g}" for x,g in items)].add(source)
    return [(d,"".join(sorted(s)),v) for (d,v),s in sorted(unique.items())]


def mapping():
    result={}
    for line in FILE.with_name("cn_map.txt").read_text(encoding="utf8").splitlines():
        code,*names=line.split()
        if code.isdigit():
            p=product(code)
            proxy=dict(zip(("kcal","protein","carbs","fat"),p["values"]),usda=p["name"],fdc=code)
        else:
            proxy=RAW[code]
        for name in names:
            if name in result:
                raise ValueError(name)
            result[name]=proxy
    return result


FOOD=mapping()
STARCH=dict(zip(("kcal","protein","carbs","fat"),product("169698")["values"]))


def load():
    result=defaultdict(dict)
    with FILE.open(encoding="utf8") as f:
        for dish,s,items in csv.reader(f,delimiter="|"):
            ident=hashlib.sha256((dish+"|"+items).encode()).hexdigest()[:12]
            grams={x:int(g) for x,g in (pair.split(":") for pair in items.split())}
            if ident in result[dish] or s not in ("A","B","AB") or not grams:
                raise ValueError(dish)
            result[dish][ident]=dict(id=ident,sources=list(s),grams=grams,missing=sorted(grams.keys()-FOOD.keys()))
    return dict(result)


class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False,strict=True)
    dish:str=Field(min_length=1,max_length=32)
    variant:str|None=Field(default=None,max_length=12)
    grams:dict[str,float]=Field(default_factory=dict,max_length=30)
    oil_g:float|None=Field(default=None,ge=0,le=300)
    sugar_g:float|None=Field(default=None,ge=0,le=300)
    fraction:float|None=Field(default=None,gt=0,le=1)
    checked:bool=False
    labels:dict[str,Label100]=Field(default_factory=dict,max_length=30)
    method:Literal["过油","干煸","红烧","勾芡","油炸"]|None=None
    net_oil_confirmed:bool=False
    extra_starch_g:float|None=Field(default=None,ge=0,le=300)


SPECIAL={
    "海带":("只接受鲜海带克数，不可填干重。","Solo alga kelp fresca."),
    "紫菜":("只接受鲜紫菜克数，干品请用标签。","Solo alga fresca, para seca usá etiqueta."),
    "面条":("只接受干小麦面克数，参照干素面。","Solo fideos secos de trigo."),
    "粉丝":("只接受绿豆粉丝干重。","Solo fideos secos de frijol mungo."),
    "木耳":("只接受干木耳克数，泡发重量不可直接填。","Solo peso seco del hongo negro."),
    "香菇":("只接受鲜香菇克数，干香菇不可直接填。","Solo shiitake fresco.")}


def lookup(q):
    result=_lookup(q)
    missing=sorted(set(INDEX[q.dish][q.variant]["missing"])-q.labels.keys()) if result["status"]=="unmapped" else []
    result["next_question"]=mq.chinese(q,result,SPECIAL,missing)
    return result


def _lookup(q):
    rows=INDEX.get(q.dish)
    if not rows:
        return dict(status="unknown",questions=["请确认菜名和主料，组合餐请拆开。"])
    out=dict(dish=q.dish,variants=list(rows.values()),sources={k:SOURCES[k] for k in "AB"},
             note="指南示例，克数按烹调前可食净重试算。部位和品种是近似匹配。油糖另填，未计其他调料、残油和损耗。")
    if q.variant is None:
        return dict(out,status="choose",questions=["请核对配料并选择一条参考配方。"])
    if q.variant not in rows:
        raise ValueError("unknown variant")
    row=rows[q.variant]
    if q.grams.keys()-row["grams"].keys() or any(not 0<g<=3000 for g in q.grams.values()):
        raise ValueError("invalid override")
    if q.labels.keys()-q.grams.keys():
        raise ValueError("label requires matching explicit weight")
    missing=sorted(set(row["missing"])-q.labels.keys())
    if missing:
        return dict(out,status="unmapped",questions=["需填写同状态实际克数及每100克营养标签："+"、".join(missing)])
    method=q.method or next((x for x in RULES if q.dish.startswith(x)),None)
    foods={**FOOD,**{x:dict(v.model_dump(),usda="user label / 100g") for x,v in q.labels.items()}}
    grams={**row["grams"],**q.grams}
    out.update(method=method,process_tip=RULES.get(method),grams=grams,proxies={x:foods[x]["usda"] for x in grams},overrides=sorted(q.grams))
    ask=[]
    for x in grams:
        if x in SPECIAL and x not in q.grams:
            ask.append(SPECIAL[x][0]+"请明确填写重量。")
    if (method in FRIED or q.dish.startswith(tuple(FRIED))) and not q.net_oil_confirmed:
        ask.append("请确认填入的是净留油量。")
    if method=="勾芡" and q.extra_starch_g is None:
        ask.append(RULES[method]+"请填额外淀粉克数。")
    if q.oil_g is None:
        ask.append("整份实际用油多少克？没放填 0，过油请核实留在菜中的油。")
    if q.sugar_g is None:
        ask.append("额外加糖多少克？没加填 0。")
    if q.fraction is None:
        ask.append("吃了整份的多少？")
    if not q.checked:
        ask.append("请确认生净重、干湿、肉类部位和配料匹配，额外酱汁另计。")
    if ask:
        return dict(out,status="clarify",questions=ask)
    batch={f:(sum(foods[x][f]*g for x,g in grams.items())+
              STARCH[f]*(q.extra_starch_g or 0)+RAW["oil"][f]*q.oil_g+
              RAW["sugar"][f]*q.sugar_g)/100 for f in ("kcal","protein","carbs","fat")}
    return dict(out,status="estimate",extra_starch_g=q.extra_starch_g,oil_g=q.oil_g,sugar_g=q.sugar_g,fraction=q.fraction,
                portion={f:round(v*q.fraction,2) for f,v in batch.items()},
                batch={f:round(v,2) for f,v in batch.items()})


if __name__=="__main__":
    import sys
    lines=extract({k:Path(sys.argv[i]).read_text(encoding="utf8") for i,k in enumerate("AB",1)})
    data="".join("|".join(r)+"\n" for r in lines)
    if "--build" in sys.argv:
        FILE.write_text(data,encoding="utf8")
    if FILE.read_text(encoding="utf8")!=data:
        raise ValueError("source index differs")
INDEX=load()


def export_index(db):
    db.executescript("""
    CREATE TABLE reference(id TEXT PRIMARY KEY,dish TEXT,sources TEXT,missing TEXT);
    CREATE INDEX by_dish ON reference(dish);
    CREATE TABLE component(variant TEXT,food TEXT,grams INTEGER,proxy TEXT,kcal100 REAL,
                           PRIMARY KEY(variant,food));
    """)
    for dish,rows in INDEX.items():
        for i,r in rows.items():
            db.execute("INSERT INTO reference VALUES(?,?,?,?)",(i,dish,"".join(r["sources"]),",".join(r["missing"])))
            for x,g in r["grams"].items():
                p=FOOD.get(x,{})
                db.execute("INSERT INTO component VALUES(?,?,?,?,?)",(i,x,g,p.get("usda"),p.get("kcal")))


def panel(st,tr,scope):
    dish=st.selectbox(tr("查中文菜名","Plato en chino"),sorted(INDEX),index=None,key=scope+"name")
    if not dish:
        return
    rows=INDEX[dish]
    def describe(i):
        r=rows[i]
        return " · ".join(f"{x} {g} g" for x,g in r["grams"].items())+(
            tr("（需标签）"," (requiere etiqueta)") if r["missing"] else "")
    ident=st.selectbox(tr("选择与实际做法相符的配方","Elegí una receta"),list(rows),index=None,
                       format_func=describe,key=scope+dish)
    if not ident:
        return
    row=rows[ident]
    prefix=scope+ident
    for s in row["sources"]:
        title,url=SOURCES[s]
        st.caption(f"[{title}]({url}) · {dish}")
    labels={}
    method=st.selectbox(tr("关键制作步骤","Técnica principal"),[None,*LABELS],
        index=next((j for j,x in enumerate(LABELS,1) if dish.startswith(x)),0),
        format_func=lambda x:tr(x,ES[LABELS.index(x)]) if x else tr("常规","Normal"),key=prefix+"method")
    net=False
    starch=None
    if method:
        st.caption(tr(RULES[method],"Revisá aceite retenido, azúcar, salsas y almidón extra."))
    if method in FRIED or dish.startswith(tuple(FRIED)):
        net=st.checkbox(tr("仅填写净留油量","Solo aceite retenido"),key=prefix+"net")
    if method=="勾芡":
        starch=st.number_input(tr("额外干玉米淀粉 g","Almidón de maíz extra g"),0.,300.,value=None,key=prefix+"starch")
    st.caption(tr("只读试算。按烹调前可食净重，肉类去骨，谷物按干重。请检查下方对应食材。额外酱料和烹饪损耗未计。",
                  "Solo estimación. Peso neto crudo sin huesos, cereales secos. Revisá equivalencias. No incluye salsas ni pérdidas."))
    amounts={}
    for x,g in row["grams"].items():
        use=x not in FOOD or st.checkbox(tr(x+" 使用包装标签",x+" usar etiqueta"),key=prefix+x+"use")
        if use:
            st.info(tr(*mq.state_hint(x)))
            st.caption(x+tr(" 按同状态每100克标签填写，并填实际重量"," Etiqueta por 100 g y peso real en el mismo estado"))
            try:
                lab=label_panel(st,tr,prefix+x+"lab")
            except ValueError:
                st.warning(tr("请检查标签数值。","Revisá la etiqueta."))
                return
            if lab is None:
                return
            labels[x]=lab
        else:
            st.caption(x+" · "+FOOD[x]["usda"])
        if x in SPECIAL and not use:
            st.info(tr(SPECIAL[x][0],SPECIAL[x][1]))
        value=st.number_input(f"{x} · {g} g",0.1,3000.,value=None,key=prefix+x)
        if value is not None:
            amounts[x]=value
        elif use:
            st.info(tr("标签必须配合实际克数。","Ingresá el peso real."))
            return
    oil=st.number_input(tr("整份用油 g（无油填 0）","Aceite total g (0 si no hay)"),0.,300.,value=None,key=prefix+"oil")
    sugar=st.number_input(tr("整份加糖 g（无糖填 0）","Azúcar extra g (0 si no hay)"),0.,300.,value=None,key=prefix+"sugar")
    pct=st.number_input(tr("吃了百分之几？","¿Qué porcentaje comiste?"),0.1,100.,value=None,key=prefix+"pct")
    q=Query(dish=dish,variant=ident,grams=amounts,labels=labels,method=method,net_oil_confirmed=net,extra_starch_g=starch,oil_g=oil,sugar_g=sugar,fraction=pct/100 if pct else None)
    checkkey=prefix+hashlib.sha256(q.model_dump_json().encode()).hexdigest()
    q.checked=st.checkbox(tr("确认配料、部位和干湿重量与上述对应项一致","Confirmo ingredientes, cortes y pesos"),key=checkkey)
    result=lookup(q)
    if result["status"]!="estimate":
        mq.show(st,tr,result["next_question"])
        return
    st.write(tr("整份估算","Total estimado"),result["batch"]["kcal"],"kcal")
    import nutrition_quality as quality
    st.caption(quality.caption(quality.recipe_evidence(result),tr))
    v=result["portion"]
    st.write(tr("个人份量估算","Tu porción"),v["kcal"],"kcal")
    st.text(tr("蛋白质 / 碳水 / 脂肪","Proteína / carbohidratos / grasa")+f" (g) {v['protein']} / {v['carbs']} / {v['fat']}")
