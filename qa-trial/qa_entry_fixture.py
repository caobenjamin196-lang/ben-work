"""Streamlit component fixture for CI only. No sign-in, credentials or database."""
import streamlit as st
import home_page
import ui

st.set_page_config(layout="centered")
theme = next(iter(ui.THEMES))
st.markdown("\n".join(line.strip() for line in ui.css(theme).splitlines()), unsafe_allow_html=True)
es = st.query_params.get("lang") == "es"
tr = lambda zh, spanish: spanish if es else zh
labels = ("Foto", "Texto", "Repetir", "Etiqueta", "Casera", "Manual") if es else (
    "拍照", "文字", "常吃", "标签", "家常菜", "手填")
modes = dict(zip(ui.REC_MODES, labels))
with st.container(key="recmode"), st.container(key="rm_" + "_".join(modes)):
    mode = st.segmented_control("input", list(modes), format_func=modes.get, key="rec_mode",
                                label_visibility="collapsed")
st.caption("selected-" + str(mode))
items = [dict(food=tr("煮鸡蛋", "Huevo")), dict(food=tr("西红柿", "Tomate"))]
home_page.m_meals(dict(tr=tr, T=ui.palette(theme), photos={}),
                  dict(rows=items, by_meal=dict(breakfast=items, lunch=[], dinner=[], snacks=[], exercise=[])))
