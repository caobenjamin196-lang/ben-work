"""顺手记: log what you usually eat with one tap, and notice meals nobody logged.

Suggestions come only from the person's own records, never from the dish library. All rules are plain functions of
the rows, so they can be tested without a page.
"""
import datetime as dt
import re

import streamlit as st

import ahead
import reliability
import ui
from core import MEALS

MAIN = ("breakfast", "lunch", "dinner")
NAMES = {"breakfast": ("早餐", "Desayuno"), "lunch": ("午餐", "Almuerzo"), "dinner": ("晚餐", "Cena"), "snacks": ("加餐", "Colación")}
DAYS = 28           # how far back habits are read
HALF = 7            # days after which a meal counts half
OVER = {"breakfast": 10, "lunch": 15, "dinner": 21}     # from this hour on a meal that is not logged was missed


# ---------------------------------------------------------------- what the records say
def bare(food):
    """Name without the amount, so that 米饭 200g and 米饭 150g are the same habit."""
    text = re.sub(r"\s*[×x]\s*\d+(?:\.\d+)?\s*$", "", ui.plain(str(food)).strip())
    text = re.sub(r"\s*\d+(?:\.\d+)?\s*(?:g|克|kg|ml|毫升)(?![a-z])", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip().casefold()


def by_day(rows, meal=None):
    """{date: [rows]} of food, oldest entry first."""
    out = {}
    for r in rows:
        if r.get("removed") or r.get("kind") not in MEALS or (meal and r["kind"] != meal):
            continue
        out.setdefault(r["date"], []).append(r)
    for items in out.values():
        items.sort(key=lambda r: r.get("created", ""))
    return out


def monday(day):
    return day - dt.timedelta(days=day.weekday())


def share(rows, dates):
    """How the last days were logged: (days with two main meals or more, entries, entries made with one tap)."""
    food = [r for r in rows if r["date"] in dates and r.get("kind") in MEALS and not r.get("removed")]
    meals = {}
    for r in food:
        if r["kind"] in MAIN:
            meals.setdefault(r["date"], set()).add(r["kind"])
    return sum(len(m) >= 2 for m in meals.values()), len(food), sum(r.get("origin") in ("quick", "copy") for r in food)


def meal_now(hour):
    return "breakfast" if hour < 10 else "lunch" if hour < 15 else "dinner" if hour < 21 else "snacks"


def usual(rows, meal, day, templates=None, k=3):
    """What this person is likely to be eating at this meal. Best guess first.
    [{key, items, times, last, why}]; why: "often", "yesterday", "menu" or "recent"."""
    today = dt.date.fromisoformat(day)
    low = (today - dt.timedelta(days=DAYS)).isoformat()
    past = {d: items for d, items in by_day(rows, meal).items() if low <= d < day}
    found = {}

    def add(key, items, date):
        age = (today - dt.date.fromisoformat(date)).days
        same_kind = (dt.date.fromisoformat(date).weekday() >= 5) == (today.weekday() >= 5)      # weekends eat differently
        c = found.setdefault(key, dict(key=key, items=items, times=0, last=date, score=0.0))
        c["times"] += 1
        c["score"] += .5 ** (age / HALF) * (1.15 if same_kind else 1)
        if date >= c["last"]:
            c["last"], c["items"] = date, items          # the latest portion is the best guess

    for date, items in past.items():
        names = {}
        for r in items:
            names.setdefault(bare(r["food"]), r)
        if len(items) <= 12:
            add(tuple(sorted(names)), items, date)
        if len(names) > 1:
            for name, r in names.items():
                add((name,), [r], date)

    yesterday = (today - dt.timedelta(days=1)).isoformat()
    whole = {tuple(sorted({bare(r["food"]) for r in items})) for items in past.values()}
    keep = []
    for c in found.values():
        c["why"] = "often" if c["times"] >= 2 else "yesterday" if c["last"] == yesterday else "recent"
        if c["key"] in whole:
            if c["times"] >= 2 or c["last"] >= (today - dt.timedelta(days=7)).isoformat():
                keep.append(c)
        elif c["times"] >= 3:             # a single food out of larger meals must be a real habit
            keep.append(c)
    keep.sort(key=lambda c: (-(c["times"] >= 2), -round(c["score"], 3), -len(c["key"]), c["key"]))
    chosen = []
    for c in keep:
        twin = any(set(c["key"]) < set(o["key"]) and c["times"] <= o["times"] for o in chosen)
        if not twin:
            chosen.append(c)
    chosen = chosen[:k]
    last = next((c for c in keep if c["last"] == yesterday and c["key"] in whole), None)
    if last and last not in chosen:       # "same as yesterday" is always on offer
        chosen = chosen[:k - 1] + [last]
    for name, menu in (templates or {}).items():
        if len(chosen) >= k:
            break
        if isinstance(menu, dict) and menu.get("items") and isinstance(menu["items"], list):
            chosen.append(dict(key=("menu", name), items=menu["items"], times=0, last="", why="menu", title=str(menu.get("name", ""))))
    return chosen


def habit(rows, day, need=2, days=14):
    """Main meals this person normally logs: on two or more of the last 14 days. Someone who never has breakfast is not asked about it."""
    low = (dt.date.fromisoformat(day) - dt.timedelta(days=days)).isoformat()
    seen = {}
    for r in rows:
        if not r.get("removed") and r.get("kind") in MAIN and low <= r["date"] < day:
            seen.setdefault(r["kind"], set()).add(r["date"])
    return tuple(m for m in MAIN if len(seen.get(m, ())) >= need)


def missed(rows, day, hour, skipped=()):
    """Main meals of today that are over, usually logged, and neither logged nor marked as not eaten."""
    have = {r["kind"] for r in rows if r["date"] == day and not r.get("removed")}
    return [m for m in habit(rows, day) if hour >= OVER[m] and m not in have and m not in skipped]


def complete(rows, checks, dates, expected):
    """Days on which every usual main meal is logged or marked as not eaten. rows: all food rows of those days."""
    have = {}
    for r in rows:
        if not r.get("removed") and r.get("kind") in MEALS:
            have.setdefault(r["date"], set()).add(r["kind"])
    return [d for d in dates if have.get(d) and set(expected) <= have[d] | set((checks.get(d) or {}).get("skipped", []))]


# ---------------------------------------------------------------- reading and writing
def older(ctx):
    """Rows from before the week the home page reads. Asked for once per visit, they hardly ever change."""
    ss, key = st.session_state, span(ctx["today"])
    if (ss.get("_habit") or (None,))[0] != key:
        try:
            ss["_habit"] = (key, [d.to_dict() for d in ahead.rows(*reliability.between(ctx["entries"], *key))])
        except Exception:
            return []
    return ss["_habit"][1]


def span(today):
    return (today - dt.timedelta(days=DAYS)).isoformat(), (today - dt.timedelta(days=7)).isoformat()


def history(ctx):
    rows = [r for r in ctx["rows_all"].values() if not r.get("removed")]
    first = min((r["date"] for r in rows), default="9")
    low, high = span(ctx["today"])
    return rows if first <= low else rows + [r for r in older(ctx) if r["date"] <= high and not r.get("removed")]


def mark_skipped(root, day, meal, on=True):
    from google.cloud import firestore as fs
    root.collection("checks").document(day).set({"skipped": (fs.ArrayUnion if on else fs.ArrayRemove)([meal])}, merge=True)


def answer(ctx, day, meal, on=True):
    """on_click: this meal was not eaten (or take that back)."""
    try:
        mark_skipped(ctx["root"], day, meal, on)
    except Exception:
        ui.say(ctx["tr"]("没能保存，请刷新后再试。", "No se pudo guardar. Actualizá y probá de nuevo."))


# ---------------------------------------------------------------- page pieces
def title(items, limit=40):
    text = " + ".join(re.sub(r"\s*×1$", "", ui.plain(str(r["food"]))) for r in items)
    return text if len(text) <= limit else text[:limit - 1] + "…"


def why(c, tr, day):
    if c["why"] == "menu":
        return tr("常用套餐", "Menú guardado")
    if c["why"] == "yesterday":
        return tr("昨天吃的", "Lo de ayer")
    if c["why"] == "often":
        return tr(f"近 4 周吃过 {c['times']} 次", f"{c['times']} veces en 4 semanas")
    last = dt.date.fromisoformat(c["last"])
    return tr(f"{last.month}月{last.day}日吃过", f"Del {last.day}/{last.month}")


def log(ctx, meal, items):
    """on_click: write the chosen meal. A second tap on the same button writes nothing new."""
    import meal_reuse
    from google.api_core.exceptions import AlreadyExists
    ss, tr = st.session_state, ctx["tr"]
    try:
        saved = meal_reuse.save_copy(ctx, meal, items, origin="quick")
    except AlreadyExists:
        return
    except Exception:
        ui.say(tr("无法确认保存结果，请刷新查看后再试。", "No se confirmó el guardado. Actualizá y revisá antes de reintentar."))
        return
    kcal = sum(r.get("calories", 0) for r in items)
    ss["just_saved"] = dict(food=title(items), kind=meal, date=ctx["day"], calories=kcal)
    ss["last_quick"] = dict(day=ctx["day"], meal=meal, food=title(items), refs=saved)


def take_back(ctx, refs):
    """on_click: undo the last one-tap entry."""
    import meal_reuse
    from google.api_core.exceptions import FailedPrecondition
    st.session_state.pop("last_quick", None)
    try:
        meal_reuse.undo(ctx, refs)
    except FailedPrecondition:
        ui.say(ctx["tr"]("这条已经改过，请到日记里处理。", "Ese registro ya cambió. Editalo desde el diario."))
    except Exception:
        ui.say(ctx["tr"]("没能撤销，请刷新后再试。", "No se pudo deshacer. Actualizá y probá de nuevo."))


def undo_row(ctx):
    """The last one-tap entry with a way back. Gone once it is undone, edited, or another page took over."""
    ss, tr = st.session_state, ctx["tr"]
    last = ss.get("last_quick")
    if not last or last["day"] != ctx["day"] or not all(doc in ctx["rows_all"] for doc, _ in last["refs"]):
        return
    with st.container(key="qkundo", horizontal=True, vertical_alignment="center"):
        st.html(f'<div class="qk"><b>{ui.icon("check")} {tr("刚记入" + NAMES[last["meal"]][0], "Registrado en " + NAMES[last["meal"]][1].lower())}</b><span>{ui.escape(last["food"])}</span></div>')
        st.button(tr("撤销", "Deshacer"), key="undo_quick", type="tertiary", on_click=take_back, args=(ctx, last["refs"]))


def rows(ctx, meal, options, start=0):
    """Suggestions as rows with their own button."""
    tr = ctx["tr"]
    for i, c in enumerate(options, start):
        kcal = sum(r.get("calories", 0) for r in c["items"])
        with st.container(key=f"qkrow_{i}", horizontal=True, vertical_alignment="center"):
            st.html(f'<div class="qk"><b>{ui.escape(c.get("title") or title(c["items"]))}</b><span class="num">{kcal:.0f} kcal · {why(c, tr, ctx["day"])}</span></div>')
            st.button(tr("记入", "Anotar"), key=f"qk_{meal}_{i}", on_click=log, args=(ctx, meal, c["items"]))


def ways(ctx, meal, main=False):
    """Camera and text, for anything that is not a habit."""
    tr, cfg = ctx["tr"], ctx["cfg"]
    modes = [m for m, on in (("photo", cfg.get("vision")), ("text", cfg.get("text"))) if on] if ctx["ai_left"]() > 0 else []
    names = {"photo": tr("拍照记", "Con foto"), "text": tr("写一句", "Escribir"), "manual": tr("手填", "A mano")}
    with st.container(key="qkways"):
        cells = st.columns(max(len(modes), 1))
    for cell, m in zip(cells, modes or ["manual"]):
        cell.button(names[m], key="way_" + m, width="stretch", type="primary" if main and m == (modes or ["manual"])[0] else "secondary",
                    on_click=ui.turn, args=("rec",), kwargs=dict(rec_kind=meal, rec_mode=m))


def card(ctx, d):
    """The centre of the home page."""
    tr, day = ctx["tr"], ctx["day"]
    past = history(ctx)
    skipped = ctx.get("day_checks", {}).get("skipped", [])
    meal, late = meal_now(ctx["hour"]), missed(past, day, ctx["hour"], skipped)
    if meal == "snacks" and "dinner" in late:       # a late dinner, or one still to be written down, matters more than a snack
        meal = "dinner"
    done = bool(d["by_meal"][meal]) or meal in skipped
    name = tr(*NAMES[meal])
    undo_row(ctx)
    options = [] if done else usual(past, meal, day, ctx["profile"].get("meal_templates"))
    if done:
        head, sub = tr(f"{name}记好了", f"{name}: listo"), tr("又吃了别的？接着记", "¿Algo más? Anotalo")
    elif options:
        head, sub = tr(f"顺手记 · {name}", f"Anotar · {name}"), tr("你常吃的，点一下就记", "Lo que solés comer, con un toque")
    elif any(r["date"] < day for r in past):
        head, sub = tr(f"记{name}", f"Anotar · {name}"), tr("同一餐记过几次后，常吃的会出现在这里", "Cuando repitas comidas, van a aparecer acá")
    else:
        head, sub = tr(f"记{name}", f"Anotar · {name}"), tr("拍一张就行，热量由 App 估算", "Una foto alcanza: la app calcula")
    sure = bool(options) and options[0]["why"] in ("often", "yesterday")
    if sure:            # what the button is about to add, readable before tapping
        sub = f'{sum(r.get("calories", 0) for r in options[0]["items"]):.0f} kcal · {why(options[0], tr, day)}'
    st.html(f'<div class="qkhead"><b>{head}</b><span class="num">{sub}</span></div>')
    if sure:
        first, options = options[0], options[1:]
        with st.container(key="nextlog"):           # stays in reach at the bottom until the page is scrolled to its place
            st.button(f'{tr("记入" + NAMES[meal][0], "Anotar " + NAMES[meal][1].lower())} · {title(first["items"], 26)}', key=f"qk_{meal}_top", type="primary", width="stretch",
                      on_click=log, args=(ctx, meal, first["items"]))
    if options:
        with st.container(key="card_quick"):
            rows(ctx, meal, options, 1)
    ways(ctx, meal, main=not sure and not done)
    gaps(ctx, day, late)


def gaps(ctx, day, meals):
    """Meals that are over and not logged. Two answers: fill it in, or say it was not eaten."""
    tr = ctx["tr"]
    if not meals:
        return
    with st.container(key="card_gaps"):
        for m in meals:
            with st.container(key=f"gap_{m}", horizontal=True, vertical_alignment="center"):
                st.html(f'<div class="qk"><b>{tr(NAMES[m][0] + "还没记", NAMES[m][1] + " sin registrar")}</b></div>')
                st.button(tr("补记", "Completar"), key=f"gapfill_{day}_{m}", on_click=ui.turn, args=("rec",), kwargs=dict(daysel=day, far_day=None, rec_kind=m))
                st.button(tr("没吃", "No comí"), key=f"gapskip_{day}_{m}", on_click=answer, args=(ctx, day, m))
