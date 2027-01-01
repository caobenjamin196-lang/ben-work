"""Deterministic preview hints. A question never supplies a missing answer."""
from cooking import FRIED

# UX threshold for optional prompts only; not an accuracy guarantee.
MIN_OPTIONAL_KCAL = 10


def ask(field, zh, es, *, ingredient=None, reason="required", scenario=None):
    return dict(field=field, ingredient=ingredient, reason=reason,
                text={"zh":zh, "es":es}, scenario=scenario)


def show(st, tr, question):
    if question is None:
        return
    words=question["text"]
    st.info(tr(words["zh"],words["es"]))
    example=question["scenario"]
    if example:
        grams, kcal=example["delta_g"], example["portion_delta_kcal"]
        st.caption(tr(f"整盘该项相差 {grams:g} 克，你这份约差 {kcal:g} 千卡。",
                      f"Una diferencia de {grams:g} g en la receta cambia tu porción en unas {kcal:g} kcal."))


def fraction():
    return ask("fraction","这份菜你吃了多少？可以说一半或几分之几。","¿Qué parte comiste? Por ejemplo, la mitad.")


def confirm():
    return ask("checked","份量、用油、配菜和调料都核对过了吗？",
               "¿Confirmás las cantidades, el aceite, los acompañamientos y los condimentos?")


def home(result, foods, cooked, main, requires_oil):
    share=result["fraction"]
    if share is None:
        return fraction()
    ranked=[]
    for key, origin in result["basis"].items():
        if origin!="template" or key not in (*main,"oil","egg","tomato","sugar"):
            continue
        # Compare declared changes, not learned errors or confidence intervals.
        grams=result["ingredients"][key]
        change={"oil":5,"egg":50,"sugar":5}.get(key, grams*.25)
        delta=change*foods[key]["kcal"]*share/100
        mandatory=requires_oil and key=="oil"
        if not mandatory and delta < MIN_OPTIONAL_KCAL:
            continue
        scenario=dict(delta_g=change, portion_delta_kcal=round(delta,2))
        if key=="egg":
            zh,es="整盘用了几个鸡蛋？知道去壳净重也可以填克数。","¿Cuántos huevos usaste? También podés indicar gramos sin cáscara."
        elif key=="oil":
            zh,es="整盘实际用了多少克油？没放填 0，过油只算留在菜里的油。","¿Cuánto aceite quedó en la receta? Si no usaste, indicá 0."
            if result["method"]=="egg":
                zh,es="炒蛋和炒菜两次合计新加了多少克油？余油不重复计。","¿Cuántos gramos de aceite agregaste en los dos pasos, sin contar dos veces el sobrante?"
        elif key=="sugar":
            zh,es="整盘额外加了多少克糖？没加填 0。","¿Cuántos gramos de azúcar agregaste? Si no agregaste, indicá 0."
        else:
            zh=foods[key]["zh"]+("熟重" if key in cooked else "烹调前可食净重")+"是多少克？"
            es="¿Cuántos gramos de "+foods[key]["es"]+(" ya cocidos?" if key in cooked else " comestibles antes de cocinar?")
        hint=ask("eggs" if key=="egg" else "grams",zh,es,ingredient=key,
                 reason="required_oil" if mandatory else "sensitivity",scenario=scenario)
        ranked.append((mandatory,delta,key,hint))
    return max(ranked,key=lambda v:v[:3])[-1] if ranked else None


# Preparation state only. These hints never supply a weight or a nutrient value.
STATE_HINTS = {
    "虾皮": ("区分干虾皮和泡发后的重量，别按鲜虾算。","Distinguí camarón seco de rehidratado, no uses datos de camarón fresco."),
    "黑米": ("区分生黑米和熟饭，不用熟饭克数套生米标签。","Distinguí arroz negro crudo de cocido. No uses peso cocido con etiqueta en crudo."),
    "蒜苗": ("核对蒜苗还是蒜瓣。","Confirmá si son brotes o dientes de ajo."),
    "豆腐皮": ("区分鲜豆皮、干豆皮和泡发后的重量。","Distinguí láminas de tofu frescas, secas y rehidratadas."),
    "豆腐丝": ("核对干湿状态和是否已拌油。","Revisá si las tiras de tofu están secas, hidratadas o ya tienen aceite."),
    "香干": ("核对原味或调味香干，调味油不要重复算。","Verificá el tofu prensado y si ya incluye aceite."),
    "粉条": ("区分干粉条和泡发后的重量。","Distinguí fideos de almidón secos de hidratados."),
    "杏鲍菇": ("区分鲜菇和干制品。","Confirmá si el hongo de cardo es fresco o seco."),
}


def state_hint(x):
    return STATE_HINTS.get(x, ("克数和标签必须对应同一加工状态。",
                               "El peso y la etiqueta deben corresponder al mismo estado."))


def chinese(q, result, special, missing):
    status=result["status"]
    if status=="estimate":
        return None
    if status=="unknown":
        return ask("dish","请确认一道菜的名称和主料。","¿Cuál es el plato y su ingrediente principal?")
    if status=="choose":
        return ask("variant","哪一条参考配方最接近你的做法？","¿Qué receta se parece más a la tuya?")
    if missing:
        x=missing[0]
        zh,es=state_hint(x)
        if x not in q.grams:
            return ask("grams",zh+x+"的实际可食重量是多少克？",es+" "+f"¿Cuántos gramos comestibles de {x} usaste?",ingredient=x)
        return ask("labels",zh+x+"同状态的每 100 克营养表是什么？",es+" "+f"¿Qué indica la etiqueta de {x} por 100 g en ese estado?",ingredient=x)
    if q.fraction is None:
        return fraction()
    if (result["method"] in FRIED or q.dish.startswith(tuple(FRIED))) and not q.net_oil_confirmed:
        return ask("net_oil_confirmed","能确认只计留在食物里的油，不计整锅炸油吗？",
                   "¿Confirmás que solo contás el aceite retenido y no todo el de la freidora?")
    if q.oil_g is None:
        return ask("oil_g","整份净留油多少克？没有填 0。","¿Cuántos gramos de aceite quedaron en la receta? Si no hay, indicá 0.")
    for key in result["grams"]:
        if key in special and key not in q.grams:
            zh,es=special[key]
            return ask("grams",zh+"实际多少克？",es+" ¿Cuántos gramos?",ingredient=key)
    if result["method"]=="勾芡" and q.extra_starch_g is None:
        return ask("extra_starch_g","额外勾芡用了几克干淀粉？","¿Cuántos gramos de almidón seco extra usaste?")
    if q.sugar_g is None:
        return ask("sugar_g","整份另加糖多少克？没有填 0。","¿Cuántos gramos de azúcar extra? Si no hay, indicá 0.")
    return confirm() if not q.checked else None


def regional(q, result, ingredients, needs_label=()):
    if result["status"]=="estimate":
        return None
    if result["status"]=="unknown" or "supported" in result:
        return ask("dish","请确认国家、当地菜名和馅料。","¿De qué país es el plato, cómo se llama y qué relleno lleva?")
    context=getattr(q,"context","home")
    if context!="home":
        if not q.sku:
            if context=="chain" and not q.brand:
                return ask("brand","当地品牌和规格是什么？","¿Cuál es la marca y la presentación local?")
            if not q.reference:
                return ask("reference","同款产品的营养资料来自哪里？","¿Cuál es la fuente nutricional del producto local?")
            if not q.label:
                return ask("label","每 100 克的热量和三大营养素是多少？","¿Cuántas kcal y macros hay por 100 g?")
        if q.size_g is None:
            return ask("size_g","整份可食净重是多少克？","¿Cuánto pesa la porción completa en gramos comestibles?")
    if q.fraction is None:
        return fraction()
    if context=="home":
        extras=("fry","oil","sugar")
        main=[x for x in result["required"] if x not in extras]
        if not main and not any(g>0 and x not in extras for x,g in q.grams.items()):
            return ask("grams","用了什么主料，整份各多少克？","¿Qué ingredientes principales usaste y cuántos gramos de cada uno?")
        for x in [*main,*[i for i in extras if i in result["required"]]]:
            if x in q.grams:
                continue
            if x=="fry":
                return ask("grams","油炸部分实际留油几克？不要填炸锅总油量。","¿Cuántos gramos de aceite absorbió la fritura? No cuentes toda la freidora.",ingredient=x)
            if x=="oil":
                return ask("grams","煎炒净留油几克？不含另计的炸油，没有填 0。","¿Cuántos gramos de aceite quedaron del salteado, sin repetir la fritura? Si no hay, indicá 0.",ingredient=x)
            if x=="sugar":
                return ask("grams","额外放糖几克？没有填 0。","¿Cuántos gramos de azúcar extra? Si no hay, indicá 0.",ingredient=x)
            zh,es=ingredients[x][:2]
            return ask("grams",f"整份的{zh}有多少克？",f"¿Cuántos gramos de {es} usaste en total?",ingredient=x)
        for x in q.grams:
            if (x in needs_label or x not in ingredients) and x not in q.labels:
                zh,es=ingredients[x][:2] if x in ingredients else ("清单外食材","ingrediente adicional")
                return ask("labels",zh+"每 100 克的营养表是什么？",f"¿Qué indica la etiqueta de {es} por 100 g?",ingredient=x)
    return confirm() if not q.checked else None
