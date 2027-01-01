import streamlit as st
import companions
import json
import datetime
from PIL import Image
import boot
import imports
# ================= 页面配置 =================
st.set_page_config(page_title="饮食日记 · Diario de comidas", page_icon="static/art/balance_face.svg", layout="wide", initial_sidebar_state="collapsed")
# Public test-site diagnostic. Stop before configuration, login and database access.
if st.query_params.get("qa_version") == "1":
    import hashlib
    from pathlib import Path
    source = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for name in ("app.py", "ui.py", "home_page.py", "record_page.py", "meal_parse.py",
                 "lessons.py", "personal_foods.py", "chain_menu.py", "nutrition.py"):
        digest.update(name.encode("ascii"))
        digest.update(hashlib.sha256((source / name).read_bytes()).digest())
    st.caption("测试版 · Versión de prueba")
    st.code("nutrition-" + digest.hexdigest()[:16], language=None)
    st.stop()

from core import local_day,month,legacy_days,summary,validate,ask,MEALS,FIELDS
import io
from streamlit.errors import StreamlitSecretNotFoundError
import qa_local
if qa_local.enabled():
    db = qa_local.database()
    settings = {"FIREBASE_WEB_API_KEY": "demo-key", "REGISTRATION": "open", "AI_DAILY_LIMIT": 0}
    st.caption("本地模拟测试 · QA local · demo-nutrition-qa")
else:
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
    from probe import firebase_config, normalized
    db = boot.database(lambda: firebase_config(normalized(st.secrets)))
    settings = st.secrets
import nutrition, sys
# in dependency order
OUR_MODULES = ("ahead", "warm", "browser", "themes", "nutrition_quality", "core", "budgets", "moves", "zones", "reliability", "hydration", "evidence", "access_review", "auth", "login", "legacy", "backup", "nutrition", "food_benchmark", "label_eval", "food_markets", "usda_catalog", "portion_memory", "cooking", "chain_menu", "lessons", "meal_parse", "market_reference", "flash_eval", "independent_eval", "flash_trial", "plate_trial", "run_cost",
               "meal_questions", "portion_query", "recipe_preview", "cn_library", "cn_index",
               "latam_recipes", "rio", "six_cuisines", "regional_catalog", "home_dish",
               "personal_foods", "barcode_preview", "weekly", "dish_photos", "kids", "companions", "loader", "stage", "ui", "world", "kids_page", "meal_reuse", "habit_input", "quick", "home_page", "record_page", "mobile_trial", "trends_page", "diary_page", "me_page", "plan_page", "ideas_page", "agent_ledger", "agent_inbox", "label_photos", "leave", "legal")
def _reload_data_modules():
    """Streamlit Cloud may keep old copies of our own modules after a git pull. Reload all of them, in dependency
    order, whenever any project .py or data file changes."""
    import importlib, pathlib
    here = pathlib.Path(__file__).parent
    files = list(here.glob("*.py")) + [p for p in (here / "data").glob("*.*") if p.is_file()]
    # Recipe tables and source records are loaded at import time.
    files.extend(here.glob("*.psv"))
    files.extend(here.glob("*_sources.json"))
    files.extend(here / name for name in ("cn_map.txt", "sr_legacy.json.gz") if (here / name).is_file())
    sig = tuple(sorted((str(p.relative_to(here)), p.stat().st_mtime_ns) for p in files))
    if getattr(nutrition, "_DATA_SIG", None) != sig:
        if "login" in sys.modules:      # already loaded by an earlier run, possibly from older files
            for name in OUR_MODULES:
                if name in sys.modules:
                    try:
                        importlib.reload(sys.modules[name])
                    except Exception as e:
                        print("reload failed", name, type(e).__name__, file=sys.stderr)
            import nutrition as _n
            globals()["nutrition"] = _n
        sys.modules["nutrition"]._DATA_SIG = sig
with boot.START:       # one visitor reloads, the others wait instead of using half-loaded modules
    _reload_data_modules()
    imports.load(OUR_MODULES)
import stage
stage.begin()
# ================= 登录 =================
from login import gate, sign_out, tr, language_picker
OPT = {"男":"Hombre","女":"Mujer","减脂":"Bajar grasa","营养监测/维持健康":"Mantener / control","增肌":"Ganar músculo",
       "几乎不运动":"Sedentario","轻度活动":"Actividad ligera","中度活动":"Actividad moderada"}
import ahead, time, warm
ahead.clear()
_started=time.perf_counter()
warm.start(db)
def look_ahead(account, today=None, theme=None):
    """Ask for everything this run is going to read, all at once (see ahead.py)."""
    from auth import digest
    import diary_page, quick, reliability, ui, weekly
    ss=st.session_state
    root=db.collection("nutrition_v2").document(account["uid"])
    refs=[db.collection("sessions").document(digest(account["token"])),root,db.collection("config").document("access"),
          db.collection("config").document("bindings"),db.collection("beta_access").document(account["uid"])]
    queries={}
    if today:
        page=ui.where(ss)
        day=today.isoformat()
        entries=root.collection("entries")
        spans=[]
        if page in ("today","rec","trend","idea"):
            spans=[(reliability.window(today,page,theme),today)]
        elif page=="plan" and not ss.get("plan_dish"):
            start=weekly.week_start(today)+datetime.timedelta(weeks=ss.get("week_offset",0))
            spans=[(today-datetime.timedelta(days=7),today),(start,start+datetime.timedelta(days=6))]
            refs.append(root.collection("plans").document(start.isoformat()))
        elif page=="diary":
            first,last=diary_page.spans(ss,today)
            spans=[(first-datetime.timedelta(days=14),last)]
            key,query=reliability.days(root.collection("checks"),first.isoformat(),last.isoformat()); queries[key]=query
        if page=="today" and theme!="dog" and (ss.get("_habit") or (None,))[0]!=quick.span(today):
            key,query=reliability.between(entries,*quick.span(today)); queries[key]=query
        if page=="trend":
            key,query=reliability.days(root.collection("checks"),(today-datetime.timedelta(days=29)).isoformat(),today.isoformat()); queries[key]=query
        if page=="idea": refs.append(root.collection("plans").document(weekly.week_start(today).isoformat()))
        if page=="today": refs.append(root.collection("checks").document(day))
        if page=="today" or page=="me" and ss.get("me_sub")=="agent":
            import agent_inbox
            queries["agent_waiting"]=agent_inbox.waiting_query(root)
        if page in ("today","trend"):
            queries["weights"]=root.collection("weights")
        if page=="today": refs.append(root.collection("weights").document(day))
        if page in ("today","plan","rec","trend"): refs.append(root.collection("usage").document(today.isoformat()))
        for low,high in spans:
            key,query=reliability.between(entries,low.isoformat(),high.isoformat()); queries[key]=query
    ahead.want(db,refs,queries,owner=account["uid"])
known=st.session_state.get("account")
if known:
    if st.session_state.get("sync_data"):      # pulled down to refresh: ask the database again
        ahead.forget(known["uid"])
    look_ahead(known,*st.session_state.get("_seen",(None,None)))
me = gate(db, settings)
uid = me["uid"]
if not known:
    look_ahead(me)
selected_user = me["email"].split("@")[0]
from themes import THEMES, USER_THEMES, pick, segment, AUTO
import nutrition
import ui
import budgets, me_page, zones
from me_page import display_name, ACT_LABEL, act_note as _act_note
def act_note():
    _act_note(tr)
from themes import THEMES, USER_THEMES, pick, segment, AUTO
import ui
def dish_photos_cached(db):
    import dish_photos as P
    now=datetime.datetime.now().timestamp()
    c=st.session_state.get("_photos")
    if not c or now-c[0]>300:
        try: c=(now,P.sync(db))
        except Exception as e:
            print("photo sync failed", type(e).__name__, file=sys.stderr); c=(now,{})
        st.session_state._photos=c
    return c[1]

def photo_admin(db):
    import dish_photos as P
    import nutrition as N_
    st.markdown(tr("**推荐菜品图片**","**Fotos de los platos**"))
    cfg=P.settings(settings)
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
        if b1_.button(tr(f"先试 {min(6,len(missing))} 张",f"Probar {min(6,len(missing))}"), key="gen_photos", width="stretch"):
            batch=missing[:6]
        if b2_.button(tr(f"生成全部剩余 {len(missing)} 张",f"Generar las {len(missing)} restantes"), key="gen_all_photos", type="primary", width="stretch"):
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
                    errs.append(f"{N_.DISHES_BY[k]['zh']}：{type(e).__name__}")
                    print("dish photo failed", k, type(e).__name__, file=sys.stderr)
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
                    except Exception as e: st.warning(type(e).__name__)

def draw_header(th_key, menu=True):
    """Theme CSS for this run (kept under the old name; the app bar is now part of each page)."""
    ss = st.session_state
    if ui.where(ss) == "me" and ss.get("me_sub") == "kids" and (ss.get("view_next") or ss.get("kid_sel")):
        th_key = "kids"      # a child's page keeps its own light look, whatever the parent's theme
    with st.container(key="globalcss"):
        st.markdown("\n".join(line.strip() for line in ui.css(th_key).splitlines()), unsafe_allow_html=True)
def inject_bg(th_key):
    pass
is_admin = me["role"] == "admin"
# 管理员在软件里添加的受邀邮箱
access_doc = db.collection("config").document("access")
invited = set((ahead.get(access_doc).to_dict() or {}).get("emails", []))
import access_review
access_review.admit(db, me, invited, tr, sign_out, draw_header)
if st.session_state.get("owner")!=uid:
    for k in [k for k in st.session_state if k not in ("account","lang","lang_picker","memory","_stage","_going","_shown")]:
        del st.session_state[k]
    st.session_state.owner=uid
# ================= 核心计算公式 =================
from budgets import calculate_metrics as compute_metrics, base
def calculate_metrics(*args):
    try:
        return compute_metrics(*args)
    except ValueError:
        st.warning(tr("资料和目标计算结果不一致，请核对身高、体重、年龄和目标后再保存。","Revisá talla, peso, edad y objetivo antes de guardar."))
        st.stop()

import reliability
root=db.collection("nutrition_v2").document(uid)
entries=root.collection("entries")
weights=root.collection("weights")
profile=ahead.get(root).to_dict()
if profile:
    profile=budgets.safe(profile)          # older profiles may hold a budget below the floor
import legacy as old
@st.cache_resource
def legacy_db():
    return old.client(settings)
legacy=old.bindings(db, settings).get(me["email"])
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
        st.html(f'''<div class="hero"><div class="top"><img class="anim-bob" src="app/static/{companions.pose("light",is_admin,"wave")}" alt="" style="width:112px;height:112px;margin:-10px">
          <div><div style="font-size:1.25rem;font-weight:650">{tr("先认识一下你","Queremos conocerte")}</div>
          <div class="sub">{tr("填几项资料，马上算出你的每日预算和专属首页。以后都能改。","Unos pocos datos para calcular tu meta y armar tu inicio. Podés cambiarlos después.")}</div></div></div></div>''')
    if True:
        with st.form("new_user_form"):
            choose = tr("请选择","Elegí una opción")
            st.markdown(tr("**1 · 你的目标**","**1 · Tu objetivo**"))
            goal = st.selectbox(tr("主要目标","Objetivo"), ["减脂", "营养监测/维持健康", "增肌"], index=None, placeholder=choose, format_func=lambda v: tr(v, OPT[v]))
            st.caption(tr("怀孕、哺乳期，或有糖尿病、肾病、进食障碍等情况，先问医生，不要自己选减脂。",
                          "Si estás embarazada o amamantando, o tenés diabetes, enfermedad renal o un trastorno alimentario, consultá primero a tu médico y no elijas bajar grasa por tu cuenta."))
            st.markdown(tr("**2 · 身体数据**","**2 · Tus datos**"))
            with st.container(key="onb_pairs"):
                left_col, right_col = st.columns(2)
                gender = left_col.selectbox(tr("性别","Sexo"), ["男", "女"], index=None, placeholder=choose, format_func=lambda v: tr(v, OPT[v]))
                age = right_col.number_input(tr("年龄","Edad"), 18, 100, None, placeholder="18–100")
                height = left_col.number_input(tr("身高 (cm)","Altura (cm)"), 100, 250, None, placeholder="cm")
                weight = right_col.number_input(tr("体重 (kg)","Peso (kg)"), 30.0, 200.0, None, step=0.1, placeholder="kg")
            st.markdown(tr("**3 · 日常生活**","**3 · Tu día a día**"))
            activity = st.selectbox(tr("日常活动量（不含专门运动）","Actividad diaria (sin ejercicio)"), ["几乎不运动", "轻度活动", "中度活动"], index=None, placeholder=choose, format_func=lambda v: tr(*ACT_LABEL[v]))
            act_note()
            from plan_page import exclude_picker, NO_PREFS
            exclude = exclude_picker(tr, key="onb_exclude")
            here = zones.device()
            timezone = st.selectbox(tr("所在时区","Zona horaria"), zones.options(here), format_func=lambda z: zones.label(z, tr))
            if here:
                st.caption(tr("已按你的手机自动选好。","Elegida según tu teléfono."))
            import legal
            agreed = legal.consent(tr)
            if st.form_submit_button(tr("生成我的专属方案","Crear mi plan"), type="primary", width="stretch"):
                missing=[name for name,value in ((tr("主要目标","objetivo"),goal),(tr("性别","sexo"),gender),(tr("年龄","edad"),age),(tr("身高","altura"),height),
                                                 (tr("体重","peso"),weight),(tr("日常活动量","actividad diaria"),activity)) if value is None]
                if missing:
                    st.warning(tr("还差：","Falta: ")+tr("、",", ").join(missing))
                elif not agreed:
                    st.warning(tr("请先阅读并勾选隐私同意。不同意就不能保存资料。","Leé y marcá el consentimiento de privacidad. Sin él no podemos guardar tus datos."))
                elif goal=="减脂" and not budgets.may_lose(weight,height):
                    st.warning(me_page.too_thin(tr,weight,height))
                else:
                    bmr, tdee, target, macros = calculate_metrics(gender, weight, height, age, activity, goal)
                    root.create({
                        "gender": gender, "age": age, "height": height, "weight": weight, "activity": activity,
                        "goal": goal, "bmr": bmr, "tdee": tdee, "target": target, "macros": macros,
                        "consent": {"version": legal.VERSION, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "lang": st.session_state.get("lang","zh")},
                        "timezone": timezone, "plan_prefs": dict(NO_PREFS, exclude=exclude),
                        "period": {"is_active": False, "last_start": None, "last_end": None, "cycle_length": 28}
                    })
                    st.rerun()
    st.stop()
u_data=profile
th_key=pick(profile, is_admin)
st.set_page_config(page_icon="static/"+companions.path(companions.chosen(th_key,profile),is_admin))
TH=THEMES[th_key]
draw_header(th_key)
if "imported_msg" in st.session_state:
    n_imp=st.session_state.pop("imported_msg")
    st.success(tr(f"已导入旧档案的 {n_imp} 条历史记录。", f"Se importaron {n_imp} registros del perfil anterior."))
if legacy and profile.get("legacy_imported")!=legacy:
    with st.container(border=True, key="card_legacy"):
        st.markdown(tr(f"**发现你的旧档案「{legacy}」**", f"**Encontramos tu perfil anterior «{legacy}»**"))
        st.caption(tr("导入会把旧版的全部历史饮食和运动记录复制到这里，你现在的资料和新记录不变，旧数据也保持不变。可重复导入，不会重复记账。",
                      "Se copiará todo el historial de comidas y ejercicio. Tu perfil actual y los registros nuevos no cambian; los datos originales tampoco. Repetir la importación no duplica registros."))
        if st.button(tr("导入历史记录","Importar historial"), type="primary", key="import_existing"):
            run_import(False)
zone=profile.get("timezone","Asia/Shanghai")
business_now=qa_local.clock(zone)
today_date=business_now.date()
today_str=today_date.isoformat()
u_goal = u_data.get("goal", "减脂")
st.session_state["_seen"]=(today_date,th_key)
st.session_state["_avatar"]=companions.pose(companions.chosen(th_key,profile),is_admin,"train")
look_ahead(me,today_date,th_key)      # adds only what was not asked for above
users={selected_user:profile}
USERS_COLLECTION="users"
def save_user_data(name,data,collection):
    root.update({"period":data["period"]})

# ================= AI =================
from probe import config, normalized
cfg=settings.get("ai",{})
ai_settings=normalized(settings)
if ai_settings.get("DEEPSEEK_API_KEY"):
    cfg=config(ai_settings["DEEPSEEK_API_KEY"])
AI_LIMIT=int(settings.get("AI_DAILY_LIMIT",30))
usage_doc=root.collection("usage").document(today_str)
def meter(event):
    from google.cloud.firestore import Increment
    import re
    # Count attempts, including retries and responses lacking token details.
    model = re.sub("[^a-zA-Z0-9_-]", "_", str(event["returned_model"]))[:80]
    key = "meter_" + event["route"] + "_" + model
    stats = {k: Increment(event[k]) for k in ("incoming","outgoing","hit","ms","low_usd","high_usd")
             if event.get(k) is not None}
    stats.update(attempts=Increment(1), unpriced=Increment(int("low_usd" not in event)))
    if event.get("rate_date"):
        stats["rate_date"] = event["rate_date"]
    try:
        usage_doc.set({key:stats}, merge=True, timeout=3, retry=None)
    except Exception:
        event["unsynced"] = True
    st.session_state["last_ai_usage"] = event

cfg = dict(cfg or {}, _meter=meter)
def ai_left():
    return max(AI_LIMIT-(ahead.get(usage_doc).to_dict() or {}).get("ai",0),0)
def ai_spend(key):
    return reliability.charge(db,usage_doc,AI_LIMIT,key)

def admin_panel():
    if me.get("role") != "admin":
        st.stop()
    from auth import clean_email, AuthError
    access_review.panel(db, me, invited, settings, tr)
    st.caption(tr("下方为旧邀请名单。已单独批准的用户请在上方暂停权限。","Lista anterior. Suspendé los accesos aprobados desde el panel superior."))
    fixed = sorted({e.lower() for e in settings.get("ALLOWED_EMAILS", [])} | {e.lower() for e in settings.get("ADMIN_EMAILS", [])})
    st.caption(tr("Secrets 里设置的邮箱（只读）：","Correos definidos en Secrets (solo lectura): ")+(", ".join(fixed) or "—"))
    for e in sorted(invited):
        c1_, c2_ = st.columns([4,1])
        c1_.write(e)
        if c2_.button(tr("移除","Quitar"), key="rm_"+e):
            access_doc.set({"emails": sorted(invited - {e})})
            st.rerun()
    with st.form("invite", clear_on_submit=True):
        new_email = st.text_input(tr("新增受邀邮箱","Invitar correo"))
        if st.form_submit_button(tr("添加受邀邮箱","Añadir correo invitado")):
            try:
                access_doc.set({"emails": sorted(invited | {clean_email(new_email)})})
                st.rerun()
            except AuthError:
                st.warning(tr("邮箱格式不正确。","El correo no es válido."))
    st.markdown(tr("**收不到验证邮件**","**No llega el correo de verificación**"))
    st.caption(tr("对方注册后收不到验证邮件时，确认邮箱确实是本人的，再在这里标记为已验证，对方就能直接登录。",
                  "Si alguien no recibe el correo de verificación, confirma que el correo es suyo y márcalo aquí para que pueda entrar."))
    from login import vouched as _vouched, set_vouched as _set_vouched
    _v=_vouched(db)
    for e in sorted(_v):
        v1_,v2_=st.columns([4,1])
        v1_.write(""+e)
        if v2_.button(tr("撤销","Quitar"), key="unvouch_"+e):
            _set_vouched(db, _v-{e}); st.rerun()
    with st.form("vouch", clear_on_submit=True):
        ve=st.text_input(tr("标记为已验证的邮箱","Correo a marcar como verificado"))
        if st.form_submit_button(tr("标记已验证","Marcar verificado")):
            try:
                em=clean_email(ve)
                if em in {e.lower() for e in settings.get("ADMIN_EMAILS", [])}:
                    st.warning(tr("管理员须通过邮箱验证。","Los administradores deben verificar su correo."))
                    st.stop()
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
    current=old.bindings(db, settings)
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

# ================= 导航 =================
ui.follow_today(st.session_state, today_date.isoformat())
page = ui.nav(tr)
ui.said()
with st.container(key="topsync" if page!="me" else "mesync"):
    ui.refresh_control(tr)
import zoneinfo
hour = business_now.hour
import portion_memory
if st.session_state.pop("portion_changed", None) == portion_memory.token(uid):
    st.success(tr("常用量已更新，饮食记录未变。记账前请重新核对用量。","Preferencias actualizadas. El diario no cambió. Revisá las cantidades antes de registrar."))
ctx = dict(db=db, root=root, entries=entries, weights=weights, profile=profile, me=me, tr=tr, th_key=th_key, T=TH,
           today=today_date, zone=zone, hour=hour, lang=st.session_state.get("lang","zh"), macros=u_data.get("macros", {"protein": 80, "carbs": 150, "fat": 40}),
           cfg=cfg, ai_left=ai_left, ai_spend=ai_spend, ai_limit=AI_LIMIT, metrics=calculate_metrics, sign_out=sign_out,
           language_picker=language_picker, admin_panel=admin_panel, auth_key=settings["FIREBASE_WEB_API_KEY"])

if page=="plan":
    import plan_page
    plan_page.render(root, entries, profile, th_key, tr, ctx["lang"], today_date,
                     dict(cfg=cfg, ask=ask, left=ai_left(), spend=ai_spend), photos=dish_photos_cached(db), admin=is_admin)
    stage.done()
    st.stop()
if page=="diary":
    import diary_page
    diary_page.render(ctx)
    stage.done()
    st.stop()
if page=="me":
    import me_page
    me_page.render(ctx)
    stage.done()
    st.stop()

# today / record / trend share the month of entries
import home_page, quick
day_key="daysel"
def day_sub(chosen):
    wd=ui.WEEKDAYS[chosen.weekday()]
    return tr(f"{chosen.month}月{chosen.day}日 · 周{wd[0]}", f"{chosen.day}/{chosen.month} · {wd[1]}")
def to_diary(chosen):
    st.button(tr("回到日记","Volver al diario"),key="to_diary",type="tertiary",on_click=ui.turn,args=("diary",),
              kwargs=dict(diary_day=chosen.isoformat(),diary_week=-((quick.monday(today_date)-quick.monday(chosen)).days//7)))
if page=="rec":
    chosen=ui.day_head(today_date, tr, day_key, lambda x: (tr("记一笔","Registrar") if x==today_date else tr("补录","Registro anterior"), day_sub(x)), to_diary)
else:
    chosen=today_date          # past days live in the diary
    if page=="today":
        nickname=display_name(profile,me["email"])
        with st.container(key="dayhead"):
            st.html(ui.head(tr(f"{ui.greeting(tr,hour)}，{nickname}",f"{ui.greeting(tr,hour)}, {nickname}"), day_sub(today_date)))
day=chosen.isoformat()
ctx["day"]=day
st.session_state["_day"]=day
try:
    rows_raw=reliability.read_entries(entries,today_date,chosen,page,th_key)
except Exception:
    st.warning(tr("记录暂时无法读取。请检查网络后重试，避免重复录入。","No se pudieron cargar los registros. Comprobá la conexión antes de volver a registrar."))
    if st.button(tr("重新加载","Reintentar")):
        st.rerun()
    st.stop()
ctx["removed"]={k:r for k,r in rows_raw.items() if r.get("removed") and r["date"]==day}
rows_all={k:nutrition.with_food_tags(r) for k,r in rows_raw.items() if not r.get("removed")}
ctx["rows_all"]=rows_all
ctx["photos"]=dish_photos_cached(db) if page in ("today","idea") else {}

is_period=False
if page=="today":
    ctx["hero_slot"]=st.container(key="heroslot")      # the scene stays under the page head; the period panel comes after it
    zones.ask(root,profile,tr)
if page=="today" and u_data.get("gender")=="女":
    with st.expander(tr("生理期", "Ciclo menstrual"), expanded=bool((u_data.get("period") or {}).get("is_active"))):
        is_period = False
        if u_data.get('gender') == '女':
            # 安全获取并初始化 period 字段，确保不会因历史遗留问题丢失
            needs_save = False
            if 'period' not in u_data:
                u_data['period'] = {"is_active": False, "last_start": None, "last_end": None, "cycle_length": 28}
                needs_save = True
        
            p_data = u_data['period']
        
        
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
                    st.error(tr(f"**您当前正处于生理期（第 {days_in} 天）。** 可在下方自行调整预算。",f"**Estás en el día {days_in} del período.** Puedes ajustar la meta abajo."))
                    st.info(tr("**每日确认**：今天大姨妈走了吗？如果已经彻底干净，请点击下方按钮恢复正常追踪。","**Confirmación diaria**: ¿ya terminó el período? Si es así, pulsa el botón de abajo."))
                else:
                    st.error(tr(f"**您当前正处于生理期（第 {days_in} 天）。**",f"**Estás en el día {days_in} del período.**"))
                    st.warning(tr("您的生理期记录已经超过 7 天啦！如果大姨妈已经彻底离开，请千万记得点击下方按钮结束本次记录哦！","El registro ya supera los 7 días. Si el período terminó, ciérralo con el botón de abajo."))
                
                if st.button(tr("确认大姨妈已彻底结束","El período terminó"), key=f"p_end_{selected_user}_{today_str}"):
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
                        st.info(tr(f"距离下一次生理期预计还有 **{days_left}** 天。",f"Faltan unos **{days_left}** días para el próximo período."))
                    elif 0 < days_left <= 3:
                        st.warning(tr(f"**倒计时提醒**：距离下次生理期仅剩 **{days_left}** 天！预测仅供参考。",f"Faltan solo **{days_left}** días para el próximo período (estimación)."))
                    else:
                        st.error(tr(f"**到期确认**：预计生理期已经到了 (已延迟 {abs(days_left)} 天)。您的姨妈来了吗？",f"El período estimado ya llegó ({abs(days_left)} días de atraso). ¿Comenzó?"))
                
                    if st.button(tr("是的，大姨妈今天来了","Sí, comenzó hoy"), key=f"p_start_{selected_user}_{today_str}"):
                        p_data['is_active'] = True
                        p_data['last_start'] = today_str
                        users[selected_user]['period'] = p_data
                        save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                        st.rerun()
                else:
                    st.info(tr("首次使用，当您大姨妈来临之际请在此标记，系统将自动开启下月的循环提醒。","Primera vez: marca aquí cuando comience el período y se activarán los recordatorios."))
                    if st.button(tr("标记今天生理期开始","Marcar inicio hoy"), key=f"p_first_{selected_user}_{today_str}"):
                        p_data['is_active'] = True
                        p_data['last_start'] = today_str
                        users[selected_user]['period'] = p_data
                        save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                        st.rerun()
                is_period = False
            
            # 如果是老用户强行补齐字段，顺手保存一下防丢失
            if needs_save:
                save_user_data(selected_user, users[selected_user], USERS_COLLECTION)

if is_period and chosen==today_date:
    bonus_saved = profile.get("bonus_day")==today_str
    bonus = st.checkbox(tr("生理期：今日预算增加 150 kcal","Período: sumar 150 kcal a la meta de hoy"), value=bonus_saved, key="bonus"+today_str)
    if bonus != bonus_saved:
        root.update({"bonus_day": today_str if bonus else None})
        profile["bonus_day"] = today_str if bonus else None
target=base(profile,day)
d=home_page.day_data(rows_all, day, profile, target)

if page=="today":
    home_page.render(ctx, d)
elif page=="idea":
    import ideas_page
    ideas_page.render(ctx, d)
elif page=="rec":
    import record_page
    record_page.render(ctx, d)
else:
    import trends_page
    trends_page.render(ctx)
stage.done()
warm.slow(page,_started)

