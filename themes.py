"""User segments and per-segment themes.

Age thresholds are internal only: theme names and UI never mention age.
"""

THEMES = {
    "dog": dict(zh="专属 · 豆豆", es="Exclusivo · Dodo", main="#d9893f", soft="#fdf1e4", dark="#7a4312", metric="kcal",
                tip_zh="豆豆陪你好好吃饭", tip_es="Dodo te acompaña en cada comida"),
    "light": dict(zh="轻盈", es="Ligero", main="#10b981", soft="#e7f8f1", dark="#065f46", metric="kcal",
                  tip_zh="稳定的小缺口，比饿肚子更有效", tip_es="Un déficit pequeño y constante funciona mejor que pasar hambre"),
    "power": dict(zh="力量", es="Fuerza", main="#6366f1", soft="#eef0ff", dark="#3730a3", metric="protein",
                  tip_zh="蛋白质分到三餐里，吸收更好", tip_es="Reparte la proteína en las tres comidas"),
    "balance": dict(zh="均衡", es="Equilibrio", main="#0ea5e9", soft="#e6f5fd", dark="#075985", metric="balance",
                    tip_zh="主食、蛋白质、蔬菜，每餐都有一点", tip_es="Un poco de cereal, proteína y verdura en cada comida"),
    "nourish": dict(zh="滋养", es="Nutrición", main="#f59e0b", soft="#fff4e0", dark="#92400e", metric="checks", big=True,
                    tip_zh="每餐有蛋白质，每天喝奶或吃豆制品", tip_es="Proteína en cada comida y lácteos o soja cada día"),
    "kids": dict(zh="成长", es="Crecer", main="#ec6fa8", soft="#fdebf4", dark="#9d2a62", metric="kids",
                 tip_zh="多样食物，快乐吃饭", tip_es="Variedad y comidas felices"),
}

AUTO = "auto"
USER_THEMES = [k for k in THEMES if k != "kids"]


def bmi(profile):
    try:
        h = float(profile["height"]) / 100
        return float(profile["weight"]) / (h * h)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def segment(profile):
    """Recommend a theme from profile data. Internal rule; never shown to users as age bands."""
    age = int(profile.get("age") or 30)
    goal = profile.get("goal")
    b = bmi(profile)
    if age >= 60:
        return "nourish"
    if age < 45 and goal == "增肌":
        return "power"
    if age < 45 and goal == "减脂" and (b is None or b >= 18.5):
        return "light"
    return "balance"


def pick(profile, is_admin):
    """Theme in effect: the user's own choice, else the admins' exclusive theme, else the recommendation."""
    chosen = (profile or {}).get("theme", AUTO)
    if chosen in USER_THEMES and (chosen != "dog" or is_admin):
        return chosen
    return "dog" if is_admin else segment(profile or {})


def macro_balance(p, c, f):
    """How many of the three energy ratios fall in the usual ranges (protein 15–25 %, fat 20–35 %, carbs 45–60 %)."""
    kcal = p * 4 + c * 4 + f * 9
    if kcal <= 0:
        return 0, {}
    ratios = dict(protein=p * 4 / kcal, fat=f * 9 / kcal, carbs=c * 4 / kcal)
    ok = dict(protein=0.15 <= ratios["protein"] <= 0.25, fat=0.20 <= ratios["fat"] <= 0.35, carbs=0.45 <= ratios["carbs"] <= 0.60)
    return sum(ok.values()), ok
