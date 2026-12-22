"""Record page: pick a meal, estimate with AI (text or photos) or fill by hand, reuse recents, manage the day's entries."""
import datetime as dt
import io
import sys

import streamlit as st
import evidence
import companions
import reliability
import budgets
import hashlib
from PIL import Image

import loader
import nutrition
import ui
from core import FIELDS, ask, parse_json, validate

KINDS = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"),
         "snacks": ("加餐", "Colación"), "exercise": ("运动", "Ejercicio")}


def compress(upload):
    from PIL import ImageOps
    if upload.size > 10 * 1024 ** 2:
        raise ValueError
    with Image.open(upload) as im:
        if im.width * im.height > 25000000:
            raise ValueError
        im.thumbnail((1440, 1440))
        image = ImageOps.exif_transpose(im).convert("RGB")
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=85)
        return buf.getvalue()


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def default_kind(hour):
    return "breakfast" if hour < 10 else "lunch" if hour < 15 else "dinner" if hour < 21 else "snacks"


def exercise_picker(ctx, d, scope):
    tr, profile = ctx["tr"], ctx["profile"]
    goal = profile.get("goal")
    labels = {k: tr(zh, es) for k, (zh, es, _) in budgets.ACTIVITIES.items()}
    labels["other"] = tr("其他 / AI 估算", "Otro / IA")
    st.caption(tr(f"{ctx['day']} · 运动消耗全额记录，App 按当天总量的 {d['share']:.0%} 增加饮食预算。",
                  f"{ctx['day']} · Regla de la app · Se registra todo el gasto. El {d['share']:.0%} del total diario se suma al presupuesto."))
    if d["burned"]:
        st.info(tr(f"已记录 {d['burned']:g} kcal · 预算 +{d['credited']} kcal",
                   f"Gasto registrado {d['burned']:g} kcal · Presupuesto +{d['credited']} kcal"))
        st.caption(tr(f"剩余 {d['remaining']:.0f} = 原预算 {d['target']} − 已吃 {d['consumed']:.0f} + 运动计入 {d['credited']} kcal",
                      f"Disponible {d['remaining']:.0f} = base {d['target']} − consumo {d['consumed']:.0f} + ejercicio {d['credited']} kcal"))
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
    st.caption(tr(f"成人 MET 估算 · {met:g} MET · 可改填手表的活动热量",
                  f"Estimación MET · {met:g} MET · Podés ingresar las calorías activas de tu reloj"))
    age = profile.get("age")
    if age is not None and not 19 <= age <= 59:
        st.caption(tr("年龄超出成人表的 19–59 岁范围，仅供参考。","Edad fuera del rango de 19–59 años. Valor orientativo."))
    burned = st.number_input(tr("活动消耗（kcal）", "Gasto activo (kcal)"), 0., 50000., estimate,
                             step=1., key=f"active_{key}_{activity}_{minutes}_{kg}")
    preview_credit(ctx, d, burned)
    with st.expander(tr("消耗怎么算？ · 2024 成人活动汇编", "¿Cómo se estima? · Compendio 2024")):
        evidence.met_details(tr, activity, kg, minutes, met, estimate, age)
        if burned != estimate:
            st.caption(tr(f"已改用手动输入的 {burned:g} kcal。", f"Se usa tu valor manual de {burned:g} kcal."))
        evidence.budget_rule(tr, d)
    if st.button(tr("确认记下", "Guardar"), key="save_activity_"+key, type="primary", disabled=burned<=0, use_container_width=True):
        item = validate(dict(food=f"{labels[activity]} · {minutes} min", burned=burned), True)
        reliability.save_entry(ctx, dict(item, date=ctx["day"], kind="exercise", created=now_iso(),
                                         origin="met" if item["burned"]==estimate else "manual",
                                         activity=activity, minutes=minutes, met_value=met, met_weight=kg, met_estimate=estimate))
        st.session_state.pop("draft", None)
        st.session_state.pop("draft_meta", None)
        st.session_state.version = int(version)+1
        st.rerun()
    return True


def preview_credit(ctx, d, burned):
    tr = ctx["tr"]
    amount = budgets.added_credit(d["burned"], round(burned, 1), ctx["profile"].get("goal"))
    st.caption(tr(f"本次 {burned:.1f} kcal → 饮食预算 +{amount} kcal（按日汇总取整）",
                  f"Actividad {burned:.1f} kcal → presupuesto +{amount} kcal (redondeo diario)"))


def render(ctx, d):
    tr, th_key, entries, profile = ctx["tr"], ctx["th_key"], ctx["entries"], ctx["profile"]
    day, cfg, left, limit = ctx["day"], ctx["cfg"], ctx["ai_left"](), ctx["ai_limit"]
    st.html(ui.head(tr("记一笔", "Registrar"), tr(f"记到 {day[5:].replace('-', '/')}", f"Para el {day[8:]}/{day[5:7]}"), companions.image(companions.chosen(ctx["th_key"],profile),ctx["me"]["role"]=="admin",tr)))
    kinds = {k: tr(*v) for k, v in KINDS.items()}
    if "rec_kind" in st.session_state:
        st.session_state.kind = st.session_state.pop("rec_kind")
    if st.session_state.get("kind") not in kinds:
        st.session_state.kind = default_kind(ctx["hour"])
    kind = st.segmented_control(tr("类型", "Tipo"), list(kinds), format_func=kinds.get, key="kind", label_visibility="collapsed") or "breakfast"
    ex = kind == "exercise"
    scope = day + kind

    if not ex:
        import meal_reuse
        meal_reuse.render(ctx,kind,kinds[kind])
    with st.container(border=True, key="card_log"):
        if not ex or not exercise_picker(ctx, d, scope):
            info = st.text_input(tr("吃了什么（中文或西语都行）", "¿Qué comiste? (español o chino)") if not ex else tr("做了什么运动、多久", "Qué ejercicio y cuánto tiempo"),
                                 key="desc" + scope, max_chars=400)
            photos = [] if ex else st.file_uploader(tr("拍照识别：最多三张，每张不超过 10 MB", "Fotos: hasta 3, máx. 10 MB cada una"),
                                                    type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True, key="photo" + scope)
            if not ex:
                st.caption(tr("请注明生重或熟重。带骨食物请填去骨可食重量，合餐只填个人份量。照片和份量均需核对。",
                              "Indicá peso crudo o cocido, solo tu porción comestible sin hueso. Revisá las estimaciones."))
                with st.expander(tr("可选 · 单份食物称重","Opcional · Peso de una porción")):
                    state = st.radio(tr("称重状态","Estado"),["unknown","raw","cooked"],
                                     format_func={"unknown":tr("未指定","Sin especificar"),"raw":tr("生重","Crudo"),"cooked":tr("熟重","Cocido")}.get,
                                     key="state_"+scope,horizontal=True)
                    gross = st.number_input(tr("该份总重 g","Peso total g"),0,3000,0,key="gross_"+scope)
                    waste = st.number_input(tr("已称骨头等不可食部分 g","Parte no comestible g"),0,3000,0,key="waste_"+scope)
                    if gross>waste:
                        st.caption(tr(f"可食部分 {gross-waste} g · 用于本次 AI 估算",f"Porción comestible {gross-waste} g · Para estimar con IA"))
            channel = "vision" if photos else "text"
            vendor = cfg.get(channel, {}).get("provider", tr("未配置", "sin configurar"))
            st.caption(tr(f"估算会把描述和照片发给 {vendor}；也可以跳过 AI 直接手填。今日 AI 剩余 {left}/{limit} 次。",
                          f"La estimación envía la descripción y las fotos a {vendor}; también puedes completar a mano. IA hoy: {left}/{limit}."))
            reference = None if ex else meal_reuse.yesterday_context(info,ctx["rows_all"].values(),day,kind)
            allow = True
            if reference:
                st.text(tr("前一天同餐 · ","Comida del día anterior · ")+" · ".join(reference))
                allow = st.checkbox(tr("估算时附上以上食物名称和份量","Incluir estos alimentos y porciones en la estimación"),
                                    key="send_"+reliability.fingerprint(scope,reference))
            elif reference==[]:
                st.info(tr("前一天没有这餐的记录，请直接描述食物。","No hay registro de esa comida el día anterior. Describí lo que comiste."))
                allow=False
            if st.button(tr("AI 估算", "Estimar con IA"), type="primary", disabled=not allow or not cfg.get(channel) or left <= 0 or not (info.strip() or photos), use_container_width=True):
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
            note = st.session_state.get("std_note")
            if note and len(note)==4 and note[0] == scope and st.session_state.get("draft", ("",))[0] == scope:
                with st.expander(tr(f"AI 估份量 · {note[1]}/{note[2]} 项匹配 USDA SR28", f"Porción IA · {note[1]}/{note[2]} con USDA SR28")):
                    st.caption(tr("按原估算顺序列出，请核对份量。未匹配项由 AI 估算。","Orden de la estimación inicial. Revisá las porciones. La IA estima los ingredientes sin coincidencia."))
                    evidence.ingredients(tr, note[3])
            draft_key, draft = st.session_state.get("draft", ("", {}))
            if draft_key==scope and ex:
                preview_credit(ctx, d, draft["burned"])
                evidence.budget_rule(tr, d)
                st.caption(tr("以上按 AI 估算预览，修改后按保存值重新计算。","Vista previa de IA. Al guardar se recalcula con el valor confirmado."))
            elif draft_key==scope:
                st.caption(tr("AI 估算草稿 · 核对可食份量和营养值后再确认。","Estimación de IA · Revisá la porción comestible y los valores antes de guardar."))
            editor(ctx, "new" + scope + str(st.session_state.get("version", 0)), draft if draft_key == scope else {"food": info}, kind)

    if not ex and day == ctx["today"].isoformat():
        with st.expander(tr("不知道吃什么？看看推荐", "¿No sabes qué comer? Sugerencias")):
            recs = nutrition.recommend(th_key, kind, d["remaining"], ctx["macros"]["protein"] - d["p"], dict(protein=d["p"], carbs=d["c"], fat=d["f"]), ctx["zone"])
            st.caption(tr("根据你今天还剩的额度挑选，营养按 USDA 标准数据计算。", "Según lo que te queda hoy; nutrientes con datos estándar del USDA."))
            for dish in recs:
                n = dish["n"]
                c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
                c1.markdown(f'**{tr(dish["zh"], dish["es"])}**  \n{n["kcal"]:.0f} kcal · {tr("蛋白质", "Proteína")} {n["protein"]:.0f} g')
                if c2.button(tr("就吃这个", "Elegir"), key=f"rec_{scope}_{dish['key']}"):
                    reliability.save_entry(ctx,dict(nutrition.dish_entry(dish, n), food=tr(dish["zh"], dish["es"]), date=day, kind=kind,
                                                   source="dish:" + dish["key"], created=now_iso()))
                    st.rerun()

    if ex:
        recent = {}
        for r in sorted(ctx["rows_all"].values(), key=lambda r: (r["date"], r.get("created", "")), reverse=True):
            if (r["kind"] == "exercise") == ex and len(recent) < 10:
                recent.setdefault(r["food"], r)
        if recent:
            with st.expander(tr("重复最近运动", "Repetir ejercicio")):
                pick_food = st.selectbox(tr("最近记录", "Recientes"), list(recent), key="recent" + scope,
                                         format_func=lambda f: f'{f} · {recent[f].get("calories", recent[f].get("burned", 0)):.0f} kcal')
                if st.button(tr("添加运动", "Añadir"), key="addrecent" + scope):
                    src = recent[pick_food]
                    keep = {k: src[k] for k in (("food", "burned") if ex else ("food", "groups", "keys") + FIELDS) if k in src}
                    reliability.save_entry(ctx,dict(keep, origin="copy", date=day, kind=kind, created=now_iso()))
                    st.rerun()

    with st.container(border=True, key="card_today"):
        st.markdown(tr("**这一天的记录**", "**Registros del día**"))
        if not d["rows"]:
            st.caption(tr("还没有记录。", "Todavía no hay registros."))
        for doc, r in d["rows"].items():
            with st.expander(f'{kinds[r["kind"]]} · {r["food"][:30]} · {r.get("calories", r.get("burned", 0)):.0f} kcal'):
                origin = r.get("origin") or ("recipe" if str(r.get("source","")).startswith(("plan:","dish:")) else "old")
                sources = {"met":("按体重和时长估算","Estimado por peso y duración"),"manual":("手动录入或修改","Manual o editado"),"copy":("历史复制","Copia del historial"),
                           "recipe":("食谱库计算","Receta calculada"),"ai":("AI 估算 · 请核对","Estimación IA · Revisar"),
                           "ai_db":("AI 估份量，含数据库匹配 · 请核对","Porción estimada con IA y base de datos · Revisar")}
                st.caption(tr(*sources.get(origin,("历史记录 · 来源未标注","Historial sin fuente"))))
                if origin=="met" and r.get("activity") in evidence.MET and r.get("met_value"):
                    evidence.met_details(tr, r["activity"], r["met_weight"], r["minutes"], r["met_value"], r["met_estimate"])
                if r["kind"] == "exercise" and r.get("ai_burned") is not None:
                    st.caption(tr(f"AI 原估算 {r['ai_burned']:g} · 当前记录 {r['burned']:g} kcal",
                                  f"IA inicial {r['ai_burned']:g} · Registro actual {r['burned']:g} kcal"))
                editor(ctx, "edit" + doc, r, r["kind"], doc)
                if st.checkbox(tr("确认移除这笔记录", "Confirmar eliminación"), key="check" + doc) and st.button(tr("移至回收站", "Mover a la papelera"), key="remove" + doc):
                    entries.document(doc).update({"removed": True})
                    st.rerun()
        if ctx["removed"]:
            with st.expander(tr("回收站", "Papelera")):
                for doc, r in ctx["removed"].items():
                    if st.button(tr("恢复 ", "Restaurar ") + r["food"][:30], key="restore" + doc):
                        entries.document(doc).update({"removed": False})
                        st.rerun()


def estimate(ctx, info, photos, ex, scope):
    tr, cfg, profile, th_key = ctx["tr"], ctx["cfg"], ctx["profile"], ctx["th_key"]
    loading = st.empty()
    raw = ""
    try:
        if not (info.strip() or photos) or len(photos) > 3:
            raise ValueError("empty input")
        steps = [tr("识别运动", "Reconociendo la actividad"), tr("按你的体重估算", "Calculando según tu peso"), tr("整理结果", "Preparando el resultado")] if ex else \
            ([tr("看照片", "Mirando la foto")] if photos else []) + [tr("识别食物", "Reconociendo alimentos"), tr("拆分配料和克数", "Separando ingredientes y gramos"),
                                                               tr("查 USDA 标准营养库", "Consultando la base del USDA"), tr("计算热量和营养", "Calculando energía y nutrientes")]
        with loading:
            st.html(loader.html(th_key, steps, admin=ctx["me"]["role"]=="admin", profile=profile))
        try:
            images = [compress(p) for p in photos]
        except Exception:
            loading.empty()
            st.warning(tr("照片无法读取或过大，请换图或手填。未扣次数。","Foto inválida o demasiado grande. No se descontó ningún uso."))
            return
        request = reliability.fingerprint("estimate",scope,info.strip(),[hashlib.sha256(b).hexdigest() for b in images])
        lang = st.session_state.get("lang", "zh")
        meta = {}
        with ctx["ai_spend"](request):
            if ex:
                body = f"用户体重 {profile['weight']} kg，{'男' if profile.get('gender') == '男' else '女'}，按此体重估算活动热量，扣除静息部分，不要按饮食目标打折或调整。"
                prompt = "辨认运动。只返回 JSON 对象，字段：food（运动名称，用" + tr("中文", "西班牙语") + "）, burned（消耗千卡，数字）。无法判断返回 {}。" + body + "用户描述：" + info
                raw = ask(cfg, prompt, images, json_mode=True)
                result = validate(parse_json(raw), ex)
                meta["ai_burned"] = result["burned"]
                st.session_state.std_note = None
            else:
                prompt = ("辨认中国或乌拉圭常见饮食，拆成配料并估算每样可食部分克数。未给出生熟状态时标明假设。"
                          "只返回 JSON：{\"items\":[{\"key\":\"配料清单里的 key，没有合适的就留空\",\"name\":\"配料名\",\"grams\":数字,"
                          "\"kcal\":数字,\"protein\":数字,\"carbs\":数字,\"fat\":数字}]}。"
                          "能对应清单的一定填 key；炒菜记得把食用油单独列出。无法判断返回 {}。"
                          "按用户说明区分生熟重。只计可食部分，去掉骨重；已去骨不重复扣除。不得把生重直接套用熟食数据，无法匹配则留空 key。配料清单（key=名称）：" + nutrition.catalog(lang) + "。用户描述：" + info)
                raw = ask(cfg, prompt, images, json_mode=True)
                data = parse_json(raw)
                try:
                    parts = []
                    result, matched, total_items = nutrition.from_ai(data, lang, breakdown=parts)
                except ValueError:
                    if "calories" not in data:
                        raise
                    result, matched, total_items = data, 0, 0
                meta = {k: result[k] for k in ("groups", "keys") if k in result} if total_items else {}
                result = validate(result, ex)
                st.session_state.std_note = (scope, matched, total_items, parts) if total_items else None
        meta["origin"] = "ai_db" if meta.get("keys") else "ai"
        meta["original_food"] = result["food"]
        st.session_state.draft = (scope, result)
        st.session_state.draft_meta = (scope, meta)
        st.session_state.version = st.session_state.get("version", 0) + 1
        st.rerun()
    except Exception as e:
        if type(e).__name__ in ("RerunException", "StopException"):
            raise
        loading.empty()
        from urllib.error import HTTPError
        print(f"AI estimate failed: {type(e).__name__}", file=sys.stderr, flush=True)
        if isinstance(e,reliability.Repeated):
            msg = tr("刚已提交相同请求，75 秒内不会重复扣次。","Solicitud repetida. No se descontó otro uso en 75 segundos.")
        elif isinstance(e,reliability.Limit):
            msg = tr("今日 AI 次数已用完，仍可手填。","Límite diario alcanzado. Podés registrar a mano.")
        elif isinstance(e, HTTPError):
            msg = tr(f"AI 服务返回错误（HTTP {e.code}），请稍后再试，或直接手填。", f"El servicio de IA devolvió un error (HTTP {e.code}). Prueba más tarde o completa a mano.")
        elif isinstance(e, (TimeoutError, OSError)):
            msg = tr("连接 AI 超时，请稍后再试，或直接手填。", "La IA tardó demasiado. Prueba más tarde o completa a mano.")
        elif str(e) == "empty input":
            msg = tr("请先写一句描述或选择照片（最多三张）。", "Escribe una descripción o elige fotos (máximo tres).")
        else:
            msg = tr("AI 这次的回答没能识别，已记录问题。可以换个说法再试，或直接手填。", "No pudimos leer la respuesta de la IA. Prueba con otra descripción o completa a mano.")
        st.warning(msg + tr(" 已有记录未变。", " Tus registros no cambiaron."))


def editor(ctx, key, r, kind, doc=None):
    tr, entries = ctx["tr"], ctx["entries"]
    exercise = kind == "exercise"
    with st.form(key):
        values = {"food": st.text_input(tr("项目及份量", "Alimento y porción"), value=r.get("food", ""), max_chars=400, key=key + "food")}
        labels = {"burned": tr("消耗 kcal", "Gasto kcal")} if exercise else dict(zip(FIELDS, [tr("热量 kcal", "Energía kcal"), tr("蛋白质 g", "Proteína g"),
                                                                                              tr("碳水 g", "Carbohidratos g"), tr("脂肪 g", "Grasas g")]))
        cols = st.columns(len(labels))
        for col, (f, label) in zip(cols, labels.items()):
            values[f] = col.number_input(label, 0., 50000., float(r.get(f, 0)), key=key + f)
        save = st.form_submit_button(tr("保存修改", "Guardar cambios") if doc else tr("确认记下", "Guardar"), use_container_width=True)
        if save:
            try:
                item = validate(values, exercise)
            except (KeyError, ValueError):
                st.warning(tr("请填写内容和有效的热量数值。", "Completa la descripción y un valor de energía válido."))
                return
            if doc:
                previous = ctx["rows_all"].get(doc,{})
                item["origin"]="manual"
                if exercise and item["food"] != previous.get("food"):
                    item.update(activity=None, minutes=None)
                if item["food"]!=previous.get("food"):
                    item.update(keys=[],groups=[],source="manual")
                entries.document(doc).update(item)
            else:
                meta_scope, meta = st.session_state.get("draft_meta", ("", {}))
                extra = meta if meta_scope == ctx["day"] + kind and st.session_state.get("draft", ("",))[0] == meta_scope else {}
                extra = dict(extra)
                if extra.pop("original_food",None)!=item["food"]:
                    extra={"origin":"manual"}
                elif any(item.get(k)!=st.session_state.draft[1].get(k) for k in (("burned",) if exercise else FIELDS)):
                    extra["origin"]="manual"
                reliability.save_entry(ctx,dict(item, **extra, date=ctx["day"], kind=kind, created=now_iso()))
                st.session_state.pop("draft", None)
                st.session_state.pop("draft_meta", None)
                st.session_state.version = st.session_state.get("version", 0) + 1
                st.toast(tr("已记下", "Registrado"))
            st.rerun()
