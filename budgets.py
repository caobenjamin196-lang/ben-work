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
