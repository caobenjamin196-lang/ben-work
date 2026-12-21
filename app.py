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
    .appbar .logo { width:44px; height:44px; border-radius:14px; flex:none; }
    .appbar .t { font-size:1.15rem; font-weight:700; color:var(--ink); line-height:1.2; }
    .appbar .s { font-size:.78rem; color:var(--muted); }

    @keyframes floaty { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-3px); } }
    @keyframes pop { 0% { transform: scale(.6); opacity: 0; } 70% { transform: scale(1.08); opacity: 1; } 100% { transform: scale(1); } }
    @keyframes wag { 0%,100% { transform: rotate(-7deg); } 50% { transform: rotate(7deg); } }
    @keyframes fill { from { opacity: .2; } to { opacity: 1; } }
    .appbar .logo { animation: floaty 3.2s ease-in-out infinite; }
    .kindrow img { animation: pop .45s ease-out; }
    .dash .pet { animation: wag 1.8s ease-in-out infinite; transform-origin: 50% 90%; }
    .dash .ring { animation: fill .6s ease-out; }
    @media (prefers-reduced-motion: reduce) { .appbar .logo, .kindrow img, .dash .pet, .dash .ring { animation: none !important; } }
    .block-container { padding-bottom: 11rem !important; }
    .st-key-bottomnav { position: fixed !important; left: 12px; right: 12px; bottom: calc(68px + env(safe-area-inset-bottom)); z-index: 1000;
        width: auto !important; max-width: 560px; margin: 0 auto; background: rgba(255,255,255,.97); border: 1px solid #e2e8f0;
        border-radius: 22px; padding: 6px 8px !important; box-shadow: 0 8px 28px rgba(15,23,42,.14); }
    .st-key-bottomnav [data-testid="stElementContainer"], .st-key-bottomnav [data-testid="stButtonGroup"] { width: 100% !important; max-width: 560px; margin: 0 auto; }
    .st-key-bottomnav [role="radiogroup"] { display: flex !important; width: 100% !important; max-width: none !important; flex: 1 1 100% !important; gap: 6px; flex-wrap: nowrap !important; }
    .st-key-bottomnav [role="radiogroup"] button { flex: 1 1 0 !important; justify-content: center !important; border: none !important;
        border-radius: 14px !important; padding: .6rem .2rem !important; background: transparent !important; }
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"] { background: var(--tsoft) !important; }
    .pagehead { display:flex; align-items:center; gap:12px; margin:.2rem 0 .6rem; }
    .pagehead img { width:46px; height:46px; background:var(--tsoft); border-radius:14px; padding:6px; }
    .pagehead .pt { font-size:1.25rem; font-weight:700; color:var(--brand-d); }
    .pagehead .ps { font-size:.8rem; color:#64748b; }
    .portrait { background:#fff; border-radius:20px; padding:14px 16px; box-shadow:0 4px 20px rgba(15,23,42,.06); margin-bottom:.6rem; }
    .portrait .ph { font-weight:650; margin-bottom:8px; color:var(--brand-d); }
    .portrait .grid { display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:10px; }
    .portrait .grid div { background:var(--tsoft); border-radius:12px; padding:8px 10px; }
    .portrait small { display:block; font-size:.7rem; color:#64748b; }
    .portrait b { font-size:.95rem; color:#0f172a; }
    .exnote { margin-top:10px; font-size:.8rem; color:#475569; background:var(--tsoft); border-radius:12px; padding:8px 12px; }
    .portrait .focus { margin-top:10px; font-size:.82rem; color:#475569; }
    .portrait .focus span { display:inline-block; background:var(--tsoft); color:var(--brand-d); border-radius:999px; padding:2px 10px; margin:3px 4px 0 0; font-weight:600; }
    .dishphoto { width:100%; aspect-ratio:4/3; object-fit:cover; border-radius:16px; display:block; background:var(--tsoft); }
    .mealrow { display:flex; gap:12px; align-items:flex-start; }
    .mealrow img { width:42px; height:42px; background:var(--tsoft); border-radius:12px; padding:5px; flex:none; }
    .mealrow .mn { font-weight:650; color:#0f172a; }
    .mealrow .mv { font-size:.8rem; color:#64748b; margin:2px 0 4px; font-variant-numeric: tabular-nums; }
    .mealrow .mr { font-size:.8rem; color:var(--brand-d); line-height:1.5; }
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
from themes import THEMES, USER_THEMES, pick, segment, macro_balance, AUTO
import nutrition, loader, sys
ACT_LABEL={"几乎不运动":("久坐为主（办公室、在家，走动少）","Sedentaria (oficina o casa, poco movimiento)"),
           "轻度活动":("日常走动较多（常步行、站着工作）","Bastante movimiento diario (caminar, trabajo de pie)"),
           "中度活动":("体力活较多（整天走动、搬运）","Trabajo físico (todo el día en movimiento, cargar)")}
def act_note():
    st.caption(tr("ⓘ 只按日常生活和工作选，**不要把健身、跑步、球类等专门运动算进来**。专门运动请在「记一笔 → 运动」里单独记录，"
                  "会加回当天预算：减脂目标按消耗的 50% 计入，其他目标按 70% 计入（运动消耗的估算普遍偏高，减脂期身体还会自动少消耗一部分）。",
                  "ⓘ Elige solo según tu vida diaria y trabajo, **sin contar gimnasio, correr ni deportes**. El ejercicio se registra aparte en "
                  "«Registrar → Ejercicio» y se suma a tu meta del día: 50% si tu objetivo es bajar grasa, 70% en los demás casos "
                  "(las estimaciones de ejercicio suelen ser altas y el cuerpo compensa en parte)."))
def exercise_share(goal):
    return 0.5 if goal=="减脂" else 0.7
def _reload_data_modules():
    """Streamlit only reloads changed .py files; reload the data-backed modules when data/*.json changes."""
    import importlib, pathlib
    sig = tuple(sorted((p.name, p.stat().st_mtime_ns) for p in (pathlib.Path(__file__).parent / "data").glob("*.json")))
    if getattr(nutrition, "_DATA_SIG", None) != sig:
        if hasattr(nutrition, "_DATA_SIG"):
            importlib.reload(nutrition)
            for name in ("weekly", "dish_photos", "plan_page"):
                if name in sys.modules:
                    importlib.reload(sys.modules[name])
        nutrition._DATA_SIG = sig
_reload_data_modules()
from core import parse_json
header_box = st.container()
def dish_photos_cached(db):
    import dish_photos as P
    now=datetime.datetime.now().timestamp()
    c=st.session_state.get("_photos")
    if not c or now-c[0]>300:
        try: c=(now,P.sync(db))
        except Exception as e:
            print("photo sync failed", repr(e)[:200], file=sys.stderr); c=(now,{})
        st.session_state._photos=c
    return c[1]

def photo_admin(db):
    import dish_photos as P
    import nutrition as N_
    st.markdown(tr("**🖼 推荐菜品图片**","**🖼 Fotos de los platos**"))
    cfg=P.settings(st.secrets)
    urls=P.sync(db)
    N_.DISHES_BY={d["key"]:d for d in N_.DISHES}
    keys=[d["key"] for d in N_.DISHES]
    missing=[k for k in keys if k not in urls]
    st.caption(tr(f"已有 {len(keys)-len(missing)}/{len(keys)} 张。用通义万相生成（{cfg['model']}），每张约 0.14 元，新账号有免费额度。生成后保存在数据库，不会重复收费。",
                  f"Hay {len(keys)-len(missing)}/{len(keys)}. Se generan con Wan ({cfg['model']}); se guardan y no se vuelven a cobrar."))
    if not cfg["key"]:
        st.info(tr("还没有设置 DASHSCOPE_API_KEY：在 Streamlit Secrets 里加上后即可生成。","Falta DASHSCOPE_API_KEY en Secrets."))
    elif missing:
        b1_,b2_=st.columns(2)
        batch=None
        if b1_.button(tr(f"先试 {min(6,len(missing))} 张",f"Probar {min(6,len(missing))}"), key="gen_photos", use_container_width=True):
            batch=missing[:6]
        if b2_.button(tr(f"生成全部剩余 {len(missing)} 张",f"Generar las {len(missing)} restantes"), key="gen_all_photos", type="primary", use_container_width=True):
            batch=missing
        if batch:
            st.caption(tr("生成中请保持页面打开、不要锁屏；中途断了也没关系，已生成的会保存，再点一次从缺的继续。",
                          "Mantén la página abierta; si se corta, lo generado queda guardado y puedes continuar."))
            bar=st.progress(0.0); errs=[]; done=0
            FATAL=("Arrearage","InvalidApiKey","AccessDenied","401","403")
            for i_,k in enumerate(batch):
                bar.progress(i_/len(batch), text=tr(f"正在生成第 {i_+1}/{len(batch)} 张：{N_.DISHES_BY[k]['zh']}",f"Generando {i_+1}/{len(batch)}: {N_.DISHES_BY[k]['es']}"))
                try:
                    P.make(db,k,cfg); done+=1; st.session_state.pop("_photos",None)
                except Exception as e:
                    msg=str(e)
                    errs.append(f"{N_.DISHES_BY[k]['zh']}：{msg}")
                    print("dish photo failed", k, repr(e)[:300], file=sys.stderr)
                    if any(f in msg for f in FATAL):
                        errs.append(tr("这是账号或 key 的问题，已停止生成，处理好后再点继续。","Problema de cuenta o clave: se detuvo la generación."))
                        break
            bar.progress(1.0)
            st.session_state.photo_errs=errs
            st.session_state.photo_done=done
            st.rerun()
    if "photo_done" in st.session_state:
        n_=st.session_state.pop("photo_done")
        if n_: st.success(tr(f"本次生成 {n_} 张。",f"Se generaron {n_}."))
    for e in st.session_state.pop("photo_errs",[]):
        st.warning(tr("生成失败：","Error: ")+e)
    if urls:
        with st.popover(tr("查看和重新生成","Ver y regenerar")):
            for k in keys:
                if k not in urls: continue
                st.html(f'<img src="{urls[k]}" style="width:100%;border-radius:12px"><div style="font-size:.8rem;color:#64748b">{N_.DISHES_BY[k]["zh"]}</div>')
                if cfg["key"] and st.button(tr("重新生成","Regenerar"), key="regen_"+k):
                    try: P.make(db,k,cfg); st.session_state.pop("_photos",None); st.rerun()
                    except Exception as e: st.warning(str(e))

def draw_header(th_key, menu=True):
    """App bar and theme colors. Called once per run, as soon as the theme is known."""
    T = THEMES[th_key]
    with header_box:
        bar_l, bar_r = st.columns([5, 1.3], vertical_alignment="center")
        bar_l.html(f'''<div class="appbar"><img class="logo" src="app/static/icons/{th_key}_logo.png" alt="">
<div><div class="t">{tr("饮食日记","Diario de comidas")}</div><div class="s">{tr(T["zh"], T["es"])} · {me["email"]}</div></div></div>''')
        if menu:
            with bar_r.popover("⚙️", use_container_width=True):
                language_picker(compact=True)
                if st.button(tr("退出登录","Cerrar sesión"), use_container_width=True):
                    sign_out(db)
    big = """
        .stApp p, .stApp label, .stApp li, .stApp input, .stApp textarea, .stApp button p,
        details[data-testid="stExpander"] summary p { font-size: 1.12rem !important; }
        h2, h3 { font-size: 1.3rem !important; }
        .stButton > button, .stFormSubmitButton > button { padding: .75rem 1.4rem !important; }
        .dash .rt b { font-size: 2rem !important; }""" if T.get("big") else ""
    st.markdown(f"""<style>
        :root {{ --brand: {T["main"]}; --brand-d: {T["dark"]}; --tsoft: {T["soft"]}; }}
        .appbar .logo {{ background: {T["soft"]} !important; padding: 5px; box-shadow: none !important; object-fit: contain; }}
        [data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[aria-checked="true"],
        [data-testid="stButtonGroup"] button[data-selected] {{
            background: {T["soft"]} !important; color: {T["dark"]} !important; border-color: {T["main"]} !important; }}
        [data-testid="stButtonGroup"] button[aria-pressed="true"] *, [data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: {T["dark"]} !important; }}
        .kidhead {{ display:flex; align-items:center; gap:12px; background:#fff; border-radius:22px; padding:14px 16px; box-shadow:0 4px 20px rgba(15,23,42,.06); }}
        .kidhead img {{ width:52px; height:52px; background:{T["soft"]}; border-radius:16px; padding:6px; animation: floaty 3s ease-in-out infinite; }}
        .kidhead .kn {{ font-size:1.25rem; font-weight:700; color:{T["dark"]}; }}
        .kidhead .ks {{ font-size:.85rem; color:#64748b; }}
        .kindrow {{ display:flex; align-items:center; gap:10px; margin:.2rem 0 .1rem; }}
        .kindrow img {{ width:40px; height:40px; background:{T["soft"]}; border-radius:12px; padding:5px; }}
        .kindrow span {{ font-weight:600; color:{T["dark"]}; }}
        {big}
    </style>""", unsafe_allow_html=True)
is_admin = me["role"] == "admin"
# 管理员在软件里添加的受邀邮箱
access_doc = db.collection("config").document("access")
invited = set((access_doc.get().to_dict() or {}).get("emails", []))
if me["role"] is None and me["email"] in invited:
    me["role"] = "user"
if me["role"] is None:
    draw_header("light")
    st.info(tr("账号已验证，等待管理员开通。请把你的注册邮箱告诉管理员。",
               "Cuenta verificada. Falta que un administrador la habilite; envíale tu correo."))
    st.code(me["email"])
    st.stop()
if st.session_state.get("owner")!=uid:
    for k in [k for k in st.session_state if k not in ("account","lang","lang_picker","set_cookie")]:
        del st.session_state[k]
    st.session_state.owner=uid
# ================= 主题背景（原创图案，静态文件缓存） =================
def inject_bg(th_key):
    st.markdown(f'''<style>
        .stApp {{ background-color: #f4f6f8; background-image: url("app/static/bg/{th_key}.png"); background-size: 260px 260px; background-repeat: repeat; }}
    </style>''', unsafe_allow_html=True)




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
    draw_header("dog" if is_admin else "light")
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
            activity = st.selectbox(tr("日常活动量（不含专门运动）","Actividad diaria (sin ejercicio)"), ["几乎不运动", "轻度活动", "中度活动"], format_func=lambda v: tr(*ACT_LABEL[v]))
            act_note()
            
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
# ================= 📱 底部导航：首页 / 推荐 / 我的 =================
NAV={"home":tr("🏠 首页","🏠 Inicio"),"plan":tr("🍽️ 推荐","🍽️ Plan"),"me":tr("👤 我的","👤 Perfil")}
if st.session_state.get("nav") not in NAV:
    st.session_state.nav="home"
with st.container(key="bottomnav"):
    page=st.segmented_control("nav",list(NAV),format_func=NAV.get,key="nav",label_visibility="collapsed") or "home"
if page=="home":
    # ================= 👶 我自己 / 孩子 切换 =================
    kids_col=root.collection("kids")
    kid_docs={d.id:d.to_dict() for d in kids_col.stream()}
    view_opts=["me"]+sorted(kid_docs, key=lambda k:kid_docs[k].get("created",""))+["add"]
    view_labels={"me":tr("👤 我自己","👤 Yo"),"add":tr("＋ 添加孩子","＋ Niño/a"),**{k:"🧒 "+v.get("name","") for k,v in kid_docs.items()}}
    if "view_next" in st.session_state:          # set by code, e.g. after adding or deleting a child
        st.session_state.viewsel=st.session_state.pop("view_next")
    if st.session_state.get("viewsel") not in view_opts:
        st.session_state.viewsel="me"
    view=st.segmented_control("view",view_opts,format_func=view_labels.get,key="viewsel",label_visibility="collapsed") or "me"
    if view!="me":
        draw_header("kids", menu=False)
        inject_bg("kids")
        import kids_page
        kid_today=local_day(profile.get("timezone","Asia/Shanghai"))
        if view=="add":
            kids_page.add_form(kids_col, tr, kid_today)
        else:
            kids_page.render(view, kid_docs[view], kids_col, tr, st.session_state.get("lang")=="es", kid_today)
        st.stop()
th_key=pick(profile, is_admin)
TH=THEMES[th_key]
draw_header(th_key, menu=False)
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
if page=="plan":
    inject_bg(th_key)
    import plan_page
    from probe import config as _cfg, normalized as _norm
    _settings=_norm(st.secrets)
    _ai_cfg=_cfg(_settings["DEEPSEEK_API_KEY"]) if _settings.get("DEEPSEEK_API_KEY") else st.secrets.get("ai",{})
    _limit=int(st.secrets.get("AI_DAILY_LIMIT",30))
    _usage=root.collection("usage").document(today_str)
    _used=(_usage.get().to_dict() or {}).get("ai",0)
    plan_page.render(root, entries, profile, th_key, tr, st.session_state.get("lang","zh"), today_date,
                     dict(cfg=_ai_cfg, ask=ask, left=max(_limit-_used,0), spend=lambda: _usage.set({"ai": _used+1})),
                     photos=dish_photos_cached(db))
    st.stop()
if page=="me":
    inject_bg(th_key)
    st.html(f'<div class="pagehead"><img src="app/static/icons/{th_key}_logo.png" alt=""><div><div class="pt">{tr("我的","Mi perfil")}</div><div class="ps">{me["email"]}</div></div></div>')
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
            e_activity = st.selectbox(tr("日常活动量（不含专门运动）","Actividad diaria (sin ejercicio)"), ["几乎不运动","轻度活动","中度活动"],
                                      index=["几乎不运动","轻度活动","中度活动"].index(profile.get("activity")) if profile.get("activity") in ACT_LABEL else 0,
                                      format_func=lambda v: tr(*ACT_LABEL[v]))
            act_note()
            e_height = st.number_input(tr("身高 (cm)","Altura (cm)"), 100, 250, int(profile.get("height",170)))
            e_age = st.number_input(tr("年龄","Edad"), 18, 100, int(profile.get("age",25)))
            e_zone = st.selectbox(tr("记账时区","Zona horaria del diario"), zones, index=zones.index(zone))
            theme_opts = [AUTO] + [k for k in USER_THEMES if k != "dog" or is_admin]
            rec = "dog" if is_admin else segment(profile)
            cur = profile.get("theme", AUTO)
            e_theme = st.selectbox(tr("界面风格","Estilo"), theme_opts, index=theme_opts.index(cur) if cur in theme_opts else 0,
                                   format_func=lambda k: tr(f"自动（推荐：{THEMES[rec]['zh']}）", f"Automático ({THEMES[rec]['es']})") if k == AUTO else tr(THEMES[k]["zh"], THEMES[k]["es"]))
            if st.form_submit_button(tr("保存资料并重算预算","Guardar y recalcular")):
                b,t,g,m=calculate_metrics(e_gender,profile["weight"],e_height,e_age,e_activity,e_goal)
                root.update(dict(gender=e_gender,goal=e_goal,activity=e_activity,height=e_height,age=e_age,timezone=e_zone,theme=e_theme,bmr=b,tdee=t,target=g,macros=m))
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
            st.markdown(tr("**✉️ 收不到验证邮件**","**✉️ No llega el correo de verificación**"))
            st.caption(tr("对方注册后收不到验证邮件时，确认邮箱确实是本人的，再在这里标记为已验证，对方就能直接登录。",
                          "Si alguien no recibe el correo de verificación, confirma que el correo es suyo y márcalo aquí para que pueda entrar."))
            from login import vouched as _vouched, set_vouched as _set_vouched
            _v=_vouched(db)
            for e in sorted(_v):
                v1_,v2_=st.columns([4,1])
                v1_.write("✅ "+e)
                if v2_.button(tr("撤销","Quitar"), key="unvouch_"+e):
                    _set_vouched(db, _v-{e}); st.rerun()
            with st.form("vouch", clear_on_submit=True):
                ve=st.text_input(tr("标记为已验证的邮箱","Correo a marcar como verificado"))
                if st.form_submit_button(tr("标记已验证","Marcar verificado")):
                    try:
                        em=clean_email(ve)
                        _set_vouched(db, _v|{em})
                        if em not in invited and em not in fixed:
                            access_doc.set({"emails": sorted(invited | {em})})
                        st.rerun()
                    except AuthError:
                        st.warning(tr("邮箱格式不正确。","El correo no es válido."))
            photo_admin(db)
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
    with st.expander(tr("💾 数据备份与恢复","💾 Copia de seguridad")):
        import backup
        st.caption(tr("把你的资料、饮食和体重记录、孩子的记录、每周方案下载成一个文件，换手机或出问题时可以恢复。",
                      "Descarga tu perfil y todos tus registros en un archivo para restaurarlos si cambias de teléfono o algo falla."))
        if st.button(tr("准备备份文件","Preparar copia"), key="prep_backup", use_container_width=True):
            st.session_state.backup_raw=backup.export(root, me["email"])
        if st.session_state.get("backup_raw"):
            st.download_button(tr("⬇️ 下载备份","⬇️ Descargar copia"), st.session_state.backup_raw,
                               file_name=f"diet-backup-{today_date.isoformat()}.json", mime="application/json",
                               key="dl_backup", use_container_width=True, type="primary")
        st.divider()
        up=st.file_uploader(tr("从备份恢复（只补回缺少的记录，不会覆盖现有记录）","Restaurar (solo agrega lo que falta, no sobrescribe)"),
                            type=["json"], key="backup_up")
        if up is not None:
            try:
                bdata=backup.load(up.getvalue().decode("utf-8"))
            except Exception:
                st.warning(tr("这个文件不是本 App 的备份文件。","Este archivo no es una copia de esta app."))
            else:
                names={"entries":tr("饮食记录","comidas"),"weights":tr("体重","peso"),"checks":tr("打卡","controles"),
                       "plans":tr("每周方案","planes"),"kids":tr("孩子档案","niños")}
                cnt=backup.summary(bdata)
                st.write(tr(f"备份时间：{bdata.get('exported_at','')[:16].replace('T',' ')}",f"Fecha: {bdata.get('exported_at','')[:16].replace('T',' ')}")
                         + " · " + "、".join(f"{names.get(k,k)} {v}" for k,v in cnt.items()))
                if bdata.get("email") and bdata["email"]!=me["email"]:
                    st.info(tr(f"注意：这是 {bdata['email']} 的备份，会恢复到当前账号。",f"Ojo: es la copia de {bdata['email']}; se restaurará en esta cuenta."))
                if st.button(tr("确认恢复","Restaurar"), key="do_restore", type="primary", use_container_width=True):
                    r_=backup.restore(root, bdata)
                    st.success(tr(f"恢复完成：补回 {r_['added']} 条，已存在跳过 {r_['skipped']} 条。",
                                  f"Listo: {r_['added']} agregados, {r_['skipped']} ya existían."))
    with st.container(border=True, key="card_prefs"):
        st.markdown(tr("**语言**","**Idioma**"))
        language_picker(compact=True)
        st.divider()
        if st.button(tr("退出登录","Cerrar sesión"), use_container_width=True):
            sign_out(db)
    st.caption(tr("营养数据来源：美国农业部 USDA FoodData Central / SR28（公共领域）。","Datos nutricionales: USDA FoodData Central / SR28 (dominio público)."))
    st.stop()
if profile:
    inject_bg(th_key)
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
    share=exercise_share(u_goal)
    credited=round(burned*share)
    remaining=target-consumed+credited
    target_macros = u_data.get('macros', {"protein": 80, "carbs": 150, "fat": 40})
    over = remaining < 0
    metric = TH["metric"]
    def bar(label, val, goal, color):
        w = min(val / goal * 100, 100) if goal else 0
        return (f'<div class="mrow"><div class="mlab"><span>{label}</span><span class="mv">{val:.0f} / {goal} g</span></div>'
                f'<div class="mbar"><i style="width:{w:.0f}%;background:{color}"></i></div></div>')
    if metric == "protein":
        p_goal = target_macros["protein"] or 1
        p_left = p_goal - p_sum
        pct = min(max(p_sum / p_goal, 0), 1)
        ring = TH["main"]
        big_num = f"{max(p_left, 0):.0f}"
        big_lab = tr("蛋白质还差 g", "g de proteína por cubrir") if p_left > 0 else tr("蛋白质达标 ✓", "proteína cumplida ✓")
        stats = [("🎯", tr("蛋白质目标","Meta de proteína"), f"{p_goal} g"), ("🍽️", tr("热量剩余","Kcal disponibles"), f"{remaining:.0f}"), ("🏃", tr("运动","Ejercicio"), f"{burned:.0f}")]
    else:
        pct = min(max(consumed / (target + credited), 0), 1) if target + credited > 0 else 0
        ring = "#ef4444" if over else TH["main"]
        big_num = f"{abs(remaining):.0f}"
        big_lab = (tr("还能吃","disponibles") if not over else tr("已超出","excedido")) + " kcal"
        stats = [("🎯", tr("预算","Meta"), f"{target:.0f}"), ("🍽️", tr("已摄入","Consumido"), f"{consumed:.0f}"), ("🏃", tr("运动","Ejercicio"), f"{burned:.0f}")]
    extra = ""
    if metric == "balance" and consumed > 0:
        score, ok = macro_balance(p_sum, c_sum, f_sum)
        chips = "".join(f'<span class="chip{" on" if ok.get(k) else ""}">{"✓ " if ok.get(k) else ""}{lab}</span>'
                        for k, lab in [("protein", tr("蛋白质","Proteína")), ("carbs", tr("碳水","Carbohidratos")), ("fat", tr("脂肪","Grasas"))])
        extra = f'<div class="bal"><span>{tr("今日均衡度","Equilibrio de hoy")} <b>{score}/3</b></span>{chips}</div>'
    if burned > 0:
        extra += (f'<div class="exnote">🏃 {tr(f"运动消耗 {burned:.0f} kcal，按 {share*100:.0f}% 计入，今日预算 +{credited:.0f}",f"Ejercicio {burned:.0f} kcal: se suma el {share*100:.0f}% (+{credited:.0f}) a tu meta")}</div>')
    pet = ""
    if th_key == "dog":
        mood = "happy" if consumed == 0 else ("sleep" if over else "eat")
        pet = f'<img class="pet" src="app/static/icons/dog_mascot_{mood}.png" alt="">'
    stats_html = "".join(f"<div><span>{i} {l}</span><b>{v}</b></div>" for i, l, v in stats)
    st.html(f'''<style>
      .dash {{ position:relative; background:#fff; border-radius:22px; padding:18px 18px 14px; box-shadow:0 4px 20px rgba(15,23,42,.06); font-variant-numeric: tabular-nums; }}
      .dash .top {{ display:flex; align-items:center; gap:18px; }}
      .dash .ringwrap {{ position:relative; width:128px; height:128px; flex:none; }}
      .dash .ring {{ width:128px; height:128px; border-radius:50%; background: conic-gradient({ring} {pct*360:.1f}deg, #eef2f6 0deg); }}
      .dash .ring::after {{ content:""; position:absolute; inset:12px; border-radius:50%; background:#fff; }}
      .dash .rt {{ position:absolute; inset:0; z-index:1; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; }}
      .dash .rt b {{ font-size:1.7rem; font-weight:700; color:#0f172a; line-height:1.1; }}
      .dash .rt small {{ font-size:.72rem; color:#64748b; max-width:90px; }}
      .dash .stats {{ display:grid; gap:8px; flex:1; }}
      .dash .stats div {{ display:flex; justify-content:space-between; align-items:baseline; font-size:.85rem; color:#64748b; }}
      .dash .stats b {{ font-size:1.05rem; color:#0f172a; font-weight:650; }}
      .dash .macros {{ margin-top:14px; display:grid; gap:10px; }}
      .dash .mlab {{ display:flex; justify-content:space-between; font-size:.8rem; color:#334155; margin-bottom:4px; }}
      .dash .mv {{ color:#64748b; }}
      .dash .mbar {{ height:7px; background:#eef2f6; border-radius:99px; overflow:hidden; }}
      .dash .mbar i {{ display:block; height:100%; border-radius:99px; }}
      .dash .bal {{ margin-top:12px; display:flex; flex-wrap:wrap; align-items:center; gap:6px; font-size:.8rem; color:#334155; }}
      .dash .bal b {{ color:{TH["dark"]}; }}
      .dash .chip {{ padding:2px 10px; border-radius:99px; background:#f1f5f9; color:#64748b; }}
      .dash .chip.on {{ background:{TH["soft"]}; color:{TH["dark"]}; }}
      .dash .note {{ margin-top:12px; font-size:.75rem; color:{TH["dark"]}; background:{TH["soft"]}; padding:8px 12px; border-radius:12px; }}
      .dash .pet {{ position:absolute; right:10px; top:-18px; width:58px; height:58px; }}
    </style>
    <div class="dash">
      {pet}
      <div class="top">
        <div class="ringwrap"><div class="ring"></div><div class="rt"><b>{big_num}</b><small>{big_lab}</small></div></div>
        <div class="stats">{stats_html}</div>
      </div>
      <div class="macros">
        {bar("🍗 " + tr("蛋白质","Proteína"), p_sum, target_macros["protein"], "#f59e0b")}
        {bar("🍚 " + tr("碳水","Carbohidratos"), c_sum, target_macros["carbs"], "#3b82f6")}
        {bar("🥑 " + tr("脂肪","Grasas"), f_sum, target_macros["fat"], "#8b5cf6")}
      </div>
      {extra}
      <div class="note">💡 {tr(TH["tip_zh"], TH["tip_es"])}</div>
    </div>''')
    if metric == "checks":
        checks_doc = root.collection("checks").document(day)
        saved = (checks_doc.get().to_dict() or {}).get("items", [])
        protein_ok = p_sum >= 0.8 * (target_macros["protein"] or 1)
        CHECK = {"dairy": tr("🥛 奶或豆制品","🥛 Lácteos o soja"), "veg": tr("🥬 蔬菜水果","🥬 Frutas y verduras"), "water": tr("💧 喝够水","💧 Agua suficiente")}
        with st.container(border=True, key="card_checks"):
            st.markdown(tr("**今日营养打卡**","**Lo esencial de hoy**") + f" · {(len(saved)+protein_ok)}/4")
            st.caption((tr("✅ 蛋白质已吃够","✅ Proteína suficiente") if protein_ok else tr("⬜ 蛋白质还不够，下一餐加个鸡蛋、鱼或豆腐","⬜ Falta proteína: suma huevo, pescado o tofu en la próxima comida")))
            picked = st.pills(tr("点一下打勾","Toca para marcar"), list(CHECK), format_func=CHECK.get, selection_mode="multi",
                              default=[k for k in saved if k in CHECK], key="checks"+day)
            if sorted(picked) != sorted(saved):
                checks_doc.set({"items": sorted(picked)})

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
    st.html(f'<div class="kindrow"><img src="app/static/icons/{th_key}_{kind}.png" alt=""><span>{kinds[kind]}</span></div>')
    ex=kind=="exercise"
    scope=day+kind
    info=st.text_input(tr("描述（支持中文或西语）","Descripción (español o chino)"),key="desc"+scope,max_chars=400)
    photos=[] if ex else st.file_uploader(tr("最多三张，每张不超过 10 MB","Hasta 3 fotos, máx. 10 MB cada una"),type=["jpg","jpeg","png","webp"],accept_multiple_files=True,key="photo"+scope)
    channel="vision" if photos else "text"
    vendor=cfg.get(channel,{}).get("provider",tr("未配置","sin configurar"))
    st.caption(tr(f"估算将发送描述及所选照片给 {vendor}。可跳过 AI 直接手填。",f"La estimación envía la descripción y las fotos a {vendor}. También puedes completar a mano.")
               +tr(f" 今日 AI 剩余 {left}/{AI_LIMIT} 次。",f" IA disponible hoy: {left}/{AI_LIMIT}."))
    if st.button(tr("✨ AI 估算","✨ Estimar con IA"),type="primary",disabled=not cfg.get(channel) or left<=0):
        loading=st.empty()
        raw=""
        try:
            if not (info.strip() or photos) or len(photos)>3: raise ValueError("empty input")
            steps=[tr("识别运动","Reconociendo la actividad"),tr("按你的体重估算","Calculando según tu peso"),tr("整理结果","Preparando el resultado")] if ex else \
                  ([tr("看照片","Mirando la foto")] if photos else [])+[tr("识别食物","Reconociendo alimentos"),tr("拆分配料和克数","Separando ingredientes y gramos"),
                   tr("查 USDA 标准营养库","Consultando la base del USDA"),tr("计算热量和营养","Calculando energía y nutrientes")]
            with loading:
                st.html(loader.html(th_key, steps))
            ai_spend()
            lang=st.session_state.get("lang","zh")
            if ex:
                body=f"用户体重 {profile['weight']} kg，{'男' if profile.get('gender')=='男' else '女'}，按此体重估算运动消耗。"
                prompt="辨认运动。只返回 JSON 对象，字段：food（运动名称，用"+tr("中文","西班牙语")+"）, burned（消耗千卡，数字）。无法判断返回 {}。"+body+"用户描述："+info
                raw=ask(cfg,prompt,[compress(p) for p in photos],json_mode=True)
                result=validate(parse_json(raw),ex)
                st.session_state.std_note=None
            else:
                prompt=("辨认中国或乌拉圭常见饮食，把这一餐拆成配料并估计每样的克数（按可食部分、熟重）。"
                        "只返回 JSON：{\"items\":[{\"key\":\"配料清单里的 key，没有合适的就留空\",\"name\":\"配料名\",\"grams\":数字,"
                        "\"kcal\":数字,\"protein\":数字,\"carbs\":数字,\"fat\":数字}]}。"
                        "能对应清单的一定填 key；炒菜记得把食用油单独列出。无法判断返回 {}。"
                        "配料清单（key=名称）："+nutrition.catalog(lang)+"。用户描述："+info)
                raw=ask(cfg,prompt,[compress(p) for p in photos],json_mode=True)
                data=parse_json(raw)
                try:
                    result,matched,total_items=nutrition.from_ai(data,lang)
                except ValueError:
                    if "calories" not in data: raise      # model ignored the ingredient format: accept plain totals
                    result,matched,total_items=data,0,0
                result=validate(result,ex)
                st.session_state.std_note=(scope,matched,total_items) if total_items else None
            st.session_state.draft=(scope,result)
            st.session_state.version=st.session_state.get("version",0)+1
            st.rerun()
        except Exception as e:
            loading.empty()
            from urllib.error import HTTPError
            print(f"AI estimate failed: {type(e).__name__}: {str(e)[:120]} | reply={raw[:300]!r}", file=sys.stderr, flush=True)
            st.session_state.pop("draft",None)
            st.session_state.version=st.session_state.get("version",0)+1
            if isinstance(e,HTTPError):
                msg=tr(f"AI 服务返回错误（HTTP {e.code}），请稍后再试，或直接手填。",f"El servicio de IA devolvió un error (HTTP {e.code}). Prueba más tarde o completa a mano.")
            elif isinstance(e,(TimeoutError,OSError)):
                msg=tr("连接 AI 超时，请稍后再试，或直接手填。","La IA tardó demasiado. Prueba más tarde o completa a mano.")
            elif str(e)=="empty input":
                msg=tr("请先写一句描述或选择照片（最多三张）。","Escribe una descripción o elige fotos (máximo tres).")
            else:
                msg=tr("AI 这次的回答没能识别，已记录问题。可以换个说法再试，或直接手填。","No pudimos leer la respuesta de la IA (quedó registrado). Prueba con otra descripción o completa a mano.")
            st.warning(msg+tr(" 已有流水未变。"," Tus registros no cambiaron."))
    note=st.session_state.get("std_note")
    if note and note[0]==scope and st.session_state.get("draft",("",))[0]==scope:
        st.caption(tr(f"📐 {note[1]}/{note[2]} 项配料按 USDA 标准营养数据计算，其余为 AI 估算。可在下方修改。",
                      f"📐 {note[1]}/{note[2]} ingredientes calculados con datos estándar del USDA; el resto, estimación de la IA."))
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
    if not ex and day==today_str:
        with st.expander(tr("💡 不知道吃什么？看看推荐","💡 ¿No sabes qué comer? Sugerencias")):
            recs=nutrition.recommend(th_key, kind, remaining, target_macros["protein"]-p_sum, dict(protein=p_sum,carbs=c_sum,fat=f_sum), zone)
            st.caption(tr("根据你今天还剩的额度和当前风格挑选，营养按 USDA 标准数据计算。","Elegido según lo que te queda hoy y tu estilo; nutrientes con datos estándar del USDA."))
            for d in recs:
                n=d["n"]
                c1_,c2_=st.columns([4,1.4], vertical_alignment="center")
                c1_.markdown(f'**{tr(d["zh"], d["es"])}**  \n{n["kcal"]:.0f} kcal · {tr("蛋白质","Proteína")} {n["protein"]:.0f} g · {tr("碳水","Carb.")} {n["carbs"]:.0f} g · {tr("脂肪","Grasas")} {n["fat"]:.0f} g')
                if c2_.button(tr("就吃这个","Elegir"), key=f"rec_{scope}_{d['key']}"):
                    entries.document().create(dict(food=tr(d["zh"], d["es"]), calories=round(n["kcal"],1), protein=round(n["protein"],1),
                                                   carbs=round(n["carbs"],1), fat=round(n["fat"],1), date=day, kind=kind, source="dish:"+d["key"],
                                                   created=datetime.datetime.now(datetime.timezone.utc).isoformat()))
                    st.rerun()
            if th_key in ("light","dog") and remaining<=0:
                st.info(tr("今天的额度已经用完，以上是最轻的选择，也可以只喝水或吃点蔬菜。","Ya usaste tu meta de hoy: estas son las opciones más ligeras."))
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
            loading=st.empty()
            with loading:
                st.html(loader.html(th_key,[tr("汇总记录","Reuniendo registros"),tr("分析趋势","Analizando tendencias"),tr("写建议","Escribiendo sugerencias")]))
            try:
                ai_spend()
                report=ask(cfg,"仅按已记录的天数总结营养趋势，说明缺失和估算局限，不做诊断。请用"+tr("中文","西班牙语")+"回答。每日千卡及蛋白质、碳水、脂肪克数："+json.dumps(data))
                loading.empty()
                st.text(report)
            except Exception:
                loading.empty()
                st.warning(tr("回顾暂不可用，饮食记录不受影响。","El resumen no está disponible; tus registros no se ven afectados."))

