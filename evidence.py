"""Bilingual, result-specific explanations. Links are fixed, never supplied by AI."""
import streamlit as st
import budgets
from nutrition import FOODS

MET = {"walk": ("walking", "17200"), "jog": ("running", "12020"),
       "bike": ("bicycling", "01010"), "lift": ("conditioning-exercise", "02054")}
USDA = "https://fdc.nal.usda.gov/data-documentation/"
REE = "https://pubmed.ncbi.nlm.nih.gov/2305711/"


def met_details(tr, activity, kg, minutes, met, estimate, age=None):
    section, code = MET[activity]
    st.markdown(f"[2024 Adult Compendium · {code}](https://pacompendium.com/{section}/) · **{met:g} MET**")
    st.caption(tr("MET 表示相对静息时的活动强度。App 扣除 1 MET，估算高于静息的消耗。",
                  "MET expresa intensidad relativa al reposo. La app resta 1 MET para estimar el gasto adicional."))
    st.write(f"({met:g} − 1) × {kg:g} kg × {minutes} min ÷ 60 ≈ {estimate:g} kcal")
    note = tr("成人表适用于 19–59 岁。实际消耗会随速度、负重和休息时间变化。",
              "Tabla para 19–59 años. El gasto varía con el ritmo, la carga y las pausas.")
    if age is not None and not 19 <= age <= 59:
        st.warning(tr("你的年龄超出该表范围，请谨慎参考。","Tu edad está fuera del rango de esta tabla. Usá la estimación con cautela."))
    st.caption(note)


def budget_rule(tr, d):
    st.caption(tr(f"App 预算规则 · 当天运动总量 × {d['share']:.0%}，取整后加回饮食预算。该比例由 App 设定，运动记录保留全额。",
                  f"Regla de la app · Se suma el {d['share']:.0%} del gasto diario redondeado. El registro conserva todo el gasto."))


def energy(tr, p):
    with st.expander(tr("每日预算怎么算？ · Mifflin–St Jeor", "¿Cómo se calcula mi meta? · Mifflin–St Jeor")):
        st.markdown(f"[Mifflin et al. · 1990 · PubMed]({REE})")
        try:
            b, t, target, macros = budgets.calculate_metrics(*(p[k] for k in ("gender","weight","height","age","activity","goal")))
        except (KeyError, TypeError, ValueError):
            b = None
        if b is None or (b,t,target) != (p.get("bmr"),p.get("tdee"),p.get("target")):
            st.caption(tr("历史档案与当前公式不一致，可核对资料后重新计算。","Revisá el perfil y recalculá para ver el desglose actualizado."))
            return
        offset = "+ 5" if p["gender"]=="男" else "− 161"
        st.caption(tr("静息能量估算 · 体重 kg、身高 cm、年龄（岁）","Estimación en reposo · peso kg, altura cm, edad en años"))
        st.write(f"10 × {p['weight']:g} + 6.25 × {p['height']:g} − 5 × {p['age']} {offset} ≈ {b} kcal")
        st.markdown(tr("**App 规则** · 日常活动系数和目标调整由应用设定，单独记录的运动另计。",
                       "**Reglas de la app** · Factor diario y ajuste por objetivo. El ejercicio registrado se suma aparte."))
        st.write(f"{b} × {budgets.activity_factor(p['activity']):g} ≈ {t} kcal")
        st.write(f"{t} {target-t:+d} = {target} kcal")
        if p.get("macros",{}).get("protein")==macros["protein"]:
            st.caption(tr("蛋白质目标 · App 规则","Proteína · regla de la app") +
                       f" · {p['weight']:g} kg × {budgets.protein_factor(p['goal']):g} g/kg ≈ {macros['protein']} g")


def ingredients(tr, parts):
    for key, grams, kcal in parts:
        f = FOODS.get(key)
        if f:
            st.caption(f"{tr(f['zh'],f['es'])} · NDB {f['ndb']} · {f['kcal']:g} kcal/100 g × {grams:g} g ≈ {kcal:.1f} kcal")
        else:
            st.caption(tr("未匹配配料 · AI 估算", "Ingrediente sin coincidencia · IA")+f" · {grams:g} g ≈ {kcal:.1f} kcal")
    if any(k in FOODS for k,_,_ in parts):
        st.markdown(tr(f"[USDA SR28 · 数据说明]({USDA}) · 使用本地食物表，部分食材按相近品种估算。",
                       f"[USDA SR28 · Datos]({USDA}) · Tabla local. Algunos alimentos se aproximan con variedades similares."))


def recipe(tr, dish):
    with st.expander(tr("这份餐怎么算？ · USDA SR28", "Cálculo de la porción · USDA SR28")):
        st.caption(tr("按食谱份量估算，实际用油和份量会影响结果。菜品排序由 App 完成。",
                      "Porciones de la receta. El aceite y la cantidad cambian el resultado. La app ordena las sugerencias."))
        ingredients(tr, [(k,g,FOODS[k]["kcal"]*g/100) for k,g in dish["ingredients"].items()])
