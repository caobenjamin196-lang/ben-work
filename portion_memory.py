"""Explicit, account-scoped portion suggestions. Never scan entries or send prompts."""
import hashlib
import json
import math
import uuid

COLLECTION = "portion_preferences"
NOTICE = "portion-v1"


def token(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def catalog_id(p):
    return token("catalog",p.market,p.title,p.unit,str(p.base),list(map(str,p.values)),p.url)


def ref(ctx):
    uid = ctx["me"]["uid"]
    if not isinstance(uid,str) or not uid or "/" in uid or ctx["root"].path != "nutrition_v2/" + uid:
        raise ValueError("account changed")
    return ctx["root"].collection(COLLECTION).document("current")


def read(ctx):
    data = ref(ctx).get().to_dict() or {}
    if data and (data.get("notice") != NOTICE or not isinstance(data.get("items"), dict)
                 or not isinstance(data.get("revision"), str)):
        raise ValueError("unsupported preference version")
    return data


def enabled(ctx, st):
    try:
        return read(ctx)
    except Exception:
        st.caption(ctx["tr"]("常用量暂不可用，请手填。","No se pudieron cargar las preferencias. Ingresá la cantidad."))
        return {}


def validate(entry):
    kind = entry["type"]
    if kind == "recipe":
        import home_dish as home
        key = entry["dish"]
        if set(entry) != {"type","dish","grams","eggs","oil_steps"} or key not in home.BASE:
            raise ValueError("recipe")
        req = home.Dish(dish=home.MENU[key][0], grams=entry["grams"], eggs=entry["eggs"],
                        oil_steps=entry["oil_steps"])
        if not req.grams and req.eggs is None and req.oil_steps is None:
            raise ValueError("empty")
        return token(kind,key)
    if kind not in ("vessel","product") or set(entry) != {"type","name","unit","amount","product"}:
        raise ValueError("fields")
    name, unit, amount = entry["name"], entry["unit"], entry["amount"]
    if not isinstance(name,str) or not 1 <= len(name.strip()) <= 60 or not name.isprintable():
        raise ValueError("name")
    if unit not in ("g","ml","serving") or type(amount) not in (int,float) or not math.isfinite(amount):
        raise ValueError("unit")
    if not .01 <= amount <= (20 if unit=="serving" else 3000):
        raise ValueError("amount")
    if kind=="vessel":
        if unit!="ml" or entry["product"] is not None:
            raise ValueError("volume only")
        return token(kind,name.strip().casefold())
    if not isinstance(entry["product"],str) or len(entry["product"])!=64:
        raise ValueError("product")
    return token(kind,entry["product"])


def transition(old, revision, action, value=None):
    if (old or {}).get("revision") != revision:
        raise ValueError("stale revision")
    if action=="enable" and not old:
        items={}
    elif not old or old.get("notice")!=NOTICE:
        raise ValueError("disabled")
    elif action=="erase":
        return None
    elif action=="delete":
        items=dict(old["items"])
        del items[value]
    elif action=="save":
        items=dict(old["items"])
        items[validate(value)] = value
        if len(items)>80:
            raise ValueError("full")
    else:
        raise ValueError("action")
    return dict(notice=NOTICE,revision=uuid.uuid4().hex,items=items)


def change(ctx, st, state, action, value=None, *, amount_key=None):
    from google.cloud import firestore
    doc=ref(ctx)
    @firestore.transactional
    def apply(tx):
        old=doc.get(transaction=tx).to_dict() or {}
        new=transition(old,state.get("revision"),action,value)
        if new is None:
            tx.delete(doc)
        else:
            tx.set(doc,new)
        return new
    try:
        committed=apply(ctx["db"].transaction())
    except Exception:
        st.warning(ctx["tr"]("未确认偏好变更。请刷新核对，最多保存 80 条。","No se confirmó el cambio. Actualizá la página. Máximo 80 preferencias."))
        return
    st.session_state.pop("pending_amount_edit",None)
    if amount_key and committed and action=="save" and value["type"]=="product":
        # Preserve this form only. Never preselect a preference on the next meal.
        st.session_state["pending_amount_edit"]=token(ctx["me"]["uid"],amount_key,committed["revision"])
    st.session_state.pop("backup_raw",None)
    st.session_state["portion_changed"]=token(ctx["me"]["uid"])
    st.rerun()


def get_item(state,key):
    item=state.get("items",{}).get(key)
    try:
        return item if item and validate(item)==key else None
    except (ValueError,KeyError,TypeError,AttributeError):
        return None


def options(state, product, unit):
    result={}
    for k in state.get("items",{}):
        row=get_item(state,k)
        if not row or row.get("unit")!=unit:
            continue
        if row["type"]=="vessel" or row["product"]==product:
            result[k]=row
    return result


def amount_input(ctx,st,state,product,unit,label,default,key,step=.5):
    tr=ctx["tr"]
    rows=options(state,product,unit)
    selected=None
    if rows:
        selected=st.selectbox(tr("可选常用量","Cantidad habitual opcional"),list(rows),index=None,
            format_func=lambda i:f"{rows[i]['name']} · {rows[i]['amount']:g} {unit}",
            key=key+"pick"+state["revision"])
    if selected:
        default=rows[selected]["amount"]
        st.caption(tr("这是上次保存的参考量，请按今天实际用量修改。","Es una referencia guardada. Ajustá la cantidad de hoy."))
    carry=st.session_state.pop("pending_amount_edit",None)
    if carry and not selected and carry==token(ctx["me"]["uid"],key,state.get("revision")):
        saved=get_item(state,token("product",product))
        if saved and saved["unit"]==unit:
            default=saved["amount"]
    return st.number_input(label,min_value=.01,max_value=20. if unit=="serving" else 3000.,
                           value=float(default),step=step,key=key+"amount"+(selected+state["revision"] if selected else ""))


def remember_product(ctx,st,state,product,unit,amount,prefix,title):
    if not state:
        return
    tr=ctx["tr"]
    current=get_item(state,token("product",product))
    with st.expander(tr("保存或更正常用量","Guardar o corregir la cantidad habitual")):
        alias=st.text_input(tr("产品简称","Alias"),value=current["name"] if current else title[:60],
                            max_chars=60,key=prefix+"alias"+state["revision"]).strip()
        if st.button(tr("只保存这个规格的常用量","Guardar solo esta presentación"),
                     disabled=not alias,key=prefix+"remember"+token(product,amount,alias,state["revision"])):
            change(ctx,st,state,"save",dict(type="product",name=alias,unit=unit,amount=amount,product=product),amount_key=prefix)


def manage(ctx,st):
    import home_dish as home
    tr=ctx["tr"]
    state=enabled(ctx,st)
    prefix="pm_"+token(ctx["me"]["uid"],state.get("revision"))
    st.caption(tr("仅保存你选择的容器容量、产品简称和用量、家常菜配料。不会扫描日记或自动记账。备份包含这些偏好，恢复日记时不导入偏好。",
                  "Solo guarda capacidades, alias, cantidades y recetas que elijas. No analiza tu diario ni registra comidas. Se exportan, pero no se restauran automáticamente."))
    if not state:
        consent=st.checkbox(tr("同意在本账号保存常用量","Acepto guardar preferencias en esta cuenta"),key=prefix+"opt")
        if st.button(tr("启用常用量","Activar preferencias"),disabled=not consent,key=prefix+"enable") and consent:
            change(ctx,st,state,"enable")
        return
    st.info(tr("在「记录 → 家常菜」保存配料，在「记录 → 标签」保存指定产品的常用量。同名容器再次保存会更新容量。",
               "Guardá recetas en Registro → Casera y productos en Etiqueta. El mismo nombre actualiza el recipiente."))
    with st.form(prefix+"vessel"):
        name=st.text_input(tr("杯碗名称","Nombre del recipiente"),max_chars=40).strip()
        ml=st.number_input(tr("常用刻度容量 (ml)","Volumen habitual (ml)"),1.,3000.,value=None)
        if st.form_submit_button(tr("保存容量","Guardar volumen")):
            if name and ml:
                change(ctx,st,state,"save",dict(type="vessel",name=name,amount=ml,unit="ml",product=None))
            else:
                st.warning(tr("请填写名称和毫升数。","Completá el nombre y los ml."))
    for key in state["items"]:
        row=get_item(state,key)
        if not row:
            st.text(tr("已失效","No disponible"))
        elif row["type"]=="recipe":
            dish=row["dish"]
            st.text(tr(home.MENU[dish][0],home.ES[dish])+" · "+recipe_text(row,home.foods(dish),tr))
        else:
            st.text(f"{row['name']} · {row['amount']:g} {row['unit']}")
        if st.button(tr("删除这条偏好","Eliminar preferencia"),key=prefix+key):
            change(ctx,st,state,"delete",key)
    erase=st.checkbox(tr("确认关闭并清除全部常用量，保留饮食记录","Desactivar y borrar preferencias, sin borrar el diario"),key=prefix+"sure")
    if st.button(tr("关闭并清除","Desactivar y borrar"),disabled=not erase,key=prefix+"erase") and erase:
        change(ctx,st,state,"erase")


def recipe_entry(key,req):
    grams=dict(req.grams)
    if req.oil_balance is not None:
        grams["oil"]=req.oil_balance.net
    return dict(type="recipe",dish=key,grams=grams,eggs=req.eggs,
                oil_steps=list(req.oil_steps) if req.oil_steps is not None else None)


def recipe_text(row,foods,tr):
    parts=[tr(foods[k]["zh"],foods[k]["es"])+f" {v:g} g" for k,v in row["grams"].items()]
    if row["eggs"] is not None:
        parts.append(tr("鸡蛋","Huevos")+f" × {row['eggs']}")
    if row["oil_steps"] is not None:
        a,b=row["oil_steps"]
        parts.append(tr("用油","Aceite")+f" {a:g} + {b:g} g")
    return " · ".join(parts)
