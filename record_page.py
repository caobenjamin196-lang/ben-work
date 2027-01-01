"""Record page: pick a meal, estimate with AI (text or photos) or fill by hand, reuse recents, manage the day's entries."""
import base64
import datetime as dt
import io
import sys

import streamlit as st
import browser
import evidence
import companions
import reliability
import budgets
import hashlib
from PIL import Image

import loader
import stage
import meal_reuse
import quick
import nutrition
import meal_parse
import run_cost
from meal_parse import food_prompt
import nutrition_quality as quality
import portion_memory as pm
import ui
from core import FIELDS, BadReply, ask, num, parse_json, validate

KINDS = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"),
         "snacks": ("加餐", "Colación"), "exercise": ("运动", "Ejercicio")}


def compress(raw, side=1440):
    """Re-encode a photo from the phone (already shrunk there), which also drops its location data."""
    from PIL import ImageOps
    if len(raw) > 5 * 1024 ** 2:
        raise ValueError
    with Image.open(io.BytesIO(raw)) as im:
        if im.width * im.height > 25000000:
            raise ValueError
        im.thumbnail((side, side))
        image = ImageOps.exif_transpose(im).convert("RGB")
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=85)
        return buf.getvalue()


MAX_PHOTOS = 3


def photo_shots(ctx, key):
    """Show the photos waiting to be estimated. Returns their JPEGs."""
    tr, ss = ctx["tr"], st.session_state
    shots = ss.setdefault("shots_" + key, [])
    if ss.pop("shot_bad", False):
        st.warning(tr("有照片打不开，请换一张。", "No se pudo abrir una de las fotos. Probá con otra."))
    if shots:
        with st.container(key=f"shots_n{len(shots)}"):
            for i, (jpg, small) in enumerate(shots):
                with st.container(key=f"shot_{i}"):
                    st.html(f'<img class="shot" src="{small}" alt="{tr("餐食照片", "Foto de la comida")} {i + 1}">')
                    if st.button(tr("移除", "Quitar"), key=f"unshot_{i}_{key}"):
                        shots.pop(i)
                        st.rerun()
    return [jpg for jpg, _ in shots]


def photo_pick(ctx, key):
    """Camera and album buttons. A new pick is stored and the page runs again."""
    tr, ss = ctx["tr"], st.session_state
    shots = ss.setdefault("shots_" + key, [])
    if len(shots) < MAX_PHOTOS:
        picked = browser.photo_picker(tr, ui.photo_look(ctx["th_key"]), len(shots), MAX_PHOTOS, ss.get("shot_got"), "picker_" + key)
        if picked:
            ss.shot_got = picked["id"]
            for raw in picked["list"][:MAX_PHOTOS - len(shots)]:
                try:
                    jpg = compress(raw)
                    shots.append((jpg, "data:image/jpeg;base64," + base64.b64encode(compress(jpg, 480)).decode()))
                except Exception:
                    ss.shot_bad = True
            st.rerun()


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def default_kind(hour):
    return "breakfast" if hour < 10 else "lunch" if hour < 15 else "dinner" if hour < 21 else "snacks"


def exercise_picker(ctx, d, scope, ai_available):
    tr, profile = ctx["tr"], ctx["profile"]
    labels = {k: tr(zh, es) for k, (zh, es, _) in budgets.ACTIVITIES.items()}
    labels["other"] = tr("其他 / AI 估算", "Otro / IA") if ai_available else tr("其他 / 手动填写", "Otro / Manual")
    if d["burned"]:
        st.info(tr(f"已消耗 {d['burned']:g} kcal · 预算 +{d['credited']} kcal（计入 {d['share']:.0%}）",
                   f"Gasto {d['burned']:g} kcal · Presupuesto +{d['credited']} kcal ({d['share']:.0%})"))
    version = str(st.session_state.get("version", 0))
    key = scope + version
    activity = st.pills(tr("选运动", "Actividad"), list(labels), format_func=labels.get, key="activity_"+key)
    if activity is None:
        if st.session_state.get("draft", ("",))[0] == scope:
            return False
        return True
    if activity == "other":
        return False
    minutes = st.slider(tr("时长（分钟）", "Duración (min)"), 1, 180, 30, key="minutes_"+key)
    kg = float(profile["weight"])
    estimate = budgets.active_kcal(activity, minutes, kg)
    met = budgets.ACTIVITIES[activity][2]
    burned = st.number_input(tr("活动消耗（kcal）", "Gasto activo (kcal)"), 0., 50000., estimate,
                             step=1., key=f"active_{key}_{activity}_{minutes}_{kg}",
                             help=tr("已扣除静息消耗。也可填手表的活动热量。","Se descuenta el reposo. Podés usar las calorías activas del reloj."))
    if burned == estimate:
        evidence.activity_note(tr, activity, kg, met, profile.get("age"))
    preview_credit(ctx, d, burned, manual=burned != estimate)
    if st.button(tr("确认记下", "Guardar"), key="save_activity_"+key, type="primary", disabled=burned<=0, width="stretch"):
        item = validate(dict(food=f"{labels[activity]} · {minutes} min", burned=burned), True)
        reliability.save_entry(ctx, dict(item, date=ctx["day"], kind="exercise", created=now_iso(),
                                         origin="met" if item["burned"]==estimate else "manual",
                                         activity=activity, minutes=minutes, met_value=met, met_weight=kg, met_estimate=estimate))
        st.session_state.pop("draft", None)
        st.session_state.pop("draft_meta", None)
        st.session_state.version = int(version)+1
        st.session_state.rec_kind = default_kind(ctx["hour"])     # back to food: the next thing to log is a meal
        st.rerun()
    return True


def preview_credit(ctx, d, burned, *, manual=False, ai=False):
    tr = ctx["tr"]
    amount = budgets.added_credit(d["burned"], round(burned, 1), ctx["profile"].get("goal"))
    source = tr("估算", "Estimación") if ai else tr("手动输入", "Manual") if manual else ""
    prefix = f"{source} {burned:g} kcal · " if source else ""
    st.caption(prefix + tr(f"饮食预算 +{amount} kcal · App 按全天运动消耗的 {d['share']:.0%} 计入",
                           f"Presupuesto +{amount} kcal · La app suma el {d['share']:.0%} del ejercicio diario"))


def render(ctx, d):
    tr, th_key, entries, profile = ctx["tr"], ctx["th_key"], ctx["entries"], ctx["profile"]
    day, cfg, left, limit = ctx["day"], ctx["cfg"], ctx["ai_left"](), ctx["ai_limit"]
    kinds = {k: tr(*v) for k, v in KINDS.items()}
    if "rec_kind" in st.session_state:
        st.session_state.kind = st.session_state.pop("rec_kind")
    if st.session_state.get("kind") not in kinds:
        st.session_state.kind = default_kind(ctx["hour"])
    kind = st.segmented_control(tr("类型", "Tipo"), list(kinds), format_func=kinds.get, key="kind", label_visibility="collapsed") or "breakfast"
    ex = kind == "exercise"
    scope = day + kind

    who = companions.chosen(th_key, profile)
    saved = ui.take_saved(day)
    if saved:
        rest = "" if day != ctx["today"].isoformat() else (
            tr(f"今天还能吃 {d['remaining']:,.0f} kcal", f"Hoy te quedan {d['remaining']:,.0f} kcal") if d["remaining"] >= 0 else tr("下一餐正常吃就好", "Seguí normal en la próxima comida"))
        ui.saved_card(saved, companions.pose(who, ctx["me"]["role"] == "admin", "train" if saved["kind"] == "exercise" else "eat"), tr, rest)

    kept = st.session_state.pop("pf_result", None)
    if kept:
        st.caption({"saved": tr("标签已存入「我的食品」，下次写同样的名称会直接用。", "Etiqueta guardada en Mis alimentos. Se usará con el mismo nombre."),
                    "exists": tr("「我的食品」里已有同名产品，没有覆盖。", "Ya había un producto con ese nombre. No se reemplazó.")}.get(
                    kept, tr("这餐已记下，但标签没有存成，请到「标签 → 新增」核对。", "La comida se guardó, pero la etiqueta no. Revisala en Etiquetas → Nuevo.")))

    if st.session_state.pop("look_up", False):
        ui.show_top()
    mode = "text"
    if not ex:
        ai_on = left > 0
        modes = {}
        if ai_on and cfg.get("vision"):
            modes["photo"] = tr("拍照", "Foto")
        if ai_on and cfg.get("text"):
            modes["text"] = tr("文字", "Texto")
        modes["again"] = tr("常吃", "Repetir")
        modes["label"] = tr("标签","Etiqueta")
        modes["home_dish"] = tr("家常菜","Casera")
        modes["manual"] = tr("手填", "Manual")
        if st.session_state.get("rec_mode") not in modes:
            st.session_state.rec_mode = next((m for m in ("photo", "text") if m in modes), "manual")
        with st.container(key="recmode"), st.container(key="rm_"+"_".join(modes)):
            mode = st.segmented_control(tr("记录方式", "Cómo registrar"), list(modes), format_func=modes.get, key="rec_mode",
                                        label_visibility="collapsed") or next(iter(modes))
        # A deliberate manual selection must remain usable with a pending estimate.
        if mode == "again" and st.session_state.get("draft", ("",))[0] == scope:
            mode = "text" if "text" in modes else "photo" if "photo" in modes else mode
    if mode == "again":
        import habit_input
        if st.session_state.get("draft", ("",))[0] != scope:
            query=st.text_input(tr("常用套餐或产品简称","Menú o alias habitual"),max_chars=120,
                                placeholder=tr("老样子、牛奶 250ml、饼干九块","Lo de siempre, leche 250 ml, 9 unidades de galletas"),
                                key="usual_"+scope+str(st.session_state.get("saves",0)))
            if query.strip():
                if habit_input.panel(st,ctx,kind,query,scope,kinds[kind]):
                    return
                st.caption(tr("未匹配已保存的简称，请从下方选择。","Sin coincidencia. Elegí una opción abajo."))
        # habits first; picking an older meal, changing portions and saved menus are one step further down
        options = quick.usual(list(ctx["rows_all"].values()), kind, day, profile.get("meal_templates"), k=5)
        quick.undo_row(ctx)
        if options:
            with st.container(key="card_quick"):
                quick.rows(ctx, kind, options)
            with st.expander(tr("改份量、选别的日期、存为套餐", "Porciones, otras fechas y menús")):
                meal_reuse.render(ctx,kind,kinds[kind],inline=True)
        else:
            meal_reuse.render(ctx,kind,kinds[kind],inline=True)
    with st.container(border=mode != "again", key="card_log" if mode != "again" else "log_again"):
        result_slot = ctx["notice"] = st.container()        # an estimate shows up here, above the inputs, with its confirm button in view
        if mode == "again":
            pass
        elif mode == "home_dish":
            import home_dish
            result=home_dish.panel(st,tr,"home_"+scope+"_"+str(st.session_state.get("saves",0)),ctx=ctx)
            if result:
                values=dict(result["portion"])
                values["calories"]=values.pop("kcal")
                name=result["dish"]+tr("（估算）"," (estimación)")+f" {result['fraction']:.1%}"
                item=validate(dict(food=name,**values))
                reliability.save_entry(ctx,dict(item,origin="home_dish_estimate",date=day,kind=kind,
                    created=now_iso(),recipe_grams=result["ingredients"],recipe_basis=result["basis"],
                    recipe_fraction=result["fraction"]))
                st.session_state.saves=st.session_state.get("saves",0)+1
                st.rerun()
        elif mode == "label":
            import personal_foods
            saved_product=st.session_state.pop("pf_saved",None)
            if saved_product:
                st.success(tr("已收藏，未计入饮食。到「我的食品」选择实际用量。","Guardado sin sumar a la dieta. Elegí la cantidad en Mis alimentos."))
            library=st.radio(tr("标签来源","Origen"),["catalog","usda","barcode","mine","new"],
                             format_func=lambda k:{"barcode":tr("条码查询","Código"),"catalog":tr("厂商","Fabricante"),"usda":tr("基础食材","USDA"),"mine":tr("我的食品","Mis alimentos"),"new":tr("新增","Nuevo")}[k],
                             horizontal=True,key="label_source")
            from food_markets import MARKETS
            market=None
            if library in ("barcode","usda","catalog"):
                market=st.selectbox(tr("销售市场","Mercado de venta"),[""]+list(MARKETS),
                        format_func=lambda m:m+" · "+tr(*MARKETS[m][:2]) if m else tr("全部地区","Todos los países"),
                        key="food_market") or None
            if library=="barcode":
                import barcode_preview
                barcode_preview.panel(st,tr,market)
            elif library=="usda":
                import usda_catalog as usda
                from label_eval import Label
                st.caption(tr("美国农业部 FoodData Central · SR Legacy 2018。按可食部分克重换算。请核对英文原名、生熟和部位。",
                              "USDA FoodData Central · SR Legacy 2018. Peso comestible. Revisá corte y cocción."))
                if market:
                    st.caption(tr("试试这些关键词 · ","Probá con · ")+MARKETS[market][3])
                st.caption(tr("三语候选筛选可输入 鸡肉+翅+生 或 pollo+ala+crudo。仅供核对，请确认英文部位和做法。",
                              "Filtrá candidatos con pollo+ala+crudo o frango+asa+cru. Verificá el corte y la preparación en inglés."))
                from portion_query import calculator
                calculator(st,tr,"weight_"+str(scope))
                from recipe_preview import panel as recipe_panel
                recipe_panel(st,tr,"batch_"+str(scope),market)
                query=st.text_input(tr("查食材（如鸡胸肉、熟牛肉、rice）","Buscar alimento (pollo, boniato, rice)"),
                                    max_chars=100,key="usda_search")
                if len(query.strip())>=2:
                    from portion_query import parse
                    parsed=parse(query) or {}
                    blocked="reason" in parsed
                    lookup=parsed.get("food",query)
                    options={} if blocked else {r["query"]:" · ".join(x for x in (usda.local_name(r["query"][4:],ctx.get("lang","zh")),r["name"]) if x)
                             for r in usda.search(lookup,40,market)}
                    if blocked:
                        if parsed["reason"]=="confirm_edible_weight":
                            st.info(tr("请确认称重是否含骨，改填同一状态下去骨后的可食重量。","Confirmá si incluye hueso. Usá el peso comestible sin hueso en el mismo estado."))
                        elif parsed["reason"]=="confirm_rib_cut_and_method":
                            st.info(tr("请核对肋排部位和做法，暂不自动匹配。","Verificá corte y cocción de las costillas."))
                        else:
                            st.info(tr("请一次查一种食材，核对重量和生熟状态。","Buscá un alimento por vez y revisá el peso y la cocción."))
                    elif not options and any(s in query for s in ("+","·")):
                        st.info(tr("候选库没有符合所有条件的条目。","Ningún candidato cumple todos los filtros."))
                    elif not options and (question:=usda.product_question(lookup)):
                        st.info(tr(*question[1:]))
                    elif not options and usda.preparation_conflict(lookup,market):
                        st.info(tr("没有符合该做法的食材条目。请确认称重时是生鲜、熟制、干腌还是罐装，并按对应状态重新搜索。",
                                   "No hay una coincidencia para esa preparación. Confirmá si se pesó crudo, cocido, salado o en conserva."))
                    elif not options:
                        near=usda.similar(lookup,ctx.get("lang","zh"))
                        st.info(tr("没有完全对应的条目，看看是不是其中一种：","Sin coincidencia exacta. ¿Es alguno de estos?") if near else
                                tr("没有这种食材的数据。可以换个常用叫法，或用「文字」估算。","No hay datos de este alimento. Probá otro nombre o estimá con «Texto»."))
                        for name in near:
                            st.button(name,key="near_"+name,on_click=lambda n=name: st.session_state.update(usda_search=n))
                    else:
                        selected=st.selectbox(tr("核对并选择食材","Verificá y elegí"),list(options),index=None,
                                              format_func=lambda k:options[k]+" · "+k,
                                              key="fdc_pick_"+hashlib.sha256(query.encode()).hexdigest()[:16])
                        if selected:
                            food=usda.product(selected.split(":")[1])
                            st.link_button("USDA · "+selected,food["url"])
                            prefix=f"fdc_{scope}_{selected}_{st.session_state.get('saves',0)}"
                            prefix+=hashlib.sha256(query.encode()).hexdigest()[:16]
                            grams=st.number_input(tr("可食重量 (g)","Peso comestible (g)"),1.0,3000.0,parsed.get("edible_g",100.0),key=prefix)
                            st.caption(quality.caption(quality.evidence("database"), tr))
                            values=Label(food["name"],"","","g",100,food["values"],0).portion(grams)
                            st.write(f"{values['calories']:g} kcal · "+tr("蛋白质","Proteína")+f" {values['protein']:g} g · "+
                                     tr("碳水","Carbohidratos")+f" {values['carbs']:g} g · "+tr("脂肪","Grasas")+f" {values['fat']:g} g")
                            if not values["calories"]:
                                st.info(tr("当前日记不支持零热量条目。","No se guardan entradas de cero kcal."))
                            elif st.button(tr("确认记下","Guardar"),key=prefix+"_save",type="primary"):
                                known=usda.local_name(selected.split(":")[1],ctx.get("lang","zh")).split(" · ")
                                shown=known[0]+(tr("（","  (").replace("  "," ")+known[1]+tr("）",")") if len(known)>1 else "") if known[0] else food["name"]
                                item=validate(dict(food=f"{shown} {grams:g} g",**values))
                                reliability.save_entry(ctx,dict(item,origin="usda_sr_legacy",fdc_id=selected,
                                    label_url=food["url"],date=day,kind=kind,created=now_iso()))
                                for key in ("draft","draft_meta","std_note","food_review"):
                                    st.session_state.pop(key,None)
                                st.session_state.saves=st.session_state.get("saves",0)+1
                                st.rerun()
            elif library=="new":
                personal_foods.add(ctx,st)
            elif library=="mine":
                personal_item=personal_foods.choose(ctx,st,scope)
                if personal_item:
                    reliability.save_entry(ctx,dict(personal_item,date=day,kind=kind,created=now_iso()))
                    for key in ("draft","draft_meta","std_note","food_review"):
                        st.session_state.pop(key,None)
                    st.session_state.saves=st.session_state.get("saves",0)+1
                    st.rerun()
            else:
                from label_eval import CATALOG
                choices=[i for i,p in enumerate(CATALOG) if not market or p.market==market]
                if not choices:
                    st.info(tr("该市场还没有已核实的厂商条目。请用条码查询或新增包装标签。","Aún no hay fichas verificadas para este país. Consultá el código o agregá la etiqueta."))
                else:
                    st.caption(tr("按厂商公布的营养值换算，请核对地区、版本和单位。","Verificá el país, la versión y la unidad."))
                    memory=pm.enabled(ctx,st)
                    def display(i):
                        p=CATALOG[i]
                        saved=pm.get_item(memory,pm.token("product",pm.catalog_id(p)))
                        alias=" · "+saved["name"] if saved else ""
                        return p.market+" · "+p.title+tr(" · "+p.zh,"")+alias
                    sku = st.selectbox(tr("选择产品","Elegí el producto"),choices,
                                       format_func=display,
                                       key="label_sku_"+scope+str(market))
                    product = CATALOG[sku]
                    serving = product.unit == "serving"
                    unit = tr("份","porción") if serving else product.unit
                    prefix = "label_" + scope + str(sku) + "_" + str(st.session_state.get("saves",0))
                    st.link_button(tr("厂商营养表","Ficha del fabricante"),product.url)
                    st.caption(tr("每份","Porción")+f" {product.base} {unit} · {product.portion(product.base)['calories']:g} kcal")
                    fingerprint=pm.catalog_id(product)
                    prefix+=fingerprint
                    amount=pm.amount_input(ctx,st,memory,fingerprint,product.unit,
                        tr("实际用量","Cantidad consumida")+" ("+unit+")",product.base,prefix,step=.5 if serving else 1.)
                    pm.remember_product(ctx,st,memory,fingerprint,product.unit,amount,prefix,product.title)
                    st.caption(quality.caption(quality.evidence("manufacturer"), tr))
                    values = product.portion(amount)
                    st.write(f"{values['calories']:g} kcal · "+tr("蛋白质","Proteína")+f" {values['protein']:g} g · "+
                             tr("碳水","Carbohidratos")+f" {values['carbs']:g} g · "+tr("脂肪","Grasas")+f" {values['fat']:g} g")
                    if st.button(tr("确认记下","Guardar"),key=prefix+"_save",type="primary"):
                        food=f"{product.title} {amount:g} {unit}"
                        item=validate(dict(food=food,**values))
                        reliability.save_entry(ctx,dict(item,origin="label_"+product.market.lower(),label_url=product.url,
                                                         date=day,kind=kind,created=now_iso()))
                        for key in ("draft","draft_meta","std_note","food_review"):
                            st.session_state.pop(key,None)
                        st.session_state.saves=st.session_state.get("saves",0)+1
                        st.rerun()
        elif not ex or not exercise_picker(ctx, d, scope, left > 0 and bool(cfg.get("text"))):
            info = ""
            field_key = scope + str(st.session_state.get("saves", 0))   # a new key empties the inputs after saving
            use_ai = mode != "manual" and left > 0 and (cfg.get("text") or (not ex and cfg.get("vision")))
            if use_ai:
                photos = []
                if mode == "photo" and not ex:
                    photos = photo_shots(ctx, field_key)
                    if not photos:
                        photo_pick(ctx, field_key)
                info = st.text_input(tr("做了什么运动、多久", "Qué ejercicio y cuánto tiempo") if ex else
                                     tr("补充说明（可不填）", "Detalles (opcional)") if mode == "photo" else tr("吃了什么、大概多少", "Qué comiste y cuánto"),
                                     key="desc" + field_key, max_chars=400,
                                     placeholder=tr("例：慢走 5 公里 70 分钟；深蹲 100 次", "Ej.: caminata 5 km en 70 min; 100 sentadillas") if ex else tr("例：番茄炒蛋一盘，米饭一碗", "Ej.: milanesa con puré, un plato"))
                action = st.container()     # the estimate button; filled in below, once every input is known
                if photos:
                    photo_pick(ctx, field_key)
                if not ex:
                    with st.expander(tr("补充生熟重与去骨重量","Peso crudo, cocido o con hueso")):
                        st.caption(tr("合餐只填个人份量。骨头等不可食部分会自动扣除。","Indicá tu porción. Se descuenta la parte no comestible."))
                        state = st.radio(tr("称重状态","Estado"),["unknown","raw","cooked"],
                                         format_func={"unknown":tr("未指定","Sin especificar"),"raw":tr("生重","Crudo"),"cooked":tr("熟重","Cocido")}.get,
                                         key="state_"+scope,horizontal=True)
                        gross = st.number_input(tr("该份总重 g","Peso total g"),0,3000,0,key="gross_"+scope)
                        waste = st.number_input(tr("已称骨头等不可食部分 g","Parte no comestible g"),0,3000,0,key="waste_"+scope)
                        if gross>waste:
                            st.caption(tr(f"可食部分 {gross-waste} g · 用于本次 AI 估算",f"Porción comestible {gross-waste} g · Para estimar con IA"))
                if not ex and mode=="text" and info.strip() and not gross and not waste and state=="unknown" and st.session_state.get("draft",("",))[0]!=scope:
                    import habit_input
                    if habit_input.panel(st,ctx,kind,info,scope,kinds[kind],ai_option=True):
                        return
                channel = "vision" if photos else "text"
                vendor = cfg.get(channel, {}).get("provider", tr("未配置", "sin configurar"))
                st.caption(tr(f"估算时描述和照片将发送给 {vendor} · 今日剩余 {left}/{limit} 次",
                              f"Texto y fotos se envían a {vendor} · Quedan {left}/{limit} hoy"))
                reference = None if ex else meal_reuse.yesterday_context(info,ctx["rows_all"].values(),day,kind)
                allow = True
                if reference:
                    action.text(tr("前一天同餐 · ","Comida del día anterior · ")+" · ".join(reference))
                    allow = action.checkbox(tr("估算时附上以上食物名称和份量","Incluir estos alimentos y porciones en la estimación"),
                                        key="send_"+reliability.fingerprint(scope,reference))
                elif reference==[]:
                    action.info(tr("前一天没有这餐的记录，请直接描述食物。","No hay registro de esa comida el día anterior. Describí lo que comiste."))
                    allow=False
                again = st.session_state.get("draft", ("",))[0] == scope
                label = tr("重新估算", "Estimar de nuevo") if again else tr("估算这份饭菜", "Estimar esta comida") if photos else tr("AI 估算", "Estimar con IA")
                if action.button(label, key="estimate_"+scope, type="secondary" if again else "primary", disabled=not allow or not cfg.get(channel) or left <= 0 or not (info.strip() or photos), width="stretch"):
                    if not ex and (gross or waste) and gross<=waste:
                        st.warning(tr("总重必须大于不可食部分。","El peso total debe superar la parte no comestible."))
                    else:
                        note = ""
                        if not ex and (info.strip() or photos):
                            if state!="unknown":
                                note += " " + ("生重" if state=="raw" else "熟重")
                            if gross:
                                note += f" 此份已去骨可食重量 {budgets.edible(gross,waste)} g，不再扣减。"
                        if reference:
                            note += " 前一天同餐内容为「"+"、".join(reference)+"」。按用户描述增删替换后，只估算修改后的整餐一次。"
                        estimate(ctx, info+note, photos, ex, scope)
            elif left <= 0 and (cfg.get("text") or cfg.get("vision")):
                st.caption(tr("今日 AI 次数已用完，可直接手填。", "Alcanzaste el límite de IA. Podés registrar a mano."))
            note = st.session_state.get("std_note")
            draft_key, draft = st.session_state.get("draft", ("", {}))
            if mode == "manual" and draft_key == scope:
                show_draft = st.checkbox(
                    tr("查看未保存的估算", "Ver estimación pendiente"),
                    key="pending_" + scope + str(st.session_state.get("version", 0)))
                if not show_draft:
                    st.caption(tr("手填保存后将清除此餐的未保存估算。", "Al guardar a mano se descarta la estimación pendiente."))
                    draft_key = ""
            if draft_key==scope and ex:
                with result_slot:
                    preview_credit(ctx, d, draft["burned"], ai=True)
                    notes_scope, worked = st.session_state.get("move_notes", ("", {}))
                    if notes_scope == scope and worked.get("burned") == draft["burned"]:
                        import moves
                        st.caption(tr(f"合理范围约 {worked['low']}–{worked['high']} kcal", f"Rango probable: {worked['low']}–{worked['high']} kcal"))
                        st.caption("  \n".join(moves.lines(worked["moves"], float(ctx["profile"]["weight"]), tr) + worked["notes"]))
            elif draft_key==scope:
                parts = note[3] if note and len(note)==4 and note[0]==scope else []
                with result_slot:
                    small = "".join(f'<img src="{s}" alt="">' for _, s in st.session_state.get("shots_" + field_key, [])[:1])
                    st.html(f'''<div class="est">{small}<div><span>{tr("AI 估算 · 还没计入今天", "Estimación IA · Todavía sin registrar")}</span>
                      <b class="fig">{draft["calories"]:,.0f}<small> kcal</small></b>
                      <span>{tr("蛋白质", "Proteína")} {draft["protein"]:.0f} g · {tr("碳水", "Carbos")} {draft["carbs"]:.0f} g · {tr("脂肪", "Grasas")} {draft["fat"]:.0f} g</span></div></div>''')
            editor_key = "new" + scope + str(st.session_state.get("version", 0))
            if use_ai and draft_key != scope:
                if ex:
                    with st.expander(tr("手动填写热量", "Registrar a mano")):
                        editor(ctx, editor_key, {"food":info}, kind)
            elif draft_key == scope:
                missing = st.session_state.get("draft_missing", ("", []))
                with result_slot:
                    if not ex and missing[0] == scope and missing[1]:
                        st.warning(tr("没算进去：", "No está incluido: ") + tr("、", ", ").join(dict.fromkeys(missing[1])) + tr("，可以另记。", ". Registralo aparte."))
                    review_scope, reasons = st.session_state.get("food_review", (None, []))
                    if not ex and review_scope == scope and reasons:
                        st.warning(" · ".join(reasons))
                        st.caption(tr("请对照原文核对食物、份量和营养值，必要时修改后再确认。", "Revisá los alimentos, las porciones y los nutrientes antes de guardar."))
                    editor(ctx, editor_key, draft, kind, fold=not ex, require_review=bool(not ex and review_scope == scope and reasons))
                    if not ex:
                        notes_scope, notes = st.session_state.get("food_notes", (None, []))
                        if notes_scope == scope and notes:
                            st.caption(" · ".join(notes))
                        info_level = quality.meal_evidence(
                            sum(p[0] in nutrition.FOODS or bool(getattr(p,"official",None)) for p in parts), len(parts), ai=True,
                            missing=missing[0] == scope and bool(missing[1]),
                            review=review_scope == scope and bool(reasons))
                        st.caption(quality.caption(info_level, tr))
                        st.caption(evidence.food_note(tr, parts))
                        if parts and quality.enabled("food_sources"):
                            with st.expander(tr("逐项查看营养来源", "Fuentes por ingrediente")):
                                for line in quality.source_lines(parts, nutrition.FOODS, ctx.get("lang","zh")=="zh"):
                                    st.text(line)
                                st.caption(tr("数据库提供每百克数值，份量仍需核对。手动修改后这里保留原估算。", "Los gramos son estimados. Al editar se conserva aquí el cálculo original."))
                        event = st.session_state.get("last_ai_usage")
                        if event and quality.enabled("model_meter", ctx["me"]["role"]=="admin"):
                            with st.expander(tr("最近一次模型调用 · 管理员", "Última llamada · Admin")):
                                st.text(f"{event['returned_model']} · {event['route']} · {event['ms']} ms")
                                st.text(f"Tokens IN {event['incoming']} / OUT {event['outgoing']} / Cache {event['hit']}")
                                if "low_usd" in event:
                                    st.caption(f"USD {event['low_usd']:.7f} – {event['high_usd']:.7f} · " + tr("单次参考区间，非账单", "Estimación por llamada"))
                                if event.get("unsynced"):
                                    st.warning(tr("调用量未同步", "No se guardó el consumo"))
            else:
                if mode == "manual":
                    st.caption(tr("请填写食物及份量和整份热量。未填的营养素按 0 记录。",
                                  "Indicá alimento, porción y kcal totales. Los macros sin completar se registran como 0."))
                editor(ctx, "manual_" + editor_key if mode == "manual" else editor_key, {"food": info}, kind)

    if not ex and ctx["me"]["role"]=="admin" and cfg.get("text"):
        model_check(ctx)
        label_check(ctx)
        import label_photos
        label_photos.panel(ctx,st)
        import plate_trial
        plate_trial.panel(ctx,st,compress)
    if ex:
        recent = {}
        for r in sorted(ctx["rows_all"].values(), key=lambda r: (r["date"], r.get("created", "")), reverse=True):
            if (r["kind"] == "exercise") == ex and len(recent) < 10:
                recent.setdefault(r["food"], r)
        if recent:
            with st.expander(tr("重复最近运动", "Repetir ejercicio")):
                pick_food = st.selectbox(tr("最近记录", "Recientes"), list(recent), key="recent" + scope,
                                         format_func=lambda f: f'{ui.plain(f)} · {recent[f].get("calories", recent[f].get("burned", 0)):.0f} kcal')
                if st.button(tr("再记一次", "Registrar de nuevo"), key="addrecent" + scope):
                    src = recent[pick_food]
                    keep = {k: src[k] for k in (("food", "burned") if ex else ("food", "groups", "keys") + FIELDS) if k in src}
                    reliability.save_entry(ctx,dict(keep, origin="copy", date=day, kind=kind, created=now_iso()))
                    st.session_state.rec_kind = default_kind(ctx["hour"])
                    st.rerun()

    with st.container(border=True, key="card_today"):
        st.markdown(tr("**这一天的记录**", "**Registros del día**"))
        if not d["rows"]:
            st.caption(tr("还没有记录。", "Todavía no hay registros."))
        # one editor at a time: a form for every entry made the page slower with each meal of the day
        opened = st.session_state.get("edit_open")
        for doc, r in d["rows"].items():
            now_open = doc == opened
            with st.container(key="gap_e_" + doc, horizontal=True, vertical_alignment="center"):
                st.html(f'<div class="qk"><b>{ui.escape(ui.plain(r["food"]))[:80]}</b><span class="num">{kinds[r["kind"]]} · {r.get("calories", r.get("burned", 0)):.0f} kcal</span></div>')
                st.button(tr("收起", "Cerrar") if now_open else tr("修改", "Editar"), key="edit_row_" + doc, type="tertiary", on_click=ui.put, kwargs=dict(edit_open=None if now_open else doc))
            if now_open:
                with st.container(key="editing"):
                    one_entry(ctx, doc, r)
        if ctx["removed"]:
            with st.expander(tr("回收站", "Papelera")):
                for doc, r in ctx["removed"].items():
                    if st.button(tr("恢复 ", "Restaurar ") + r["food"][:30], key="restore" + doc):
                        entries.document(doc).update({"removed": False})
                        st.rerun()


AGAIN = ("\n注意：上一次的回答无法使用。这次务必返回完整的 JSON 对象，每一项的 grams 和 kcal 都写成纯数字（不带单位、不写范围）。"
         "仅列实际摄入项。继续遵守原有追问与跳过规则，不得编造缺失用量。")


def label_check(ctx):
    import label_eval as le
    tr=ctx["tr"]
    with st.expander(tr("管理员 · 估算经验库","Admin · Lecciones de estimación")):
        import lessons
        lessons.panel(st,tr,ctx["rows_all"].values())
    with st.expander(tr("管理员 · 品牌与读图对照","Admin · Marcas y lectura visual")):
        st.caption(tr("每组 4 次，使用同款产品。文字组不提供营养表，读图组提供模拟表格，均不写入日记。","4 consultas por grupo. Texto sin etiqueta o tabla simulada en imagen. No se guarda comida."))
        group=st.selectbox(tr("对照组","Grupo de referencia"),[0,1],key="label_group",
                           format_func=lambda i: (tr("牛奶与奶粉","Leche"),tr("焦糖酱与肉制品","Dulce y fiambres"))[i])
        batch=le.LABELS if group==0 else le.READING
        run_key="label_test_"+str(group)+"_"
        text_run=st.button(tr("仅按品名测 4 条","Probar 4 nombres"),disabled=ctx["ai_left"]()<4)
        photo_run=st.button(tr("读标签图测 4 条","Probar 4 imágenes"),disabled=ctx["ai_left"]()<4 or not ctx["cfg"].get("vision"))
        if text_run or photo_run:
            cfg=dict(ctx["cfg"])
            meter=cfg.get("_meter")
            events, results=[], []
            def collect(event):
                events.append(event)
                if meter:
                    meter(event)
            cfg["_meter"]=collect
            for product in batch:
                question, photos=le.request(product,photo_run)
                reply=None
                try:
                    with ctx["ai_spend"](reliability.fingerprint("labels",product.slug,photo_run)):
                        reply=parse_json(ask(cfg,question,photos,json_mode=True))
                except Exception:
                    st.warning(tr("请求未完成或无法解析，请核对额度。","Consulta fallida o sin JSON. Revisá cuota."))
                results.append(le.score(product,reply))
            st.session_state[run_key+str(photo_run)]=(results,le.costs(events,{}),[e["returned_model"] for e in events])
        for image in (False,True):
            result=st.session_state.get(run_key+str(image))
            if not result:
                continue
            rows, cost, models=result
            st.write(tr("标签图","Imagen") if image else tr("品名","Texto"),", ".join(sorted(set(models))))
            errors=[r["error_pct"] for r in rows if r["error_pct"] is not None]
            mean=f"{sum(errors)/len(errors):.2f}%" if errors else "—"
            st.caption(tr("平均绝对百分比误差","Error porcentual absoluto medio")+f" {mean} · "+
                       tr("有效结果","Resultados válidos")+f" {len(errors)}/{len(rows)}")
            for r in sorted(rows,key=lambda x: -1 if x["error_pct"] is None else x["error_pct"],reverse=True):
                st.text(f"{r['product']} | {r['reported']} / {r['target']} kcal | {r['error_pct']}% | base={r['base_ok']} fields={r['fields_ok']} math={r['math_ok']}")
            st.caption(tr("依次为模型值、标签换算值、偏差、每份规格、整表一致、换算正确。","Modelo / referencia, error, porción, tabla y cálculo."))
            st.text("USD %.7f – %.7f (%d/%d)" % (*cost["model_usd"],cost["attempts"]-cost["unpriced"],cost["attempts"]))
            st.caption(tr("仅计已知模型费用，不含存储、云服务和人工。","Solo costo estimado de IA con medición."))


def model_check(ctx):
    import flash_trial
    flash_trial.panel(ctx,st)
    import food_benchmark as bench
    tr = ctx["tr"]
    with st.expander(tr("管理员 · 识别抽测与成本", "Admin · Pruebas y costos")):
        st.caption(tr("仅用模拟文字，逐例扣 AI 次数，不保存为饮食。比较已知食材、重量和库内参考热量。", "Textos simulados. Consume cuotas sin guardar comidas."))
        group = st.selectbox(tr("抽测组", "Grupo"), [0,1,2], format_func=lambda i: ("A","B","C")[i],key="qa_group")
        batch = [bench.SEEDS[i] for i in ((0,5,7,10),(1,3,6,9),(2,4,8,11))[group]]
        if st.button(tr("运行 4 条文字抽测","Probar 4 textos"),disabled=ctx["ai_left"]()<4,key="run_food_check"):
            samples, results, events = [], [], []
            cfg = dict(ctx["cfg"])
            meter = cfg.get("_meter")
            def collect(event):
                events.append(event)
                if meter:
                    meter(event)
            cfg["_meter"]=collect
            for case in batch:
                name = case[1]
                response = None
                try:
                    with ctx["ai_spend"](reliability.fingerprint("food_qa",name)):
                        response = parse_json(ask(cfg,food_prompt(name,"zh"),json_mode=True))
                except Exception:
                    st.warning(tr("抽测中断，请检查额度和连接。","Prueba interrumpida. Revisá tu cuota y conexión."))
                    samples.append((case,None))
                    break
                samples.append((case,response))
                score = bench.score([(case,response)])
                results.append({"样例 / Texto":name, "匹配 / Exacto":bool(score["exact"]),
                                "偏差 % / Error %":score["mape_pct"],"复核 / Revisar":bool(score["review"])})
            totals=bench.score(samples)
            st.write(totals)
            if results:
                st.dataframe(results,hide_index=True)
            for event in events:
                st.text(f"{event['returned_model']} · {event['incoming']} / {event['outgoing']} tokens · {event['ms']} ms")
            priced=[e for e in events if "low_usd" in e]
            if priced:
                st.text(f"USD {sum(e['low_usd'] for e in priced):.7f} – {sum(e['high_usd'] for e in priced):.7f} ({len(priced)}/{len(events)})")
            if any(e.get("unsynced") for e in events):
                st.warning(tr("用量汇总未同步","No se guardó el consumo"))


def ask_twice(cfg, prompt, images, read, *, observation=None):
    """read(raw) turns the reply into a result and raises ValueError if it cannot. One more try before giving up:
    most unusable replies are a one-off. Network and HTTP errors are not repeated here."""
    for again in ("", AGAIN):
        try:
            return read(ask(run_cost.measured(cfg,observation), prompt + again, images, json_mode=True))
        except (ValueError, KeyError, TypeError) as e:
            print(f"AI reply unusable ({'second' if again else 'first'} try): {e if isinstance(e, BadReply) else type(e).__name__}", file=sys.stderr, flush=True)
            if again:
                raise


CookieDetailsNeeded = meal_parse.CookieDetailsNeeded


def estimate(ctx, info, photos, ex, scope):
    tr, cfg, profile, th_key = ctx["tr"], ctx["cfg"], ctx["profile"], ctx["th_key"]
    try:
        if not (info.strip() or photos) or len(photos) > 3:
            raise ValueError("empty input")
        steps = [tr("识别运动", "Reconociendo la actividad"), tr("按体重和时长计算", "Calculando según peso y duración"), tr("整理结果", "Preparando el resultado")] if ex else \
            ([tr("看照片", "Mirando la foto")] if photos else []) + [tr("识别食物", "Reconociendo alimentos"), tr("拆分配料和克数", "Separando ingredientes y gramos"),
                                                               tr("查 USDA 标准营养库", "Consultando la base del USDA"), tr("计算热量和营养", "Calculando energía y nutrientes")]
        stage.busy(loader.html(th_key, steps, admin=ctx["me"]["role"]=="admin", profile=profile, lang=st.session_state.get("lang", "zh")))
        images = list(photos)
        request = reliability.fingerprint("estimate",scope,info.strip(),[hashlib.sha256(b).hexdigest() for b in images])
        lang = st.session_state.get("lang", "zh")
        meta = {}
        with ctx["ai_spend"](request):
            if ex:
                import moves
                kg = float(profile["weight"])
                worked = ask_twice(cfg, moves.prompt(info, lang), images, lambda raw: moves.read(parse_json(raw), info, kg, tr))
                result = validate(worked, ex)
                meta.update(ai_burned=result["burned"], moves=worked["moves"], met_weight=kg)
                st.session_state.move_notes = (scope, worked)
                st.session_state.std_note = None
            else:
                prompt = food_prompt(info,lang)
                import personal_foods
                mine=personal_foods.library(ctx)
                observation=run_cost.begin(st.session_state,ctx,images)
                try:
                    parsed=ask_twice(cfg,prompt,images,lambda raw:meal_parse.read(raw,info,lang,zone=ctx.get("zone",""),foods=mine),observation=observation)
                except CookieDetailsNeeded:
                    if observation is not None:
                        observation["status"]="clarify"
                    raise
                if isinstance(parsed,meal_parse.Decision):
                    if observation is not None:
                        observation["status"]=parsed.action
                    stage.idle()
                    ctx["notice"].info(tr(*parsed.message()))
                    if st.session_state.get("draft",("",))[0]==scope:
                        ctx["notice"].warning(tr("下方仍为上次的草稿。","Abajo sigue el borrador anterior."))
                    return
                result, matched, total_items, parts, skipped, review, notes = parsed
                st.session_state.food_notes = (scope, notes)
                st.session_state.food_review = (scope, review)
                st.session_state.draft_missing = (scope, skipped)
                meta = {k: result[k] for k in ("groups", "keys") if k in result} if total_items else {}
                result = validate(result, ex)
                st.session_state.std_note = (scope, matched, total_items, parts) if total_items else None
        meta["origin"] = "moves" if ex else "ai_db" if meta.get("keys") else "ai"
        meta["original_food"] = result["food"]
        if not ex and info.strip():
            result = dict(result, _portion_input=info.strip())
        st.session_state.draft = (scope, result)
        st.session_state.draft_meta = (scope, meta)
        if not ex:
            run_cost.draft(st.session_state,ctx,observation)
        st.session_state.version = st.session_state.get("version", 0) + 1
        st.session_state.look_up = True
        st.rerun()
    except Exception as e:
        if type(e).__name__ in ("RerunException", "StopException"):
            raise
        stage.idle()
        from urllib.error import HTTPError
        print(f"AI estimate failed: {type(e).__name__}{': ' + str(e) if isinstance(e, BadReply) else ''}", file=sys.stderr, flush=True)
        if hasattr(e, "pair"):      # moves.Unclear, compared by shape because modules are reloaded after a deploy
            msg = tr(*e.pair)
        elif isinstance(e, CookieDetailsNeeded):
            msg = tr("巧克力饼干每块多重？请补充总克重和包装营养表，或在手填页填写整份热量。",
                     "¿Cuánto pesa cada galleta de chocolate? Indicá el peso total y la etiqueta o registrá las kcal a mano.")
        elif isinstance(e,reliability.Repeated):
            msg = tr("刚已提交相同请求，75 秒内不会重复扣次。","Solicitud repetida. No se descontó otro uso en 75 segundos.")
        elif isinstance(e,reliability.Limit):
            msg = tr("今日 AI 次数已用完，仍可手填。","Límite diario alcanzado. Podés registrar a mano.")
        elif isinstance(e, HTTPError):
            msg = tr(f"AI 服务返回错误（HTTP {e.code}），请稍后再试，或直接手填。", f"El servicio de IA devolvió un error (HTTP {e.code}). Prueba más tarde o completa a mano.")
        elif isinstance(e, (TimeoutError, OSError)):
            msg = tr("连接 AI 超时，请稍后再试，或直接手填。", "La IA tardó demasiado. Prueba más tarde o completa a mano.")
        elif str(e) == "empty input":
            msg = tr("请先写一句描述或选择照片（最多三张）。", "Escribe una descripción o elige fotos (máximo tres).")
        elif ex:
            msg = tr("没算出来，没有扣次数。请写清动作，再加上分钟数、距离或次数，例如「深蹲 100 次」。",
                     "No se pudo calcular y no se descontó ningún uso. Escribí el ejercicio con minutos, distancia o repeticiones.")
        else:
            msg = tr("AI 连续两次没给出能用的结果，没有扣次数。请在说明里写上菜名和大概份量再试，或直接手填。",
                     "La IA no dio un resultado útil en dos intentos. No se descontó ningún uso. Escribí el plato y la porción aproximada, o completá a mano.")
        ctx["notice"].warning(msg + tr(" 已有记录未变。", " Tus registros no cambiaron."))
        ui.show_top()


def one_entry(ctx, doc, r):
    """Where the numbers of one logged entry came from, and the form to change or remove it."""
    tr, entries = ctx["tr"], ctx["entries"]
    origin = r.get("origin") or ("recipe" if str(r.get("source","")).startswith(("plan:","dish:")) else "old")
    sources = {"personal_label":("个人核对标签","Etiqueta verificada por vos"),"label_uy":("厂商标签换算","Etiqueta del fabricante"),"met":("按体重和时长估算","Estimado por peso y duración"),"moves":("按动作、时长和体重计算","Calculado por ejercicio, duración y peso"),"manual":("手动录入或修改","Manual o editado"),"copy":("历史复制","Copia del historial"),"quick":("顺手记","Un toque"),
               "recipe":("食谱库计算","Receta calculada"),"ai":("AI 估算 · 请核对","Estimación IA · Revisar"),
               "ai_db":("AI 估份量，含数据库匹配 · 请核对","Porción estimada con IA y base de datos · Revisar")}
    if origin == "home_dish_estimate" and r.get("recipe_basis"):
        info = quality.recipe_evidence(dict(status="estimate",portion=r,basis=r.get("recipe_basis") or {}))
        st.caption(quality.caption(info,tr))
    elif origin == "usda_sr_legacy":
        st.caption(quality.caption(quality.evidence("database"),tr))
    elif isinstance(origin,str) and origin.startswith("label_") and r.get("label_url"):
        st.caption(quality.caption(quality.evidence("manufacturer"),tr))
    elif origin != "met" or not r.get("met_value"):
        st.caption(tr(*sources.get(origin,("历史记录 · 来源未标注","Historial sin fuente"))))
    if origin=="met" and r.get("activity") in evidence.MET and r.get("met_value"):
        evidence.activity_note(tr, r["activity"], r["met_weight"], r["met_value"])
    if r["kind"] == "exercise" and r.get("moves") and r.get("met_weight"):
        import moves
        st.caption("  \n".join(moves.lines(r["moves"], r["met_weight"], tr)))
    if r["kind"] == "exercise" and r.get("ai_burned") is not None and r["ai_burned"] != r["burned"]:
        st.caption(tr(f"原估算 {r['ai_burned']:g} · 当前记录 {r['burned']:g} kcal",
                      f"Estimación inicial {r['ai_burned']:g} · Registro actual {r['burned']:g} kcal"))
    editor(ctx, "edit" + doc, r, r["kind"], doc)
    if st.checkbox(tr("确认移除这笔记录", "Confirmar eliminación"), key="check" + doc) and st.button(tr("移至回收站", "Mover a la papelera"), key="remove" + doc):
        entries.document(doc).update({"removed": True})
        st.rerun()


def input_fields(tr, key, r, exercise=False, fold=False):
    values = {"food": st.text_input((tr("运动及时长","Ejercicio y duración") if exercise else tr("食物及份量","Alimento y porción")), value=r.get("food", ""), max_chars=400, key=key + "food")}
    labels = {"burned": tr("消耗 kcal", "Gasto kcal")} if exercise else dict(zip(FIELDS, [tr("热量 kcal", "Energía kcal"), tr("蛋白质 g", "Proteína g"),
                                                                                          tr("碳水 g", "Carbohidratos g"), tr("脂肪 g", "Grasas g")]))
    confirm = st.container() if fold else None
    with st.expander(tr("数值不对？在这里改", "¿No coincide? Corregilo acá")) if fold else st.container():
        cols = st.columns(len(labels))
    for col, (f, label) in zip(cols, labels.items()):
        values[f] = col.number_input(label, 0., 50000., float(r.get(f, 0)), key=key + f)
    return values, confirm


def portion_note(food, description, tr):
    """Keep user quantities separate from the ingredient totals used for nutrition."""
    original = " ".join(description.split())
    if not original or original in food:
        return ""
    return food + tr("｜原描述：", " | Descripción original: ") + original


def editor(ctx, key, r, kind, doc=None, fold=False, require_review=False):
    """fold: an AI estimate. The confirm button comes first and the numbers sit in a closed panel under it."""
    tr, entries = ctx["tr"], ctx["entries"]
    exercise = kind == "exercise"
    with st.form(key):
        original = r.get("_portion_input", "") if fold and not exercise else ""
        if original:
            st.text(tr("本次估算依据：", "Descripción usada: ") + original)
            st.caption(tr("下方克数是各食材的合计估重。请核对件数和杯量，改文字不会自动重算热量。",
                          "Los gramos son totales estimados por ingrediente. Revisá unidades y volumen. Editar el texto no recalcula las calorías."))
        values, confirm = input_fields(tr, key, r, exercise, fold)
        keep_portions = bool(original) and confirm.checkbox(
            tr("在记录中附上原描述，保留份数", "Guardar también la descripción original con las cantidades"),
            key=key+"portions")
        import personal_foods
        from_label = bool(fold and not exercise and personal_foods.from_entry(r.get("food"), {**dict.fromkeys(FIELDS, 0), "calories": 1})) and confirm.checkbox(
            tr("数值已按包装标签改好，存入「我的食品」，下次直接用", "Copié los valores de la etiqueta. Guardar en Mis alimentos para la próxima"), key=key+"label")
        reviewed = True
        if require_review:
            reviewed = (confirm or st).checkbox(tr("已核对食物及营养值", "Revisé alimentos y nutrientes"), key=key+"review")
        save = (confirm or st).form_submit_button(tr("保存修改", "Guardar cambios") if doc else tr("确认记下", "Guardar"), width="stretch")
        if save and not reviewed:
            st.warning(tr("请先核对标记的食物。", "Revisá los alimentos marcados."))
            return
        if save:
            try:
                item = validate(values, exercise)
            except (KeyError, ValueError):
                if not values["food"].strip():
                    st.warning(tr("请填写运动及时长。" if exercise else "请填写食物及份量。",
                                  "Indicá ejercicio y duración." if exercise else "Indicá alimento y porción."))
                else:
                    st.warning(tr("请填写大于 0 的热量（kcal），重量请写在名称栏。", "Ingresá más de 0 kcal. Escribí el peso junto al nombre."))
                return
            if doc:
                previous = ctx["rows_all"].get(doc,{})
                item["origin"]="manual"
                if exercise and item["food"] != previous.get("food"):
                    item.update(activity=None, minutes=None, moves=[])
                if item["food"]!=previous.get("food"):
                    item.update(keys=[],groups=[],source="manual")
                entries.document(doc).update(item)
                st.session_state.edit_open = None
            else:
                meta_scope, meta = st.session_state.get("draft_meta", ("", {}))
                extra = meta if not key.startswith("manual_") and meta_scope == ctx["day"] + kind and st.session_state.get("draft", ("",))[0] == meta_scope else {}
                extra = dict(extra)
                if extra.pop("original_food",None)!=item["food"]:
                    extra={"origin":"manual"}
                elif any(item.get(k)!=st.session_state.draft[1].get(k) for k in (("burned",) if exercise else FIELDS)):
                    extra["origin"]="manual"
                product = personal_foods.from_entry(item["food"], item) if from_label is True else None
                if product and st.session_state.get("draft"):
                    import lessons
                    extra["ai_gap"]=lessons.gap(st.session_state.draft[1],item)
                if keep_portions:
                    combined = portion_note(item["food"], original, tr)
                    if len(combined) > 400:
                        st.warning(tr("合计超过400字，请缩短食物说明或取消附上原描述。", "Supera los 400 caracteres. Acortá el texto o desmarcá la opción."))
                        return
                    if combined:
                        item["food"] = combined
                reliability.save_entry(ctx,dict(item, **extra, date=ctx["day"], kind=kind, created=now_iso()))
                if from_label is True:
                    st.session_state.pf_result = personal_foods.keep(ctx["root"], product)
                if exercise:
                    st.session_state.rec_kind = default_kind(ctx["hour"])
                if st.session_state.get("draft", ("",))[0] == ctx["day"] + kind:
                    if not exercise:
                        run_cost.confirmed(st.session_state,ctx,from_draft=fold and meta_scope==ctx["day"]+kind,
                                           edited=extra.get("origin")=="manual")
                    st.session_state.pop("draft", None)
                    st.session_state.pop("draft_meta", None)
                st.session_state.version = st.session_state.get("version", 0) + 1
                st.session_state.saves = st.session_state.get("saves", 0) + 1
                for k in [k for k in st.session_state if str(k).startswith("shots_" + ctx["day"] + kind)]:
                    del st.session_state[k]
            st.rerun()

