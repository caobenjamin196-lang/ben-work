"""Me page: profile card, grouped list rows, each opening its own sub-view."""
import streamlit as st
import budgets
import evidence
import zones as Z
import companions

import ui
from themes import THEMES, USER_THEMES, AUTO, segment

OPT = {"男": "Hombre", "女": "Mujer", "减脂": "Bajar grasa", "营养监测/维持健康": "Mantener / control", "增肌": "Ganar músculo"}
ACT_LABEL = {"几乎不运动": ("久坐为主（办公室、在家，走动少）", "Sedentaria (oficina o casa, poco movimiento)"),
             "轻度活动": ("日常走动较多（常步行、站着工作）", "Bastante movimiento diario (caminar, trabajo de pie)"),
             "中度活动": ("体力活较多（整天走动、搬运）", "Trabajo físico (todo el día en movimiento, cargar)")}


def too_thin(tr, weight, height):
    value = budgets.bmi(weight, height)
    return tr(f"按身高体重算，BMI 是 {value:.1f}，低于成人健康范围（18.5），这里不提供减脂目标。请选「营养监测/维持健康」或「增肌」，对体重有担心可以问问医生。",
              f"Tu IMC es {value:.1f}, por debajo del rango saludable (18,5): acá no se ofrece bajar grasa. Elegí «Mantener / control» o «Ganar músculo», y consultá a un médico si te preocupa tu peso.")


def act_note(tr):
    st.caption(tr("只按日常生活和工作选，**不要把健身、跑步、球类等专门运动算进来**。专门运动请在「记录 → 运动」里单独记，"
                  "会加回当天预算：减脂目标按消耗的 50% 计入，其他目标按 70% 计入（应用估算规则，训练日开关不额外增加热量）。",
                  "Elige solo según tu vida diaria y trabajo, **sin contar gimnasio, correr ni deportes**. El ejercicio se registra aparte en "
                  "«Registrar → Ejercicio» y se suma a tu meta del día: 50% si tu objetivo es bajar grasa, 70% en los demás casos "
                  "(regla estimada de la app, marcar el entrenamiento no suma calorías)."))


ROW_CSS = """<style>
.st-key-melist, .st-key-melist2 { background: var(--card); border-radius: 20px; padding: 2px 6px !important; gap: 0 !important;
    box-shadow: 0 6px 24px rgba(15,23,42,.05); }
.st-key-melist .stButton > button, .st-key-melist2 .stButton > button { width: 100%; justify-content: flex-start !important; border: none !important;
    border-radius: 12px !important; background: transparent !important; padding: .8rem .6rem !important; font-weight: 500 !important; }
.st-key-melist .stButton > button p, .st-key-melist2 .stButton > button p { font-size: .98rem !important; text-align: left; }
.st-key-melist .stButton > button > div, .st-key-melist2 .stButton > button > div { flex: 1 1 auto; justify-content: flex-start !important; text-align: left; }
.st-key-melist .stButton > button::after, .st-key-melist2 .stButton > button::after { content: ""; margin-left: auto; width: 16px; height: 16px;
    background: var(--muted); -webkit-mask: url(app/static/ui/chevron.svg) center/contain no-repeat; mask: url(app/static/ui/chevron.svg) center/contain no-repeat; }
.st-key-melist [data-testid="stElementContainer"] + [data-testid="stElementContainer"],
.st-key-melist2 [data-testid="stElementContainer"] + [data-testid="stElementContainer"] { border-top: 1px solid var(--line); }
.st-key-logout .stButton > button { border: none !important; background: transparent !important; color: #DC2626 !important; }
.st-key-logout .stButton > button p { color: #DC2626 !important; }
</style>"""


def back(tr, title):
    st.button(tr("返回", "Volver"), key="me_back", on_click=ui.put, kwargs=dict(me_sub=None))
    st.html(ui.head(title))


def display_name(profile, email):
    value = profile.get("nickname")
    if isinstance(value, str) and 0 < len(value.strip()) <= 24:
        return value.strip()
    return email.split("@")[0]


def edit_name(root, profile, tr):
    if st.session_state.pop("name_saved",False):
        st.success(tr("昵称已更新。","Nombre actualizado."))
    with st.popover(tr("修改昵称","Editar nombre"),width="stretch"):
        st.caption(tr("仅更改显示名称。留空保存可恢复默认昵称。","Solo cambia tu nombre visible. Dejalo vacío para volver al original."))
        with st.form("nickname_form"):
            value = st.text_input(tr("昵称","Nombre"),value=profile.get("nickname") or "",max_chars=24)
            if st.form_submit_button(tr("保存昵称","Guardar nombre"),type="primary"):
                clean = value.strip()
                if len(clean)>24 or (clean and not clean.isprintable()):
                    st.warning(tr("请使用 24 字以内的可见字符。","Usá hasta 24 caracteres visibles."))
                else:
                    root.update({"nickname":clean})
                    st.session_state.name_saved=True
                    st.rerun()


def avatar_picker(root, profile, theme, tr):
    current = profile.get("avatar")
    current = current if current in companions.OPTIONS else "auto"
    with st.container(border=True,key="card_avatars"):
        st.caption(tr("点选即保存。固定头像不会改变饮食目标和界面。","Tocá para guardar. El avatar no cambia tus metas ni tu tema."))
        choices = ("auto", *companions.OPTIONS)
        for start in (0,3):
            with st.container(horizontal=True):
                for key in choices[start:start+3]:
                    with st.container():
                        visual = theme if key=="auto" else key
                        name = tr("跟随主题","Automático") if key=="auto" else tr(*companions.NAMES[key])
                        st.html('<div style="display:grid;place-items:center">'+companions.image(visual,False,tr,68)+'</div>')
                        if st.button(("✓ " if key==current else "")+name,key="avatar_"+key,disabled=key==current,
                                     type="primary" if key==current else "secondary",width="stretch"):
                            root.update({"avatar":key})
                            st.session_state.avatar_open=False
                            st.session_state.avatar_saved=True
                            st.rerun()


def render(ctx):
    tr, T, profile, me = ctx["tr"], ctx["T"], ctx["profile"], ctx["me"]
    sub = st.session_state.get("me_sub")
    st.html(ROW_CSS)
    if sub=="admin" and me.get("role")!="admin":
        st.session_state.me_sub=None
        sub=None
    if sub:
        return SUBS[sub](ctx)
    goal = profile.get("goal", "减脂")
    avatar = companions.image(companions.chosen(ctx["th_key"],profile), me["role"]=="admin", tr, 56)
    badge = (f'<span style="font-size:.72rem;font-weight:600;color:{T["dark"]};background:{T["soft"]};border-radius:999px;padding:2px 8px">'
             f'{tr(T["zh"], T["es"])}</span>')
    w = profile.get("weight")
    st.html(ui.head(tr("我的", "Perfil")) + f'''<div class="hcard" style="display:flex;flex-direction:column;gap:14px">
      <div style="display:flex;gap:14px;align-items:center"><div style="width:60px;height:60px;border-radius:50%;background:var(--tsoft);display:flex;align-items:center;justify-content:center;flex:none">{avatar}</div>
        <div style="min-width:0"><div style="display:flex;gap:8px;align-items:center"><b style="font-size:1.1rem;overflow-wrap:anywhere;min-width:0">{companions.escape(display_name(profile,me["email"]))}</b>{badge}</div>
        <div style="font-size:.8rem;color:var(--muted);overflow:hidden;text-overflow:ellipsis">{companions.escape(me["email"])}</div></div></div>
      <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));text-align:center">
        <div><b class="num" style="font-size:1.05rem">{w}</b><br><small class="muted">{tr("体重 kg", "Peso kg")}</small></div>
        <div style="border-left:1px solid var(--line);border-right:1px solid var(--line)"><b class="num" style="font-size:1.05rem">{profile.get("target", 0):,}</b><br><small class="muted">{tr("每日预算", "Meta diaria")}</small></div>
        <div><b class="num" style="font-size:1.05rem">{(profile.get("macros") or {}).get("protein", 0)} g</b><br><small class="muted">{tr("蛋白质目标", "Proteína")}</small></div></div></div>''')
    with st.container(key="me_edit"):
        cells = st.columns(2) if me["role"] != "admin" else [st.container()]
        with cells[0]:
            edit_name(ctx["root"], profile, tr)
        if me["role"] != "admin":
            if cells[1].button(tr("更换头像","Cambiar avatar"),key="edit_avatar",width="stretch"):
                st.session_state.avatar_open = not st.session_state.get("avatar_open",False)
    if me["role"] != "admin" and st.session_state.get("avatar_open"):
        avatar_picker(ctx["root"],profile,ctx["th_key"],tr)
    if st.session_state.pop("avatar_saved",False):
        st.success(tr("头像已更新。","Avatar actualizado."))
    rows1 = [("profile", tr(f"目标与身体数据 · {tr(goal, OPT.get(goal, goal))}", f"Objetivo y datos · {OPT.get(goal, goal)}")),
             ("portions", tr("常用量与做法", "Cantidades habituales y recetas")),
             ("prefs", tr("口味与忌口", "Gustos y restricciones")),
             ("kids", tr("孩子", "Niños"))]
    rows2 = [("backup", tr("数据备份与恢复", "Copia de seguridad")),
             ("lang", tr("语言 · 中文", "Idioma · Español")),
             ("about", tr("关于、数据来源与隐私", "Acerca de, datos y privacidad")),
             ("leave", tr("注销账号", "Eliminar cuenta"))]
    if me["role"] == "admin":
        rows2.insert(2, ("admin", tr("管理后台", "Administración")))
        rows2.insert(2, ("agent", tr("Agent 的记录（测试）", "Registros del Agente (prueba)")))
    for key, rows in (("melist", rows1), ("melist2", rows2)):
        with st.container(key=key):
            for k, label in rows:
                st.button(label, key="me_" + k, width="stretch", on_click=ui.put, kwargs=dict(me_sub=k))
    with st.container(key="logout"):
        if st.button(tr("退出登录", "Cerrar sesión"), key="me_logout", width="stretch"):
            ctx["sign_out"](ctx["db"])


def s_profile(ctx):
    tr, profile, root = ctx["tr"], ctx["profile"], ctx["root"]
    back(tr, tr("目标与身体数据", "Objetivo y datos"))
    st.html(f'''<div class="hcard" style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));text-align:center;gap:6px">
      <div><b class="num">{profile.get("bmr", 0)}</b><br><small class="muted">{tr("静息消耗", "En reposo")}</small></div>
      <div><b class="num">{profile.get("tdee", 0)}</b><br><small class="muted">{tr("维持热量", "Gasto diario")}</small></div>
      <div><b class="num">{profile.get("target", 0)}</b><br><small class="muted">{tr("每日预算", "Meta")}</small></div></div>''')
    evidence.energy(tr, profile)
    note = budgets.held_note(tr, profile)
    if note:
        st.info(note)
    zone = profile.get("timezone", "Asia/Shanghai")
    zones = Z.options(zone, Z.device())
    with st.form("profile_edit"):
        def pick(label, options, current):
            return st.selectbox(label, options, index=options.index(current) if current in options else 0, format_func=lambda v: tr(v, OPT.get(v, v)))
        e_gender = pick(tr("性别", "Sexo"), ["男", "女"], profile.get("gender"))
        e_goal = pick(tr("主要目标", "Objetivo"), ["减脂", "营养监测/维持健康", "增肌"], profile.get("goal"))
        e_activity = st.selectbox(tr("日常活动量（不含专门运动）", "Actividad diaria (sin ejercicio)"), list(ACT_LABEL),
                                  index=list(ACT_LABEL).index(profile.get("activity")) if profile.get("activity") in ACT_LABEL else 0,
                                  format_func=lambda v: tr(*ACT_LABEL[v]))
        act_note(tr)
        e_height = st.number_input(tr("身高 (cm)", "Altura (cm)"), 100, 250, int(profile.get("height", 170)))
        e_age = st.number_input(tr("年龄", "Edad"), 18, 100, int(profile.get("age", 25)))
        e_zone = st.selectbox(tr("记账时区", "Zona horaria del diario"), zones, index=zones.index(zone), format_func=lambda z: Z.label(z, tr))
        is_admin = ctx["me"]["role"] == "admin"
        theme_opts = [AUTO] + [k for k in USER_THEMES if k != "dog" or is_admin]
        rec = "dog" if is_admin else segment(profile)
        cur = profile.get("theme", AUTO)
        st.html(companions.gallery(is_admin,tr))
        e_theme = st.selectbox(tr("界面版本", "Versión de la app"), theme_opts, index=theme_opts.index(cur) if cur in theme_opts else 0,
                               format_func=lambda k: tr(f"自动（为你推荐：{THEMES[rec]['zh']}）", f"Automático ({THEMES[rec]['es']})") if k == AUTO else tr(THEMES[k]["zh"], THEMES[k]["es"]))
        if st.form_submit_button(tr("保存资料并重算预算", "Guardar y recalcular"), width="stretch"):
            if e_goal == "减脂" and not budgets.may_lose(profile["weight"], e_height):
                st.warning(too_thin(tr, profile["weight"], e_height))
                return
            b, t, g, m = ctx["metrics"](e_gender, profile["weight"], e_height, e_age, e_activity, e_goal)
            root.update(dict(gender=e_gender, goal=e_goal, activity=e_activity, height=e_height, age=e_age, timezone=e_zone, theme=e_theme,
                             bmr=b, tdee=t, target=g, macros=m))
            st.rerun()


def s_prefs(ctx):
    import plan_page
    tr = ctx["tr"]
    back(tr, tr("口味与忌口", "Gustos y restricciones"))
    if st.session_state.pop("prefs_saved", False):
        st.success(tr("已保存。推荐和计划都会按新的来。", "Guardado. Las sugerencias y el plan ya lo tienen en cuenta."))
    if plan_page.prefs_form(ctx["root"], ctx["profile"].get("plan_prefs", plan_page.NO_PREFS), tr):
        st.session_state.prefs_saved = True
        st.rerun()


def s_kids(ctx):
    import kids_page
    tr, root = ctx["tr"], ctx["root"]
    kids_col = root.collection("kids")
    kid_docs = {d.id: d.to_dict() for d in kids_col.stream()}
    if "view_next" in st.session_state:
        st.session_state.kid_sel = st.session_state.pop("view_next")
    sel = st.session_state.get("kid_sel")
    if sel and (sel == "add" or sel in kid_docs):
        if st.button(tr("返回", "Volver"), key="kid_back"):
            st.session_state.kid_sel = None
            st.rerun()
        if sel == "add":
            kids_page.add_form(kids_col, tr, ctx["today"])
        else:
            kids_page.render(sel, kid_docs[sel], kids_col, tr, ctx["lang"] == "es", ctx["today"])
        return
    back(tr, tr("孩子", "Niños"))
    st.caption(tr("孩子页面不显示热量，也不做减重；按年龄段给出一般建议。", "Las páginas de niños no muestran calorías ni metas de peso."))
    with st.container(key="melist"):
        for k in sorted(kid_docs, key=lambda k: kid_docs[k].get("created", "")):
            if st.button(kid_docs[k].get("name", "?"), key="kid_" + k, width="stretch"):
                st.session_state.kid_sel = k
                st.rerun()
        if st.button(tr("添加孩子", "Añadir niño/a"), key="kid_add", width="stretch"):
            st.session_state.kid_sel = "add"
            st.rerun()


def s_backup(ctx):
    import backup
    tr, root, me = ctx["tr"], ctx["root"], ctx["me"]
    back(tr, tr("数据备份与恢复", "Copia de seguridad"))
    import sample_audit
    if sample_audit.show(st, ctx):
        return
    st.caption(tr("把你的资料、饮食和体重记录、孩子的记录、每周方案下载成一个文件，换手机或出问题时可以恢复。",
                  "Descarga tu perfil y todos tus registros en un archivo para restaurarlos si cambias de teléfono o algo falla."))
    if st.button(tr("准备备份文件", "Preparar copia"), key="prep_backup", width="stretch"):
        st.session_state.backup_raw = backup.export(root, me["email"])
    if st.session_state.get("backup_raw"):
        st.download_button(tr("下载备份", "Descargar copia"), st.session_state.backup_raw,
                           file_name=f"diet-backup-{ctx['today'].isoformat()}.json", mime="application/json",
                           key="dl_backup", width="stretch", type="primary")
    st.divider()
    up = st.file_uploader(tr("从备份恢复（只补回缺少的记录，不会覆盖现有记录）", "Restaurar (solo agrega lo que falta, no sobrescribe)"), type=["json"], key="backup_up")
    if up is not None:
        try:
            bdata = backup.load(up.getvalue().decode("utf-8"))
        except Exception:
            st.warning(tr("这个文件不是本 App 的备份文件。", "Este archivo no es una copia de esta app."))
            return
        names = {"entries": tr("饮食记录", "comidas"), "weights": tr("体重", "peso"), "checks": tr("打卡", "controles"),
                 "plans": tr("每周方案", "planes"), "kids": tr("孩子档案", "niños"), "agent_requests": tr("防重复标记", "Control de duplicados"), "agent_log": tr("Agent 改动", "cambios del Agente"), "personal_foods": tr("我的食品", "mis alimentos")}
        cnt = backup.summary(bdata)
        if cnt.pop("portion_preferences",0):
            st.info(tr("常用量仅供导出，恢复时跳过，启用状态不变。","Las preferencias se omiten al restaurar. No cambia tu consentimiento."))
        st.write(tr(f"备份时间：{bdata.get('exported_at', '')[:16].replace('T', ' ')}", f"Fecha: {bdata.get('exported_at', '')[:16].replace('T', ' ')}")
                 + " · " + "、".join(f"{names.get(k, k)} {v}" for k, v in cnt.items()))
        if bdata.get("email") and bdata["email"] != me["email"]:
            import hashlib
            token = hashlib.sha256(up.getvalue()).hexdigest()
            if not st.checkbox(tr("备份邮箱与当前账号不同。我确认有权导入此文件，且目标账号正确。",
                                  "La copia es de otra cuenta. Confirmo la autorización y la cuenta de destino."),key="confirm_"+token):
                return
        if st.button(tr("确认恢复", "Restaurar"), key="do_restore", type="primary", width="stretch"):
            try:
                r_ = backup.restore(root, bdata)
            except Exception:
                st.warning(tr("恢复中断。可用同一文件重试，已写入的记录会跳过。","Restauración interrumpida. Podés repetirla sin sobrescribir registros."))
                return
            st.success(tr(f"恢复完成：补回 {r_['added']} 条，已存在跳过 {r_['skipped']} 条。", f"Listo: {r_['added']} agregados, {r_['skipped']} ya existían."))


def s_lang(ctx):
    tr = ctx["tr"]
    back(tr, tr("语言", "Idioma"))
    ctx["language_picker"](compact=True)


def s_about(ctx):
    tr = ctx["tr"]
    back(tr, tr("关于、数据来源与隐私", "Acerca de, datos y privacidad"))
    st.markdown(tr(
        "- **营养数据**：美国农业部 USDA FoodData Central / SR28（公共领域）；少数本地食物为近似值。\n"
        "- **AI 估算**：描述和照片只在你点“AI 估算”时发给 AI 服务，结果是估算，可以修改。\n"
        "- **你的数据**：其他用户看不到；可在“数据备份与恢复”里随时下载。\n"
        "- **健康提示**：本 App 提供一般饮食建议，不能代替医生或营养师；有疾病、怀孕或特殊情况请遵医嘱。",
        "- **Datos nutricionales**: USDA FoodData Central / SR28 (dominio público); algunos alimentos locales son aproximados.\n"
        "- **IA**: la descripción y las fotos se envían solo cuando pulsas «Estimar con IA»; el resultado es una estimación editable.\n"
        "- **Tus datos**: ningún otro usuario los ve; puedes descargarlos en «Copia de seguridad».\n"
        "- **Salud**: son recomendaciones generales y no reemplazan a un médico o nutricionista."))
    import legal
    st.divider()
    legal.show(tr)


def s_admin(ctx):
    if ctx["me"].get("role") != "admin":
        return
    tr = ctx["tr"]
    back(tr, tr("管理后台", "Administración"))
    import mobile_trial
    if mobile_trial.panel(st, tr):
        return
    import run_cost
    run_cost.panel(ctx,st)
    ctx["admin_panel"]()


def s_agent(ctx):
    import agent_inbox
    tr = ctx["tr"]
    back(tr, tr("Agent 的记录", "Registros del Agente"))
    st.caption(tr("Agent 拿不准的记录先放在这里，你确认后才计入。它不能替你确认。", "Lo que el Agente no tiene claro espera acá hasta que confirmes. No puede confirmar por vos."))
    agent_inbox.cards(ctx)
    agent_inbox.history(ctx)


def s_leave(ctx):
    import leave
    back(ctx["tr"], ctx["tr"]("注销账号", "Eliminar cuenta"))
    leave.page(ctx)


def s_portions(ctx):
    import portion_memory
    tr=ctx["tr"]
    back(tr,tr("常用量与做法","Cantidades habituales y recetas"))
    portion_memory.manage(ctx,st)


SUBS = dict(portions=s_portions, leave=s_leave, agent=s_agent, profile=s_profile, kids=s_kids, backup=s_backup, lang=s_lang, about=s_about, admin=s_admin, prefs=s_prefs)
