"""Session-only crossover exercise. Never receives a user context or a database."""
import json
from statistics import median
from time import monotonic

from typing import NamedTuple

from core import FIELDS, validate


class Sample(NamedTuple):
    title: str
    aliases: tuple
    unit: str
    usual: int
    labels: dict


# Frozen numbers for scoring, independent of the live portion calculator.
SAMPLES = {
    "dulce": Sample("Conaprole Dulce de Leche Clásico 970g", ("奶酱","dulce"), "g", 20,
                    {20:(65,1.6,11,1.6), 40:(130,3.2,22,3.2)}),
    "powder": Sample("Conaprole Leche en polvo descremada", ("奶粉","polvo"), "g", 18,
                     {18:(64,6.1,9.5,0), 36:(128,12.2,19,0)}),
    "whole": Sample("Conaprole Leche larga vida entera", ("全脂奶","entera"), "ml", 200,
                    {200:(124,6.8,9.7,6.4), 100:(62,3.4,4.9,3.2)}),
    "skim": Sample("Conaprole Leche larga vida descremada", ("脱脂奶","descremada"), "ml", 200,
                   {200:(68,7,10,0), 300:(102,10.5,15,0)}),
}
KEY = "mobile_trial_v2"


def begin(reverse=False, swap=False):
    return dict(order="BAABABBA" if reverse else "ABBABAAB", swap=swap, rows=[], active=None)


def start(state, now):
    i = len(state["rows"])
    if state["active"] is not None or i >= len(state["order"]):
        raise ValueError("no pending task")
    # Same product and amount four positions later, opposite input method.
    code = ("dulce","powder","whole","skim")[i % 4]
    sample = SAMPLES[code]
    changed = bool(i % 2) != state["swap"]
    amount = next(n for n in sample.labels if (n != sample.usual) == changed)
    state["active"] = dict(mode=state["order"][i], product=code, amount=amount,
                           unit=sample.unit, changed=changed, started=now, errors=0, old_portions=0)


def submit(state, now, values=None):
    """None is explicit abandonment. Never store the submitted text."""
    task = state["active"]
    if not task or now < task["started"]:
        raise ValueError("inactive or clock reset")
    if values is not None:
        sample = SAMPLES[task["product"]]
        amount = task["amount"]
        try:
            item = validate(values)
            food = "".join(item["food"].lower().split())
            for suffix, unit in (("毫升","ml"),("克","g")):
                if food.endswith(suffix):
                    food = food[:-len(suffix)] + unit
            names = (*sample.aliases, "".join(sample.title.lower().split()))
            if task["changed"] and food in {n+str(sample.usual)+sample.unit for n in names}:
                task["old_portions"] += 1
            correct = (food in {n+str(amount)+sample.unit for n in names}
                       and tuple(item[k] for k in FIELDS) == sample.labels[amount])
        except (ValueError, KeyError):
            correct = False
        if not correct:
            task["errors"] += 1
            return False
    elapsed = round(now-task.pop("started"), 3)
    state["rows"].append(dict(task, seconds=elapsed, completed=values is not None))
    state["active"] = None
    return True


def report(state):
    result = dict(protocol="mobile-v2", swap=state["swap"], order=state["order"], rows=state["rows"])
    for mode in "AB":
        rows = [r for r in state["rows"] if r["mode"] == mode]
        ok = [r for r in rows if r["completed"]]
        result[mode] = dict(completed=len(ok), abandoned=len(rows)-len(ok),
                            first_pass=sum(r["errors"] == 0 for r in ok),
                            errors=sum(r["errors"] for r in rows),
                            old_portions=sum(r["old_portions"] for r in rows),
                            median_seconds=median(r["seconds"] for r in ok) if ok else None)
    # Keep one-sided failures visible but never count them as zero-second wins.
    result["paired"] = {}
    for changed, name in ((False,"usual"), (True,"changed")):
        rows = [r for r in state["rows"] if r["changed"] == changed]
        deltas = []
        for code in SAMPLES:
            times = {r["mode"]:r["seconds"] for r in rows if r["product"] == code and r["completed"]}
            if len(times) == 2:
                deltas.append(round(times["A"]-times["B"],3))
        result["paired"][name] = dict(pairs=len(deltas),
            median_manual_minus_saved_s=median(deltas) if deltas else None,
            abandoned={m:sum(not r["completed"] for r in rows if r["mode"] == m) for m in "AB"})
    return result


def panel(st, tr):
    if KEY not in st.session_state:
        if not st.button(tr("手机试记 · 8 题","Prueba móvil · 8 tareas"), key="trial_open"):
            return False
        st.session_state[KEY] = begin()
    state = st.session_state[KEY]
    st.subheader(tr("手机试记 · 不写入日记","Prueba móvil · Sin guardar en el diario"))
    st.caption(tr("只用示例，勿填个人信息。计时包含页面等待和中途离开。关闭会话将丢失结果。",
                  "Solo datos ficticios. El tiempo incluye esperas y pausas. Cerrar la sesión borra los resultados."))
    i = len(state["rows"])
    if i == 8:
        result = report(state)
        for mode, name in (("A",tr("手填","Manual")), ("B",tr("常吃","Repetir"))):
            r = result[mode]
            seconds = "—" if r["median_seconds"] is None else f'{r["median_seconds"]:.1f} s'
            st.markdown(f"**{name}** · "+tr("完成","Completadas")+f' {r["completed"]}/4 · '+
                        tr("首次正确","Al primer intento")+f' {r["first_pass"]}/4 · '+
                        tr("放弃","Abandonos")+f' {r["abandoned"]} · '+
                        tr("错交","Errores")+f' {r["errors"]} · '+
                        tr("误用旧份量","Porción anterior")+f' {r["old_portions"]} · '+
                        tr("完成中位用时","Mediana de tareas completadas")+f" {seconds}")
        st.caption(tr("同商品、同份量且两次都完成才配对。正数表示常吃更快。每类最多两对。",
                      "Solo pares completos del mismo producto y cantidad. Positivo = Repetir más rápido. Máximo dos pares por grupo."))
        for group, label in (("usual",tr("原份量","Habitual")), ("changed",tr("改量","Modificada"))):
            pair = result["paired"][group]
            delta = pair["median_manual_minus_saved_s"]
            diff = "—" if delta is None else f"{delta:+.1f} s"
            st.write(f"{label} · {pair['pairs']}/2 · "+tr("中位时间差","Mediana de diferencias")+f" {diff}")
        st.download_button(tr("下载匿名结果","Descargar resultados anónimos"),
                           json.dumps(result,indent=2), "mobile-trial.json","application/json")
    elif not state["active"]:
        if not i:
            st.write(tr("请轮换起始方式。点击开始后查示例标签、填写并确认。错交后继续计时。",
                        "Alterná el orden entre participantes. Leé la etiqueta y confirmá. El reloj sigue tras errores."))
            reverse = st.toggle(tr("先试常吃","Empezar por Repetir"),key="trial_reverse")
            swap = st.toggle(tr("互换每种商品的原份量和改量题","Alternar porciones entre productos"),key="trial_swap")
            st.caption(tr("两项开关共有四种组合，请在不同试用者之间轮换。",
                          "Alterná las cuatro combinaciones entre participantes."))
            state = st.session_state[KEY] = begin(reverse,swap)
        if st.button(tr("开始计时","Iniciar cronómetro")+f" · {i+1}/8",key=f"trial_start{i}"):
            start(state,monotonic())
            st.rerun()
    else:
        task_panel(st,tr,state,i)
        if st.button(tr("放弃此题","Abandonar tarea"),key=f"trial_skip{i}"):
            submit(state,monotonic())
            st.rerun()
    if not state["active"] and st.button(tr("清空并退出","Borrar y salir"),key="trial_exit"):
        del st.session_state[KEY]
        st.rerun()
    return True


def task_panel(st,tr,state,i):
    import record_page, habit_input, portion_memory
    from label_eval import CATALOG
    key = f"trial_{i}_"
    task = state["active"]
    sample = SAMPLES[task["product"]]
    alias = tr(*sample.aliases)
    manual = task["mode"] == "A"
    st.write(f"{i+1}/8 · "+(tr("手填","Manual") if manual else tr("常吃","Repetir"))+
             tr(" · 本次用量 "," · Cantidad de hoy ")+f"{task['amount']} {sample.unit}")
    st.text(sample.title)
    st.caption(tr(f"示例标签 · {sample.unit} / 热量 kcal / 蛋白质 / 碳水 / 脂肪",
                  f"Etiqueta · {sample.unit} / kcal / proteínas / carbohidratos / grasas"))
    for amount, fields in sample.labels.items():
        st.text(" / ".join(map(str,(amount,*fields))))
    usual = f"{sample.usual} {sample.unit}"
    st.caption(tr(f"简称「{alias}」，平时 {usual}。输入简称和本次用量，单位用 {sample.unit}。",
                  f"Alias «{alias}». Porción habitual {usual}. Escribí alias y cantidad en {sample.unit}."))
    if manual:
        with st.form(key):
            values,_ = record_page.input_fields(tr,key,{})
            if not st.form_submit_button(tr("确认试记","Confirmar prueba")):
                return
    else:
        query = st.text_input(tr("输入常吃","Ingresá el alias y la cantidad"),key=key+"query")
        intent = habit_input.parse(query,"snacks",{"demo":alias})
        if not intent or intent[0] not in ("amount","usual"):
            if query:
                st.info(tr("请检查简称与用量。","Revisá el alias y la cantidad."))
            return
        product = next(p for p in CATALOG if p.title == sample.title)
        rows = {"demo":dict(product=portion_memory.catalog_id(product),unit=sample.unit,amount=float(sample.usual))}
        values = habit_input.product_panel(st,{"tr":tr},intent,rows,key+portion_memory.token(intent))
        if not values:
            return
        st.text(f"{values['food']} · {values['calories']} kcal")
        st.caption(" / ".join(str(values[k]) for k in FIELDS[1:])+" g")
        if not st.button(tr("确认试记","Confirmar prueba"),key=key+"check"):
            return
    if submit(state,monotonic(),values):
        st.rerun()
    st.warning(tr("与示例不符，请检查简称、份量和营养值。","Revisá alias, cantidad y valores nutricionales."))
