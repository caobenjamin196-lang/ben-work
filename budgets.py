def calculate_metrics(gender, weight, height, age, activity, goal):
    bmr = int(10*weight + 6.25*height - 5*age + (5 if gender=="男" else -161))
    activity_multiplier = {"几乎不运动": 1.2, "轻度活动": 1.375, "中度活动": 1.55}.get(activity, 1.2)
    tdee = int(bmr * activity_multiplier)

    target = tdee
    if goal == "减脂": target -= 400
    elif goal == "增肌": target += 300

    if goal == "减脂":
        protein = int(weight * 1.8)
        fat = int(weight * 0.8)
    elif goal == "增肌":
        protein = int(weight * 2.0)
        fat = int(weight * 1.0)
    else:
        protein = int(weight * 1.2)
        fat = int(weight * 1.0)

    allocated = protein * 4 + fat * 9
    if allocated >= target or target <= 0:
        raise ValueError("inconsistent macro budget")
    carbs = max(0,(target - protein*4 - fat*9)//4)
    return bmr, tdee, target, {"protein": protein, "carbs": carbs, "fat": fat}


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
    "walk": ("🚶 快走", "🚶 Caminata rápida", 4.8),
    "jog": ("🏃 慢跑", "🏃 Trote", 7.5),
    "bike": ("🚲 休闲骑行", "🚲 Bici suave", 4.0),
    "lift": ("🏋️ 力量训练", "🏋️ Pesas", 3.5),
}


def active_kcal(activity, minutes, kg):
    if activity not in ACTIVITIES or not 1 <= minutes <= 1440 or not 0 < kg <= 500:
        raise ValueError("invalid activity, minutes or weight")
    return round((ACTIVITIES[activity][2] - 1) * kg * minutes / 60, 1)


def added_credit(current, extra, goal):
    return credit([{"kind":"exercise","burned":current+extra}], goal)[2] - credit(
        [{"kind":"exercise","burned":current}], goal)[2]
