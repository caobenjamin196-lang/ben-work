"""Weekly meal plans built from the user's profile, segment and recent logs, with plain-language reasons.

Deterministic for a given seed (no AI needed); every number comes from the USDA-based food data.
"""
import datetime as dt
import random

import nutrition as N
from themes import macro_balance

MEALS = ("breakfast", "lunch", "dinner", "snacks")
SPLIT = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.30, "snacks": 0.10}
SODIUM_LIMIT = 2000  # mg/day, WHO adult recommendation

EXCLUDE_GROUPS = N.EXCLUDE_GROUPS


def week_start(day):
    return day - dt.timedelta(days=day.weekday())


def goal_mode(theme, profile):
    """Which explanation style applies. The admin theme follows the user's stated goal."""
    if theme == "dog":
        return {"减脂": "light", "增肌": "power"}.get(profile.get("goal"), "balance")
    return theme if theme in ("light", "power", "balance", "nourish") else "balance"


def portrait(profile, theme, recent_days):
    """Targets plus what the last 7 days of logs say. recent_days: {date: dict(calories, protein, carbs, fat)}."""
    macros = profile.get("macros", {})
    p = dict(mode=goal_mode(theme, profile), target=float(profile.get("target", 1800)), tdee=float(profile.get("tdee", 2000)),
             protein=float(macros.get("protein", 80)), weight=float(profile.get("weight", 65)),
             goal=profile.get("goal", ""), female=profile.get("gender") == "女",
             period=bool((profile.get("period") or {}).get("is_active")))
    logged = [v for v in recent_days.values() if v.get("calories", 0) > 0]
    p["days_logged"] = len(logged)
    if logged:
        p["avg_kcal"] = sum(v["calories"] for v in logged) / len(logged)
        p["avg_protein"] = sum(v["protein"] for v in logged) / len(logged)
        pr, cb, ft = (sum(v[k] for v in logged) for k in ("protein", "carbs", "fat"))
        p["balance"] = macro_balance(pr, cb, ft)
        energy = pr * 4 + cb * 4 + ft * 9 or 1
        p["avg_fat_pct"] = ft * 9 / energy * 100
    focus = []
    if p["days_logged"] >= 2:
        if p["avg_protein"] < p["protein"] * 0.8:
            focus.append("protein")
        if p["avg_fat_pct"] > 35:
            focus.append("fat")
        if p["avg_kcal"] > p["target"] + 150:
            focus.append("over")
    p["focus"] = focus
    return p


_allowed = N.allowed


def _scaled(dish, f):
    return {k: v * f for k, v in dish["n"].items()}


def _score(mode, n, dish, meal_target, protein_goal, local, used, recent, focus=(), eaten=()):
    s = -abs(n["kcal"] - meal_target) / 70
    if "protein" in focus:
        s += min(n["protein"], protein_goal * 1.3) / 12
    if "fat" in focus:
        s -= n["fat"] / 12
    if "over" in focus:
        s += ("lowcal" in dish["tags"]) * 0.5
    s -= (dish["key"] in eaten) * 1.5
    tags = dish["tags"]
    if mode == "light":
        s += min(n["protein"], protein_goal * 1.3) / 10 - max(n["protein"] - protein_goal * 1.6, 0) / 15 + ("lowcal" in tags) * 0.6 + n["fiber"] / 5
    elif mode == "power":
        s += min(n["protein"], protein_goal) / 6 + ("highprotein" in tags) * 0.8
    elif mode == "balance":
        s += macro_balance(n["protein"], n["carbs"], n["fat"])[0] * 0.8 + n["fiber"] / 4
    elif mode == "nourish":
        s += min(n["protein"], protein_goal * 1.4) / 9 + min(n["calcium"], 500) / 250 + ("soft" in tags) + ("lowsalt" in tags) - n["sodium"] / 500
    if mode in ("nourish", "balance"):
        s -= max(n["protein"] - protein_goal * 1.4, 0) / 8
    if local and dish["cuisine"] in (local, "both"):
        s += 0.7
    s -= used.get(dish["key"], 0) * 2.5 + (dish["key"] in recent) * 4
    return s


# Share of the day's protein that should be reached after each meal (weight loss and muscle gain only).
REACH = {"breakfast": 0.25, "lunch": 0.6, "dinner": 0.9, "snacks": 1.0}


def _behind(mode, meal, so_far, goal, n):
    """Penalty for a dish that leaves the day short of protein."""
    if mode not in ("light", "power"):
        return 0
    need = max(goal * REACH[meal] - so_far, 0)
    return max(need - n["protein"], 0) / 8


def build(profile, theme, start, prefs=None, seed=0, recent_days=None, eaten=()):
    """Return 7 days: [{date, meals: {meal: {key, factor, n}}, totals}].
    recent_days: last 7 days of logs (shapes the focus); eaten: dish keys eaten recently (variety)."""
    prefs = prefs or {}
    pt = portrait(profile, theme, recent_days or {})
    focus, eaten = pt["focus"], set(eaten)
    mode, target, prot = pt["mode"], pt["target"], pt["protein"]
    cuisine = prefs.get("cuisine", "auto")
    zone = profile.get("timezone", "")
    local = cuisine if cuisine in ("cn", "uy") else ("uy" if "Montevideo" in zone else "cn" if "Shanghai" in zone else None)
    lo, hi = (0.8, 1.2) if mode == "nourish" else (0.7, 1.4)
    rnd = random.Random(seed)
    pool = [d for d in N.ALL if _allowed(d, prefs.get("exclude", []))]
    used, history, days = {}, [], []
    for i in range(7):
        day = start + dt.timedelta(days=i)
        recent = {k for past in history[-2:] for k in past}
        meals, tot = {}, dict.fromkeys(N.FIELDS, 0.0)
        for meal in MEALS:
            meal_target = target * SPLIT[meal]
            if meal == "snacks":  # fill what is left of the day
                meal_target = max(target - tot["kcal"], 80)
            protein_goal = max(prot * SPLIT[meal] if meal != "snacks" else prot - tot["protein"], 0)
            best = None
            for d in pool:
                if meal not in d["meals"]:
                    continue
                f = min(max(round(meal_target / d["n"]["kcal"], 1), lo), hi)
                n = _scaled(d, f)
                s = _score(mode, n, d, meal_target, protein_goal, local, used, recent, focus, eaten) + rnd.uniform(0, 0.6) - _behind(mode, meal, tot["protein"], prot, n)
                if best is None or s > best[0]:
                    best = (s, d, f, n)
            if best:
                _, d, f, n = best
                meals[meal] = dict(key=d["key"], factor=f, n={k: round(v, 1) for k, v in n.items()})
                used[d["key"]] = used.get(d["key"], 0) + 1
                for k in tot:
                    tot[k] += n[k]
        history.append({m["key"] for m in meals.values()})
        days.append(dict(date=day.isoformat(), meals=meals, totals={k: round(v, 1) for k, v in tot.items()}))
    return days


def candidates(plan_days, day_index, meal, profile, theme, prefs=None, order="score", favorites=()):
    """Rank alternatives not already used that day or the day before."""
    prefs = prefs or {}
    day = plan_days[day_index]
    old = day["meals"].get(meal)
    taken = {m["key"] for m in day["meals"].values()}
    if day_index:
        taken |= {m["key"] for m in plan_days[day_index - 1]["meals"].values()}
    mode = goal_mode(theme, profile)
    meal_target = old["n"]["kcal"] if old else float(profile.get("target", 1800)) * SPLIT[meal]
    prot = float(profile.get("macros", {}).get("protein", 80)) * SPLIT[meal]
    options = []
    for d in N.ALL:
        if meal not in d["meals"] or d["key"] in taken or not _allowed(d, prefs.get("exclude", [])):
            continue
        f = min(max(round(meal_target / d["n"]["kcal"], 1), 0.7), 1.4)
        n = _scaled(d, f)
        sc = _score(mode, n, d, meal_target, prot, None, {}, set())
        options.append((sc, dict(key=d["key"], factor=f, n={k: round(v, 1) for k, v in n.items()})))
    def rank(pair):
        score, m = pair
        return {"protein": m["n"]["protein"], "light": -m["n"]["kcal"],
                "favorite": int(m["key"] in favorites)}.get(order, score), score
    return [m for _, m in sorted(options, key=rank, reverse=True)[:5]]


def swap(plan_days, day_index, meal, profile, theme, prefs=None):
    options = candidates(plan_days, day_index, meal, profile, theme, prefs)
    if options:
        day = plan_days[day_index]
        day["meals"][meal] = options[0]
        recount(day)
    return plan_days


def portion(key, factor):
    if not 0 < factor <= 5:
        raise ValueError("invalid portion")
    return dict(key=key, factor=factor, n={k: round(v, 1) for k,v in _scaled(DISH[key], factor).items()})


def merge_days(old, fresh, dates, occupied, prefs):
    for day in fresh:
        prior = next((d for d in old if d["date"] == day["date"]), None)
        if not prior:
            continue
        if day["date"] not in dates:
            day["meals"] = dict(prior["meals"])
        for kind, item in prior["meals"].items():
            if item["key"] not in DISH:
                day["meals"].pop(kind, None)
                continue
            recorded = (day["date"], kind) in occupied
            if recorded or ((item.get("locked") or item.get("skip")) and _allowed(DISH[item["key"]], prefs.get("exclude", []))):
                day["meals"][kind] = item
        recount(day)
    return fresh


def is_stale(saved, prefs, theme, target, now="", occupied=()):
    """Does a saved week no longer match the profile? Also true when an open meal breaks a restriction."""
    if (not saved.get("days") or saved.get("prefs") != prefs or saved.get("theme") != theme
            or saved.get("target") != target or not set(saved.get("dish_keys", [])) <= set(DISH)):
        return True
    return any(day["date"] >= now and (day["date"], meal) not in occupied and not _allowed(DISH[m["key"]], prefs.get("exclude", []))
               for day in saved["days"] for meal, m in day["meals"].items() if m["key"] in DISH)


def recount(day):
    tot = dict.fromkeys(N.FIELDS, 0.0)
    for m in day["meals"].values():
        for k in tot:
            tot[k] += m["n"][k]
    day["totals"] = {k: round(v, 1) for k, v in tot.items()}



DISH = {d["key"]: d for d in N.ALL}


def week_stats(days):
    keys = N.FIELDS
    return {k: sum(d["totals"][k] for d in days) / max(len(days), 1) for k in keys}


def reasons_for_meal(meal, lang="zh"):
    """Short reasons for one planned meal, from its nutrients and tags."""
    zh = lang == "zh"
    d, n, f = DISH[meal["key"]], meal["n"], meal["factor"]
    out = []
    if n["protein"] >= 25:
        out.append(f"蛋白质 {n['protein']:.0f} g，帮助维持和修复肌肉" if zh else f"{n['protein']:.0f} g de proteína para mantener y reparar músculo")
    if n["fiber"] >= 6:
        out.append(f"膳食纤维 {n['fiber']:.0f} g，饱腹、助消化" if zh else f"{n['fiber']:.0f} g de fibra: saciedad y buena digestión")
    if n["calcium"] >= 250:
        out.append(f"钙 {n['calcium']:.0f} mg，有益骨骼" if zh else f"{n['calcium']:.0f} mg de calcio para los huesos")
    if n["iron"] >= 3:
        out.append(f"铁 {n['iron']:.1f} mg" if zh else f"{n['iron']:.1f} mg de hierro")
    if "soft" in d["tags"]:
        out.append("软烂好消化" if zh else "suave y fácil de digerir")
    if "lowsalt" in d["tags"] or n["sodium"] < 300:
        out.append("少盐" if zh else "bajo en sal")
    if f != 1:
        out.append(f"按你这一餐的热量，安排 {f:g} 份" if zh else f"{f:g} porciones, según tu meta")
    return out[:4]


def explain_week(days, pt, lang="zh", eaten=()):
    """Why this week looks the way it does, tied to the user's targets and recent logs."""
    zh = lang == "zh"
    w = week_stats(days)
    kcal4 = w["protein"] * 4 + w["carbs"] * 4 + w["fat"] * 9 or 1
    ratio = dict(p=w["protein"] * 4 / kcal4 * 100, c=w["carbs"] * 4 / kcal4 * 100, f=w["fat"] * 9 / kcal4 * 100)
    lines = [f"本周平均每天约 {w['kcal']:.0f} kcal（你的目标 {pt['target']:.0f}），蛋白质 {w['protein']:.0f} g（目标 {pt['protein']:.0f}）。"
             if zh else f"Promedio diario: {w['kcal']:.0f} kcal (tu meta: {pt['target']:.0f}) y {w['protein']:.0f} g de proteína (meta: {pt['protein']:.0f})."]
    mode = pt["mode"]
    if mode == "light":
        gap = pt["tdee"] - w["kcal"]
        if gap > 0:
            kg = gap * 7 / 7700
            lines.append(f"每天比你的维持热量（约 {pt['tdee']:.0f} kcal）少约 {gap:.0f} kcal。按 1 kg 体脂约 7700 kcal 粗略估算，一周大约减少 {kg:.1f} kg，是比较稳、不容易反弹的节奏。"
                         if zh else f"Unas {gap:.0f} kcal menos que tu gasto diario (~{pt['tdee']:.0f}). Con la estimación de ~7700 kcal por kg de grasa, serían unos {kg:.1f} kg por semana: un ritmo sostenible.")
        lines.append("每餐都安排了蛋白质，减脂期间帮助保住肌肉，也更顶饱。" if zh else "Cada comida incluye proteína: ayuda a conservar músculo y da saciedad.")
    elif mode == "power":
        per_kg = w["protein"] / max(pt["weight"], 1)
        lines.append(f"蛋白质约每公斤体重 {per_kg:.1f} g，分到三餐和加餐里，帮助训练后的恢复和肌肉增长。"
                     if zh else f"Alrededor de {per_kg:.1f} g de proteína por kg de peso, repartida en el día para recuperarte y ganar músculo.")
        lines.append(f"热量比维持水平多约 {w['kcal'] - pt['tdee']:.0f} kcal，给增肌留出余量。" if zh and w["kcal"] > pt["tdee"] else
                     ("" if zh else f"Unas {w['kcal'] - pt['tdee']:.0f} kcal sobre tu gasto diario para ganar músculo." if w["kcal"] > pt["tdee"] else ""))
    elif mode == "balance":
        lines.append(f"三大营养素供能比：蛋白质 {ratio['p']:.0f}%、碳水 {ratio['c']:.0f}%、脂肪 {ratio['f']:.0f}%（常用参考范围 15–25%、45–60%、20–35%）。每天膳食纤维约 {w['fiber']:.0f} g。"
                     if zh else f"Reparto de energía: proteína {ratio['p']:.0f}%, carbohidratos {ratio['c']:.0f}%, grasas {ratio['f']:.0f}% (referencias habituales 15–25%, 45–60%, 20–35%). Fibra: ~{w['fiber']:.0f} g al día.")
    elif mode == "nourish":
        lines.append("每餐都有优质蛋白（蛋、鱼、豆腐、奶、瘦肉），帮助维持肌肉和体力；多选软烂、好消化的做法。"
                     if zh else "Proteína de calidad en cada comida (huevo, pescado, tofu, lácteos, carne magra) para conservar músculo; preparaciones suaves.")
        lines.append(f"每天钙约 {w['calcium']:.0f} mg，钠约 {w['sodium']:.0f} mg（世界卫生组织建议成人每天钠少于 {SODIUM_LIMIT} mg）。"
                     if zh else f"Calcio ~{w['calcium']:.0f} mg y sodio ~{w['sodium']:.0f} mg al día (la OMS recomienda menos de {SODIUM_LIMIT} mg de sodio).")
    if pt["female"] and pt["period"]:
        lines.append(f"生理期期间安排了含铁的食物，每天铁约 {w['iron']:.0f} mg。" if zh else f"Durante el período se incluyen alimentos con hierro (~{w['iron']:.0f} mg al día).")
    if pt.get("days_logged"):
        pct = pt["avg_protein"] / max(pt["protein"], 1) * 100
        if pct < 80:
            lines.append(f"过去 7 天你记录了 {pt['days_logged']} 天，蛋白质平均只达到目标的 {pct:.0f}%，所以本周每天比你平时多安排约 {max(w['protein'] - pt['avg_protein'], 0):.0f} g 蛋白质。"
                         if zh else f"En los últimos 7 días registraste {pt['days_logged']} días y llegaste al {pct:.0f}% de tu meta de proteína; esta semana suma unos {max(w['protein'] - pt['avg_protein'], 0):.0f} g diarios.")
        diff = pt["avg_kcal"] - pt["target"]
        if diff > 150:
            lines.append(f"最近平均每天比目标多约 {diff:.0f} kcal。本周计划严格按目标热量安排，照着份量吃就能把差距拉回来。"
                         if zh else f"Últimamente comiste ~{diff:.0f} kcal por encima de tu meta. Este plan respeta tu meta: siguiendo las porciones cerrarás la diferencia.")
        elif diff < -300:
            lines.append(f"最近平均每天比目标少约 {-diff:.0f} kcal，吃得太少不利于坚持，本周按目标吃够。"
                         if zh else f"Últimamente comiste ~{-diff:.0f} kcal por debajo de tu meta; comer muy poco es difícil de sostener, esta semana se ajusta.")
        if "fat" in pt.get("focus", ()):
            lines.append(f"最近脂肪供能约占 {pt['avg_fat_pct']:.0f}%，偏高（建议 20–35%），本周优先选了少油的做法，平均每天脂肪约 {w['fat']:.0f} g。"
                         if zh else f"Últimamente la grasa aporta ~{pt['avg_fat_pct']:.0f}% de tu energía (lo recomendado es 20–35%); esta semana se eligen preparaciones con menos aceite (~{w['fat']:.0f} g de grasa al día).")
        repeat = len(set(eaten) & {m["key"] for d in days for m in d["meals"].values()})
        if eaten:
            lines.append(f"最近 7 天吃过的 {len(set(eaten))} 道推荐菜，本周尽量换成别的（重复 {repeat} 道），吃得更多样。"
                         if zh else f"Se evitan en lo posible los {len(set(eaten))} platos del plan que comiste en los últimos 7 días (se repiten {repeat}), para variar más.")
    else:
        lines.append("记录满几天后，推荐会根据你的实际饮食进一步调整。" if zh else "Cuando registres algunos días, el plan se ajustará a lo que realmente comes.")
    return [l for l in lines if l]
