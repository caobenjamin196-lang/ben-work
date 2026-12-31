"""Exact-market, read-only per-product nutrition facts. No cross-market fallback."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from cooking import FIELDS

UY="https://www.mcdonalds.com.uy/menu/"
AR="https://www.argentina.gridohelado.com/tablas/TablaNutricional-Bombones.pdf"
# Local name, serving grams, published per unit kcal/P/C/F, optional published per 100 g, URL.
ITEMS={
 "UY":{
 "big-mac":("McDonald's · Big Mac",216,(532,26,48,27),None,UY+"sandwiches-de-carne/big-mac"),
 "hamburguesa":("McDonald's · Hamburguesa",82,(239,11.6,25.7,10),None,UY+"sandwiches-de-carne/hamburguesa"),
 "mcnifica":("McDonald's · McNífica",266,(517,27,37,30),None,UY+"sandwiches-de-carne/mcnifica"),
 "criollo-lomito":("McDonald's · Criollo con Lomito Queso y Huevo",None,(455,20,55,17),None,UY+"mccafe/criollo-con-lomito-queso-y-huevo"),
 "papas-m":("McDonald's · Papas medianas",100,(292,4,33,16),None,UY+"para-acompanar/papas-medianas"),
 "papas-g":("McDonald's · Papas grandes",116,(339,5,38,19),None,UY+"para-acompanar/papas-grandes"),
 "pan-grasa":("Pagnifique · Pan con grasa 1845",40,(198,2.7,17,13),None,"https://www.pagnifique.com.uy/_data/products_attachment/1845_uy.pdf")},
 "AR":{
 "crocante":("Grido · Bombón Crocante",70,(188,2.2,26,8.4),(268,3.1,37,12),AR+"#page=1"),
 "vainilla":("Grido · Bombón Vainilla Split",67,(159,3.1,20,7.4),(236,4.7,30,11),AR+"#page=1"),
 "shot":("Grido · Alfajor Shot",82,(311,4.7,37,16),(379,5.7,45,19),AR+"#page=2")}}
ITEMS.update({
 "MX":{
    "big-mac":("McDonald's · Big Mac",218,(541,23,52,21),None,"https://www.mcdonalds.com.mx/menu/hamburguesas/big-mac"),
    "papas-m":("McDonald's · Papas medianas",92,(280,4,45,9),None,"https://www.mcdonalds.com.mx/menu/para-acompanar/papas-medianas")},
 "PE":{"big-mac-blt":("McDonald's · Big Mac BLT",272,(586.34,28.89,50.43,30.61),None,"https://www.mcdonalds.com.pe/menu/hamburguesas/big-mac-blt")},
 "BR":{"big-mac":("McDonald's · Big Mac",None,(524,26,43,27),None,"https://www.mcdonalds.com.br/cardapio/sanduiches-de-carne-bovina/big-mac")}})
STAMP="2026-12-30"
CHECKED={("UY","mcnifica"):"2026-12-31",("UY","criollo-lomito"):"2026-12-31"}


def checked_on(market,item):
    return CHECKED.get((market,item),STAMP)


class Serving(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False)
    market:Literal["UY","AR","MX","PE","BR"]
    item:str=Field(min_length=1,max_length=50)
    units:float|None=Field(default=None,gt=0,le=50)
    grams:float|None=Field(default=None,gt=0,le=5000)
    confirmed:bool=False

    @model_validator(mode="after")
    def exclusive(self):
        if self.units is not None and self.grams is not None:
            raise ValueError("one basis only")
        return self


def preview(q):
    row=ITEMS[q.market].get(q.item)
    if not row:
        return {"status":"unknown"}
    name,g,values,per100,url=row
    result=dict(status="clarify",market=q.market,name=name,unit_g=g,source=url,checked_on=checked_on(q.market,q.item),
                per_unit=dict(zip(FIELDS,values)),per_100g=None if not per100 else dict(zip(FIELDS,per100)))
    if not q.confirmed or q.grams is None and q.units is None:
        return result
    if q.grams is not None and per100:
        scale=q.grams/100
        basis="published_100g"
        values=per100
    elif q.grams is not None and not g:
        return dict(result,reason="unit_only")
    elif q.grams is not None:
        scale=q.grams/g
        basis="scaled_from_unit"
    else:
        scale=q.units
        basis="published_unit"
    return dict(result,status="estimate",basis=basis,
                portion={k:round(scale*v,2) for k,v in zip(FIELDS,values)})


def export(db):
    db.execute("CREATE TABLE local_menu(market,item,name,unit_g,kcal,protein,carbs,fat,kcal100,protein100,carbs100,fat100,url,checked_on,PRIMARY KEY(market,item))")
    for m,rows in ITEMS.items():
        for code,(n,g,v,per100,url) in rows.items():
            db.execute("INSERT INTO local_menu VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (m,code,n,g,*v,*(per100 or [None]*4),url,checked_on(m,code)))


def panel(st,tr,market,scope):
    scope+=market+"product"
    rows=ITEMS[market]
    item=st.selectbox(tr("品牌及规格","Producto y tamaño"),list(rows),index=None,
                      format_func=lambda i:rows[i][0],key=scope+"item")
    if not item:
        return
    name,g,values,per100,url=rows[item]
    key=scope+item
    unit=f"{g} g" if g else tr("每份","Por unidad")
    st.caption(f"[{name}]({url}) · {unit} · {values[0]} kcal")
    st.caption(tr("只计所选单品，不含套餐和额外酱汁。","Solo el producto elegido. No incluye combo ni salsas extra."))
    by_weight=bool(g) and st.checkbox(tr("按实际吃掉的克数","Por gramos consumidos"),key=key+"weight")
    amount=st.number_input(tr("食用克数","Gramos") if by_weight else tr("吃了几份？半份填 0.5","Unidades consumidas (media = 0.5)"),
                           .01,5000. if by_weight else 50.,value=None,key=key+str(by_weight))
    if amount is None:
        return
    if not st.checkbox(tr("核对过当地产品和份量","Confirmo producto local y cantidad"),key=key+str(by_weight)+str(amount)):
        return
    r=preview(Serving(market=market,item=item,confirmed=True,**{"grams" if by_weight else "units":amount}))
    import nutrition_quality as quality
    st.caption(quality.caption(quality.with_quality(r,"chain")["quality"],tr))
    p=r["portion"]
    if r["basis"]=="scaled_from_unit":
        st.caption(tr("按公布的单份克数等比例估算。","Estimación proporcional al peso por unidad."))
    st.write(tr("本份估算","Porción"),p["kcal"],"kcal")
    st.text(tr("蛋白质 / 碳水 / 脂肪","Proteína / carbohidratos / grasa")+f" (g) {p['protein']} / {p['carbs']} / {p['fat']}")
