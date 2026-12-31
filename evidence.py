"""Bilingual, result-specific explanations. Links are fixed, never supplied by AI."""
import streamlit as st
import budgets
from nutrition import FOODS

MET = {"walk": ("walking", "17200"), "jog": ("running", "12020"),
       "bike": ("bicycling", "01010"), "lift": ("conditioning-exercise", "02054")}
USDA = "https://fdc.nal.usda.gov/data-documentation/"
REE = "https://pubmed.ncbi.nlm.nih.gov/2305711/"


def activity_note(tr, activity, kg, met, age=None):
    section, code = MET[activity]
    label = tr("2024 成人活动汇编", "Compendio 2024")
    st.caption(tr(f"按 {kg:g} kg 估算", f"Estimado para {kg:g} kg") +
               f" · [{label}](https://pacompendium.com/{section}/) · {met:g} MET")
    if age is not None and not 19 <= age <= 59:
        st.caption(tr("年龄超出参考范围（19–59 岁），估算偏差可能较大。","Fuera del rango de 19–59 años, la estimación puede ser menos precisa."))


def food_note(tr, parts):
    official = sum(bool(getattr(p, "official", None)) for p in parts)
    if official:
        rest = [p for p in parts if not getattr(p, "official", None)]
        note = tr(f"{official} 项用官网或标签数值，请核对用量", f"{official} con valores oficiales o de etiqueta. Revisá la cantidad")
        return note + (" · " + food_note(tr, rest) if rest else "")
    matched = sum(k in FOODS for k,_,_ in parts)
    if not matched:
        return tr("AI 估算 · 请核对食材和份量", "Estimación IA · Revisá ingredientes y porciones")
    source = f"[USDA SR28]({USDA})"
    missing = len(parts)-matched
    if missing:
        return tr(f"{matched} 项匹配 {source} · 另 {missing} 项由 AI 估算，请核对份量",
                  f"{matched} con {source} · IA estimó {missing} más. Revisá las porciones")
    return tr(f"营养数据来自 {source} · 份量由 AI 估算，请核对",
              f"Nutrientes de {source} · Revisá las porciones estimadas por IA")


def energy(tr, p):
    try:
        b, t, target, _ = budgets.calculate_metrics(*(p[k] for k in ("gender","weight","height","age","activity","goal")))
    except (KeyError, TypeError, ValueError):
        return
    if (b,t,target) != (p.get("bmr"),p.get("tdee"),p.get("target")):
        st.caption(tr("旧档案预算，请核对资料后重算。","Meta anterior. Revisá el perfil para recalcular."))
        return
    source = f"[Mifflin–St Jeor]({REE})"
    note = tr(f"静息消耗按 {source} 估算",f"Gasto en reposo según {source}")
    if t != target:
        note += tr(f" · App 目标调整 {target-t:+d} kcal",f" · Ajuste de la app {target-t:+d} kcal")
    st.caption(note)


def meal_fit(tr, budget, kcal, gap, protein):
    delta = round(budget - kcal)
    if delta < 0:
        return tr(f"超出剩余额度 {-delta} kcal", f"Supera tu saldo en {-delta} kcal")
    if gap >= 1 and protein >= 1:
        left = max(0, round(gap-protein))
        if left:
            return tr(f"吃完还差 {left} g 蛋白质",f"Después faltarían {left} g de proteína")
        if gap <= protein:
            return tr("这份可补足今日蛋白质","Completa tu meta de proteína")
    return tr(f"吃完还剩 {delta} kcal",f"Te quedarían {delta} kcal")
