"""Session-only crossover exercise. Never receives a user context or a database."""
import json
from statistics import median
from time import monotonic

from core import FIELDS, validate

TITLE = "Conaprole Dulce de Leche Clásico 970g"
# Fixed reference, independent of the live portion calculator.
REFERENCE = {20: (65, 1.6, 11, 1.6), 40: (130, 3.2, 22, 3.2)}
KEY = "mobile_trial_v1"


def begin(reverse=False):
    return dict(order="BAAB" if reverse else "ABBA", rows=[], active=None)


def start(state, now):
    i = len(state["rows"])
    if state["active"] is not None or i >= 4:
        raise ValueError("no pending task")
    state["active"] = dict(mode=state["order"][i], grams=(20,40,20,40)[i],
                           started=now, errors=0, old_portions=0)


def submit(state, now, values=None):
    """None is explicit abandonment. Never store the submitted text."""
    task = state["active"]
    if not task or now < task["started"]:
        raise ValueError("inactive or clock reset")
    if values is not None:
        grams = task["grams"]
        food = "".join(values["food"].lower().split())
        names = ("奶酱", "dulce", "".join(TITLE.lower().split()))
        if grams != 20 and food in {n+"20g" for n in names}:
            task["old_portions"] += 1
        try:
            item = validate(values)
            correct = (food in {n+str(grams)+"g" for n in names}
                       and tuple(item[k] for k in FIELDS) == REFERENCE[grams])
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
    result = dict(protocol="mobile-v1", order=state["order"], rows=state["rows"])
    for mode in "AB":
        rows = [r for r in state["rows"] if r["mode"] == mode]
        ok = [r for r in rows if r["completed"]]
        result[mode] = dict(completed=len(ok), abandoned=len(rows)-len(ok),
                            first_pass=sum(r["errors"] == 0 for r in ok),
                            errors=sum(r["errors"] for r in rows),
                            old_portions=sum(r["old_portions"] for r in rows),
                            median_seconds=median(r["seconds"] for r in ok) if ok else None)
    return result


def panel(st, tr):
    if KEY not in st.session_state:
        if not st.button(tr("手机试记 · 4 题","Prueba móvil · 4 tareas"), key="trial_open"):
            return False
        st.session_state[KEY] = begin()
    state = st.session_state[KEY]
    st.subheader(tr("手机试记 · 不写入日记","Prueba móvil · Sin guardar en el diario"))
    st.caption(tr("只用示例，勿填个人信息。计时包含页面等待和中途离开。关闭会话将丢失结果。",
                  "Solo datos ficticios. El tiempo incluye esperas y pausas. Cerrar la sesión borra los resultados."))
    i = len(state["rows"])
    if i == 4:
        result = report(state)
        for mode, name in (("A",tr("手填","Manual")), ("B",tr("常吃","Repetir"))):
            r = result[mode]
            seconds = "—" if r["median_seconds"] is None else f'{r["median_seconds"]:.1f} s'
            st.markdown(f"**{name}** · "+tr("完成","Completadas")+f' {r["completed"]}/2 · '+
                        tr("首次正确","Al primer intento")+f' {r["first_pass"]}/2 · '+
                        tr("放弃","Abandonos")+f' {r["abandoned"]} · '+
                        tr("错交","Errores")+f' {r["errors"]} · '+
                        tr("误用旧份量","Porción anterior")+f' {r["old_portions"]} · '+
                        tr("完成中位用时","Mediana de tareas completadas")+f" {seconds}")
        st.download_button(tr("下载匿名结果","Descargar resultados anónimos"),
                           json.dumps(result,indent=2), "mobile-trial.json","application/json")
    elif not state["active"]:
        if not i:
            st.write(tr("请轮换起始方式。点击开始后查示例标签、填写并确认。错交后继续计时。",
                        "Alterná el orden entre participantes. Leé la etiqueta y confirmá. El reloj sigue tras errores."))
            reverse = st.toggle(tr("先试常吃","Empezar por Repetir"),key="trial_reverse")
            state = st.session_state[KEY] = begin(reverse)
        if st.button(tr("开始计时","Iniciar cronómetro")+f" · {i+1}/4",key=f"trial_start{i}"):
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
    grams = task["grams"]
    alias = tr("奶酱","dulce")
    manual = task["mode"] == "A"
    st.write(f"{i+1}/4 · "+(tr("手填","Manual") if manual else tr("常吃","Repetir"))+
             tr(" · 今天吃了 "," · Hoy comiste ")+f"{grams} g")
    st.text(TITLE)
    st.caption(tr("示例标签 · 克数 / 热量 / 蛋白质 / 碳水 / 脂肪",
                  "Etiqueta · g / kcal / proteínas / carbohidratos / grasas"))
    for amount, fields in REFERENCE.items():
        st.text(" / ".join(map(str,(amount,*fields))))
    st.caption(tr("简称「奶酱」，平时 20g。输入简称和本次克数，单位用 g。",
                  "Alias «dulce». Porción habitual 20g. Escribí alias y cantidad de hoy en g."))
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
                st.info(tr("请检查简称与克数。","Revisá el alias y los gramos."))
            return
        product = next(p for p in CATALOG if p.title == TITLE)
        rows = {"demo":dict(product=portion_memory.catalog_id(product),unit="g",amount=20.)}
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
