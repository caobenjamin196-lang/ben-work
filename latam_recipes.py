"""Read-only ingredient worksheets. Local variants, never automatic portion assignments."""
import hashlib
import meal_questions as mq
import unicodedata
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from cooking import FIELDS, Label100, label_panel
from usda_catalog import product

URL={"UY":"https://morfar.ar/receta-del-mes-chivito-uruguayo/","CO":"https://www.recetasnestle.com.co/blog-del-sabor/recetas-caseras/arepas-rellenas","MX":"https://www.recetasnestle.com.mx/recetas/ninos-super-taco-pollo","CL":"https://www.recetasnestle.cl/index.php/recetas/receta-pastel-de-choclo-tradicional","BR":"https://www.receitasnestle.com.br/receitas/feijao-tropeiro","AR":"https://www.recetasnestle.com.ar/index.php/recetas/empanadas-de-carne","PE":"https://www.peru.travel/gastronomy/en/recipes/main-dishes/lomo-saltado.html","VE":"https://www.recetasnestle.com.ve/recetas/arepa-reina-pepiada"}
# Country, explicit variant, Chinese name, required items, configurable extras, preparation check.
DISHES={
 "UY":("Chivito al pan","乌拉圭牛排三明治","pan carne","jamon mozzarella panceta huevo mayonesa tomate lechuga cebolla manteca",
       "确认是夹面包版，薯条另计。","Confirmá que es al pan. Papas aparte."),
 "AR":("Empanadas de carne","阿根廷牛肉馅饼","tapa picada","cebolla tomate huevo aceitunas harina",
       "区分烤制和油炸，按整批或单只统一填写。","¿Al horno o fritas? Usá la misma base para masa y relleno."),
 "MX":("Tacos de pollo","墨西哥鸡肉塔可","tortilla pollo","crema queso tomate lechuga palta",
       "按全部玉米饼重量填，双层饼也要计入。","Incluí todas las tortillas, incluso las dobles."),
 "BR":("Feijão tropeiro","巴西炒豆配木薯粉","feijao mandioca","panceta linguica huevo couve cebolla",
       "豆子用煮熟沥干重，木薯粉用干重，米饭另计。","Feijão cozido e escorrido, farinha seca. Arroz à parte."),
 "CO":("Arepa con queso","哥伦比亚奶酪玉米饼","maiz queso","manteca",
       "按预煮玉米粉干重，奶酪单独计。","Harina precocida seca y queso por separado."),
 "PE":("Lomo saltado","秘鲁炒牛柳","carne cebolla tomate papa","arroz soja",
       "土豆填生重，另计薯条净留油，米饭填熟重。","Papa cruda, aceite retenido al freír y arroz cocido por separado."),
 "CL":("Pastel de choclo","智利玉米肉派","choclo picada cebolla","leche pollo huevo aceitunas manteca",
       "整盘核对玉米层、肉馅和表面撒糖。","Revisá choclo, pino y azúcar de la cubierta."),
 "VE":("Arepa reina pepiada","委内瑞拉鸡肉牛油果玉米饼","maiz pollo palta","mayonesa manteca cebolla",
       "饼皮用干粉克数，熟鸡丝、牛油果和蛋黄酱分别计。","Pesá harina seca, pollo cocido, aguacate y mayonesa por separado.")}
DATA="""pan 172675 面包 pan
carne 173121 瘦牛肉生重 carne_magra_cruda
jamon 173864 火腿 jamón
mozzarella 170845 马苏里拉 mozzarella
panceta 167914 熟培根 panceta_cocida
huevo 171287 去壳生蛋 huevo_crudo_sin_cáscara
mayonesa 171009 蛋黄酱 mayonesa
tomate 170457 番茄 tomate
lechuga 169249 生菜 lechuga
cebolla 170000 洋葱 cebolla
manteca 173410 黄油 mantequilla
picada 174030 生牛肉馅约10%脂肪 carne_molida_cruda_10%
aceitunas 169094 橄榄 aceitunas
harina 168894 小麦粉 harina_de_trigo
tortilla 175036 玉米饼 tortilla_de_maíz
pollo 171477 去皮熟鸡胸 pollo_cocido_sin_piel
crema 170857 淡奶油 crema
queso 172223 鲜奶酪 queso_fresco
palta 171705 牛油果果肉 aguacate
feijao 175200 熟斑豆沥干 feijão_cozido_escorrido
linguica 174579 熟香肠 linguiça_cozida
couve 168421 羽衣甘蓝 couve
papa 170026 生土豆 papa_cruda
arroz 168878 熟米饭 arroz_cocido
soja 174277 酱油 salsa_de_soja
choclo 169998 生甜玉米粒 choclo_crudo
leche 171265 全脂奶 leche_entera
oil 171411 炒制或煎制净留油 aceite_retenido_sin_fritura
fry 171411 另计油炸净留油 aceite_retenido_solo_fritura
sugar 169655 额外加糖 azúcar_extra"""
FOODS={}
for line in DATA.splitlines():
    key,code,zh,es=line.split()
    p=product(code)
    FOODS[key]=(zh,es.replace("_"," "),p["values"],p["url"],p["name"])
FOODS.update(
    maiz=("白色预煮玉米粉干重","harina blanca precocida seca",[366,7.21,80.07,1.89],
          "https://www.dia.es/bolleria-reposteria-y-azucar/harinas-y-levaduras/p/161360","P.A.N. blanca (España)"),
    tapa=("馅饼皮生重","tapa cruda",[320,6.2,50.3,10.5],
          "https://www.carrefour.es/supermercado/tapas-para-empanada-dona-petrona-410-g/R-744905839/p","Doña Petrona 410 g (España)"),
    mandioca=("烘烤木薯粉干重","farinha de mandioca torrada",[351,1.23,89.2,.29],
              "https://www.tbca.net.br/base-dados-en/int_statistical_composition.php?cod_produto=BRC0088B","TBCA BRC0088B"))


class Request(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False)
    market:Literal["UY","AR","MX","BR","CO","PE","CL","VE"]
    dish:str=Field(min_length=1,max_length=65)
    grams:dict[str,Annotated[float,Field(ge=0,le=5000)]]=Field(default_factory=dict,max_length=30)
    labels:dict[str,Label100]=Field(default_factory=dict,max_length=30)
    fraction:float|None=Field(default=None,gt=0,le=1)
    checked:bool=False


def norm(name):
    return "".join(x for x in unicodedata.normalize("NFD",name.strip().casefold()) if not unicodedata.combining(x))


def preview(q):
    result=_preview(q)
    result["next_question"]=mq.regional(q,result,FOODS)
    return result


def _preview(q):
    name,zh,main,extra,tip,local=DISHES[q.market]
    if norm(q.dish) not in (norm(name),zh):
        return dict(status="clarify",market=q.market,supported=name,question="请核实国家、菜名和馅料。")
    required=main.split()+["oil","sugar"]
    if q.market in ("PE","AR"):
        required.append("fry")
    keys=required+extra.split()
    if q.grams.keys()-set(keys) or q.labels.keys()-q.grams.keys() or any(q.grams.get(x)==0 for x in main.split()):
        raise ValueError("check ingredients")
    missing=[x for x in required if x not in q.grams]
    result=dict(market=q.market,dish=name,source=URL[q.market],tips=[tip,local],required=required,
                missing=missing,optional=extra.split(),portion_missing=q.fraction is None,
                proxies={x:FOODS[x] for x in keys},label_overrides=sorted(q.labels),
                note="每100克按千卡、蛋白质、碳水、脂肪排列。未填选配项按无计，须确认。配方仅供参考。")
    if missing or q.fraction is None or not q.checked:
        return dict(result,status="clarify")
    by_item={x:[g*v/100 for v in ([getattr(q.labels[x],f) for f in FIELDS] if x in q.labels else FOODS[x][2])]
             for x,g in q.grams.items()}
    def totals(scale):
        return {f:round(sum(v[i] for v in by_item.values())*scale,2) for i,f in enumerate(FIELDS)}
    return dict(result,status="estimate",grams=q.grams,batch=totals(1),fraction=q.fraction,
                portion=totals(q.fraction),kcal_by_item={x:round(v[0],2) for x,v in by_item.items()})


def panel(st,tr,scope):
    market=st.selectbox(tr("国家和菜品","País y plato"),list(DISHES),index=None,
                        format_func=lambda m:m+" · "+DISHES[m][0]+" · "+DISHES[m][1],key=scope+"country")
    if not market:
        return
    prefix=scope+market
    q=Request(market=market,dish=DISHES[market][0])
    r=preview(q)
    st.caption(f'[{q.dish}]({r["source"]}) · '+tr(*r["tips"]))
    st.caption(tr("只读试算。请统一填写整份克数，无额外油糖填 0。选配料留空视为未用。","Solo consulta. Gramos de toda la receta. Sin aceite o azúcar indicá 0. Extras en blanco se omiten."))
    for x in r["required"]+r["optional"]:
        a,b,values,url,source=FOODS[x]
        label=tr(a,b)+" g"+(" *" if x in r["required"] else "")
        g=st.number_input(label,0.1 if x in DISHES[market][2].split() else 0.,5000.,value=None,key=prefix+x)
        if g is not None:
            q.grams[x]=g
            st.caption(f"[{source}]({url}) · {values[0]} kcal / 100 g")
            if g and st.checkbox(tr("使用包装标注（每100克）","Etiqueta por 100 g"),key=prefix+x+"custom"):
                try:
                    lab=label_panel(st,tr,prefix+x+"label")
                except ValueError:
                    st.warning(tr("标签数值异常","Revisá la etiqueta"))
                    return
                if lab is None:
                    return
                q.labels[x]=lab
    pct=st.number_input(tr("吃了百分之几？","¿Qué porcentaje comiste?"),.1,100.,value=None,key=prefix+"pct")
    q.fraction=pct/100 if pct else None
    q.checked=st.checkbox(tr("确认原料和生熟状态，未填选配项均未使用","Confirmo pesos, preparación y extras omitidos"),
                          key=prefix+hashlib.sha256(q.model_dump_json().encode()).hexdigest())
    result=preview(q)
    if result["status"]!="estimate":
        mq.show(st,tr,result["next_question"])
        return
    st.write(tr("整份估算","Total"),result["batch"]["kcal"],"kcal")
    import nutrition_quality as quality
    st.caption(quality.caption(quality.recipe_evidence(result),tr))
    v=result["portion"]
    st.write(tr("本份估算","Porción"),v["kcal"],"kcal")
    st.text(tr("蛋白质 / 碳水 / 脂肪","Proteína / carbohidratos / grasa")+f" (g) {v['protein']} / {v['carbs']} / {v['fat']}")
