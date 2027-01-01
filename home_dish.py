"""Home cooking scenarios. Estimates only, never write through the Agent."""
import re
import meal_questions as mq
from cooking import OilBalance, oil_panel
from typing import Annotated
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator
import nutrition as n

TOMATO="tomato_egg_rice"
from cn_library import MENU, ES, METHOD, REFS, RAW, PROCESS
STEPS={
 TOMATO:("炒蛋盛出","炒番茄出汁","回锅翻匀"),
 "bitter_melon_egg":("炒蛋盛出","炒苦瓜","回锅翻匀"),
 "egg_fried_rice":("焯蔬菜","炒蛋","加熟米饭和蔬菜翻炒"),
 "pepper_pork_rice":("腌肉","炒肉盛出","炒青椒后回锅"),
 "garlic_broccoli_beef":("腌肉","焯西兰花","炒肉后加蒜和西兰花"),
 "eggplant_minced_pork":("微波处理茄子（未过油）","炒肉末","加茄子焖煮"),
}
BASE={d["key"]:{k:v for k,v in d["ingredients"].items()
                if d["key"]=="egg_fried_rice" or k not in ("rice_cooked","brown_rice_cooked")}
      for d in n.DISHES if d["key"] in STEPS}
COOKED={"bitter_melon","rice_cooked","peas","pork_lean","broccoli","beef_lean","eggplant","pork_ground"}
MAIN={TOMATO:("egg","tomato"),"bitter_melon_egg":("egg","bitter_melon"),
      "egg_fried_rice":("egg","rice_cooked"),"pepper_pork_rice":("pork_lean","green_pepper"),
      "garlic_broccoli_beef":("beef_lean","broccoli"),"eggplant_minced_pork":("eggplant","pork_ground")}
LEGACY=frozenset(BASE)
for k in MENU.keys()-LEGACY:
    oil,*steps=PROCESS[METHOD[k]]
    BASE[k]=dict(REFS[k][0]["grams"],oil=oil)
    STEPS[k]=tuple(steps)
    MAIN[k]=tuple(x for x in BASE[k] if x not in ("oil","garlic"))


def foods(k):
    return n.FOODS if k in LEGACY else RAW


def cooked(k):
    return COOKED if k in LEGACY else set()


GRAM=Annotated[float,Field(strict=True,ge=0,le=3000)]


def identify(text):
    name=re.sub(r"^(?:我)?(?:今天)?(?:吃了)?(?:一份|一盘)?","",text.strip()).rstrip("。")
    return next((k for k,v in MENU.items() if name in v or (text==k and k!=TOMATO)),None)


class Dish(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    dish:str=Field(min_length=1,max_length=60)
    grams:dict[str,GRAM]=Field(default_factory=dict)
    eggs:int|None=Field(default=None,strict=True,ge=1,le=30)
    oil_balance:OilBalance|None=None
    oil_steps:tuple[GRAM,GRAM]|None=None
    fraction:float|None=Field(default=None,strict=True,gt=0,le=1)

    @model_validator(mode="after")
    def check(self):
        k=identify(self.dish)
        if k is None or set(self.grams)-BASE[k].keys():
            raise ValueError("unsupported dish or ingredient")
        if self.eggs is not None and ("egg" not in BASE[k] or "egg" in self.grams):
            raise ValueError("use egg count OR net egg weight")
        if self.oil_balance is not None and ("oil" in self.grams or self.oil_steps is not None):
            raise ValueError("specify only one oil input")
        if self.oil_steps is not None and (METHOD[k]!="egg" or "oil" in self.grams):
            raise ValueError("use either total oil or two frying steps")
        if any(self.grams.get(x,1)==0 for x in MAIN[k]):
            raise ValueError("missing main ingredient")
        return self


def preview(req):
    k=identify(req.dish)
    amounts={**BASE[k],**req.grams}
    why={key:"input" if key in req.grams else "template" for key in amounts}
    if req.eggs is not None:
        amounts["egg"]=req.eggs*50
        why["egg"]="count_times_50g_estimate"
    if req.oil_steps is not None:
        amounts["oil"]=sum(req.oil_steps)
        why["oil"]="sum_of_two_steps"
    if req.oil_balance is not None:
        amounts["oil"]=req.oil_balance.net
        why["oil"]="input"
    fields=("kcal","protein","carbs","fat")
    raw={f:sum(Decimal(str(foods(k)[key][f]))*Decimal(str(g))/100
               for key,g in amounts.items()) for f in fields}
    def totals(fraction):
        return {f:float(round(v*Decimal(str(fraction)),2)) for f,v in raw.items()}
    ask=[]
    if req.fraction is None:
        ask.append("这盘菜你吃了几成？")
    if why["oil"]=="template":
        ask.append("炒蛋和炒菜两次合计放了多少油？" if METHOD[k]=="egg"
                   else "茄子是否过油？请填实际吃进菜里的油量。" if k=="eggplant_minced_pork"
                   else "这盘菜一共用了多少油？")
    if why.get("egg")=="template":
        ask.append("用了几个鸡蛋？有去壳净重可直接填克数。")
    if why.get("tomato")=="template":
        ask.append("西红柿大约多少克？")
    if why.get("sugar")=="template":
        ask.append("是否加糖？没加请填 0 克。")
    for key in MAIN[k]:
        if why[key]=="template" and key not in ("egg","tomato"):
            ask.append(foods(k)[key]["zh"]+("熟重" if key in cooked(k) else "净重")+"多少克？")
    scenarios=[]
    if why["oil"]=="template":
        for oil in sorted({max(0,amounts["oil"]-5),amounts["oil"],amounts["oil"]+5}):
            kcal=raw["kcal"]+Decimal(str(n.FOODS["oil"]["kcal"]))*(oil-amounts["oil"])/100
            scenarios.append(dict(oil_g=oil,batch_kcal=float(round(kcal,2)),
                                 portion_kcal=None if req.fraction is None else
                                 float(round(kcal*Decimal(str(req.fraction)),2))))
    result=dict(status="estimate",oil_scenarios=scenarios,oil_steps=req.oil_steps,dish=MENU[k][0],steps=STEPS[k],ingredients=amounts,
                basis=why,questions=ask,batch=totals(1),
                portion=None if req.fraction is None else totals(req.fraction),
                fraction=req.fraction,oil_kcal_per_5g=round(n.FOODS["oil"]["kcal"]*.05,2),
                cooked_grams=sorted(cooked(k).intersection(amounts)),
                includes_rice="rice_cooked" in amounts,source="App recipe + USDA SR28" if k in LEGACY else "Guide example + USDA SR Legacy/SR28 proxies",
                references=REFS[k],method=METHOD[k],steps_basis="illustrative",
                proxies={x:foods(k)[x]["usda"] for x in amounts},
                oil_unconfirmed=why["oil"]=="template",
                note="指南仅供对照。做法、默认油量和肉类部位为假设。按整盘均匀分配，计入所填全部油量。未计额外酱料、锅底残油或烹饪损耗。")

    if req.oil_balance is not None:
        result["oil_balance"]=req.oil_balance.summary()
        result["note"]="按新加油减去单独量出的未食用油估算，整盘均匀分配。原料参考量及肉类部位为假设，未计额外酱料和其他损耗。"
    result["next_question"]=mq.home(result,foods(k),cooked(k),MAIN[k],k not in LEGACY)
    return result


def panel(st,tr,scope,ctx=None):
    import hashlib
    mode=st.radio(tr("功能","Modo"),[tr("家常菜记录","Registro"),tr("资料库试算","Consulta"),tr("拉美特色菜","Latinoamérica")],
                key=scope+"mode",horizontal=True)
    if mode==tr("拉美特色菜","Latinoamérica"):
        import regional_catalog
        return regional_catalog.panel(st,tr,scope+"latam")
    if mode==tr("资料库试算","Consulta"):
        import cn_index
        return cn_index.panel(st,tr,scope+"reference")
    key=st.selectbox(tr("家常菜参考配方","Receta casera de referencia"),list(MENU),
                     format_func=lambda k:tr(MENU[k][0],ES[k]),
                     key=scope+"dish")
    prefix=scope+key
    st.caption(tr("下方是原文用量对照。做法、油量和肉类部位是估算。","Ejemplos publicados. Preparación, aceite y cortes estimados."))
    for ref in REFS[key]:
        desc=" · ".join(tr(ref["labels"][x],RAW[x]["es"])+f" {g} g" for x,g in ref["grams"].items())
        if ref["url"]:
            st.caption(f'[{ref["title"]}]({ref["url"]}) · {ref["locator"]} · {desc}')
        else:
            st.caption(tr("仅有 App 配方，暂无来源核验。","Solo receta de la app, sin verificar."))
    if key in LEGACY:
        st.caption(tr("试算沿用 App 配方，部分使用熟重，与原文用量不同。","Se usa la receta de la app con algunos pesos cocidos."))
    else:
        st.caption(tr("按首条示例试算，食材填烹调前可食净重。","Primer ejemplo, peso comestible antes de cocinar."))
    st.caption(tr(" → ".join(STEPS[key]),"Revisá la preparación y el aceite usado."))
    if key==TOMATO:
        st.caption(tr("参考做法为5 克油炒蛋盛出，再用 5 克油炒番茄，最后合炒。若沿用锅中余油，第二次只填新加的油。",
                      "Ejemplo con 5 g para huevos y 5 g para tomates. En el segundo paso contá solo el aceite nuevo."))
    if key!="egg_fried_rice":
        st.caption(tr("只算这道菜，配饭另记。","No incluye arroz de acompañamiento."))
    st.caption(tr("空白沿用参考克数。填 0 表示未放可选配料。每个蛋暂按去壳 50 克。",
                  "En blanco se usa la referencia. Cero omite un extra. Cada huevo se estima en 50 g sin cáscara."))
    pct=st.number_input(tr("你吃了整盘的百分之几？","¿Qué porcentaje comiste?"),1.,100.,value=None,key=prefix+"pct")
    import portion_memory as pm
    memory=pm.enabled(ctx,st) if ctx else {}
    saved=pm.get_item(memory,pm.token("recipe",key))
    defaults={}
    if saved:
        st.text(pm.recipe_text(saved,foods(key),tr))
        if st.checkbox(tr("这次沿用常用做法，下面可修改","Usar mi receta esta vez y ajustar abajo"),
                       key=prefix+"reuse"+memory["revision"]):
            defaults=saved
            prefix+=memory["revision"]
    raw=defaults.get("grams",{})
    steps=defaults.get("oil_steps")
    overrides={}
    eggs=oil=None
    def amount(label,code,low=0.):
        value=steps[0 if code=="a" else 1] if steps and code in ("a","b") else raw.get(code)
        return st.number_input(label,low,3000.,value=value,key=prefix+code)
    net="egg" in BASE[key] and st.checkbox(tr("我知道去壳蛋重","Sé el peso sin cáscara"),"egg" in raw,key=prefix+"net")
    if "egg" in BASE[key] and not net:
        eggs=st.number_input(tr("鸡蛋个数（留空按参考克数）","Huevos (en blanco usa gramos de referencia)"),1,30,value=defaults.get("eggs"),key=prefix+"count")
    balance=None
    if st.toggle(tr("按步骤计算加油和剩油","Calcular aceite agregado y recuperado"),key=prefix+"balance") is True:
        balance=oil_panel(st,tr,prefix+"balance_")
        if balance is None:
            return
    elif METHOD[key]=="egg" and st.checkbox(tr("分别填写两次用油","Ingresar aceite en dos pasos"),steps is not None,key=prefix+"split"):
        a=amount(tr("炒蛋用油 g","Aceite para huevo g"),"a")
        b=amount(tr("炒蔬菜另加油 g","Aceite adicional para verduras g"),"b")
        if a is None or b is None:
            st.info(tr("两次都要填，没另加油填 0。","Completá ambos valores. Si no agregaste más, ingresá 0."))
            return
        oil=(a,b)
    for code,g in BASE[key].items():
        if code=="egg" and not net or code=="oil" and (oil is not None or balance is not None):
            continue
        label=tr(foods(key)[code]["zh"],foods(key)[code]["es"])
        if code in cooked(key):
            label+=tr("（熟重）"," (cocido)")
        value=amount(label+tr(f" 参考 {g} g",f" referencia {g} g"),code,1. if code in MAIN[key] else 0.)
        if value is not None:
            overrides[code]=value
    req=Dish(dish=MENU[key][0],grams=overrides,eggs=eggs,oil_steps=oil,oil_balance=balance,fraction=pct/100 if pct else None)
    if memory and (overrides or eggs is not None or oil is not None or balance is not None):
        row=pm.recipe_entry(key,req)
        if balance is not None:
            st.caption(tr("常用做法只保留净留油，复用时不要再扣剩油。","Se guarda el aceite neto. No vuelvas a restar el sobrante."))
        st.caption(tr("只记住下面列出的整盘用量，不保存食用比例和空白项。再次保存会替换这道菜的常用量。",
                      "Se guardan solo estas cantidades de la receta, sin la fracción ni valores omitidos. Reemplazan las anteriores."))
        st.text(pm.recipe_text(row,foods(key),tr))
        if st.button(tr("只保存常用做法","Guardar solo mi receta"),key=prefix+pm.token(row,memory["revision"])):
            pm.change(ctx,st,memory,"save",row)
    result=preview(req)
    import nutrition_quality as quality
    level=quality.recipe_evidence(result)
    st.caption(quality.caption(level,tr))
    if level["defaults"]:
        default_names=[tr(foods(key)[x]["zh"],foods(key)[x]["es"]) for x in level["defaults"]]
        st.caption(tr("仍按参考量或个数折算 · ","Cantidades de referencia o por unidad · ")+", ".join(default_names))
    if level.get("oil_comparison"):
        scenarios=level["oil_comparison"]
        st.caption(tr("只改变整盘用油时，你这份的热量对比","Tu porción si solo cambia el aceite de la receta"))
        st.text(" / ".join(f"{s['batch_oil_g']:g} g → {s['portion_kcal']:g} kcal" for s in scenarios))
    st.write(tr("估计整盘","Receta estimada"),result["batch"]["kcal"],"kcal")
    st.caption(tr("净留油每差 5 克，整盘相差约 44 千卡。按均匀分配估算。",
                  "5 g de aceite cambian el total en unas 44 kcal. Se supone mezcla uniforme."))
    mq.show(st,tr,result["next_question"])
    if result["oil_scenarios"]:
        st.caption(tr("不同用油量下的整盘试算（仅作对比）","Total con distintas cantidades de aceite (ejemplos)"))
        st.text("  /  ".join(f"{s['oil_g']} g → {s['batch_kcal']:.0f} kcal" for s in result["oil_scenarios"]))
    if key==TOMATO:
        st.caption(tr("按家常参考做法，糖和两次用油可改。未放糖请填 0，番茄酱等另算。",
                      "Ajustá azúcar y aceite. Ingresá 0 si no usaste azúcar. Kétchup aparte."))
    if result["portion"]:
        v=result["portion"]
        st.write(tr("本份估算","Porción estimada"),v["kcal"],"kcal")
        st.text(tr("蛋白质 / 碳水 / 脂肪","Proteína / carbohidratos / grasa")+f" (g) {v['protein']} / {v['carbs']} / {v['fat']}")
        if result["oil_unconfirmed"] and key not in LEGACY:
            return
        confirm=prefix+hashlib.sha256(req.model_dump_json().encode()).hexdigest()
        if not 0.05<=v["kcal"]<=50000:
            st.warning(tr("请检查份量。","Revisá la porción."))
            return
        if st.checkbox(tr("已核对份量，接受未填写项目使用参考值","Acepto las referencias para los datos omitidos"),key=confirm):
            if st.button(tr("确认保存估算","Guardar estimación"),key=confirm+"save"):
                return result
