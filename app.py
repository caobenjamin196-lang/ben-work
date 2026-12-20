import streamlit as st
import json
import datetime
from PIL import Image
import firebase_admin
from firebase_admin import credentials, firestore
# ================= 🚨 页面配置 =================
st.set_page_config(page_title="🍏 AI 减脂与营养监督", layout="wide", initial_sidebar_state="auto")
from core import local_day,month,legacy_days,summary,validate,ask,MEALS,FIELDS
# ================= 🎨 App 风格主题 =================
st.markdown("""
<style>
    :root { --brand:#10b981; --brand-d:#059669; --ink:#0f172a; --muted:#64748b; --line:#e2e8f0; --soft:#f1f5f9; }
    html, body, .stApp, button, input, textarea, select, [class*="st-"] {
        font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB",
                     "Microsoft YaHei", "Segoe UI", Roboto, "Noto Sans SC", "Helvetica Neue", Arial, sans-serif !important;
        -webkit-font-smoothing: antialiased;
    }
    .material-symbols-rounded, [data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
    .stApp { background: #f4f6f8; color: var(--ink); }
    header[data-testid="stHeader"], #MainMenu, footer { display: none !important; }
    .block-container { max-width: 560px !important; padding: 0.8rem 0.9rem 4rem !important; }
    p, li, label, .stMarkdown, .stCaption { font-weight: 400; line-height: 1.55; }
    h1 { font-size: 1.5rem !important; font-weight: 700 !important; letter-spacing: 0 !important; }
    h2, h3 { font-size: 1.08rem !important; font-weight: 650 !important; letter-spacing: 0 !important; margin: 0.2rem 0 0.4rem !important; }
    strong { font-weight: 650; color: inherit; }
    [data-testid="stCaptionContainer"], .stCaption { color: var(--muted) !important; font-size: 0.82rem !important; }

    /* 卡片 */
    [class*="st-key-card"] {
        padding: 1rem 1rem 0.6rem !important;
        background: rgba(255,255,255,0.96); border: none !important; border-radius: 22px !important;
        box-shadow: 0 4px 20px rgba(15,23,42,0.06);
    }
    details[data-testid="stExpander"] {
        background: #fff; border: none !important; border-radius: 18px !important;
        box-shadow: 0 2px 12px rgba(15,23,42,0.05); overflow: hidden;
    }
    details[data-testid="stExpander"] summary { font-weight: 600; padding: 0.85rem 1rem !important; }
    details[data-testid="stExpander"] summary p { font-weight: 600; }
    [data-testid="stForm"] { border: none !important; background: var(--soft); border-radius: 16px; padding: 0.9rem !important; }

    /* 输入框 */
    [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {
        background: #fff !important; border-radius: 12px !important; border-color: var(--line) !important;
    }
    [data-testid="stFileUploaderDropzone"] { background: var(--soft) !important; border: 1.5px dashed #cbd5e1 !important; border-radius: 16px !important; }

    /* 按钮：胶囊形 */
    .stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {
        border-radius: 999px !important; font-weight: 600 !important; padding: 0.5rem 1.1rem !important;
        border: 1px solid var(--line) !important; background: #fff !important; color: var(--ink) !important;
        box-shadow: none !important; transition: transform .12s ease, background .12s ease !important;
    }
    .stButton > button:active, .stFormSubmitButton > button:active { transform: scale(0.97); }
    .stButton > button[data-testid="stBaseButton-primary"],
    .stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"],
    .stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"] {
        background: var(--brand) !important; border-color: var(--brand) !important; color: #fff !important;
    }
    .stButton > button[data-testid="stBaseButton-primary"] p,
    .stFormSubmitButton > button p { color: #fff !important; }
    .stButton > button:disabled, .stFormSubmitButton > button:disabled {
        opacity: 0.45 !important; filter: grayscale(1) !important; cursor: not-allowed !important;
    }

    /* 分段选择（餐次） */
    [data-testid="stButtonGroup"] button { border-radius: 999px !important; font-weight: 600 !important; }

    /* 顶部栏：手机上也保持一行 */
    [data-testid="stHorizontalBlock"]:has(.appbar) { flex-wrap: nowrap !important; align-items: center !important; gap: .5rem !important; }
    [data-testid="stHorizontalBlock"]:has(.appbar) > [data-testid="stColumn"] { min-width: 0 !important; width: auto !important; flex: 1 1 auto !important; }
    [data-testid="stHorizontalBlock"]:has(.appbar) > [data-testid="stColumn"]:last-child { flex: 0 0 64px !important; }
    .appbar { display:flex; align-items:center; gap:.7rem; padding:.2rem .1rem .2rem; }
    .appbar .logo { width:42px; height:42px; border-radius:14px; background:linear-gradient(135deg,#34d399,#059669);
                    display:flex; align-items:center; justify-content:center; font-size:22px; box-shadow:0 4px 12px rgba(16,185,129,.35); }
    .appbar .t { font-size:1.15rem; font-weight:700; color:var(--ink); line-height:1.2; }
    .appbar .s { font-size:.78rem; color:var(--muted); }

    .info-box { background:#f0f9ff; color:#0369a1; padding:14px 16px; border-radius:16px; }
    .period-box { background:#fff1f2; color:#be185d; padding:14px 16px; border-radius:16px; }
</style>
""", unsafe_allow_html=True)
import io
from streamlit.errors import StreamlitSecretNotFoundError
try:
    ready = "FIREBASE_WEB_API_KEY" in st.secrets and ("firebase" in st.secrets or "FIREBASE_JSON" in st.secrets)
except (StreamlitSecretNotFoundError, FileNotFoundError):
    ready = False
if not ready:
    from preview import demo
    demo()
    from probe import run
    try: run()
    except StreamlitSecretNotFoundError: pass
    st.stop()
# ================= ☁️ 云端数据库 (Firebase Firestore) =================
if not firebase_admin._apps:
    from probe import firebase_config, normalized
    firebase_admin.initialize_app(credentials.Certificate(firebase_config(normalized(st.secrets))))
db = firestore.client()
# ================= 🔐 邮箱账号登录 =================
from login import gate, sign_out, tr, language_picker
OPT = {"男":"Hombre","女":"Mujer","减脂":"Bajar grasa","营养监测/维持健康":"Mantener / control","增肌":"Ganar músculo",
       "几乎不运动":"Sedentario","轻度活动":"Actividad ligera","中度活动":"Actividad moderada",
       "早餐":"Desayuno","午餐":"Almuerzo","晚餐":"Cena","加餐":"Colación","运动":"Ejercicio"}
me = gate(db, st.secrets)
uid = me["uid"]
selected_user = me["email"].split("@")[0]
bar_l, bar_r = st.columns([5, 1.3], vertical_alignment="center")
bar_l.html(f'''<div class="appbar"><div class="logo">🍏</div><div><div class="t">{tr("饮食日记","Diario de comidas")}</div>
<div class="s">{me["email"]}</div></div></div>''')
with bar_r.popover("⚙️", use_container_width=True):
    language_picker(compact=True)
    if st.button(tr("退出登录","Cerrar sesión"), use_container_width=True):
        sign_out(db)
# 管理员在软件里添加的受邀邮箱
access_doc = db.collection("config").document("access")
invited = set((access_doc.get().to_dict() or {}).get("emails", []))
if me["role"] is None and me["email"] in invited:
    me["role"] = "user"
if me["role"] is None:
    st.info(tr("账号已验证，等待管理员开通。请把你的注册邮箱告诉管理员。",
               "Cuenta verificada. Falta que un administrador la habilite; envíale tu correo."))
    st.code(me["email"])
    st.stop()
if st.session_state.get("owner")!=uid:
    for k in [k for k in st.session_state if k not in ("account","lang","lang_picker","set_cookie")]:
        del st.session_state[k]
    st.session_state.owner=uid
# ================= 动态背景（静态文件，浏览器缓存，不再每次重传） =================
BACKGROUNDS = ["dog_4.jpg", "dog_5.jpg", "dog_5.webp", "dog_6.webp", "dog_8.webp", "dog_9.webp", "dog_10.webp"]
def inject_dynamic_bg(weekday_index):
    name = BACKGROUNDS[weekday_index % 7]
    st.markdown(f'''
    <style>
        .dynamic-bg {{
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background-image: url("app/static/{name}");
            background-size: cover; background-position: center; background-repeat: no-repeat;
            opacity: 0.22; z-index: -2;
        }}
        .bg-vignette {{
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background: radial-gradient(circle, rgba(244,246,248,0) 30%, rgba(244,246,248,0.9) 100%);
            z-index: -1; pointer-events: none;
        }}
    </style>
    <div class="dynamic-bg"></div>
    <div class="bg-vignette"></div>
    ''', unsafe_allow_html=True)




# ================= 核心计算公式 =================
def calculate_metrics(gender, weight, height, age, activity, goal):
    bmr = int(10*weight + 6.25*height - 5*age + (5 if gender=="男" else -161))
    activity_multiplier = {"几乎不运动": 1.2, "轻度活动": 1.375, "中度活动": 1.55}.get(activity, 1.2)
    tdee = int(bmr * activity_multiplier)
    
    target = tdee
    if goal == "减脂": target -= 400
    elif goal == "增肌": target += 300
    
    if goal == "减脂":
        protein = int(weight * 1.8)
        fat = int(weight * 0.8)
    elif goal == "增肌":
        protein = int(weight * 2.0)
        fat = int(weight * 1.0)
    else: 
        protein = int(weight * 1.2)
        fat = int(weight * 1.0)
    
    carbs = int((target - (protein * 4) - (fat * 9)) / 4)
    if carbs < 0: carbs = 0
    
    return bmr, tdee, target, {"protein": protein, "carbs": carbs, "fat": fat}

root=db.collection("nutrition_v2").document(uid)
entries=root.collection("entries")
weights=root.collection("weights")
profile=root.get().to_dict()
import legacy as old
@st.cache_resource
def legacy_db():
    return old.client(st.secrets)
legacy=old.bindings(db, st.secrets).get(me["email"])
def run_import(create_profile):
    src=legacy_db()
    prof, rows_old = old.load(src, legacy)
    if prof is None and create_profile:
        st.warning(tr("没有找到旧档案。","No se encontró el perfil anterior.")); return
    n=old.copy_entries(db, entries, rows_old)
    if create_profile:
        root.create(dict(prof, legacy_imported=legacy))
    else:
        root.update({"legacy_imported": legacy})
    st.session_state.imported_msg=n
    st.rerun()
if profile is None:
    if legacy:
        st.info(tr(f"管理员已为你关联旧档案「{legacy}」。导入会复制旧档案和全部历史饮食记录，旧数据保持不变。",
                   f"Un administrador vinculó tu perfil anterior «{legacy}». Al importarlo se copian el perfil y todo el historial; los datos originales no cambian."))
        if st.button(tr("导入我的旧档案","Importar mi perfil anterior"), type="primary"):
            run_import(True)
        st.caption(tr("也可以不导入，直接在下面新建档案。","También puedes crear un perfil nuevo abajo sin importar."))
    else:
        st.info(tr("欢迎！请填写下面的基本信息，生成你的专属方案。","¡Bienvenido! Completa tus datos abajo para crear tu plan."))
    if True:
        with st.form("new_user_form"):
            new_name = selected_user
            users = {}
            gender = st.selectbox(tr("性别","Sexo"), ["男", "女"], format_func=lambda v: tr(v, OPT[v]))
            timezone = st.selectbox(tr("所在时区","Zona horaria"), ["Asia/Shanghai", "America/Montevideo", "America/New_York", "Europe/London"])
            goal = st.selectbox(tr("主要目标","Objetivo"), ["减脂", "营养监测/维持健康", "增肌"], format_func=lambda v: tr(v, OPT[v]))
            height = st.number_input(tr("身高 (cm)","Altura (cm)"), 100, 250, 170)
            age = st.number_input(tr("年龄","Edad"), 18, 100, 25)
            weight = st.number_input(tr("体重 (kg)","Peso (kg)"), 30.0, 200.0, 65.0, step=0.1)
            activity = st.selectbox(tr("日常活动量","Actividad diaria"), ["几乎不运动", "轻度活动", "中度活动"], format_func=lambda v: tr(v, OPT[v]))
            
            if st.form_submit_button(tr("💾 生成专属方案","💾 Crear mi plan")) and new_name:
                bmr, tdee, target, macros = calculate_metrics(gender, weight, height, age, activity, goal)
                users[new_name] = {
                    "gender": gender, "age": age, "height": height, "weight": weight, "activity": activity, 
                    "goal": goal, "bmr": bmr, "tdee": tdee, "target": target, "macros": macros,
                    "timezone": timezone,
                    "period": {"is_active": False, "last_start": None, "last_end": None, "cycle_length": 28}
                }
                root.create(users[new_name])
                st.rerun()
    st.stop()
u_data=profile
users={selected_user:profile}
USERS_COLLECTION="users"
def save_user_data(name,data,collection):
    root.update({"period":data["period"]})
if "imported_msg" in st.session_state:
    n_imp=st.session_state.pop("imported_msg")
    st.success(tr(f"✅ 已导入旧档案的 {n_imp} 条历史记录。", f"✅ Se importaron {n_imp} registros del perfil anterior."))
if legacy and profile.get("legacy_imported")!=legacy:
    with st.container(border=True, key="card_legacy"):
        st.markdown(tr(f"**发现你的旧档案「{legacy}」**", f"**Encontramos tu perfil anterior «{legacy}»**"))
        st.caption(tr("导入会把旧版的全部历史饮食和运动记录复制到这里，你现在的资料和新记录不变，旧数据也保持不变。可重复导入，不会重复记账。",
                      "Se copiará todo el historial de comidas y ejercicio. Tu perfil actual y los registros nuevos no cambian; los datos originales tampoco. Repetir la importación no duplica registros."))
        if st.button(tr("导入历史记录","Importar historial"), type="primary", key="import_existing"):
            run_import(False)
zones=["Asia/Shanghai","America/Montevideo","America/New_York","Europe/London"]
zone=profile.get("timezone",zones[0])
if zone not in zones: zones.append(zone)
today_date=local_day(zone)
today_str=today_date.isoformat()
current_weekday=today_date.weekday()
u_goal = u_data.get("goal", "减脂")
u_bmr = u_data.get("bmr", int(10*u_data['weight'] + 6.25*u_data['height'] - 5*u_data['age'] + (5 if u_data['gender']=="男" else -161)))
with st.expander(tr("📋 我的方案与体重","📋 Mi plan y peso")):
    st.info(f"🦸 **{selected_user}** | 🎯 {tr(u_goal, OPT.get(u_goal, u_goal))}\n\n"
            f"📏 {u_data['height']}cm | ⚖️ {u_data['weight']}kg\n\n"
            f"🫀 {tr('基础代谢','Metabolismo basal')} (BMR): {u_bmr} kcal\n"
            f"🔥 {tr('维持热量','Gasto diario')} (TDEE): {u_data.get('tdee', 0)} kcal\n"
            f"🍽️ {tr('今日限额','Meta de hoy')}: **{u_data.get('target', 0)}** kcal")
    with st.form("weight"):
        kg=st.number_input(tr("今日体重 kg","Peso de hoy (kg)"),30.,300.,float(profile["weight"]),step=.1)
        if st.form_submit_button(tr("保存体重并重算","Guardar peso y recalcular")):
            b,t,g,m=calculate_metrics(profile["gender"],kg,profile["height"],profile["age"],profile["activity"],u_goal)
            batch=db.batch()
            batch.update(root,dict(weight=kg,bmr=b,tdee=t,target=g,macros=m))
            batch.set(weights.document(today_str),dict(kg=kg))
            batch.commit()
            st.rerun()
    points={d.id:d.to_dict()["kg"] for d in weights.stream()}
    if points:
        dates=sorted(points)
        st.line_chart({"date":dates,"kg":[points[d] for d in dates]},x="date",y="kg")
with st.expander(tr("⚙️ 修改资料","⚙️ Editar perfil")):
    with st.form("profile_edit"):
        def pick(label, options, current):
            return st.selectbox(label, options, index=options.index(current) if current in options else 0, format_func=lambda v: tr(v, OPT.get(v, v)))
        e_gender = pick(tr("性别","Sexo"), ["男","女"], profile.get("gender"))
        e_goal = pick(tr("主要目标","Objetivo"), ["减脂","营养监测/维持健康","增肌"], profile.get("goal"))
        e_activity = pick(tr("日常活动量","Actividad diaria"), ["几乎不运动","轻度活动","中度活动"], profile.get("activity"))
        e_height = st.number_input(tr("身高 (cm)","Altura (cm)"), 100, 250, int(profile.get("height",170)))
        e_age = st.number_input(tr("年龄","Edad"), 18, 100, int(profile.get("age",25)))
        e_zone = st.selectbox(tr("记账时区","Zona horaria del diario"), zones, index=zones.index(zone))
        if st.form_submit_button(tr("保存资料并重算预算","Guardar y recalcular")):
            b,t,g,m=calculate_metrics(e_gender,profile["weight"],e_height,e_age,e_activity,e_goal)
            root.update(dict(gender=e_gender,goal=e_goal,activity=e_activity,height=e_height,age=e_age,timezone=e_zone,bmr=b,tdee=t,target=g,macros=m))
            st.rerun()
if me["role"]=="admin":
    with st.expander(tr("🛠 管理员 · 受邀邮箱","🛠 Administración · correos invitados")):
        from auth import clean_email, AuthError
        fixed = sorted({e.lower() for e in st.secrets.get("ALLOWED_EMAILS", [])} | {e.lower() for e in st.secrets.get("ADMIN_EMAILS", [])})
        st.caption(tr("Secrets 里设置的邮箱（只读）：","Correos definidos en Secrets (solo lectura): ")+(", ".join(fixed) or "—"))
        for e in sorted(invited):
            c1_, c2_ = st.columns([4,1])
            c1_.write(e)
            if c2_.button(tr("移除","Quitar"), key="rm_"+e):
                access_doc.set({"emails": sorted(invited - {e})})
                st.rerun()
        with st.form("invite", clear_on_submit=True):
            new_email = st.text_input(tr("新增受邀邮箱","Invitar correo"))
            if st.form_submit_button(tr("添加","Añadir")):
                try:
                    access_doc.set({"emails": sorted(invited | {clean_email(new_email)})})
                    st.rerun()
                except AuthError:
                    st.warning(tr("邮箱格式不正确。","El correo no es válido."))
        st.markdown(tr("**旧档案关联**","**Vincular perfiles anteriores**"))
        st.caption(tr("把旧版（salud app）里的档案关联到登录邮箱，对方登录后可一键导入。只读取，不改动旧数据。",
                      "Vincula un perfil de la versión anterior a un correo; al entrar podrá importarlo. Solo lectura."))
        try:
            names=old.profiles(legacy_db())
        except Exception:
            names=[]
            st.warning(tr("暂时读不到旧数据库：请确认已在 salud app 项目授予只读权限，几分钟后再试。",
                          "No se puede leer la base anterior: confirma el permiso de solo lectura en salud app y prueba en unos minutos."))
        current=old.bindings(db, st.secrets)
        for e,n in sorted(current.items()):
            b1,b2=st.columns([4,1])
            b1.write(f"{e} → {n}")
            if b2.button(tr("解除","Quitar"), key="unbind_"+e):
                old.save_binding(db, e, None); st.rerun()
        if names:
            with st.form("bind", clear_on_submit=True):
                bname=st.selectbox(tr("旧档案","Perfil anterior"), names)
                bemail=st.text_input(tr("对应的登录邮箱","Correo de acceso"))
                if st.form_submit_button(tr("关联","Vincular")):
                    try:
                        em=clean_email(bemail)
                        old.save_binding(db, em, bname)
                        if em not in invited and em not in fixed:
                            access_doc.set({"emails": sorted(invited | {em})})
                        st.rerun()
                    except AuthError:
                        st.warning(tr("邮箱格式不正确。","El correo no es válido."))
if profile:
    inject_dynamic_bg(current_weekday)
    # ================= 🌸 智能生理期追踪闭环 (全新升级天数追踪) =================
    is_period = False
    if u_data.get('gender') == '女':
        # 安全获取并初始化 period 字段，确保不会因历史遗留问题丢失
        needs_save = False
        if 'period' not in u_data:
            u_data['period'] = {"is_active": False, "last_start": None, "last_end": None, "cycle_length": 28}
            needs_save = True
        
        p_data = u_data['period']
        
        st.markdown(tr("### 🌸 生理期智能追踪","### 🌸 Seguimiento del ciclo"))
        
        if p_data.get('is_active'):
            # 精确计算今天是生理期的第几天
            days_in = 1
            if p_data.get('last_start'):
                try:
                    start_dt = datetime.datetime.strptime(p_data['last_start'], "%Y-%m-%d").date()
                    days_in = (today_date - start_dt).days + 1
                except:
                    pass
            
            # 前7天每日强提醒确认，超过7天增加警示
            if days_in <= 7:
                st.error(tr(f"🩸 **您当前正处于生理期（第 {days_in} 天）。** 可在下方自行调整预算。",f"🩸 **Estás en el día {days_in} del período.** Puedes ajustar la meta abajo."))
                st.info(tr("🌸 **每日确认**：今天大姨妈走了吗？如果已经彻底干净，请点击下方按钮恢复正常追踪。","🌸 **Confirmación diaria**: ¿ya terminó el período? Si es así, pulsa el botón de abajo."))
            else:
                st.error(tr(f"🩸 **您当前正处于生理期（第 {days_in} 天）。**",f"🩸 **Estás en el día {days_in} del período.**"))
                st.warning(tr("🌸 您的生理期记录已经超过 7 天啦！如果大姨妈已经彻底离开，请千万记得点击下方按钮结束本次记录哦！","🌸 El registro ya supera los 7 días. Si el período terminó, ciérralo con el botón de abajo."))
                
            if st.button(tr("✅ 确认大姨妈已彻底结束","✅ El período terminó"), key=f"p_end_{selected_user}_{today_str}"):
                p_data['is_active'] = False
                p_data['last_end'] = today_str
                users[selected_user]['period'] = p_data
                save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                st.success(tr("已记录，系统恢复正常追踪模式！","Guardado. Vuelve el seguimiento normal."))
                st.rerun()
            is_period = True
        else:
            if p_data.get('last_start'):
                last_start_dt = datetime.datetime.strptime(p_data['last_start'], "%Y-%m-%d").date()
                next_start_dt = last_start_dt + datetime.timedelta(days=p_data['cycle_length'])
                days_left = (next_start_dt - today_date).days
                
                if days_left > 3:
                    st.info(tr(f"⏳ 距离下一次生理期预计还有 **{days_left}** 天。",f"⏳ Faltan unos **{days_left}** días para el próximo período."))
                elif 0 < days_left <= 3:
                    st.warning(tr(f"⚠️ **倒计时提醒**：距离下次生理期仅剩 **{days_left}** 天！预测仅供参考。",f"⚠️ Faltan solo **{days_left}** días para el próximo período (estimación)."))
                else:
                    st.error(tr(f"🚨 **到期确认**：预计生理期已经到了 (已延迟 {abs(days_left)} 天)。您的姨妈来了吗？",f"🚨 El período estimado ya llegó ({abs(days_left)} días de atraso). ¿Comenzó?"))
                
                if st.button(tr("🩸 是的，大姨妈今天来了","🩸 Sí, comenzó hoy"), key=f"p_start_{selected_user}_{today_str}"):
                    p_data['is_active'] = True
                    p_data['last_start'] = today_str
                    users[selected_user]['period'] = p_data
                    save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                    st.rerun()
            else:
                st.info(tr("首次使用，当您大姨妈来临之际请在此标记，系统将自动开启下月的循环提醒。","Primera vez: marca aquí cuando comience el período y se activarán los recordatorios."))
                if st.button(tr("🩸 标记今天生理期开始","🩸 Marcar inicio hoy"), key=f"p_first_{selected_user}_{today_str}"):
                    p_data['is_active'] = True
                    p_data['last_start'] = today_str
                    users[selected_user]['period'] = p_data
                    save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                    st.rerun()
            is_period = False
            
        # 如果是老用户强行补齐字段，顺手保存一下防丢失
        if needs_save:
            save_user_data(selected_user, users[selected_user], USERS_COLLECTION)

    target=profile["target"]
    chosen=st.date_input(tr("记账日期（可补录）","Fecha (puedes completar días anteriores)"),today_date,max_value=today_date,key="day"+zone+today_str)
    if chosen==today_date and is_period:
        bonus_saved = profile.get("bonus_day")==today_str
        bonus = st.checkbox(tr("今日预算增加 150 kcal","Sumar 150 kcal a la meta de hoy"), value=bonus_saved, key="bonus"+today_str)
        if bonus != bonus_saved:
            root.update({"bonus_day": today_str if bonus else None})
        if bonus: target+=150
    day=chosen.isoformat()
    lo,hi=month(chosen)
    rows={d.id:d.to_dict() for d in entries.where("date",">=",lo).where("date","<=",hi).stream()}
    removed={k:r for k,r in rows.items() if r.get("removed") and r["date"]==day}
    rows={k:r for k,r in rows.items() if not r.get("removed")}
    today={k:r for k,r in rows.items() if r["date"]==day}
    totals=summary(rows.values(),lo,hi)
    consumed,p_sum,c_sum,f_sum=[totals.get(day,{}).get(f,0) for f in FIELDS]
    burned=sum(r.get("burned",0) for r in today.values())
    remaining=target-consumed
    target_macros = u_data.get('macros', {"protein": 80, "carbs": 150, "fat": 40})
    over = remaining < 0
    pct = min(max(consumed / target, 0), 1) if target > 0 else 0
    ring = "#ef4444" if over else "#10b981"
    def bar(label, val, goal, color):
        w = min(val / goal * 100, 100) if goal else 0
        return (f'<div class="mrow"><div class="mlab"><span>{label}</span><span class="mv">{val:.0f} / {goal} g</span></div>'
                f'<div class="mbar"><i style="width:{w:.0f}%;background:{color}"></i></div></div>')
    st.html(f'''<style>
      .dash {{ background:#fff; border-radius:22px; padding:18px 18px 14px; box-shadow:0 4px 20px rgba(15,23,42,.06); font-variant-numeric: tabular-nums; }}
      .dash .top {{ display:flex; align-items:center; gap:18px; }}
      .dash .ringwrap {{ position:relative; width:128px; height:128px; flex:none; }}
      .dash .ring {{ width:128px; height:128px; border-radius:50%;
                     background: conic-gradient({ring} {pct*360:.1f}deg, #eef2f6 0deg); }}
      .dash .ring::after {{ content:""; position:absolute; inset:12px; border-radius:50%; background:#fff; }}
      .dash .rt {{ position:absolute; inset:0; z-index:1; display:flex; flex-direction:column; align-items:center; justify-content:center; }}
      .dash .rt b {{ font-size:1.7rem; font-weight:700; color:#0f172a; line-height:1.1; }}
      .dash .rt small {{ font-size:.72rem; color:#64748b; }}
      .dash .stats {{ display:grid; grid-template-columns:1fr; gap:8px; flex:1; }}
      .dash .stats div {{ display:flex; justify-content:space-between; align-items:baseline; font-size:.85rem; color:#64748b; }}
      .dash .stats b {{ font-size:1.05rem; color:#0f172a; font-weight:650; }}
      .dash .macros {{ margin-top:14px; display:grid; gap:10px; }}
      .dash .mlab {{ display:flex; justify-content:space-between; font-size:.8rem; color:#334155; margin-bottom:4px; }}
      .dash .mv {{ color:#64748b; }}
      .dash .mbar {{ height:7px; background:#eef2f6; border-radius:99px; overflow:hidden; }}
      .dash .mbar i {{ display:block; height:100%; border-radius:99px; }}
      .dash .note {{ margin-top:12px; font-size:.72rem; color:#94a3b8; }}
    </style>
    <div class="dash">
      <div class="top">
        <div class="ringwrap">
          <div class="ring"></div>
          <div class="rt"><b>{abs(remaining):.0f}</b><small>{tr("还能吃","disponibles") if not over else tr("已超出","excedido")} kcal</small></div>
        </div>
        <div class="stats">
          <div><span>🎯 {tr("预算","Meta")}</span><b>{target:.0f}</b></div>
          <div><span>🍽️ {tr("已摄入","Consumido")}</span><b>{consumed:.0f}</b></div>
          <div><span>🏃 {tr("运动","Ejercicio")}</span><b>{burned:.0f}</b></div>
        </div>
      </div>
      <div class="macros">
        {bar("🍗 " + tr("蛋白质","Proteína"), p_sum, target_macros["protein"], "#f59e0b")}
        {bar("🍚 " + tr("碳水","Carbohidratos"), c_sum, target_macros["carbs"], "#3b82f6")}
        {bar("🥑 " + tr("脂肪","Grasas"), f_sum, target_macros["fat"], "#8b5cf6")}
      </div>
      <div class="note">{tr(u_goal, OPT.get(u_goal, u_goal))} · {tr("运动单列，不自动增加预算","El ejercicio se muestra aparte y no suma a la meta")}</div>
    </div>''')

def compress(upload):
    from PIL import ImageOps
    if upload.size>10*1024**2: raise ValueError
    with Image.open(upload) as im:
        if im.width*im.height>25000000: raise ValueError
        im.thumbnail((1440,1440))
        image=ImageOps.exif_transpose(im).convert("RGB")
        buf=io.BytesIO()
        image.save(buf,"JPEG",quality=85)
        return buf.getvalue()

from probe import config, normalized
cfg=st.secrets.get("ai",{})
ai_settings=normalized(st.secrets)
if ai_settings.get("DEEPSEEK_API_KEY"):
    cfg=config(ai_settings["DEEPSEEK_API_KEY"])
AI_LIMIT=int(st.secrets.get("AI_DAILY_LIMIT",30))
usage_doc=root.collection("usage").document(today_str)
def ai_left():
    return max(AI_LIMIT-(usage_doc.get().to_dict() or {}).get("ai",0),0)
def ai_spend():
    usage_doc.set({"ai": AI_LIMIT-ai_left()+1})
left=ai_left()
with st.container(border=True, key="card_log"):
    st.subheader(tr("记一笔","Nuevo registro"))
    kinds={k:tr(v,OPT[v]) for k,v in {**MEALS,"exercise":"运动"}.items()}
    kind=st.segmented_control(tr("类型","Tipo"),list(kinds),format_func=kinds.get,default="breakfast",key="kind",label_visibility="collapsed") or "breakfast"
    ex=kind=="exercise"
    scope=day+kind
    info=st.text_input(tr("描述（支持中文或西语）","Descripción (español o chino)"),key="desc"+scope,max_chars=400)
    photos=[] if ex else st.file_uploader(tr("最多三张，每张不超过 10 MB","Hasta 3 fotos, máx. 10 MB cada una"),type=["jpg","jpeg","png","webp"],accept_multiple_files=True,key="photo"+scope)
    channel="vision" if photos else "text"
    vendor=cfg.get(channel,{}).get("provider",tr("未配置","sin configurar"))
    st.caption(tr(f"估算将发送描述及所选照片给 {vendor}。可跳过 AI 直接手填。",f"La estimación envía la descripción y las fotos a {vendor}. También puedes completar a mano.")
               +tr(f" 今日 AI 剩余 {left}/{AI_LIMIT} 次。",f" IA disponible hoy: {left}/{AI_LIMIT}."))
    if st.button(tr("✨ AI 估算","✨ Estimar con IA"),type="primary",disabled=not cfg.get(channel) or left<=0):
        try:
            if not (info.strip() or photos) or len(photos)>3: raise ValueError
            ai_spend()
            fmt="food（运动名称）, burned（消耗千卡）" if ex else "food（菜名、份量）, calories（千卡）, protein, carbs, fat（克）"
            body=f"用户体重 {profile['weight']} kg，{'男' if profile.get('gender')=='男' else '女'}，按此体重估算运动消耗。" if ex else ""
            prompt="辨认中国或乌拉圭常见食物或运动。只返回 JSON 对象，字段："+fmt+"，food 用"+tr("中文","西班牙语")+"，其余为数字。无法判断返回 {}。"+body+"用户描述："+info
            raw=ask(cfg,prompt,[compress(p) for p in photos])
            result=validate(json.loads(raw.removeprefix("```json").removesuffix("```").strip()),ex)
            st.session_state.draft=(scope,result)
            st.session_state.version=st.session_state.get("version",0)+1
            st.rerun()
        except Exception:
            st.session_state.pop("draft",None)
            st.session_state.version=st.session_state.get("version",0)+1
            st.warning(tr("未能估算，请检查输入或手填。已有流水未变。","No se pudo estimar. Revisa la entrada o completa a mano; tus registros no cambiaron."))
    def editor(key,r,kind,doc=None):
        exercise=kind=="exercise"
        with st.form(key):
            values={"food":st.text_input(tr("项目及份量","Alimento y porción"),value=r.get("food",""),max_chars=400,key=key+"food")}
            labels={"burned":tr("消耗 kcal","Gasto kcal")} if exercise else dict(zip(FIELDS,[tr("热量 kcal","Energía kcal"),tr("蛋白质 g","Proteína g"),tr("碳水 g","Carbohidratos g"),tr("脂肪 g","Grasas g")]))
            for f,label in labels.items():
                values[f]=st.number_input(label,0.,50000.,float(r.get(f,0)),key=key+f)
            save=st.form_submit_button(tr("保存修改","Guardar cambios") if doc else tr("确认新增","Añadir"))
            if save:
                try: item=validate(values,exercise)
                except (KeyError,ValueError):
                    st.warning(tr("请填写内容和有效的热量数值。","Completa la descripción y un valor de energía válido."))
                    return
                if doc:
                    entries.document(doc).update(item)
                else:
                    entries.document().create(dict(item,date=day,kind=kind,created=datetime.datetime.now(datetime.timezone.utc).isoformat()))
                    st.session_state.pop("draft",None)
                    st.session_state.version=st.session_state.get("version",0)+1
                st.rerun()
    recent={}
    for r in sorted(rows.values(), key=lambda r:(r["date"], r.get("created","")), reverse=True):
        if (r["kind"]=="exercise")==ex and len(recent)<10:
            recent.setdefault(r["food"], r)
    if recent:
        with st.expander(tr("⚡ 从最近记录一键添加","⚡ Repetir un registro reciente")):
            pick_food=st.selectbox(tr("最近记录","Recientes"),list(recent),key="recent"+scope,
                                   format_func=lambda f:f'{f} · {recent[f].get("calories",recent[f].get("burned",0)):.0f} kcal')
            if st.button(tr("加到本次记录","Añadir a este registro"),key="addrecent"+scope):
                src=recent[pick_food]
                keep={k:src[k] for k in (("food","burned") if ex else ("food",)+FIELDS) if k in src}
                entries.document().create(dict(keep,date=day,kind=kind,created=datetime.datetime.now(datetime.timezone.utc).isoformat()))
                st.rerun()
    draft_key,draft=st.session_state.get("draft",("",{}))
    editor("new"+scope+str(st.session_state.get("version",0)),draft if draft_key==scope else {"food":info},kind)
with st.container(border=True, key="card_today"):
    st.subheader(tr("当日流水","Registros del día"))
    for doc,r in today.items():
        with st.expander(f'{kinds[r["kind"]]} · {r["food"]} · {r.get("calories",r.get("burned",0)):.0f} kcal'):
            editor("edit"+doc,r,r["kind"],doc)
            if st.checkbox(tr("确认移除这笔记录","Confirmar eliminación"),key="check"+doc) and st.button(tr("移至回收站","Mover a la papelera"),key="remove"+doc):
                entries.document(doc).update({"removed":True})
                st.rerun()
    with st.expander(tr("当天回收站","Papelera del día")):
        for doc,r in removed.items():
            if st.button(tr("恢复 ","Restaurar ")+r["food"],key="restore"+doc):
                entries.document(doc).update({"removed":False})
                st.rerun()
with st.container(border=True, key="card_review"):
    st.subheader(tr("营养回顾","Resumen nutricional"))
    st.caption(tr("仅发送所选时段的每日营养合计给 ","Solo se envían los totales diarios del período a ")+cfg.get("text",{}).get("provider",tr("未配置","sin configurar"))+tr("。未记录不等于零摄入。",". Un día sin registros no significa cero consumo."))
    for title,data in [(tr("当日","Hoy"),{day:totals[day]} if day in totals else {}),(day[:7],totals)]:
        if st.button(title+tr(" AI 回顾"," · resumen IA"),disabled=not data or not cfg.get("text") or left<=0):
            try:
                ai_spend()
                report=ask(cfg,"仅按已记录的天数总结营养趋势，说明缺失和估算局限，不做诊断。请用"+tr("中文","西班牙语")+"回答。每日千卡及蛋白质、碳水、脂肪克数："+json.dumps(data))
                st.text(report)
            except Exception: st.warning(tr("回顾暂不可用，饮食记录不受影响。","El resumen no está disponible; tus registros no se ven afectados."))

