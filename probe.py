"""Owner-only, opt-in checks. No database, personal photos or profile data."""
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
        token=st.secrets.get("TEST_TOKEN","")
        key=st.secrets.get("DEEPSEEK_API_KEY","")
    except FileNotFoundError:
        return
    if not key or len(token)<20:
        return
    with st.expander("管理员 · DeepSeek 接口验证"):
        st.caption("仅使用固定示例。联合测试发起两次计费请求，单项一次，结果不会入账。")
        with st.form("probe",clear_on_submit=True):
            pwd=st.text_input("测试口令",type="password")
            mode=st.radio("样例",["西语和图片联合测试","中文","Español","图片读数"])
            submit=st.form_submit_button("执行一次测试")
        if not submit: return
        if not allowed(token,pwd):
            st.warning("口令不匹配")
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
