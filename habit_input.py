"""Local, explicit reuse. No inference from frequency, no model calls."""
from datetime import date, timedelta
import math
import re

import portion_memory as pm


def clean(text):
    return " ".join(text.casefold().strip(" 。.!！").split())


USUAL = {"老样子", "还是老样子", "照旧", "平时一样", "lo de siempre", "como siempre"}
HALF = {"跟昨天一样但是少放了一半油", "和昨天一样油减半", "跟昨天一样油减半",
        "igual que ayer con la mitad de aceite", "igual que ayer con la mitad del aceite"}
MEAL = {"早餐":"breakfast","早上":"breakfast","午餐":"lunch","中午":"lunch",
        "晚餐":"dinner","晚上":"dinner","加餐":"snacks","desayuno":"breakfast",
        "almuerzo":"lunch","cena":"dinner","merienda":"snacks"}


def parse(text, kind, aliases):
    q=clean(text)
    q=re.sub(r"^(?:今天|hoy +)", "", q)
    if re.search(r"没吃|没喝|不吃|不喝|打算|准备吃|计划|明天|^(?:no |mañana |voy a )",q):
        return None
    for word,meal in MEAL.items():
        if q.startswith(word) and clean(q[len(word):].lstrip("，, :：")) in USUAL:
            return ("menu" if meal==kind else "wrong_meal",)
    if q in USUAL:
        return ("menu",)
    if q.replace("，","").replace(",","") in HALF:
        return ("half",)
    # Only strip an explicit first-person past-tense prefix for a complete
    # quantity + alias match. A verb alone cannot authorize a usual portion.
    measured=re.sub(r"^(?:(?:我)?(?:吃了|喝了) *|(?:yo )?(?:comí|tomé|bebí) )", "", q, count=1)
    matches=[]
    for key,name in aliases.items():
        name=clean(name)
        if not name:
            continue
        alias=re.escape(name)
        if q in {name,"平时的"+name,name+"照旧",name+" de siempre"}:
            matches.append(("usual",key,None,None))
            continue
        if re.fullmatch(alias+r"(?:换了个大杯|换了个小杯|大杯|小杯| grande| chico)",q):
            matches.append(("volume",key,None,"ml"))
            continue
        amount=r"([0-9]{1,5}(?:[.,][0-9]{1,2})?|[一二两三四五六七八九十])\s*(毫升|克|ml|g|块|片|个|unidades?)"
        found=(re.fullmatch(r"(?:还是那个牌子的)?"+alias+r"[，, ]*(?:今天)?(?:吃了|喝了)?\s*"+amount,measured)
               or re.fullmatch(amount+r"\s*(?:de )?"+alias,measured))
        if found:
            value,unit=found.groups()
            digits="零一二三四五六七八九十"
            n=float(digits.index(value.replace("两","二"))) if value.replace("两","二") in digits else float(value.replace(",","."))
            unit={"毫升":"ml","克":"g"}.get(unit,unit)
            matches.append(("amount" if unit in ("g","ml") else "pieces",key,n,unit))
    return matches[0] if len(matches)==1 else ("ambiguous",) if matches else None


def half_source(rows,day,kind):
    """Only a single identifiable dish from yesterday, never halve the whole meal."""
    import home_dish as h
    prior=(date.fromisoformat(day)-timedelta(days=1)).isoformat()
    items=[r for r in rows if r.get("date")==prior and r.get("kind")==kind and not r.get("removed")]
    if len(items)!=1 or items[0].get("origin")!="home_dish_estimate":
        return None
    r=items[0]
    k=h.identify(re.split(r"（估算）| \(estimación\)",r["food"])[0])
    grams=r.get("recipe_grams") or {}
    basis=r.get("recipe_basis") or {}
    if k not in h.BASE or set(grams)!=set(h.BASE[k]) or basis.get("oil") not in ("input","sum_of_two_steps"):
        return None
    if any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=3000 for x in grams.values()):
        return None
    if not grams["oil"]:
        return None
    return k,grams,basis


def half_panel(st,ctx,kind,key):
    import home_dish as h
    tr=ctx["tr"]
    source=half_source(ctx["rows_all"].values(),ctx["day"],kind)
    if not source:
        st.info(tr("昨天同餐没有唯一且用油已核对的家常菜。请在家常菜填写今天的配料和用油。",
                   "No hay una única receta de ayer con aceite confirmado. Ingresá los ingredientes y el aceite en Casera."))
        return
    k,grams,basis=source
    key+=pm.token(k,grams,basis)
    st.text(tr(h.MENU[k][0],h.ES[k]))
    st.caption(tr("整盘用油减半，其他配料沿用昨天的克数（含原估算）。请核对生熟状态。",
                  "La mitad de aceite en toda la receta. El resto conserva las cantidades de ayer, incluidas las estimadas. Revisá los pesos."))
    st.text(" · ".join(tr(h.foods(k)[x]["zh"],h.foods(k)[x]["es"])+f" {v:g} g" for x,v in grams.items() if x!="oil"))
    oil=st.number_input(tr("今天整盘油量 g","Aceite de hoy en la receta (g)"),0.,3000.,grams["oil"]/2,key=key+"oil")
    pct=st.number_input(tr("今天吃了整盘的百分之几？","¿Qué porcentaje comiste hoy?"),1.,100.,value=None,key=key+"pct")
    if pct is None:
        return
    try:
        result=h.preview(h.Dish(dish=h.MENU[k][0],grams=dict(grams,oil=oil),fraction=pct/100))
    except ValueError:
        st.warning(tr("请重新核对配料。","Revisá los ingredientes."))
        return
    v=dict(result["portion"])
    v["calories"]=v.pop("kcal")
    return dict(v,food=h.MENU[k][0]+tr("（估算）"," (estimación)")+f" {pct:g}%",
                recipe_basis=dict(basis,oil="input"),recipe_grams=result["ingredients"],
                recipe_fraction=pct/100,origin="home_dish_estimate")


def product_panel(st,ctx,intent,rows,key):
    from label_eval import CATALOG
    import personal_foods
    tr=ctx["tr"]
    op,ident,n,unit=intent
    row=rows[ident]
    target=row["product"]
    label=next((p for p in CATALOG if pm.catalog_id(p)==target),None)
    personal=None
    if label:
        name=label.title
        actual=label.unit
    else:
        try:
            for doc in ctx["root"].collection("personal_foods").stream():
                p=doc.to_dict()
                if pm.token("personal",doc.id,p["name"],p["unit"],p["base"],p["values"])==target:
                    personal,sku=p,doc.id
                    break
        except Exception:
            st.warning(tr("个人标签暂不可用。","No se pudo consultar la etiqueta."))
            return
        if not personal:
            st.info(tr("对应规格已变化或移除，请重新选择标签。","La presentación cambió o ya no existe. Revisá la etiqueta."))
            return
        name,actual=personal["name"],personal["unit"]
    st.text(name)
    if actual!=row["unit"] or (op in ("amount","volume") and unit!=actual) or (op=="pieces" and actual!="g"):
        st.info(tr("单位不一致，请按标签单位填写。","Usá la unidad de la etiqueta."))
        return
    if op=="pieces":
        if not n.is_integer() or n<=0:
            st.info(tr("请填写正整数件数。","Indicá unidades enteras positivas."))
            return
        each=st.number_input(tr(f"每块多少克？共 {n:g} 块",f"¿Gramos por unidad? Total {n:g} unidades"),.01,3000.,value=None,key=key+"each")
        if each is None:
            return
        n=n*each
    if op=="volume":
        st.info(tr("今天实际喝了多少毫升？请按饮用量填写。","¿Cuántos ml tomaste hoy?"))
    if op=="usual":
        n=row["amount"]
    limit=20. if actual=="serving" else 3000.
    if n is not None and not .01<=n<=limit:
        st.warning(tr("请核对数量和单位。","Revisá cantidad y unidad."))
        return
    amount=st.number_input(tr("今天实际用量","Cantidad de hoy")+f" ({actual})",.01,limit,value=n,key=key+pm.token(n))
    if amount is None:
        return
    if personal:
        return dict(personal_foods.portion(personal,amount),origin="personal_label",personal_food_id=sku)
    return dict(label.portion(amount),food=f"{name} {amount:g} {actual}",origin="label_"+label.market.lower(),label_url=label.url)


def panel(st,ctx,kind,text,scope,meal,ai_option=False):
    import meal_reuse, reliability
    from core import validate
    tr=ctx["tr"]
    if not text.strip():
        return False
    state=pm.enabled(ctx,st)
    rows={k:r for k in state.get("items",{}) if (r:=pm.get_item(state,k)) and r["type"]=="product"}
    intent=parse(text,kind,{k:r["name"] for k,r in rows.items()})
    if not intent:
        return False
    key="habit_"+pm.token(ctx["me"]["uid"],scope,state.get("revision"),intent,st.session_state.get("saves",0))
    if ai_option and st.checkbox(tr("跳过常用量，使用普通估算","Omitir preferencias y estimar"),key=key+"skip"):
        return False
    st.caption(tr("本次在 App 内核对，不调用模型。","Revisión local sin consultar al modelo."))
    if intent[0]=="menu":
        menus={k:t for k,t in (ctx["profile"].get("meal_templates") or {}).items() if isinstance(t,dict) and isinstance(t.get("items"),list) and t["items"] and isinstance(t.get("name"),str) and t["name"]}
        if not menus:
            st.info(tr("还没存套餐。请在常吃里把本餐保存为套餐。","Guardá primero un menú en Repetir."))
        else:
            pick=st.selectbox(tr("今天是哪份套餐？","¿Qué menú comiste hoy?"),list(menus),index=None,
                              format_func=lambda k:menus[k]["name"],key=key+pm.token(menus))
            if pick:
                meal_reuse.render(ctx,kind,meal,inline=True,preset=pick)
        return True
    if intent[0] in ("wrong_meal","ambiguous"):
        st.info(tr("请切换到对应餐次。" if intent[0]=="wrong_meal" else "有同名简称，请在标签中选择具体规格。",
                   "Cambiá de comida." if intent[0]=="wrong_meal" else "Alias repetido. Elegí la presentación en Etiqueta."))
        return True
    try:
        item=half_panel(st,ctx,kind,key) if intent[0]=="half" else product_panel(st,ctx,intent,rows,key)
        if not item:
            return True
        item.update(validate(item))
    except (ValueError,ArithmeticError):
        st.warning(tr("请核对标签与实际份量。","Revisá la etiqueta y la cantidad."))
        return True
    st.text(f"{meal} · {item['food']} · {item['calories']:g} kcal")
    st.caption(tr("蛋白质 / 碳水 / 脂肪 (g)","Proteína / carbohidratos / grasas (g)")+
               f" · {item['protein']:g} / {item['carbs']:g} / {item['fat']:g}")
    if st.button(tr("确认记下本次用量","Confirmar esta cantidad"),key=key+pm.token(item)):
        from datetime import datetime, timezone
        reliability.save_entry(ctx,dict(item,date=ctx["day"],kind=kind,created=datetime.now(timezone.utc).isoformat()))
        st.session_state.saves=st.session_state.get("saves",0)+1
        st.rerun()
    return True
