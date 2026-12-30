"""Parse one weighed item. Never infer edible yield from a food name."""
import re
import unicodedata
from decimal import Decimal

MASS=re.compile(r"(?<![\d.,+\-])([0-9]+(?:[.,][0-9]+)?)\s*(公斤|千克|克|(?:kilogramos?|quilogramas?|kg|gramos?|gramas?|g)(?![a-z]))",re.I)
RIBS=re.compile(r"牛肋排|牛排骨|牛小排|猪肋排|猪排骨|排骨|\b(?:costillas?|costelas?|costelinhas?)\b")
BONE=re.compile(r"带骨|含骨|连骨|\b(?:con huesos?|com ossos?)\b")
NET=re.compile(r"去骨|无骨|可食部分|\b(?:sin huesos?|sem ossos?)\b")
CONFLICT=re.compile(r"生重.*[烤炖煎炸煮熟]|[烤炖煎炸煮熟].*生重|生.*熟重|熟重.*生")
MULTI=re.compile(r"和|加了|另有|还有|再加|以及|[+、,，;；]|\b(?:y|e|con salsa|com molho)\b")
PREFIX=re.compile(r"^(?:我(?:今天)?吃了|吃了|今天吃了|com[ií]\s+|eu comi\s+)",re.I)


def grams(value):
    if type(value) not in (int,float,Decimal):
        raise ValueError("invalid mass")
    n=Decimal(str(value))
    if not n.is_finite() or not 0<n<=3000:
        raise ValueError("invalid mass")
    return n


def edible(total, refuse=0):
    weight=grams(total)
    if type(refuse) not in (int,float,Decimal) or refuse!=0:
        weight-=grams(refuse)
    return float(grams(weight))


def equivalent(amount, *, from_batch, to_batch):
    """All masses are edible and from one batch. No nutrient retention assumption."""
    source=grams(from_batch)
    target=grams(to_batch)
    part=grams(amount)
    if part>source:
        raise ValueError("portion exceeds batch")
    return float(part*target/source)


def parse(text):
    q=PREFIX.sub("",unicodedata.normalize("NFKC",text).strip().lower()).strip()
    found=list(MASS.finditer(q))
    if not found:
        return None
    if len(found)!=1:
        return dict(reason="multiple_weights")
    m=found[0]
    num=m[1]
    if re.search(r"[.,]\d{3}$",num):
        return dict(reason="ambiguous_separator")
    weight=Decimal(num.replace(",","."))
    if m[2].lower().startswith(("k","q","千","公")):
        weight*=1000
    if not 1<=weight<=3000:
        return dict(reason="weight_range")
    left,right=q[:m.start()].strip(),q[m.end():].strip()
    right=re.sub(r"^(?:的|de\s+)","",right)
    food=" ".join(x for x in [left,right] if x).strip("。.")
    if re.search(r"装|净含量|包装|整包|\b(?:envase|paquete|embalagem|pacote)\b",food):
        return dict(reason="confirm_consumed_quantity")
    if not food or MULTI.search(food) or re.search(r"没吃|不吃|打算|准备吃|\b(no|não|nao|mañana|amanhã)\b",food):
        return dict(reason="confirm_single_item")
    if CONFLICT.search(food):
        return dict(reason="confirm_weighing_state")
    if BONE.search(food) or (RIBS.search(food) and not NET.search(food)):
        return dict(reason="confirm_edible_weight",gross_g=float(weight),food=food)
    if RIBS.search(food):
        return dict(reason="confirm_rib_cut_and_method",edible_g=float(weight),food=food)
    food=food.replace("生重","生").replace("熟重","熟")
    return dict(food=food,edible_g=float(weight))


def calculator(st,tr,key):
    with st.expander(tr("换算可食重量及生熟重量","Calcular peso comestible y equivalencia")):
        st.caption(tr("仅使用同一批食物的实测克数。总重与骨头等废弃部分必须同为生重或同为熟重。",
                      "Usá gramos medidos del mismo lote. Pesá el total y los descartes en el mismo estado."))
        def field(title,suffix):
            return st.number_input(title,min_value=0.,max_value=3000.,value=0.,key=key+suffix)
        total=field(tr("本份总重 (g)","Peso de la porción (g)"),"_total")
        waste=field(tr("本份未吃的骨、皮等 (g)","Descartes de la porción (g)"),"_waste")
        direction=st.radio(tr("换算方向","Conversión"),[0,1,2],format_func=lambda i:[
            tr("仅扣除废弃部分","Solo descontar descartes"),
            tr("熟重转生重","De cocido a crudo"),tr("生重转熟重","De crudo a cocido")][i],key=key+"_direction")
        if direction:
            raw=field(tr("整批生重（去骨等后）g","Lote comestible crudo (g)"),"_raw")
            cooked=field(tr("整批熟重（去骨等后）g","Lote comestible cocido (g)"),"_cooked")
        if total:
            try:
                net=edible(total,waste)
                value=equivalent(net,from_batch=cooked if direction==1 else raw,
                                 to_batch=raw if direction==1 else cooked) if direction else net
            except ValueError:
                st.warning(tr("请核对废弃部分和整批重量。","Revisá descartes y pesos del lote."))
            else:
                st.write(tr("对应可食克数","Gramos comestibles equivalentes"),round(value,2))
                st.caption(tr("请按结果选择对应生熟条目。仅换算质量，不估算流失的脂肪、汤汁或额外用油。",
                              "Elegí la preparación correspondiente. No estima pérdidas de grasa, jugos ni aceite añadido."))
