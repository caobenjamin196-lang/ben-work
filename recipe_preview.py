"""Local-only batch recipe preview. No diary access or model calls."""
from decimal import Decimal
import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator
from food_markets import MARKETS
from portion_query import parse
import usda_catalog as u

SPLIT=re.compile(r"[、;+；\n]|(?<!\d),|,(?!\d)|(?<!^)和|还有|以及|再加|\s+(?:y|e)\s+",re.I)
NEG=re.compile(r"没有|没吃|不吃|不放|没放|不要|打算|明天|说错|改成|\b(no|não|nao|mañana|amanhã|tal vez)\b",re.I)
DRINK=re.compile(r"酒|乙醇|\b(fernet|cerveza|cerveja|vino|vinho|whisk[ey]+|alcohol|álcool)\b",re.I)
GENERIC=re.compile(r"^(?:生|熟|烤)?(?:猪肉|牛肉|羊肉|肉|鸡肉|油|食用油|调料|咖喱块|方便面)$|^(?:carne|cerdo|pollo|frango|porco|aceite|óleo)$",re.I)
VOLUME=re.compile(r"(?<![0-9.,+-])([0-9]+(?:[.,][0-9]{1,2})?)\s*(?:毫升|ml\b)",re.I)
METRICS=("kcal","protein","carbs","fat")


class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False,str_strip_whitespace=True)


class Choice(Strict):
    fragment: str=Field(min_length=1,max_length=200)
    fdc: str=Field(pattern=r"^FDC:[0-9]+$")


class Recipe(Strict):
    text: str=Field(min_length=1,max_length=600)
    market: str|None=None
    fraction: float|None=Field(default=None,strict=True,gt=0,le=1)
    extras_checked: StrictBool=False
    choices: dict[int,Choice]=Field(default_factory=dict,max_length=20)

    @model_validator(mode="after")
    def verify(self):
        if self.market is not None and self.market not in MARKETS:
            raise ValueError("market")
        chunks=split(self.text)
        if not 1<=len(chunks)<=20 or any(len(x)>200 for x in chunks):
            raise ValueError("1-20 items, 200 characters each")
        if any(i<0 or i>=len(chunks) or c.fragment!=chunks[i] for i,c in self.choices.items()):
            raise ValueError("selection does not match recipe")
        return self


def split(text):
    # Split full-width commas first so a weight followed by another weight
    # cannot turn into a decimal on Unicode normalization.
    text=unicodedata.normalize("NFKC",text.replace("，",";"))
    return [x.strip() for x in SPLIT.split(text) if x.strip()]


def item(text,market):
    if NEG.search(text):
        return dict(reason="confirm_intent")
    if DRINK.search(text):
        return dict(reason="separate_drink_check_total_label")
    if VOLUME.search(text):
        return dict(reason="need_volume_label_or_weighed_grams")
    parsed=parse(text)
    if not parsed:
        return dict(reason="need_edible_grams")
    if "reason" in parsed:
        return parsed
    food=parsed["food"]
    if GENERIC.fullmatch(food):
        return dict(**parsed,reason="specify_cut_or_product")
    hits=u.search(food,5,market)
    return dict(**parsed,candidates=hits,reason="select_reference" if hits else "check_label_or_preparation")


def preview(recipe):
    chunks=split(recipe.text)
    issues=[]
    rows=[]
    totals=[Decimal(0)]*4
    for i,text in enumerate(chunks):
        row=dict(index=i,fragment=text,**item(text,recipe.market))
        rows.append(row)
        choice=recipe.choices.get(i)
        if choice and choice.fdc in {x["query"] for x in row.get("candidates",[])}:
            food=u.product(choice.fdc[4:])
            amounts=[Decimal(str(v))*Decimal(str(row["edible_g"]))/100 for v in food["values"]]
            totals=[a+b for a,b in zip(totals,amounts)]
            row.pop("reason")
            row.update(fdc=choice.fdc,source=food["url"],values=scaled(amounts,1))
        elif choice:
            row["reason"]="invalid_selection"
    if not recipe.extras_checked:
        issues.append("confirm_oil_sauce_and_seasonings")
    if recipe.fraction is None:
        issues.append("need_consumed_fraction")
    result=dict(status="clarify",items=rows,questions=issues)
    if not issues and not any("reason" in row for row in rows):
        result.update(status="preview",batch=scaled(totals,1),portion=scaled(totals,recipe.fraction))
    return result


def scaled(values,fraction):
    return {name:float(round(value*Decimal(str(fraction)),2)) for name,value in zip(METRICS,values)}


class Drink(Strict):
    # One source only. EU 1169/2011 Annex XIV, ethanol 7 kcal per gram.
    ethanol_g: float|None=Field(default=None,strict=True,ge=0,le=1000)
    label_kcal_per_100ml: float|None=Field(default=None,strict=True,ge=0,le=1000)
    consumed_ml: float|None=Field(default=None,strict=True,gt=0,le=5000)

    @model_validator(mode="after")
    def verify(self):
        if (self.ethanol_g is not None,self.label_kcal_per_100ml is not None,
            self.consumed_ml is not None) not in [(True,False,False),(False,True,True)]:
            raise ValueError("use either ethanol grams or full label with volume")
        return self

    def result(self):
        if self.ethanol_g is not None:
            return dict(status="partial",ethanol_kcal=round(7*self.ethanol_g,2),total_kcal=None)
        return dict(status="preview",total_kcal=round(self.consumed_ml*self.label_kcal_per_100ml/100,2))


def panel(st,tr,scope,market):
    import hashlib
    from pydantic import ValidationError
    with st.expander(tr("整锅配方与饮品试算（不保存）","Receta y bebidas (sin guardar)")):
        text=st.text_area(tr("每种食材一行，填写整锅可食克重，含油和酱料",
                             "Un ingrediente por línea en gramos comestibles, incluidos aceite y salsas"),
                          max_chars=600,key=scope+"_recipe")
        if text.strip():
            try:
                recipe=Recipe(text=text,market=market or None)
            except ValidationError:
                st.warning(tr("限 20 种食材，每项最多 200 字。","Hasta 20 ingredientes de 200 caracteres cada uno."))
                return
            key=scope+hashlib.sha256(recipe.model_dump_json().encode()).hexdigest()[:16]
            choices={}
            for row in preview(recipe)["items"]:
                fragment=row["fragment"]
                options={c["query"]:c["name"] for c in row.get("candidates",[])}
                if not options:
                    messages={
                        "confirm_edible_weight":tr("请扣除骨头后称重","Pesá la parte sin hueso"),
                        "specify_cut_or_product":tr("请补充部位或具体产品","Indicá corte o producto"),
                        "need_edible_grams":tr("请填写可食克重","Indicá gramos comestibles"),
                        "separate_drink_check_total_label":tr("饮品请分开试算","Calculá la bebida aparte"),
                        "confirm_intent":tr("请只保留实际使用的食材","Incluí solo ingredientes usados"),
                    }
                    st.text(fragment+" — "+messages.get(row["reason"],tr("核对单位、品名和做法","Verificá unidad, alimento y cocción")))
                    continue
                selected=st.selectbox(tr("核对食材","Verificá el ingrediente")+" "+str(row["index"]+1),
                                      list(options),index=None,format_func=options.get,key=key+"pick"+str(row["index"]))
                st.text(fragment)
                if selected:
                    choices[row["index"]]=Choice(fragment=fragment,fdc=selected)
            percent=st.number_input(tr("吃了整锅的百分之几？","¿Qué porcentaje de la receta comiste?"),
                                    min_value=0.,max_value=100.,value=0.,key=key+"pct")
            checked=st.checkbox(tr("已核对全部食材、用油和调料","Verifiqué ingredientes, aceite y condimentos"),key=key+"extras")
            if checked and percent and len(choices)==len(split(text)):
                result=preview(Recipe(text=text,market=recipe.market,choices=choices,
                                      fraction=percent/100,extras_checked=True))
                if result["status"]=="preview":
                    import nutrition_quality as quality
                    st.caption(quality.caption(quality.recipe_evidence(result),tr))
                    st.caption(tr("按均匀分配计算，不估算烹饪流失。","Supone mezcla uniforme, sin estimar pérdidas."))
                    for field,title in (("batch",tr("整锅","Receta")),("portion",tr("本份","Porción"))):
                        v=result[field]
                        st.text(f"{title} {v['kcal']} kcal · "+tr("蛋白质 / 碳水 / 脂肪","Proteína / carbohidratos / grasa")+
                                f" (g) {v['protein']} / {v['carbs']} / {v['fat']}")
        method=st.radio(tr("饮品单独计算","Bebida por separado"),[0,1,2],format_func=lambda i:[
            tr("不计算","Omitir"),tr("完整饮品标签","Etiqueta completa"),tr("仅纯酒精克数","Solo gramos de etanol")][i],
            key=scope+"method")
        if method==1:
            kcal=st.number_input("kcal / 100 ml",0.,1000.,value=None,key=scope+"kcal")
            ml=st.number_input(tr("饮用量 ml","Volumen tomado ml"),0.,5000.,key=scope+"ml")
            if kcal is not None and ml:
                st.text(str(Drink(label_kcal_per_100ml=kcal,consumed_ml=ml).result()["total_kcal"])+" kcal")
        if method==2:
            g=st.number_input(tr("纯乙醇克数（不是酒液毫升）","Gramos de etanol puro, no ml de bebida"),0.,1000.,key=scope+"ethanol")
            st.text(tr("仅酒精贡献，不含糖和配饮","Solo etanol, sin azúcar ni mezclas")+" "+
                    str(Drink(ethanol_g=g).result()["ethanol_kcal"])+" kcal")
