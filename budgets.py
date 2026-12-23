def activity_factor(activity):
    return {"几乎不运动": 1.2, "轻度活动": 1.375, "中度活动": 1.55}.get(activity, 1.2)


def protein_factor(goal):
    return {"减脂":1.8, "增肌":2.0}.get(goal, 1.2)


# Lowest daily food budget the app will set for losing weight. Ranges for adults without medical supervision:
# 1200-1500 kcal for women, 1500-1800 for men (2013 AHA/ACC/TOS guideline, table in PMC5819889).
FLOOR = {"女": 1200, "男": 1500}
UNDERWEIGHT = 18.5  # WHO adult BMI


def bmi(weight, height):
    return weight / (height / 100) ** 2


def may_lose(weight, height):
    """Losing weight is not offered below the healthy range."""
    return bmi(weight, height) >= UNDERWEIGHT


def lowest(gender, tdee):
    """Floor for a weight-loss budget. Never above what the person burns: that would not be losing weight."""
    return min(FLOOR.get(gender, 1500), tdee)


MOST = 0.75  # protein and fat together never take more than this share of the budget


def reference_weight(weight, height):
    """Protein and fat goals follow lean mass, so above BMI 30 only a quarter of the extra weight counts."""
    limit = 30 * (height / 100) ** 2
    return limit + 0.25 * (weight - limit) if weight > limit else weight


def calculate_metrics(gender, weight, height, age, activity, goal):
    bmr = int(10*weight + 6.25*height - 5*age + (5 if gender=="男" else -161))
    tdee = int(bmr * activity_factor(activity))
    target = tdee + {"减脂": -400, "增肌": 300}.get(goal, 0)
    if goal=="减脂":
        target = max(target, lowest(gender, tdee)) if may_lose(weight, height) else tdee
    if bmr < 400:
        raise ValueError("implausible body data")
    kg = reference_weight(weight, height)
    protein = int(kg * protein_factor(goal))
    fat = int(kg * (0.8 if goal=="减脂" else 1.0))
    room = target * MOST
    if protein*4 + fat*9 > room:            # small budget: leave a quarter for carbohydrates
        share = room / (protein*4 + fat*9)
        protein, fat = int(protein*share), int(fat*share)
    carbs = (target - protein*4 - fat*9)//4
    return bmr, tdee, target, {"protein": protein, "carbs": carbs, "fat": fat}


def safe(profile):
    """Profiles saved before the floor existed: lift a budget that is too low. Returns the profile to use."""
    try:
        if profile.get("goal")!="减脂":
            return profile
        limit = lowest(profile["gender"], profile["tdee"]) if may_lose(profile["weight"], profile["height"]) else profile["tdee"]
        if profile["target"]>=limit:
            return profile
        b,t,target,macros = calculate_metrics(*(profile[k] for k in ("gender","weight","height","age","activity","goal")))
        return dict(profile, bmr=b, tdee=t, target=target, macros=macros)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return profile


def held(profile):
    """Why a weight-loss budget is not simply "minus 400": "under", "floor" or None."""
    try:
        if profile.get("goal")!="减脂":
            return None
        if not may_lose(profile["weight"], profile["height"]):
            return "under"
        return "floor" if profile["target"] > profile["tdee"]-400 else None
    except (KeyError, TypeError, ZeroDivisionError):
        return None


def held_note(tr, profile):
    why = held(profile)
    if why=="under":
        return tr(f"按身高体重算，BMI 是 {bmi(profile['weight'],profile['height']):.1f}，低于成人健康范围（18.5），所以预算按维持热量给，不做减脂。体重在往下掉的话，建议找医生看看。",
                  f"Tu IMC es {bmi(profile['weight'],profile['height']):.1f}, por debajo del rango saludable (18,5). La meta cubre tu gasto diario, sin déficit. Si venís bajando de peso, consultá a un médico.")
    if why=="floor":
        return tr(f"你的预算停在 {profile['target']:,} kcal，没有再往下减。吃得更少容易营养不够，需要医生或营养师指导。想再快一点，可以多走动。",
                  f"Tu meta queda en {profile['target']:,} kcal y no baja más: comer menos requiere control médico o nutricional. Para avanzar más, sumá movimiento.")
    return ""


def base(profile, day):
    # The training toggle is descriptive only. Additional exercise is logged separately.
    return profile["target"] + (150 if profile.get("bonus_day")==day else 0)


def credit(rows, goal):
    burned = sum(r.get("burned",0) for r in rows if r["kind"]=="exercise" and not r.get("removed"))
    share = 0.5 if goal=="减脂" else 0.7
    return burned, share, round(burned*share)


def total(profile, day, rows):
    return base(profile,day) + credit((r for r in rows if r["date"]==day),profile.get("goal"))[2]


def edible(total, discarded):
    if total <= 0 or not 0 <= discarded < total:
        raise ValueError("invalid edible weight")
    return total-discarded


# 2024 Adult Compendium of Physical Activities, pacompendium.com.
# Codes 17200, 12020, 01010, 02054. Subtract resting expenditure.
ACTIVITIES = {
    "walk": ("快走", "Caminata rápida", 4.8),
    "jog": ("慢跑", "Trote", 7.5),
    "bike": ("休闲骑行", "Bici suave", 4.0),
    "lift": ("力量训练", "Pesas", 3.5),
}


def active_kcal(activity, minutes, kg):
    if activity not in ACTIVITIES or not 1 <= minutes <= 1440 or not 0 < kg <= 500:
        raise ValueError("invalid activity, minutes or weight")
    return round((ACTIVITIES[activity][2] - 1) * kg * minutes / 60, 1)


def added_credit(current, extra, goal):
    return credit([{"kind":"exercise","burned":current+extra}], goal)[2] - credit(
        [{"kind":"exercise","burned":current}], goal)[2]
