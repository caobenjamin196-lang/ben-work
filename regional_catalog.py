"""Country-bound recipe directory. Dish-name evidence never implies a serving weight."""
import csv
import rio
import six_cuisines as six
import chain_menu
import hashlib
import meal_questions as mq
import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from latam_recipes import DISHES, FOODS, URL, norm
from cooking import FIELDS, Label100
from usda_catalog import product

TIPS={
 "g":("肉去骨后吃了多少？请区分生熟重量、肥瘦和酱料。","¿Peso comestible sin hueso, corte, cocción y salsa?","Qual o peso sem osso, corte, preparo e molho?"),
 "s":("面包或饼皮有几层？馅料、酱和配菜分别吃了多少？","¿Cuánto pan, relleno, salsa y acompañamiento?","Quanto pão, recheio, molho e acompanhamento?"),
 "b":("面团、夹馅和奶酪各多少？整批分几份？","¿Cuánta masa, relleno y queso? ¿Cuántas porciones?","Quanta massa, recheio e queijo? Quantas porções?"),
 "f":("烤还是炸？请确认裹粉和留在食物中的油，不填整锅油。","¿Al horno o frito? Contá el rebozado y solo el aceite retenido.","Assado ou frito? Inclua o empanado e só o óleo retido."),
 "p":("主食按生重还是熟重？配料、酱和油分别多少？","¿Peso crudo o cocido? ¿Qué agregados, salsa y aceite?","Peso cru ou cozido? Quais acompanhamentos, molho e óleo?"),
 "t":("汤汁喝了多少？肉、豆和主食是否均匀分配？","¿Cuánto caldo tomaste? ¿La porción tenía la misma proporción de sólidos?","Quanto caldo tomou? A porção tinha a mesma proporção de sólidos?"),
 "d":("请核实单件重量、糖、奶油和夹心。","¿Peso por unidad, azúcar, crema y relleno?","Qual o peso por unidade, açúcar, creme e recheio?"),
 "a":("请确认净重、用油及额外调味。","¿Peso neto, aceite y aderezos?","Peso líquido, óleo e temperos?")}
INGREDIENTS={**FOODS,**rio.FOODS,**six.FOODS}
for line in """crumb 172806 面包糠 pan_rallado
garbanzo 174288 鹰嘴豆粉 harina_de_garbanzos
parmesano 170848 帕玛森 queso_parmesano
blanco 174924 白面包 pan_blanco
pasta 168928 熟意面 pasta_cocida
lentejas 172421 熟扁豆 lentejas_cocidas
provo 170850 普罗卧干酪 provolone
polenta 169697 干玉米粗粉 harina_de_maíz_seca
perejil 170416 欧芹 perejil
hongos 169251 生白蘑菇 champiñones_crudos
salsa 170054 番茄酱汁 salsa_de_tomate
chorizo 173859 生猪肉香肠 chorizo_de_cerdo_crudo
frank 173862 牛肉热狗肠 salchicha_de_res
seco 168877 生白米 arroz_crudo
ajo 169230 生蒜 ajo
condensada 171275 甜炼乳 leche_condensada""".splitlines():
    x,code,zh,local=line.split()
    p=product(code)
    INGREDIENTS[x]=(zh,local.replace("_"," "),p["values"],p["url"],p["name"])

# Editable examples for named variants. No amounts inferred.
TEMPLATES={
 "Milanesa":("carne crumb huevo","harina ajo perejil","milanesa"),
 "Milanesa a la napolitana":("carne crumb huevo mozzarella salsa","jamon harina ajo perejil","milanesa"),
 "Fainá":("garbanzo","parmesano","faina"),
 "Choripán":("pan chorizo","tomate cebolla perejil ajo","choripan"),
 "Sándwich olímpico":("blanco jamon","queso lechuga tomate huevo mayonesa aceitunas","olimpico"),
 "Fugazza":("harina cebolla","mozzarella","pizza"),
 "Revuelto gramajo":("papa huevo jamon","cebolla manteca","gramajo"),
 "Arroz con leche":("seco leche","condensada","dulce"),
 "Flan":("huevo leche","condensada","candy"),
 "Tallarines":("pasta","salsa parmesano cebolla","pasta"),
 "Tortilla de papas":("papa huevo","cebolla","potato"),
 "Pastel de papa":("papa picada cebolla","leche manteca huevo aceitunas","pastel"),
 "Polenta":("polenta","leche queso manteca salsa","polenta"),
 "Budín de pan":("blanco huevo leche","manteca","budin")}
SOURCES=json.loads(Path(__file__).with_name("regional_sources.json").read_text())
MENU={m:{} for m in DISHES}


def add(m,n,k,url,recipe=None):
    if norm(n) in MENU[m] or k not in TIPS or not url.startswith("https://"):
        raise ValueError(n)
    main,extras,source=recipe or ("","",None)
    row=dict(market=m,dish=n,category=k,name_source=url,recipe_source=source,
             required=main.split(),optional=extras.split(),tips=TIPS[k])
    if main:
        row["required"]+=["oil","sugar"]
        if k=="f" or n in ("Empanada","Pasteles criollos","Pastelitos","Chiles rellenos","Pabellón criollo","Bandeja paisa") or (m in ("AR","PE") and n==DISHES[m][0]):
            row["required"].append("fry")
    MENU[m][norm(n)]=row


for m,(name,zh,main,extras,*_) in DISHES.items():
    add(m,name,dict(UY="s",AR="b",MX="s",CO="b",VE="s",PE="p",CL="p",BR="p")[m],URL[m],(main,extras,URL[m]))
with Path(__file__).with_name("regional_catalog.psv").open(encoding="utf8") as f:
    for m,name,category,url in csv.reader(f,delimiter="|"):
        rec=rio.recipe(m,name) or six.VARIANTS.get((m,name))
        if m in ("UY","AR") and name in TEMPLATES:
            main,extras,key=TEMPLATES[name]
            rec=(main,extras,SOURCES[key])
        add(m,name,category,url,rec)


# Nutrient values in kcal and grams for the manufacturers' 20 g servings.
PRODUCTS={
    ("UY","dulce de leche"):("Conaprole Clásico 970 g",[65,1.6,11,1.6],
        "https://www.conaprole.uy/producto/producto-conaprole-dulce-de-leche-clasico-970g/"),
    ("AR","dulce de leche"):("Tregar Clásico 200 g",[61,1,11,1.4],
        "https://www.tregar.com.ar/wp-content/uploads/2024/11/FICHA-TECNICA-INF-NUTRI-DDL-CLASICO-200G-TREGAR.pdf")}


class Entry(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    market:Literal["UY","AR","MX","BR","CO","PE","CL","VE"]
    dish:str=Field(min_length=1,max_length=80)
    context:Literal["home","restaurant","chain"]="home"
    grams:dict[str,float]=Field(default_factory=dict,max_length=30)
    labels:dict[str,Label100]=Field(default_factory=dict,max_length=30)
    label:Label100|None=None
    sku:str|None=Field(default=None,min_length=1,max_length=80)
    brand:str|None=Field(default=None,min_length=1,max_length=80)
    reference:str|None=Field(default=None,min_length=1,max_length=160)
    size_g:float|None=Field(default=None,gt=0,le=10000)
    fraction:float|None=Field(default=None,gt=0,le=1)
    checked:bool=False


def preview(q):
    result=_preview(q)
    result["next_question"]=mq.regional(q,result,INGREDIENTS,rio.MANUAL)
    return result


def _preview(q):
    row=MENU[q.market].get(norm(q.dish))
    if not row:
        return dict(status="unknown",question="请核实国家和菜名，不自动替换。")
    out=dict(**row,context=q.context,status="clarify",questions=[])
    ask=out["questions"].append
    product_row=PRODUCTS.get((q.market,norm(q.dish)))
    if product_row and q.context=="chain":
        out["available_sku"]=product_row[0]
    if q.sku is not None:
        if (not product_row or q.context!="chain" or product_row[0]!=q.sku or q.grams or q.labels
                or q.label or q.reference or q.brand):
            raise ValueError("market, product or evidence mismatch")
        out.update(brand=q.sku,reference=product_row[2],source_type="manufacturer",basis_g=20)
        if q.size_g is None:
            ask("请核对食用前份量克数。")
        else:
            totals=[v*q.size_g/20 for v in product_row[1]]
    elif q.context=="home":
        if any(x is not None for x in (q.label,q.size_g,q.reference,q.brand)):
            raise ValueError("mixed evidence")
        req=row["required"] or ["oil","sugar"]+(["fry"] if row["category"]=="f" else [])
        out["required"]=req
        out["label_required"]=[x for x in req if x in rio.MANUAL]
        out["choices"]={x:INGREDIENTS[x] for x in INGREDIENTS}
        if q.labels.keys()-q.grams.keys() or any(not x.strip() or len(x)>60 or not 0<=g<=5000 for x,g in q.grams.items()):
            raise ValueError("invalid ingredient")
        if any(q.grams.get(x)==0 for x in req if x not in ("oil","sugar","fry")):
            raise ValueError("main ingredient absent")
        if not any(g>0 for x,g in q.grams.items() if x not in ("oil","sugar","fry")):
            ask("请填写实际主料和克数。")
        for x in req:
            if x not in q.grams:
                ask("请核对克数 "+x)
        parts={}
        for x,g in q.grams.items():
            if x in q.labels:
                vals=[getattr(q.labels[x],f) for f in FIELDS]
            elif x in INGREDIENTS and x not in rio.MANUAL:
                vals=INGREDIENTS[x][2]
            else:
                ask("请提供每100克营养标签 "+x)
                continue
            parts[x]=[v*g/100 for v in vals]
        totals=[sum(p[i] for p in parts.values()) for i in range(4)]
        out["label_overrides"]=sorted(q.labels)
    else:
        if q.grams or q.labels:
            raise ValueError("whole dish cannot include ingredients")
        if q.context=="chain" and not q.brand:
            ask("请提供当地连锁品牌及规格。")
        if not q.reference or not q.label:
            ask("请提供该市场、该款菜的营养资料出处及每100克数据。")
        if q.size_g is None:
            ask("请确认整份可食净重。")
        if q.label and q.size_g:
            totals=[getattr(q.label,f)*q.size_g/100 for f in FIELDS]
        out.update(brand=q.brand,reference=q.reference,source_type="user_reported")
    if q.fraction is None:
        ask("请填写实际吃掉的比例。")
    if not q.checked:
        ask("请核对份量、油、酱汁和配菜，确认没有遗漏或重复。")
    if out["questions"]:
        return out
    return dict(out,status="estimate",fraction=q.fraction,batch=dict(zip(FIELDS,map(lambda x:round(x,2),totals))),
                portion={f:round(v*q.fraction,2) for f,v in zip(FIELDS,totals)})


def export(db):
    chain_menu.export(db)
    db.execute("CREATE TABLE regional_catalog(market,dish,category,name_source,recipe_source,required,optional,PRIMARY KEY(market,dish))")
    db.execute("CREATE TABLE regional_brand(market,dish,sku,basis_g,kcal,protein,carbs,fat,source)")
    for (m,k),(sku,values,url) in PRODUCTS.items():
        db.execute("INSERT INTO regional_brand VALUES(?,?,?,?,?,?,?,?,?)",(m,MENU[m][k]["dish"],sku,20,*values,url))
    for rows in MENU.values():
        for r in rows.values():
            db.execute("INSERT INTO regional_catalog VALUES(?,?,?,?,?,?,?)",
                       (*[r[k] for k in ("market","dish","category","name_source","recipe_source")],
                        " ".join(r["required"])," ".join(r["optional"])))


def panel(st,tr,scope):
    from cooking import label_panel
    countries={"UY":"Uruguay","AR":"Argentina","BR":"Brasil","MX":"México","PE":"Perú",
               "CL":"Chile","VE":"Venezuela","CO":"Colombia"}
    market=st.selectbox(tr("国家","País"),list(countries),format_func=countries.get,index=None,key=scope+"market")
    if not market:
        return
    if market in chain_menu.ITEMS and st.radio(tr("查找方式","Buscar"),["dish","brand"],horizontal=True,
            format_func=lambda x:tr("当地菜品","Platos") if x=="dish" else tr("已核对品牌","Productos verificados"),
            key=scope+market+"lookup")=="brand":
        return chain_menu.panel(st,tr,market,scope)
    rows=MENU[market]
    k=st.selectbox(tr("当地菜名","Plato local"),sorted(rows),format_func=lambda x:rows[x]["dish"],
                   index=None,key=scope+market+"dish")
    if not k:
        return
    row=rows[k]
    name=row["dish"]
    scope+=market+k
    contexts={"home":tr("按配料","Ingredientes"),"restaurant":tr("餐厅","Restaurante"),"chain":tr("连锁品牌","Cadena")}
    mode=st.radio(tr("数据来源","Datos"),list(contexts),format_func=contexts.get,horizontal=True,key=scope+"context")
    prefix=scope+mode
    st.caption(f'[{name}]({row["name_source"]}) · '+tr(row["tips"][0],row["tips"][2 if market=="BR" else 1]))
    q=Entry(market=market,dish=name,context=mode)
    try:
        pct=st.number_input(tr("吃了百分之几？","¿Qué porcentaje comiste?"),.1,100.,value=None,key=prefix+"pct")
        q.fraction=pct/100 if pct else None
        if mode=="home":
            if row["recipe_source"]:
                st.caption(tr("配料仅作参考，需核对实际用量。","Verificá ingredientes y cantidades.")+
                           f' [↗]({row["recipe_source"]})')
            else:
                st.caption(tr("仅核对过菜名。请自行选择全部食材。","Solo nombre de referencia. Elegí todos los ingredientes."))
            req=preview(q)["required"]
            if row["required"]:
                st.caption(tr("请确认做法相符，尤其是肉的部位和生熟状态。","Verificá cortes, pesos y preparación antes de usar este ejemplo."))
                st.caption(" · ".join(tr(*INGREDIENTS[x][:2]) for x in req))
            choices=[x for x in INGREDIENTS if x not in req]
            choices.sort(key=lambda x:x not in row["optional"])
            def title(x):
                return tr(*INGREDIENTS[x][:2])
            extra=st.multiselect(tr("添加食材或配菜","Agregar ingredientes"),choices,format_func=title,key=prefix+"extra")
            st.caption(tr("输入整批克数。煎炒与油炸的净留油分开计，没有填零。","Gramos de la receta completa. Separá aceite retenido al saltear y al freír. Si no usaste, ingresá 0."))
            # Keep every selected input visible. A selected extra with missing
            # weight must never disappear from the calculation as an implicit zero.
            pending=[]
            for x in req+extra:
                lo=0. if x in ("oil","fry","sugar") else .1
                g=st.number_input(title(x)+" g",lo,5000.,value=None,key=prefix+"g"+x)
                if g is None:
                    pending.append(x)
                    continue
                q.grams[x]=g
                if g:
                    if x not in rio.MANUAL:
                        st.caption(f'[{INGREDIENTS[x][4]}]({INGREDIENTS[x][3]})')
                    if x in rio.MANUAL or st.checkbox(tr("用同状态包装标签（每100克）","Usar etiqueta por 100 g"),key=prefix+"lab"+x):
                        st.caption(tr("按每100克营养标签填","Datos por 100 g"))
                        lab=label_panel(st,tr,prefix+x+"data")
                        if lab is None:
                            return
                        q.labels[x]=lab
            count=st.number_input(tr("清单外食材数（需营养标签）","Otros ingredientes con etiqueta"),0,8,value=0,key=prefix+"more")
            for j in range(count):
                ident=prefix+"more"+str(j)
                custom=st.text_input(tr("食材名","Ingrediente"),key=ident+"n",max_chars=60).strip()
                if not custom or custom in INGREDIENTS or custom in q.grams:
                    st.info(tr("请输入不重复的食材名。","Usá nombres distintos."))
                    return
                lab=label_panel(st,tr,ident+"l")
                gram=st.number_input(custom+" g",.1,5000.,value=None,key=ident+"g")
                if lab is None or gram is None:
                    return
                q.labels[custom]=lab
                q.grams[custom]=gram
            if not row["required"] and not count and not any(x not in ("oil","sugar","fry") for x in extra):
                st.info(tr("请添加主料。","Agregá ingredientes principales."))
                return
            if pending:
                x=pending[0]
                zh,es=INGREDIENTS[x][:2]
                hint=preview(q)["next_question"]
                if not hint or hint["field"]=="checked":
                    hint=mq.ask("grams",f"整份的{zh}有多少克？",f"¿Cuántos gramos de {es} usaste?",ingredient=x)
                mq.show(st,tr,hint)
                return
        elif mode=="chain" and (market,k) in PRODUCTS and st.checkbox(
                tr("确认与该产品一致","Confirmo el producto")+" · "+PRODUCTS[market,k][0],key=prefix+"sku"):
            q.sku,values,link=PRODUCTS[market,k]
            st.caption(f"[{q.sku}]({link}) · {values[0]} kcal / 20 g")
            q.size_g=st.number_input(tr("取出多少克？","¿Cuántos gramos serviste?"),.1,10000.,value=None,key=prefix+"mass")
        else:
            st.caption(tr("只用本地同款每100克营养表。缺数据请改按配料核算。","Usá datos locales del mismo plato por 100 g. Sin datos, usá ingredientes."))
            if mode=="chain":
                q.brand=st.text_input(tr("品牌与规格","Marca y tamaño"),key=prefix+"brand",max_chars=80).strip() or None
            q.reference=st.text_input(tr("营养表出处","Fuente nutricional"),key=prefix+"ref",max_chars=160).strip() or None
            q.size_g=st.number_input(tr("整份可食净重 g","Peso comestible total g"),.1,10000.,value=None,key=prefix+"size")
            q.label=label_panel(st,tr,prefix+"whole")
        q.checked=st.checkbox(tr("已核对全部用量和营养来源","Confirmo cantidades y fuentes"),
                              key=prefix+hashlib.sha256(q.model_dump_json().encode()).hexdigest())
        result=preview(Entry.model_validate(q.model_dump()))
    except ValueError:
        st.warning(tr("请检查重量、标签单位及配料。","Verificá cantidades, unidades e ingredientes."))
        return
    if result["status"]!="estimate":
        mq.show(st,tr,result["next_question"])
        return
    import nutrition_quality as quality
    st.caption(quality.caption(quality.recipe_evidence(result),tr))
    v=result["portion"]
    st.write(tr("整份估算","Total"),result["batch"]["kcal"],"kcal")
    st.write(tr("个人份量","Tu porción"),v["kcal"],"kcal")
    st.text(tr("蛋白质 / 碳水 / 脂肪","Proteína / carbohidratos / grasa")+f" (g) {v['protein']} / {v['carbs']} / {v['fat']}")
