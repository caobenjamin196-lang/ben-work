"""Opt-in Open Food Facts preview only. No database, images or credentials."""
import json
import math
import threading
import time
import urllib.request
from urllib.error import HTTPError
from personal_foods import barcode
from label_eval import Label

LICENSE="https://opendatacommons.org/licenses/odbl/1-0/"
UA="BenWorkNutrition/1.0 (https://github.com/caobenjamin196-lang/ben-work)"
_lock=threading.Lock()
_after=0.0


def parse(data, code):
    if data.get("status")==0:
        return {"status":"not_found"}
    p=data.get("product")
    if not isinstance(p,dict) or str(p.get("code"))!=code:
        return {"status":"unverified"}
    result=dict(status="check_package",source="Open Food Facts",license=LICENSE,
                url="https://world.openfoodfacts.org/product/"+code,code=code)
    if isinstance(p.get("countries_tags"),list):
        result["_sales"]=p["countries_tags"]
    if not isinstance(p.get("product_name"),str) or not p["product_name"].strip():
        return result
    result["name"]=" · ".join(str(p[k])[:120] for k in ("brands","product_name","quantity") if p.get(k))
    n=p.get("nutriments")
    errors=p.get("data_quality_errors_tags") or []
    if errors==["en:nutrition-data-per-serving-missing-serving-size"] and p.get("nutrition_data_per")=="100g":
        result["missing_serving"]=True
    elif errors:
        return result
    if not isinstance(n,dict) or p.get("no_nutrition_data")=="on":
        return result
    # OFF uses the _100g suffix even for liquids. Never infer a density.
    unit={"g":"g","kg":"g","ml":"ml","l":"ml"}.get(str(p.get("product_quantity_unit")).lower())
    basis=p.get("nutrition_data_per")
    if not unit or basis not in ("100g","100ml"):
        return result
    # The package quantity does not establish the nutrition table's basis.
    if basis != "100"+unit:
        return dict(result,reason="verify_nutrition_basis")
    values=[]
    for key in ("energy-kcal","proteins","carbohydrates","fat"):
        v=n.get(key+"_100g")
        if type(v) not in (int,float) or not math.isfinite(v) or v<0 or n.get(key+"_modifier"):
            return result
        values.append(v)
    e,protein,carbs,fat=values
    if e>930 or max(values[1:])>100 or (unit=="g" and sum(values[1:])>102):
        return result
    if abs(4*(protein+carbs)+9*fat-e)>max(15,e*.25):
        return result
    return dict(result,status="preview",base=100,unit=unit,values=values)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def fetch(raw):
    global _after
    code=barcode(raw)
    if not code:
        raise ValueError("barcode")
    with _lock:
        if time.monotonic()<_after:
            return {"status":"rate_limit"}
        _after=time.monotonic()+2
    req=urllib.request.Request("https://world.openfoodfacts.org/api/v2/product/"+code+".json",
                               headers={"User-Agent":UA,"Accept":"application/json"})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=6) as response:
            data=json.loads(response.read(2_000_000))
        return parse(data,code)
    except HTTPError as e:
        if e.code==429:
            with _lock:
                _after=time.monotonic()+60
            return {"status":"rate_limit"}
        return {"status":"not_found" if e.code==404 else "unavailable"}
    except (OSError,ValueError,TypeError,AttributeError):
        return {"status":"unavailable"}


def portion(item,amount,unit):
    if item["status"]!="preview" or item["unit"]!=unit:
        raise ValueError("unit")
    return Label(item["name"],"","",unit,100,item["values"],0).portion(amount)


def to_label(st,code):
    """on_click: go to "new label" with the camera ready and the code filled in."""
    ss=st.session_state
    ss["label_source"]="new"
    ss["pf_code"]=code
    ss["pf_"+str(ss.get("pf_cycle",0))+"mode"]=2


def panel(st,tr,market=None):
    from food_markets import restrict
    st.caption(tr("仅在点击查询时将条码发给 Open Food Facts。社区数据仅供核对，不保存。请核实包装、每百克或每百毫升单位。","Solo se envía el código al consultar. Datos comunitarios sin guardar. Verificá el envase y la unidad por 100 g o ml."))
    st.markdown("[Open Food Facts](https://world.openfoodfacts.org/) · [ODbL 1.0]("+LICENSE+")")
    raw=st.text_input(tr("包装条码","Código de barras"),max_chars=24,key="off_code")
    if st.button(tr("查询条码","Consultar código"),key="off_lookup"):
        st.session_state.pop("off_preview",None)
        try:
            st.session_state["off_preview"]=(raw,fetch(raw))
        except ValueError:
            st.warning(tr("条码无效，请核对数字。","Código inválido."))
    saved=st.session_state.get("off_preview")
    if not saved or saved[0]!=raw:
        return
    item=restrict(saved[1],market)
    if "name" in item:
        st.text(item["name"])
    if "url" in item:
        st.link_button("Open Food Facts · "+item["code"],item["url"])
    if item.get("market_status")=="listed":
        st.caption(tr("销售地标签匹配，配方仍需核对。","País listado. Verificá la fórmula."))
    if item["status"]!="preview":
        messages={"check_market":tr("未确认该销售市场，请核对当地包装。","Mercado sin confirmar. Verificá el envase local."),"rate_limit":tr("查询过快，请稍后再试。","Esperá antes de reintentar."),
                  "unavailable":tr("查询服务暂不可用。","Servicio no disponible."),
                  "not_found":tr("未找到条码，可以拍下包装上的营养标签。","Sin resultados. Podés fotografiar la etiqueta.")}
        if item.get("reason")=="verify_nutrition_basis":
            messages["check_package"]=tr("包装容量与营养表单位不一致。请拍标签，核对每 100 克还是每 100 毫升。",
                                         "Las unidades del envase y de la tabla difieren. Verificá la etiqueta por 100 g o 100 ml.")
        st.info(messages.get(item["status"],tr("资料不完整或有冲突，请核对实物标签。","Datos incompletos o inconsistentes. Revisá el envase.")))
        if item["status"]!="rate_limit":
            st.button(tr("改为拍营养标签","Fotografiar la etiqueta"),key="off_to_label",type="primary",on_click=to_label,args=(st,barcode(raw)))
            st.caption(tr("收藏一次，以后用条码就能找到。","La guardás una vez y después la encontrás por el código."))
        return
    if item.get("missing_serving"):
        st.caption(tr("缺少每份大小，仅按百克或百毫升数据预览。","Sin tamaño de porción. Solo se usa la base de 100 g o ml."))
    unit=item["unit"]
    st.text(f"100 {unit} · {item['values'][0]} kcal")
    amount=st.number_input(tr("预览用量","Cantidad")+" ("+unit+")",0.1,3000.0,100.0,key="off_"+item["code"])
    v=portion(item,amount,unit)
    st.text(f"{v['calories']:g} kcal · "+tr("蛋白质","Proteína")+f" {v['protein']:g} g · "+
            tr("碳水","Carbohidratos")+f" {v['carbs']:g} g · "+tr("脂肪","Grasas")+f" {v['fat']:g} g")
