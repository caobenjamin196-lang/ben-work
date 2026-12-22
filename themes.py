"""User segments and per-segment themes.

Age thresholds are internal only: theme names and UI never mention age.
"""

THEMES = {
    "dog": dict(zh="专属 · 豆豆", es="Exclusivo · Dodo", main="#B7791F", soft="#FBF1E1", dark="#975A16", metric="kcal",
                home=["doudou", "next", "diary", "meals"],
                tip_zh="豆豆陪你好好吃饭", tip_es="Dodo te acompaña en cada comida"),
    "light": dict(zh="轻盈", es="Ligero", main="#0E9F6E", soft="#E7F6EF", dark="#0B7A55", metric="kcal",
                  home=["ring", "meals", "next", "weight"],
                  tip_zh="稳定的小缺口，比饿肚子更有效", tip_es="Un déficit pequeño y constante funciona mejor que pasar hambre"),
    "power": dict(zh="力量", es="Fuerza", main="#6366F1", soft="#23224A", dark="#A5B4FC", metric="protein", night=True,
                  home=["protein", "next", "sets", "sources"],
                  tip_zh="蛋白质分到三餐里，吸收更好", tip_es="Reparte la proteína en las tres comidas"),
    "balance": dict(zh="均衡", es="Equilibrio", main="#1D7FD1", soft="#E3F0FB", dark="#155E9E", metric="balance",
                    home=["plate", "variety", "meals", "next"],
                    tip_zh="主食、蛋白质、蔬菜，每餐都有一点", tip_es="Un poco de cereal, proteína y verdura en cada comida"),
    "nourish": dict(zh="滋养", es="Nutrición", main="#C2680F", soft="#FCEBD6", dark="#9A4F07", metric="checks", big=True,
                    home=["checks", "next", "meals"],
                    tip_zh="每餐有蛋白质，每天喝奶或吃豆制品", tip_es="Proteína en cada comida y lácteos o soja cada día"),
    "kids": dict(zh="成长", es="Crecer", main="#D9487A", soft="#FCE7EF", dark="#B83266", metric="kids",
                 home=[],
                 tip_zh="多样食物，快乐吃饭", tip_es="Variedad y comidas felices"),
}

# look of each world: page and sky colors, card / button / bar corners
WORLDS = {
    "light": dict(page="#F1FAEF", sky="#C9F0E6", card="30px 30px 30px 10px", btn="20px 20px 20px 8px", bar="28px"),
    "power": dict(page="#15112F", sky="#15112F", card="0px", btn="12px", bar="18px"),
    "balance": dict(page="#EEF7FF", sky="#FFFFFF", card="28px", btn="999px", bar="999px"),
    "nourish": dict(page="#FFF4E2", sky="#FFD9A0", card="34px 34px 16px 16px", btn="22px", bar="26px"),
    "kids": dict(page="#FFE9EC", sky="#FFD9DF", card="26px", btn="26px", bar="28px"),
    "dog": dict(page="#FBF3E4", sky="#CDEBF5", card="30px", btn="20px", bar="28px"),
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
