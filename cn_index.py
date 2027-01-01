"""Exact source lookup and read-only, explicitly chosen reference calculations."""
import csv
import meal_questions as mq
from cooking import OilBalance, oil_panel, Label100, RULES, FRIED, LABELS, ES, label_panel
from typing import Literal
import hashlib
import re
from collections import defaultdict
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, model_validator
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


# Test branch reference data, per 100 g edible portion. "usda" is the legacy
# display key, not a provenance claim. Keep the publisher and source URL.
GZ = "https://jyj.gz.gov.cn/attachment/7/7151/7151444/8532594.pdf"
SZ = "https://amr.sz.gov.cn/xxgk/qt/ztlm/spaq/kpxt/content/post_7831129.html"


def reference(title, url, kcal, protein, carbs, fat):
    values = Label100(kcal=kcal, protein=protein, carbs=carbs, fat=fat)
    return dict(values.model_dump(), usda=title, source_url=url, basis_g=100)


def japan(item, name, kcal, protein, carbs, fat):
    # Total carbohydrate, not the available-carbohydrate or monosaccharide columns.
    url = "https://fooddb.mext.go.jp/details/details.pl?ITEM_NO=" + item + "_7"
    return reference("日本食品標準成分表 2023 · "+item.split("_")[1]+" "+name,
                     url, kcal, protein, carbs, fat)


TOFU = reference("广州市儿童青少年膳食健康手册 · 附录1 豆腐干（代表值）", GZ, 197, 14.9, 9.6, 11.3)
LOCAL = {
    "荠菜": japan("06_06200", "なずな 葉 生", 35, 4.3, 7, .1),
    "杏鲍菇": japan("08_08025", "エリンギ 生", 31, 2.8, 6, .4),
    "木耳菜": japan("6_06165", "つるむらさき 茎葉 生", 11, .7, 2.6, .2),
    "蒜苔": japan("6_06224", "茎にんにく 花茎 生", 44, 1.9, 10.6, .3),
    "蟹味菇": japan("8_08016", "ぶなしめじ 生", 26, 2.7, 4.8, .5),
    "菜心": reference("香港食物安全中心 · 水果和蔬菜的營養素含量 · 菜心",
                    "https://www.cfs.gov.hk/sc_chi/nutrient/files/RA_FruitVeg_c.pdf", 18, 2.1, 1.6, .3),
    "豆干": TOFU, "豆腐干": TOFU,
    "虾皮": reference("广州市儿童青少年膳食健康手册 · 附录1 虾皮", GZ, 153, 30.7, 2.5, 2.2),
    "黑米": reference("深圳市市场监督管理局 · 认识黑米 · 中国食物成分表第6版", SZ, 341, 9.4, 72.2, 2.5),
}
FOOD=mapping()
if LOCAL.keys() & FOOD.keys():
    raise ValueError("duplicate ingredient reference")
FOOD.update(LOCAL)
STARCH=dict(zip(("kcal","protein","carbs","fat"),product("169698")["values"]))


def load():
    result=defaultdict(dict)
    with FILE.open(encoding="utf8") as f:
        for dish,s,items in csv.reader(f,delimiter="|"):
            ident=hashlib.sha256((dish+"|"+items).encode()).hexdigest()[:12]
            grams={x:int(g) for x,g in (pair.split(":") for pair in items.split())}
            if ident in result[dish] or s not in ("A","B","AB") or not grams:
                raise ValueError(dish)
            missing = grams.keys() - FOOD.keys()
            if "香干" in dish:
                missing.update(grams.keys() & {"豆干", "豆腐干"})
            result[dish][ident]=dict(id=ident,sources=list(s),grams=grams,missing=sorted(missing))
    return dict(result)


class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False,strict=True)
    dish:str=Field(min_length=1,max_length=32)
    variant:str|None=Field(default=None,max_length=12)
    grams:dict[str,float]=Field(default_factory=dict,max_length=30)
    oil_balance:OilBalance|None=None
    oil_g:float|None=Field(default=None,ge=0,le=300)
    sugar_g:float|None=Field(default=None,ge=0,le=300)
    fraction:float|None=Field(default=None,gt=0,le=1)
    checked:bool=False
    labels:dict[str,Label100]=Field(default_factory=dict,max_length=30)
    method:Literal["过油","干煸","红烧","勾芡","油炸"]|None=None
    net_oil_confirmed:bool=False
    extra_starch_g:float|None=Field(default=None,ge=0,le=300)

    @model_validator(mode="after")
    def check_oil(self):
        if self.oil_balance is not None and self.oil_g is not None:
            raise ValueError("use either net oil or measured balance")
        return self


TOFU_STATE = ("仅普通豆腐干，填食用前净重。调味、油炸或其他制品请使用对应标签。",
              "Solo tofu prensado simple, peso neto. Para otras variantes usá su etiqueta.")
SPECIAL={
    "荠菜": ("填鲜荠菜叶的生净重，焯水挤干后不能直接套用。","Pesá las hojas crudas de bolsa de pastor antes de blanquearlas."),
    "杏鲍菇": ("填鲜杏鲍菇生净重，干制品另核标签。","Pesá la seta de cardo fresca y cruda. Para la seca usá etiqueta."),
    "木耳菜": ("填鲜木耳菜嫩茎叶生净重，不是木耳。","Pesá tallos y hojas crudos de espinaca de Malabar, no hongos."),
    "蒜苔": ("填蒜薹花茎生净重，不是蒜苗或蒜瓣。","Pesá los tallos florales crudos del ajo, no hojas ni dientes."),
    "蟹味菇": ("填鲜蟹味菇生净重。","Pesá los hongos shimeji frescos y crudos."),
    "菜心": ("填鲜菜心生净重，不是白菜的菜芯。","Pesá el choy sum crudo, no el centro del repollo."),
    "豆干": TOFU_STATE, "豆腐干": TOFU_STATE,
    "虾皮": ("填未泡发虾皮净重，不是鲜虾或虾米。含水量有差异，优先用包装标签。",
             "Pesá el camarón diminuto seco antes de hidratarlo. Priorizá la etiqueta."),
    "黑米": ("填浸泡前的生黑米克数，不能填熟饭重量。",
             "Ingresá gramos de arroz negro crudo antes del remojo, no cocido."),
    "海带":("只接受鲜海带克数，不可填干重。","Solo alga kelp fresca."),
    "紫菜":("只接受鲜紫菜克数，干品请用标签。","Solo alga fresca, para seca usá etiqueta."),
    "面条":("只接受干小麦面克数，参照干素面。","Solo fideos secos de trigo."),
    "粉丝":("只接受绿豆粉丝干重。","Solo fideos secos de frijol mungo."),
    "木耳":("只接受干木耳克数，泡发重量不可直接填。","Solo peso seco del hongo negro."),
    "香菇":("只接受鲜香菇克数，干香菇不可直接填。","Solo shiitake fresco.")}


def lookup(q):
    balance=q.oil_balance
    if balance is not None:
        q.check_oil()
        q=q.model_copy(update={"oil_g":balance.net,"oil_balance":None})
    result=_lookup(q)
    if balance is not None and result["status"]=="estimate":
        result["oil_balance"]=balance.summary()
        result["note"]="按新加油减去单独量出的未食用油估算。原料按生净重试算，部位和品种为近似匹配，未计其他调料和损耗。"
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
    out["ingredient_sources"] = {
        x:dict(url=LOCAL[x]["source_url"], basis_g=100, state=SPECIAL[x])
        for x in grams if x in LOCAL and x not in q.labels
    }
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
                p={} if x in r["missing"] else FOOD.get(x,{})
                db.execute("INSERT INTO component VALUES(?,?,?,?,?)",(i,x,g,p.get("usda"),p.get("kcal")))


def serving_ratio(batch_g, eaten_g, uniform):
    """Use cooked edible weights on both sides. Never infer water loss."""
    if uniform is not True or batch_g is None or eaten_g is None:
        return None
    if any(type(x) not in (int, float) for x in (batch_g,eaten_g)) or not 0 < eaten_g <= batch_g <= 100000:
        raise ValueError("invalid cooked weights")
    return eaten_g / batch_g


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
        use=x in row["missing"] or st.checkbox(tr(x+" 使用包装标签",x+" usar etiqueta"),key=prefix+x+"use")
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
            if x in LOCAL:
                st.caption(f"{x} · [{LOCAL[x]['usda']}]({LOCAL[x]['source_url']}) · 100 g")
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
    oil=balance=None
    if st.toggle(tr("按步骤计算加油和剩油","Calcular aceite agregado y recuperado"),key=prefix+"balance") is True:
        balance=oil_panel(st,tr,prefix+"balance_")
        if balance is None:
            return
    else:
        oil=st.number_input(tr("整份净留油 g（无油填 0）","Aceite retenido g (0 si no hay)"),0.,300.,value=None,key=prefix+"oil")
    sugar=st.number_input(tr("整份加糖 g（无糖填 0）","Azúcar extra g (0 si no hay)"),0.,300.,value=None,key=prefix+"sugar")
    if st.toggle(tr("按成品称重分餐","Calcular por peso cocido"),key=prefix+"weighed") is True:
        st.caption(tr("两项都去掉餐具、骨头等。不要填生料总重。汤和固体比例不同请拆开计算。",
                      "Excluí vajilla y huesos. No uses peso crudo. Si cambia la proporción de caldo y sólidos, calculalos por separado."))
        batch=st.number_input(tr("整份成品净重 g","Peso cocido total g"),0.1,100000.,value=None,key=prefix+"batch_g")
        eaten=st.number_input(tr("实际吃下净重 g","Peso consumido g"),0.1,100000.,value=None,key=prefix+"eaten_g")
        uniform=st.checkbox(tr("我这份配料比例与整盘接近","Mi porción tiene proporciones similares al total"),
                            key=prefix+f"uniform-{batch}-{eaten}")
        try:
            fraction=serving_ratio(batch,eaten,uniform)
        except ValueError:
            st.warning(tr("吃下的重量不能超过整份。","El peso consumido supera el total."))
            return
        if fraction is None:
            st.info(tr("请填两项净重并核对配料比例。","Completá ambos pesos y confirmá las proporciones."))
            return
        st.caption(tr("实际分餐比例 ","Porción consumida ")+f"{fraction:.2%}")
    else:
        pct=st.number_input(tr("吃了百分之几？","¿Qué porcentaje comiste?"),0.1,100.,value=None,key=prefix+"pct")
        fraction=pct/100 if pct else None
    q=Query(dish=dish,variant=ident,grams=amounts,labels=labels,method=method,net_oil_confirmed=net,extra_starch_g=starch,oil_g=oil,oil_balance=balance,sugar_g=sugar,fraction=fraction)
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
