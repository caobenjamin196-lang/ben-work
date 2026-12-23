"""今日灵感: one dish, shown well. The only place that suggests what to eat; the weekly plan hangs behind it."""
import datetime as dt

import streamlit as st

import evidence
import nutrition as N
import ui
from quick import NAMES


def next_meal(hour, by_meal, remaining=0):
    """What to suggest next. Only looks forward from the current time: a skipped meal is never suggested later.
    Returns (meal, tomorrow) or (None, False) when nothing makes sense."""
    if hour < 10:
        ahead = ["breakfast", "lunch"]
    elif hour < 15:
        ahead = ["lunch", "dinner"]
    elif hour < 21:
        ahead = ["dinner", "snacks"]
    else:
        ahead = ["snacks"] if remaining >= 150 and hour < 23 else []
    for m in ahead:
        if not by_meal.get(m):
            return m, False
    if hour >= 15:              # dinner time or later and nothing sensible left today: suggest tomorrow's breakfast
        return "breakfast", True
    return None, False


def week_plan(ctx):
    import plan_page
    try:
        return plan_page.this_week(ctx["root"], ctx["entries"], ctx["profile"], ctx["th_key"], ctx["today"], ctx["rows_all"].values())
    except Exception as e:          # the suggestion must never depend on the plan being there
        import logging
        logging.getLogger("nutrition").warning("week plan for ideas: %s", type(e).__name__)
        return None


def planned(week, day):
    return next((x["meals"] for x in week or () if x["date"] == day), {})


def put_plan_first(recs, item, room=None):
    """Suggestions with the planned dish first. room: calories left when they matter; a planned dish well above it goes last.
    Returns (suggestions, the planned dish if it was too much)."""
    import weekly
    dish = weekly.DISH.get(item["key"]) if item and not item.get("skip") else None
    if not dish:
        return recs, None
    mine = dict(dish, n=dict(dish["n"], **item["n"]), factor=item["factor"], planned=True)
    rest = [r for r in recs if r["key"] != dish["key"]]
    if room is not None and mine["n"]["kcal"] > max(room, 0) + 80 and rest and rest[0]["n"]["kcal"] < mine["n"]["kcal"]:
        return rest + [mine], mine
    return [mine] + rest, None


def choices(ctx, d):
    """(dishes, meal, tomorrow, the planned dish if it was too much for what is left today)"""
    week = week_plan(ctx)
    skipped = {m: 1 for m, x in planned(week, ctx["day"]).items() if x.get("skip")}
    meal, tomorrow = next_meal(ctx["hour"], {**d["by_meal"], **skipped}, d["remaining"])
    if not meal:
        meal, tomorrow = "breakfast", True
    budget = ctx["profile"]["target"] if tomorrow else d["remaining"]
    item = planned(week, (ctx["today"] + dt.timedelta(days=int(tomorrow))).isoformat()).get(meal)
    recs = N.recommend(ctx["th_key"], meal, budget, ctx["macros"]["protein"] - (0 if tomorrow else d["p"]),
                       {} if tomorrow else dict(protein=d["p"], carbs=d["c"], fat=d["f"]), ctx["zone"], k=6, exclude=N.excluded(ctx["profile"]))
    # the weekly plan speaks first, so both show the same dish
    recs, over = put_plan_first(recs, item, budget if ctx["th_key"] in ("light", "dog") else None)
    return recs, meal, tomorrow, over


def render(ctx, d):
    import plan_page
    from reliability import save_entry
    tr, ss = ctx["tr"], st.session_state
    st.button(tr("返回今日", "Volver a hoy"), key="idea_back", on_click=ui.turn, args=("today",))
    recs, meal, tomorrow, over = choices(ctx, d)
    if not recs:
        st.info(tr("暂无匹配的菜，请检查忌口。", "Sin opciones. Revisá tus restricciones."))
        return
    seen = f"idea_i_{ctx['day']}_{meal}"
    dish = recs[ss.get(seen, 0) % len(recs)]
    factor, name = dish.get("factor", 1.0), tr(*NAMES[meal])
    when = tr("明天早餐", "Desayuno de mañana") if tomorrow else name
    st.html(ui.head(tr("今日灵感", "La idea de hoy"), when))
    if over and not dish.get("planned"):
        st.caption(tr(f"计划里是「{over['zh']}」，约 {over['n']['kcal']:.0f} kcal，超出今天剩下的，先看一道轻一点的。",
                      f"El plan tenía «{over['es']}» (~{over['n']['kcal']:.0f} kcal), más de lo que te queda hoy. Va algo más liviano."))

    def actions():
        with st.container(key="meal_actions"):
            cells = st.columns(1 if tomorrow else 2)
        cells[0].button(tr("换一道", "Otra idea"), key="next_swap", width="stretch", disabled=len(recs) < 2,
                        on_click=ui.put, kwargs={seen: ss.get(seen, 0) + 1})
        if not tomorrow and cells[1].button(tr("记入" + NAMES[meal][0], "Anotar en " + NAMES[meal][1].lower()), key=f"log_idea_{meal}_{dish['key']}", width="stretch"):
            save_entry(ctx, dict(N.dish_entry(dish, dish["n"]), food=tr(dish["zh"], dish["es"]) + (f" ×{factor:g}" if factor != 1 else ""), date=ctx["day"], kind=meal,
                                 source=("plan:" if dish.get("planned") else "dish:") + dish["key"], created=dt.datetime.now(dt.timezone.utc).isoformat()))
            ui.go("today")

    fit = "" if tomorrow else evidence.meal_fit(tr, d["remaining"], dish["n"]["kcal"], ctx["macros"]["protein"] - d["p"], dish["n"]["protein"])
    plan_page.dish_detail(dish["key"], factor, meal, ctx["entries"], ctx["profile"], ctx["th_key"], tr, ctx["lang"], ctx["today"], ctx["photos"], actions=actions, note=fit)
    st.button(tr("看这一周怎么吃", "Ver el plan de la semana"), key="idea_week", width="stretch", on_click=ui.turn, args=("plan",), kwargs=dict(plan_dish=None))
