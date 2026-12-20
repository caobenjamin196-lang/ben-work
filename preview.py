import streamlit as st
from core import local_day, summary

def demo():
    es=st.sidebar.radio("语言 · Idioma",["中文","Español"])=="Español"
    def tr(c,s): return s if es else c
    st.title(tr("饮食日记","Diario de comidas"))
    st.info(tr("内测演示 · 仅使用示例，刷新后重置。未连接 AI 和数据库。","Demostración con ejemplos. Se reinicia al recargar. Sin IA ni base de datos."))
    zone=st.selectbox(tr("记账时区","Zona horaria"),["Asia/Shanghai","America/Montevideo"])
    day=str(local_day(zone))
    st.caption(day)
    items=[("米饭 · Arroz",200,4,45,0),("牛排 · Bife",300,35,0,18),("酸奶 · Yogur",110,6,15,3)]
    rows=st.session_state.setdefault("demo_"+zone+day,[])
    total=summary(rows,day,day).get(day,{})
    st.metric(tr("今日已记录","Total de hoy"),f'{total.get("calories",0)} kcal')
    st.caption(tr("蛋白质 / 碳水 / 脂肪","Proteína / Carbohidratos / Grasas")+"   "+"  /  ".join(str(total.get(f,0))+" g" for f in ("protein","carbs","fat")))
    i=st.selectbox(tr("示例食物","Ejemplo"),range(3),format_func=lambda i:items[i][0])
    name,k,p,c,f=items[i]
    if st.button(tr("增加一笔加餐","Agregar colación"),type="primary"):
        rows.append(dict(kind="snacks",date=day,food=name,calories=k,protein=p,carbs=c,fat=f))
        st.rerun()
    for n,r in enumerate(rows,1):
        st.write(f'{n}. {r["food"]} · {r["calories"]} kcal')
    if rows and st.button(tr("撤销上一笔","Deshacer última entrada")):
        rows.pop()
        st.rerun()
