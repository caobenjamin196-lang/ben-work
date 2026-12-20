"""Owner-only, opt-in checks. Synthetic data only."""
import hmac
import io
import json
import time
from urllib.error import HTTPError
from core import ask, validate

def config(key):
    channel=dict(provider="deepseek",model="deepseek-flash",key=key)
    return dict(text=channel,vision=channel)

def allowed(expected, supplied):
    return len(expected)>=20 and hmac.compare_digest(expected.encode(),supplied.encode())

def run():
    import streamlit as st
    try:
        settings=normalized(st.secrets)
        token=settings.get("TEST_TOKEN","")
        key=settings.get("DEEPSEEK_API_KEY","")
    except FileNotFoundError:
        return
    db_status="missing"
    if "FIREBASE_JSON" in st.secrets or "firebase" in st.secrets:
        try:
            firebase_config(normalized(st.secrets))
            db_status="parsed"
        except Exception:
            db_status="invalid"
    token_ok=isinstance(token,str) and len(token)>=20
    print(f"Nutrition preflight: token_ok={token_ok} ai_ok={bool(key)} db={db_status}",flush=True)
    if not token_ok:
        return
    with st.expander("管理员 · 接口与数据库验证"):
        st.caption("测试库仅读写专用样例，不调用 AI。DeepSeek 联合测试计费两次，单项一次。")
        with st.form("probe",clear_on_submit=True):
            pwd=st.text_input("测试口令",type="password")
            mode=st.radio("样例",["测试库读写"]+(["西语和图片联合测试","中文","Español","图片读数"] if key else []))
            submit=st.form_submit_button("执行一次测试")
        if not submit: return
        if not allowed(token,pwd):
            st.warning("口令不匹配")
            return
        if mode=="测试库读写":
            db_check(st)
            return
        for sample in (["Español","图片读数"] if mode=="西语和图片联合测试" else [mode]):
            with st.spinner(sample):
                check(st, key, sample)

def check(st,key,mode):
        from PIL import Image, ImageDraw
        photos=[]
        if mode=="图片读数":
            buf=io.BytesIO()
            img=Image.new("RGB",(640,160),"white")
            ImageDraw.Draw(img).text((30,45),"Energy: 237 kcal",fill="black",font_size=56)
            img.save(buf,format="JPEG")
            photos=[buf.getvalue()]
            prompt='Read the energy label. Return only JSON with key calories and a numeric value.'
        else:
            food="150 克熟米饭和一个水煮蛋" if mode=="中文" else "150 g de arroz cocido y un huevo duro"
            prompt="估算以下食物营养。只返回 JSON 对象，food 为名称，calories 为千卡，protein、carbs、fat 为克，数值不要带单位。"+food
        start=time.monotonic()
        try:
            result=ask(config(key),prompt,photos)
            data=json.loads(result.removeprefix("```json").removesuffix("```").strip())
            if photos:
                if data["calories"]!=237: raise ValueError
                record={"calories":237}
            else: record=validate(data)
        except HTTPError as e:
            st.error(f"DeepSeek HTTP {e.code}。请检查密钥、余额、模型权限或限流。")
        except (TimeoutError,OSError):
            st.error("网络连接失败或超时，请稍后检查。")
        except (ValueError,KeyError,TypeError,IndexError,AttributeError):
            st.error("返回内容未通过格式或图片读数校验。")
        else:
            st.success(f"{mode} 通过 · {time.monotonic()-start:.1f} 秒。仅验证接口与返回结构。")
            st.json(record)

PROJECT = "ben-nutrition-test"

def roundtrip(db):
    import secrets
    if db.project != PROJECT:
        raise ValueError("project")
    tests=db.collection("integration_checks")
    source=tests.document("console_smoke").get(timeout=10).to_dict() or {}
    if source.get("sample") != "arroz-200-demo":
        raise ValueError("fixture")
    ref=tests.document("streamlit_smoke")
    data={"sample":source["sample"],"run_id":secrets.token_hex(12)}
    ref.set(data,merge=True,timeout=10)
    actual=ref.get(timeout=10).to_dict() or {}
    return all(actual.get(k)==v for k,v in data.items())

def firebase_config(secrets):
    raw=secrets.get("FIREBASE_JSON")
    creds=json.loads(raw) if raw else dict(secrets["firebase"])
    if not isinstance(creds,dict) or creds.get("project_id")!=PROJECT or creds.get("client_email")!="nutrition-streamlit-test@ben-nutrition-test.iam.gserviceaccount.com":
        raise ValueError("Wrong service account")
    if creds.get("type")!="service_account" or creds.get("token_uri")!="https://oauth2.googleapis.com/token":
        raise ValueError("Invalid configuration")
    return creds

def db_check(st):
    if not ("firebase" in st.secrets or "FIREBASE_JSON" in st.secrets):
        st.warning("尚未配置测试库凭据。")
        return
    try:
        try:
            creds=firebase_config(normalized(st.secrets))
        except (ValueError,KeyError,TypeError):
            st.error("请核对 JSON 格式和测试专用账号。")
            return
        from google.cloud import firestore
        from google.oauth2.service_account import Credentials
        db=firestore.Client(project=PROJECT,credentials=Credentials.from_service_account_info(creds))
        try:
            passed=roundtrip(db)
        finally:
            db.close()
        if passed: st.success("测试库通过 · 样例匹配、写入及本次回读均成功。")
        else: st.error("回读与本次写入不符。")
    except Exception:
        st.error("测试失败。请核对测试库权限、样例和凭据。")

def normalized(source):
    """Accept a misplaced pair of standalone assignments only with verified test credentials."""
    import re
    raw=source.get("FIREBASE_JSON","")
    if not isinstance(raw,str) or not raw or "TEST_TOKEN" in source or "DEEPSEEK_API_KEY" in source:
        return source
    parsed={}
    rest=[]
    for line in raw.splitlines():
        m=re.fullmatch(r"""\s*(DEEPSEEK_API_KEY|TEST_TOKEN)\s*=\s*(["'])([^"'\r\n]+)\2\s*""",line)
        if not m:
            rest.append(line)
        elif m[1] in parsed:
            return source
        else:
            parsed[m[1]]=m[3]
    if len(parsed)!=2 or len(parsed['TEST_TOKEN'])<20 or not parsed['DEEPSEEK_API_KEY'].startswith('sk-'):
        return source
    parsed['FIREBASE_JSON']='\n'.join(rest)
    try:
        firebase_config(parsed)
    except (ValueError,TypeError,KeyError):
        return source
    return parsed
