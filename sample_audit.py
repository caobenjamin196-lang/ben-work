"""On-demand retrospective counts only. No export or trial enrollment."""
from datetime import timedelta
from math import isfinite

MEALS = ("breakfast", "lunch", "dinner")


def counts(today, entries, checks):
    days = {str(today - timedelta(days=i)) for i in range(1, 8)}
    slots = {(d, m) for d in days for m in MEALS}
    logged, invalid, skipped = set(), set(), set()
    for row in entries:
        key = row.get("date"), row.get("kind")
        if key not in slots or row.get("removed") is True:
            continue
        kcal = row.get("calories")
        if (row.get("removed", False) is False and type(kcal) in (int, float)
                and isfinite(kcal) and kcal > 0):
            logged.add(key)
        else:
            invalid.add(key)
    for day, check in checks:
        if day not in days or check.get("removed") is True:
            continue
        values = check.get("skipped", [])
        if (check.get("removed", False) is not False or type(values) is not list
                or any(m not in MEALS for m in values)):
            raise ValueError("invalid meal check")
        skipped.update((day, m) for m in values)
    present = logged | invalid
    return dict(logged=len(logged - invalid - skipped), skipped=len(skipped - present),
                unknown=len(slots - present - skipped), conflict=len(present & skipped),
                invalid=len(invalid - skipped))


def read(root, today):
    import reliability
    bounds = str(today - timedelta(days=7)), str(today - timedelta(days=1))
    meals = reliability.between(root.collection("entries"), *bounds)[1]
    marks = reliability.days(root.collection("checks"), *bounds)[1]
    rows = meals.select(["date", "kind", "calories", "removed"]).stream()
    checks = marks.select(["skipped", "removed"]).stream()
    return counts(today, (s.to_dict() for s in rows), ((s.id, s.to_dict()) for s in checks))


def show(st, ctx):
    tr = ctx["tr"]
    if not st.button(tr("只读检查过去 7 个完整日", "Revisar 7 días completos sin modificar datos"),
                     key="sample_audit", width="stretch"):
        return False
    try:
        stats = read(ctx["root"], ctx["today"])
    except Exception:
        st.warning(tr("检查未完成，请稍后重试。", "Revisión incompleta. Volvé a intentar."))
        return True
    st.write(tr("21 个正餐时段（不含今天）", "21 comidas principales (sin hoy)"))
    for key, zh, es in (("logged", "有记录且热量有效", "Con calorías válidas"),
                        ("skipped", "主动跳过", "Omitidas a propósito"),
                        ("unknown", "未确认", "Sin confirmar"),
                        ("conflict", "有记录又标了跳过", "Registradas y omitidas"),
                        ("invalid", "热量或记录状态待核对", "Revisar calorías o estado")):
        st.write(tr(zh, es), stats[key])
    st.caption(tr("同一餐只算一次。未确认不代表没吃。历史记录不计入独立称重盲测。",
                  "Cada comida cuenta una vez. Sin confirmar no implica omisión. No se usa en la prueba ciega."))
    return True
