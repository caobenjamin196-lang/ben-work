"""Offline UI for regression only. No login, records, external model or storage."""
import streamlit as st
import regional_catalog
import cn_index

st.set_page_config(page_title="Nutrition QA",layout="centered")
lang=st.radio("Language",["中文","Español"],horizontal=True)
def tr(zh,es):
    return zh if lang=="中文" else es
st.caption(tr("隔离预览 · 只用模拟数据","Solo pruebas con datos simulados"))
mode=st.radio(tr("菜品","Platos"),["Latinoamérica","中国"],horizontal=True)
if mode=="Latinoamérica":
    regional_catalog.panel(st,tr,"latam_qa_")
else:
    cn_index.panel(st,tr,"cn_qa_")
