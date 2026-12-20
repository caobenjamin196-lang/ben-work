import streamlit as st
import json
import os
import datetime
import re
import base64
import time
from PIL import Image
import firebase_admin
from firebase_admin import credentials, firestore
# ================= 🚨 页面配置 =================
st.set_page_config(page_title="🍏 AI 减脂与营养监督", layout="wide", initial_sidebar_state="auto")
from core import account,local_day,month,legacy_days,summary,validate,ask,MEALS,FIELDS
import io
from streamlit.errors import StreamlitSecretNotFoundError
try:
    ready = "auth" in st.secrets and ("firebase" in st.secrets or "FIREBASE_JSON" in st.secrets)
except (StreamlitSecretNotFoundError, FileNotFoundError):
    ready = False
if not ready:
    from preview import demo
    demo()
    from probe import run
    try: run()
    except StreamlitSecretNotFoundError: pass
    st.stop()
if not st.user.is_logged_in:
    st.title("饮食日记")
    if st.button("登录个人账户"): st.login()
    st.stop()
if st.sidebar.button("退出登录"):
    st.session_state.clear()
    st.logout()
    st.stop()
try:
    uid,selected_user=account(st.user.get("iss"),st.user.get("sub"),dict(st.secrets.get("bindings",{})))
except PermissionError as e:
    st.warning("内测账号尚未绑定。请将以下编号交给管理员核验。")
    st.code(str(e))
    st.stop()
except ValueError:
    st.error("登录服务未提供完整身份标识")
    st.stop()
if st.session_state.get("owner")!=uid:
    st.session_state.clear()
    st.session_state.owner=uid
# ================= 读取图片/视频并转为 Base64 =================
def get_base64_media(filename):
    local_path = os.path.join(os.path.dirname(__file__), filename)
    if os.path.exists(local_path):
        with open(local_path, "rb") as f:
            return base64.b64encode(f.read()).decode('utf-8')
    
    mac_path = os.path.expanduser(f"~/Desktop/{filename}")
    if os.path.exists(mac_path):
        with open(mac_path, "rb") as f:
            return base64.b64encode(f.read()).decode('utf-8')
            
    return ""

# 加载边角装饰图片及加载动画素材
dog_gif_b64 = get_base64_media("dog.gif")
dog1_jpg_b64 = get_base64_media("dog 1.jpeg")

# ================= 动态背景与边缘虚化遮罩注入 =================
def inject_dynamic_bg(weekday_index):
    bg_filenames = ["dog 4.jpg", "dog 5.jpg", "dog 5.gif", "dog 6.gif", "dog 8.gif", "dog 9.gif", "dog 10.gif"]
    safe_index = weekday_index % 7 
    current_bg_filename = bg_filenames[safe_index]
    current_bg_b64 = get_base64_media(current_bg_filename)
    
    if current_bg_b64:
        bg_mime_type = "image/gif" if current_bg_filename.endswith(".gif") else "image/jpeg"
        st.markdown(f'''
        <style>
            div.stApp {{ background: transparent !important; }}
            .dynamic-bg {{
                position: fixed; top: 0; left: 0; right: 0; bottom: 0;
                background-image: url("data:{bg_mime_type};base64,{current_bg_b64}");
                background-size: cover; background-position: center; background-repeat: no-repeat;
                opacity: 0.85; z-index: -2;
            }}
            /* 边缘虚化遮罩 */
            .bg-vignette {{
                position: fixed; top: 0; left: 0; right: 0; bottom: 0;
                background: radial-gradient(circle, rgba(247,249,252,0) 20%, rgba(247,249,252,0.95) 100%);
                z-index: -1; pointer-events: none;
            }}
        </style>
        <div class="dynamic-bg"></div>
        <div class="bg-vignette"></div>
        ''', unsafe_allow_html=True)

# ================= 全局 CSS 深度优化 =================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Nunito:wght@600;700;800;900&family=Varela+Round&display=swap');
    
    html, body, div:not([class*="icon"]), p, span:not([class*="icon"]), label {
        font-family: 'Nunito', 'Varela Round', 'PingFang SC', 'Microsoft YaHei', sans-serif;
        color: #1f2937; 
    }
    
    .material-symbols-rounded, .material-icons, [data-testid="stIconMaterial"] {
        font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
    }
    
    h1, h2, h3, h4, h5, h6 {
        font-weight: 900 !important;
        color: #111827 !important;
        letter-spacing: 0.5px;
        font-family: 'Nunito', 'Varela Round', 'PingFang SC', sans-serif;
    }

    p, .stMarkdown { font-weight: 700; }
    strong { font-weight: 900 !important; color: #065f46 !important; }

    .stApp > header { background-color: transparent !important; }
    
    .stApp .main .block-container {
        background: rgba(255, 255, 255, 0.93) !important;
        border-radius: 28px !important; 
        padding: 3rem 2rem !important;
        box-shadow: 0 10px 40px 0 rgba(31, 38, 135, 0.22) !important;
        backdrop-filter: blur(25px) !important;
        -webkit-backdrop-filter: blur(25px) !important;
        border: 2px solid rgba(255, 255, 255, 0.7) !important;
        max-width: 1200px !important;
        margin-top: 2rem !important;
        z-index: 10;
        position: relative;
    }
    
    section[data-testid="stSidebar"] { background-color: rgba(255, 255, 255, 0.96) !important; z-index: 100;}
    div[data-testid="stMetricValue"] { color: #059669; font-weight: 900 !important; font-size: 2.3rem !important;}
    div[data-testid="stMetricLabel"] { font-weight: 800 !important; color: #4b5563 !important; }
    
    .stButton > button, [data-testid="stFileUploader"] button {
        background: linear-gradient(135deg, #10b981 0%, #059669 100%) !important;
        color: white !important; 
        border: 1px solid rgba(255,255,255,0.4) !important; 
        border-radius: 20px !important; 
        padding: 0.6rem 1rem !important; 
        font-weight: 800 !important; 
        font-size: 1.05rem !important;
        transition: all 0.3s ease !important;
        box-shadow: inset 0 2px 4px rgba(255,255,255,0.4), 0 4px 8px rgba(16,185,129,0.3) !important;
        text-shadow: 0 1px 2px rgba(0,0,0,0.2) !important;
    }
    .stButton > button:hover, [data-testid="stFileUploader"] button:hover { 
        transform: translateY(-3px) scale(1.02) !important; 
        box-shadow: inset 0 2px 4px rgba(255,255,255,0.5), 0 10px 20px -3px rgba(16,185,129,0.45) !important; 
        color: white !important;
    }

    [data-testid="stFileUploaderDropzone"] {
        background: rgba(240, 253, 244, 0.6) !important;
        border: 2px dashed #10b981 !important;
        border-radius: 20px !important;
    }
    
    .info-box {
        background-color: #f0f9ff; color: #0369a1; padding: 18px;
        border-radius: 18px; font-size: 1.05rem; line-height: 1.6; margin-bottom: 20px;
        border-left: 8px solid #0ea5e9;
        font-weight: 700;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    }
    .period-box {
        background-color: #fff1f2; color: #be185d; padding: 18px;
        border-radius: 18px; font-size: 1.05rem; line-height: 1.6; margin-bottom: 20px;
        border-left: 8px solid #f43f5e;
        font-weight: 700;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    }
    .bg-pet-left { position: fixed; bottom: 10px; left: 10px; width: 350px; opacity: 0.25; z-index: 0; pointer-events: none; }
    .bg-pet-right { position: fixed; bottom: 10px; right: 10px; width: 350px; opacity: 0.25; z-index: 0; pointer-events: none; }
</style>
""", unsafe_allow_html=True)

if dog_gif_b64:
    st.markdown(f'<img src="data:image/gif;base64,{dog_gif_b64}" class="bg-pet-left">', unsafe_allow_html=True)
if dog1_jpg_b64:
    st.markdown(f'<img src="data:image/jpeg;base64,{dog1_jpg_b64}" class="bg-pet-right">', unsafe_allow_html=True)

# ================= ☁️ 云端数据库持久化 (Firebase Firestore) =================
if not firebase_admin._apps:
    from probe import firebase_config, normalized
    cert_dict = firebase_config(normalized(st.secrets))
    cred = credentials.Certificate(cert_dict)
    firebase_admin.initialize_app(cred)

db = firestore.client()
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

st.title("饮食日记")
root=db.collection("nutrition_v2").document(uid)
entries=root.collection("entries")
weights=root.collection("weights")
profile=root.get().to_dict()
if profile is None:
    st.info("首次启用时会复制已绑定档案和历史饮食，旧版保持只读。")
    if db.collection("users").document(selected_user).get().exists and st.button("导入我的旧档案"):
        old=db.collection("users").document(selected_user).get().to_dict()
        if not old:
            st.warning("没有找到旧档案，可在下方新建。")
            st.stop()
        history=db.collection("records").document(selected_user).get().to_dict() or {}
        imported=list(legacy_days(history))
        for i in range(0,len(imported),300):
            batch=db.batch()
            for j,row in enumerate(imported[i:i+300],i):
                batch.set(entries.document("legacy-"+str(j)),row)
            batch.commit()
        root.create(old)
        st.rerun()
    if db.collection("users").document(selected_user).get().exists:
        st.stop()
    with st.sidebar:
        with st.form("new_user_form"):
            new_name = selected_user
            users = {}
            gender = st.selectbox("性别", ["男", "女"])
            timezone = st.selectbox("所在时区", ["Asia/Shanghai", "America/Montevideo", "America/New_York", "Europe/London"])
            goal = st.selectbox("主要目标", ["减脂", "营养监测/维持健康", "增肌"])
            height = st.number_input("身高 (cm)", 100, 250, 170)
            age = st.number_input("年龄", 18, 100, 25)
            weight = st.number_input("体重 (kg)", 30.0, 200.0, 65.0, step=0.1)
            activity = st.selectbox("日常活动量", ["几乎不运动", "轻度活动", "中度活动"])
            
            if st.form_submit_button("💾 生成专属方案") and new_name:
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
with st.sidebar:
    zones=["Asia/Shanghai","America/Montevideo","America/New_York","Europe/London"]
    zone=profile.get("timezone",zones[0])
    if zone not in zones: zones.append(zone)
    tz=st.selectbox("记账时区",zones,index=zones.index(zone))
    if tz!=zone and st.button("确认切换时区"):
        root.update({"timezone":tz})
        st.rerun()
    today_date=local_day(zone)
    today_str=today_date.isoformat()
    current_weekday=today_date.weekday()
    if profile:
        u_data = users[selected_user]
        u_goal = u_data.get("goal", "减脂")
        u_bmr = u_data.get("bmr", int(10*u_data['weight'] + 6.25*u_data['height'] - 5*u_data['age'] + (5 if u_data['gender']=="男" else -161)))
        macros = u_data.get("macros", {"protein": int(u_data['weight']*1.5), "carbs": 150, "fat": int(u_data['weight']*1.0)})
        
        st.info(f"🦸 **{selected_user}** | 🎯 {u_goal}\n\n"
                f"📏 {u_data['height']}cm | ⚖️ {u_data['weight']}kg\n\n"
                f"🫀 基础代谢 (BMR): {u_bmr} kcal\n"
                f"🔥 维持热量 (TDEE): {u_data.get('tdee', 0)} kcal\n"
                f"🍽️ 今日限额: **{u_data.get('target', 0)}** kcal")
    with st.form("weight"):
        kg=st.number_input("今日体重 kg",30.,300.,float(profile["weight"]),step=.1)
        if st.form_submit_button("保存体重并重算"):
            b,t,g,m=calculate_metrics(profile["gender"],kg,profile["height"],profile["age"],profile["activity"],u_goal)
            batch=db.batch()
            batch.update(root,dict(weight=kg,bmr=b,tdee=t,target=g,macros=m))
            batch.set(weights.document(today_str),dict(kg=kg))
            batch.commit()
            st.rerun()
    points={d.id:d.to_dict()["kg"] for d in weights.stream()}
    if points:
        dates=sorted(points)
        st.line_chart({"日期":dates,"体重":[points[d] for d in dates]},x="日期",y="体重")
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
        
        st.markdown("### 🌸 生理期智能追踪")
        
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
                st.error(f"🩸 **您当前正处于生理期（第 {days_in} 天）。** 可在下方自行调整预算。")
                st.info("🌸 **每日确认**：今天大姨妈走了吗？如果已经彻底干净，请点击下方按钮恢复正常追踪。")
            else:
                st.error(f"🩸 **您当前正处于生理期（第 {days_in} 天）。**")
                st.warning("🌸 您的生理期记录已经超过 7 天啦！如果大姨妈已经彻底离开，请千万记得点击下方按钮结束本次记录哦！")
                
            if st.button("✅ 确认大姨妈已彻底结束", key=f"p_end_{selected_user}_{today_str}"):
                p_data['is_active'] = False
                p_data['last_end'] = today_str
                users[selected_user]['period'] = p_data
                save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                st.success("已记录，系统恢复正常追踪模式！")
                st.rerun()
            is_period = True
        else:
            if p_data.get('last_start'):
                last_start_dt = datetime.datetime.strptime(p_data['last_start'], "%Y-%m-%d").date()
                next_start_dt = last_start_dt + datetime.timedelta(days=p_data['cycle_length'])
                days_left = (next_start_dt - today_date).days
                
                if days_left > 3:
                    st.info(f"⏳ 距离下一次生理期预计还有 **{days_left}** 天。")
                elif 0 < days_left <= 3:
                    st.warning(f"⚠️ **倒计时提醒**：距离下次生理期仅剩 **{days_left}** 天！预测仅供参考。")
                else:
                    st.error(f"🚨 **到期确认**：预计生理期已经到了 (已延迟 {abs(days_left)} 天)。您的姨妈来了吗？")
                
                if st.button("🩸 是的，大姨妈今天来了", key=f"p_start_{selected_user}_{today_str}"):
                    p_data['is_active'] = True
                    p_data['last_start'] = today_str
                    users[selected_user]['period'] = p_data
                    save_user_data(selected_user, users[selected_user], USERS_COLLECTION)
                    st.rerun()
            else:
                st.info("首次使用，当您大姨妈来临之际请在此标记，系统将自动开启下月的循环提醒。")
                if st.button("🩸 标记今天生理期开始", key=f"p_first_{selected_user}_{today_str}"):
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
    chosen=st.date_input("记账日期（可补录）",today_date,max_value=today_date,key="day"+zone+today_str)
    if chosen==today_date and is_period and st.checkbox("今日预算增加 150 kcal"): target+=150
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
    st.caption("使用当前目标作参考，运动单列，不自动增加预算。")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"🎯 预算 ({u_data.get('goal', '减脂')})", f"{target} kcal")
    c2.metric("🍔 摄入 (饮食)", f"{consumed} kcal", delta_color="inverse")
    c3.metric("🏃 消耗 (运动)", f"{burned} kcal")
    c4.metric("⚖️ 结余 (剩余可吃)", f"{remaining} kcal", delta_color="normal" if remaining >= 0 else "inverse")
    st.progress(min(max(consumed / (target + 0.001), 0.0), 1.0))
    
    target_macros = u_data.get('macros', {"protein": 80, "carbs": 150, "fat": 40})
    st.markdown("**🥗 核心营养素达标监控**")
    m1, m2, m3 = st.columns(3)
    with m1:
        st.caption(f"🍗 蛋白质 ({p_sum}/{target_macros['protein']}g)")
        st.progress(min(p_sum/(target_macros['protein']+0.01), 1.0))
    with m2:
        st.caption(f"🍚 碳水 ({c_sum}/{target_macros['carbs']}g)")
        st.progress(min(c_sum/(target_macros['carbs']+0.01), 1.0))
    with m3:
        st.caption(f"🥑 脂肪 ({f_sum}/{target_macros['fat']}g)")
        st.progress(min(f_sum/(target_macros['fat']+0.01), 1.0))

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
st.subheader("记一笔")
kinds={**MEALS,"exercise":"运动"}
kind=st.radio("类型",list(kinds),format_func=kinds.get,horizontal=True)
ex=kind=="exercise"
scope=day+kind
info=st.text_input("描述（支持中文或西语）",key="desc"+scope,max_chars=400)
photos=[] if ex else st.file_uploader("最多三张，每张不超过 10 MB",type=["jpg","jpeg","png","webp"],accept_multiple_files=True,key="photo"+scope)
channel="vision" if photos else "text"
vendor=cfg.get(channel,{}).get("provider","未配置")
st.caption(f"估算将发送描述及所选照片给 {vendor}。可跳过 AI 直接手填。")
if st.button("AI 估算",disabled=not cfg.get(channel)):
    try:
        if not (info.strip() or photos) or len(photos)>3: raise ValueError
        fmt="food（运动名称）, burned（消耗千卡）" if ex else "food（菜名、份量）, calories（千卡）, protein, carbs, fat（克）"
        prompt="辨认中国或乌拉圭常见食物或运动。只返回 JSON 对象，字段："+fmt+"，food 为中文，其余为数字。无法判断返回 {}。用户描述："+info
        raw=ask(cfg,prompt,[compress(p) for p in photos])
        result=validate(json.loads(raw.removeprefix("```json").removesuffix("```").strip()),ex)
        st.session_state.draft=(scope,result)
        st.session_state.version=st.session_state.get("version",0)+1
    except Exception:
        st.session_state.pop("draft",None)
        st.session_state.version=st.session_state.get("version",0)+1
        st.warning("未能估算，请检查输入或手填。已有流水未变。")
def editor(key,r,kind,doc=None):
    exercise=kind=="exercise"
    with st.form(key):
        values={"food":st.text_input("项目及份量",value=r.get("food",""),max_chars=400,key=key+"food")}
        labels={"burned":"消耗 kcal"} if exercise else dict(zip(FIELDS,["热量 kcal","蛋白质 g","碳水 g","脂肪 g"]))
        for f,label in labels.items():
            values[f]=st.number_input(label,0.,50000.,float(r.get(f,0)),key=key+f)
        save=st.form_submit_button("保存修改" if doc else "确认新增")
        if save:
            try: item=validate(values,exercise)
            except (KeyError,ValueError):
                st.warning("请填写内容和有效的热量数值。")
                return
            if doc:
                entries.document(doc).update(item)
            else:
                entries.document().create(dict(item,date=day,kind=kind))
                st.session_state.pop("draft",None)
                st.session_state.version=st.session_state.get("version",0)+1
            st.rerun()
draft_key,draft=st.session_state.get("draft",("",{}))
editor("new"+scope+str(st.session_state.get("version",0)),draft if draft_key==scope else {"food":info},kind)
st.subheader("当日流水")
for doc,r in today.items():
    with st.expander(f'{kinds[r["kind"]]} · {r["food"]} · {r.get("calories",r.get("burned"))} kcal'):
        editor("edit"+doc,r,r["kind"],doc)
        if st.checkbox("确认移除这笔记录",key="check"+doc) and st.button("移至回收站",key="remove"+doc):
            entries.document(doc).update({"removed":True})
            st.rerun()
with st.expander("当天回收站"):
    for doc,r in removed.items():
        if st.button("恢复 "+r["food"],key="restore"+doc):
            entries.document(doc).update({"removed":False})
            st.rerun()
st.subheader("营养回顾")
st.caption("仅发送所选时段的每日营养合计给 "+cfg.get("text",{}).get("provider","未配置")+"。未记录不等于零摄入。")
for title,data in [("当日",{day:totals[day]} if day in totals else {}),(day[:7],totals)]:
    if st.button(title+" AI 回顾",disabled=not data or not cfg.get("text")):
        try:
            report=ask(cfg,"仅按已记录的天数总结营养趋势，说明缺失和估算局限，不做诊断。每日千卡及蛋白质、碳水、脂肪克数："+json.dumps(data))
            st.text(report)
        except Exception: st.warning("回顾暂不可用，饮食记录不受影响。")
