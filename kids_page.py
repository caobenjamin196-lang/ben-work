"""Child nutrition pages. Called from app.py when a child is selected in the top switch."""
import datetime as dt
import uuid

import streamlit as st

import kids as K
import ui
import world


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def add_form(kids_col, tr, today):
    with st.container(border=True, key="card_kidadd"):
        st.markdown(tr("**添加孩子**", "**Añadir niño o niña**"))
        st.caption(tr("适用于 0～10 岁。孩子的记录只有你能看到。", "Para 0 a 10 años. Solo tú ves sus registros."))
        with st.form("kid_add", clear_on_submit=True):
            name = st.text_input(tr("小名", "Nombre o apodo"), max_chars=20)
            birth = st.date_input(tr("出生日期", "Fecha de nacimiento"), value=today - dt.timedelta(days=365),
                                  min_value=today - dt.timedelta(days=11 * 366), max_value=today)
            sex = st.selectbox(tr("性别", "Sexo"), ["男", "女"], format_func=lambda v: tr(v, {"男": "Niño", "女": "Niña"}[v]))
            if st.form_submit_button(tr("保存孩子档案", "Guardar perfil infantil")):
                if not name.strip():
                    st.warning(tr("请填写小名。", "Escribe un nombre."))
                elif K.stage(birth, today) is None:
                    st.warning(tr("目前支持 0～10 岁的孩子。", "Por ahora, solo de 0 a 10 años."))
                else:
                    kid_id = uuid.uuid4().hex[:12]
                    kids_col.document(kid_id).set(dict(name=name.strip(), birth=birth.isoformat(), sex=sex, created=_now()))
                    st.session_state.view_next = kid_id
                    st.rerun()


def render(kid_id, kid, kids_col, tr, es, today):
    ref = kids_col.document(kid_id)
    birth = K.parse_date(kid["birth"])
    stg = K.stage(birth, today)
    day = today.isoformat()
    day_ref = ref.collection("days").document(day)
    day_data = day_ref.get().to_dict() or {}

    # header card
    stage_name = tr(K.STAGES[stg]["zh"], K.STAGES[stg]["es"]) if stg else tr("超出支持范围", "Fuera de rango")
    options = {k: tr(zh, es_) for k, zh, es_ in K.CHECKS.get(stg, [])}
    saved = [k for k in day_data.get("checks", []) if k in options]
    glad = st.session_state.pop("kid_glad", None) == kid_id
    if glad:
        st.session_state.play = st.session_state.get("play", 0) + 1
    said = (tr("贴满啦，太厉害了！", "¡Página completa, genial!") if options and len(saved) == len(options) else tr(f"今天贴了 {len(saved)} 张，好厉害！", f"¡{len(saved)} figuritas hoy, genial!") if saved
            else tr("今天想先贴哪一张？", "¿Cuál pegamos primero?"))
    act = "cheer" if glad else "train" if saved else "wave"
    st.html(world.scene("kids", 206, f'<div class="kidname"><b>{ui.escape(tr(kid["name"] + "的贴纸本", "Álbum de " + kid["name"]))}</b><span>{K.age_text(birth, today, es)} · {stage_name}</span></div>'
                        + world.bubble(said, "left:14px;top:74px;max-width:50%") + f'<div class="who" style="right:-4px;bottom:-12px">{world.actor(f"art/kids_{act}.svg", 206, fresh=st.session_state.get("play", ""))}</div>'))
    if not stg:
        st.info(tr("孩子已超过 10 岁，可以为 TA 单独注册账号使用成人模式。", "Ya tiene más de 10 años: puede usar una cuenta propia."))
        return

    # growth records
    growth = ref.collection("growth")
    pts = {d.id: d.to_dict() for d in growth.stream() if d.id <= day}
    if pts:
        elapsed = (today - dt.date.fromisoformat(max(pts))).days
        st.caption(tr(f"手动测量 · 距上次 {elapsed} 天，有新测量可补记。",f"Medición manual · Hace {elapsed} días. Podés agregar otra medición."))
    else:
        st.caption(tr("身高和体重需要手动测量。","La talla y el peso se registran manualmente."))
    if st.button((tr("修改今天的身高体重","Editar talla y peso") if day in pts else tr("记录身高体重","Registrar talla y peso")),key="child_open_"+kid_id,type="primary",use_container_width=True):
        st.session_state.child_measure = None if st.session_state.get("child_measure")==kid_id else kid_id
    if st.session_state.get("child_measure")==kid_id:
        date = st.date_input(tr("测量日期","Fecha de medición"),today,min_value=birth,max_value=today,key="measure_"+kid_id).isoformat()
        previous = pts.get(date,{})
        with st.form(f"growth_{kid_id}_{date}"):
            c1, c2 = st.columns(2)
            h = c1.number_input(tr("身高 cm", "Talla cm"), 30.0, 180.0, previous.get("height"), step=0.5)
            w = c2.number_input(tr("体重 kg", "Peso kg"), 1.0, 80.0, previous.get("weight"), step=0.1)
            if st.form_submit_button(tr("更新测量","Actualizar") if previous else tr("保存测量","Guardar")):
                if h is None or w is None:
                    st.warning(tr("请填写身高和体重。","Ingresá talla y peso."))
                else:
                    st.session_state.pop("child_measure",None)
                    growth.document(date).set(dict(height=h, weight=w))
                    st.rerun()
    # daily check-in
    with st.container(border=True, key="card_kidcheck"):
        st.markdown(tr("**今天的贴纸**", "**Figuritas de hoy**") + f" · {len(saved)}/{len(options)}")
        st.caption(tr("吃到了就点一下，贴上贴纸。再点一下可以撕下来。", "Tocá para pegar la figurita. Tocá otra vez para sacarla."))
        with st.container(key="stickers"):
            keys = list(options)
            for start in range(0, len(keys), 3):
                for col, k in zip(st.columns(3), keys[start:start + 3]):
                    on = k in saved
                    if col.button(options[k], key=f"{'stkon' if on else 'stkoff'}_{k}_{kid_id}", use_container_width=True):
                        day_ref.set(dict(day_data, checks=sorted(set(saved) ^ {k})))
                        if not on:
                            st.session_state.kid_glad = kid_id
                        st.rerun()

    # milk log (under 1 year)
    if stg in ("milk", "wean"):
        with st.container(border=True, key="card_kidmilk"):
            feeds = day_data.get("feeds", [])
            total = sum(f.get("ml", 0) for f in feeds)
            st.markdown(tr("**喂奶记录**", "**Tomas de leche**") + f" · {len(feeds)} {tr('次','tomas')}" + (f" · {total:.0f} ml" if total else ""))
            with st.form(f"feed_{kid_id}", clear_on_submit=True):
                c1, c2 = st.columns(2)
                kind = c1.selectbox(tr("类型", "Tipo"), ["breast", "formula"],
                                    format_func=lambda v: {"breast": tr("母乳", "Pecho"), "formula": tr("配方奶", "Fórmula")}[v])
                ml = c2.number_input(tr("奶量 ml（亲喂可不填）", "ml (opcional)"), 0, 400, 0, step=10)
                if st.form_submit_button(tr("记一次", "Registrar toma")):
                    feeds = feeds + [dict(kind=kind, ml=ml, at=_now())]
                    day_ref.set(dict(day_data, feeds=feeds))
                    st.rerun()
            for f in feeds[-6:][::-1]:
                t = f["at"][11:16]
                st.caption(f'{t} UTC · {tr("母乳","Pecho") if f["kind"]=="breast" else tr("配方奶","Fórmula")}' + (f' · {f["ml"]} ml' if f.get("ml") else ""))

    # new foods & reactions (6 months to 4 years)
    if stg in ("wean", "toddler"):
        foods_col = ref.collection("foods")
        with st.container(border=True, key="card_kidfoods"):
            st.markdown(tr("**新食物尝试**", "**Alimentos nuevos**"))
            st.caption(tr("每次只加一种新食物，记下孩子的反应。", "Un alimento nuevo a la vez; anota cómo reaccionó."))
            with st.form(f"food_{kid_id}", clear_on_submit=True):
                food = st.text_input(tr("食物", "Alimento"), max_chars=40)
                reaction = st.selectbox(tr("反应", "Reacción"), list(K.REACTIONS), format_func=lambda k: tr(*K.REACTIONS[k]))
                if st.form_submit_button(tr("记录", "Guardar")) and food.strip():
                    foods_col.document().set(dict(food=food.strip(), reaction=reaction, date=day, at=_now()))
                    st.rerun()
            recent = sorted((d.to_dict() for d in foods_col.stream()), key=lambda r: r.get("at", ""), reverse=True)[:8]
            for r in recent:
                bad = r.get("reaction") != "none"
                label = tr(*K.REACTIONS.get(r.get("reaction"), K.REACTIONS["other"]))
                color = "#B45309" if bad else "#0B7A55"
                st.html(f'<div style="display:flex;align-items:center;gap:8px;font-size:.92rem;color:var(--ink)"><span style="color:{color}">{ui.icon("alert" if bad else "check")}</span>'
                        f'{r["date"]} · <b>{ui.escape(r["food"])}</b> · {label}</div>')
            if any(r.get("reaction") != "none" for r in recent):
                st.warning(tr("有不适反应的食物建议先暂停，并咨询儿科医生。", "Si hubo reacción, pausa ese alimento y consulta al pediatra."))

    with st.container(border=True, key="card_childtrend"):
        st.markdown(tr("**成长趋势**","**Crecimiento**"))
        labels = {"height":tr("身高","Talla"), "weight":tr("体重","Peso")}
        if not pts:
            st.caption(tr("保存第一次测量后，这里会显示身高和体重。","Guardá una medición para ver la talla y el peso."))
        else:
            dates = sorted(pts)
            selected = st.segmented_control(tr("查看变化","Ver evolución"),list(labels),
                format_func=labels.get,default="height",key="growth_axis_"+kid_id) or "height"
            for col,(k,unit) in zip(st.columns(2),[("height","cm"),("weight","kg")]):
                col.metric(labels[k],f"{pts[dates[-1]][k]:g} {unit}")
            st.caption(tr("最近测量 · ","Medición más reciente · ")+dates[-1])
            if len(dates)>1:
                st.line_chart({"date": dates, labels[selected]: [pts[d][selected] for d in dates]}, x="date", height=180)
                prior = st.selectbox(tr("与哪次测量比较","Comparar con"),dates[-2::-1],key="growth_prev_"+kid_id)
                unit = "cm" if selected=="height" else "kg"
                st.write(f"{labels[selected]} · {pts[prior][selected]:g} → {pts[dates[-1]][selected]:g} {unit} ({pts[dates[-1]][selected]-pts[prior][selected]:+.1f})")
            st.caption(tr("生长曲线是否正常，请以儿科体检为准。", "Si la curva de crecimiento es normal lo indica el control pediátrico."))

    # tips
    with st.container(border=True, key="card_kidtips"):
        st.markdown(tr("**这个阶段的小贴士**", "**Consejos para esta etapa**"))
        for zh, es_ in K.TIPS[stg]:
            st.markdown("• " + tr(zh, es_))
        st.caption(tr(*K.DISCLAIMER))

    # manage
    with st.expander(tr("孩子资料", "Datos del niño o niña")):
        with st.form(f"kidedit_{kid_id}"):
            name = st.text_input(tr("小名", "Nombre o apodo"), value=kid["name"], max_chars=20)
            new_birth = st.date_input(tr("出生日期", "Fecha de nacimiento"), value=birth,
                                      min_value=today - dt.timedelta(days=11 * 366), max_value=today)
            if st.form_submit_button(tr("保存", "Guardar")):
                ref.update(dict(name=name.strip() or kid["name"], birth=new_birth.isoformat()))
                st.rerun()
        if st.checkbox(tr("我确认要删除这个孩子的档案", "Confirmo que quiero borrar este perfil"), key=f"kiddelok_{kid_id}"):
            if st.button(tr("删除档案", "Borrar perfil"), key=f"kiddel_{kid_id}"):
                ref.delete()
                st.session_state.view_next = "me"
                st.rerun()
