"""Standard food data (USDA SR28, public domain) and theme-aware next-meal suggestions."""
import json
import math
import os
import re

from themes import macro_balance

_DIR = os.path.join(os.path.dirname(__file__), "data")
FIELDS = ("kcal", "protein", "carbs", "fat", "fiber", "sugar", "sodium", "calcium", "iron")
MEAL_KCAL = {"breakfast": 400, "lunch": 600, "dinner": 550, "snacks": 200}


def _load(name):
    with open(os.path.join(_DIR, name), encoding="utf-8") as f:
        return json.load(f)


FOODS = {f["key"]: f for f in _load("foods.json")["foods"]}
DISHES = _load("dishes.json")["dishes"]


def totals(ingredients):
    """Nutrients for {food_key: grams}."""
    out = dict.fromkeys(FIELDS, 0.0)
    for key, grams in ingredients.items():
        food = FOODS[key]
        for f in FIELDS:
            out[f] += food.get(f, 0) * grams / 100
    return {f: round(v, 1) for f, v in out.items()}


def catalog(lang="zh"):
    """Compact list for the AI prompt: key=name/aliases (both languages' aliases, since users mix them)."""
    name = "zh" if lang == "zh" else "es"
    out = []
    for k, f in FOODS.items():
        names = [f[name]] + f.get("alias_zh", []) + f.get("alias_es", [])
        out.append(f"{k}={'/'.join(dict.fromkeys(names))}")
    return "; ".join(out)


def _num(v, hi):
    """Parsed number within 0..hi, or None."""
    from core import num
    try:
        x = num(v)
    except ValueError:
        return None
    return x if math.isfinite(x) and 0 <= x <= hi else None


def from_ai(data, lang="zh", *, breakdown=None, skipped=None):
    """Turn the AI's ingredient list into a record. Known ingredients use USDA values; others keep the AI's own numbers.

    Returns (record, matched_count, item_count). Raises ValueError on unusable input. One ingredient without usable
    numbers does not spoil the rest: it is left out and its name goes into skipped, for the page to say so.
    """
    from core import BadReply
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items or len(items) > 40:
        raise BadReply(f"no items, fields={len(data) if isinstance(data, dict) else type(data).__name__}"
                       if not items else f"items is {type(items).__name__} of {len(items)}")
    left_out = []
    total = dict(calories=0.0, protein=0.0, carbs=0.0, fat=0.0)
    names, matched, groups, keys = [], 0, set(), set()
    for it in items:
        if not isinstance(it, dict):
            left_out.append("?")
            continue
        g, key = _num(it.get("grams"), 3000), it.get("key")
        if key not in FOODS:
            key = None
        if not g and (key or _num(it.get("kcal"), 5000) is None):
            left_out.append(FOODS[key]["zh" if lang == "zh" else "es"] if key else str(it.get("name") or "?")[:40])
            continue
        if key in FOODS:
            food = FOODS[key]
            vals = dict(calories=food["kcal"] * g / 100, protein=food["protein"] * g / 100,
                        carbs=food["carbs"] * g / 100, fat=food["fat"] * g / 100)
            label = food["zh" if lang == "zh" else "es"]
            matched += 1
            keys.add(key)
            if food.get("group") in PLATE:
                groups.add(food["group"])
        else:
            est = {k: _num(it.get(k), 5000) for k in ("kcal", "protein", "carbs", "fat")}
            if est["kcal"] is None and any(est[k] for k in ("protein", "carbs", "fat")):
                est["kcal"] = 4 * (est["protein"] or 0) + 4 * (est["carbs"] or 0) + 9 * (est["fat"] or 0)
            if est["kcal"] is None:
                left_out.append(str(it.get("name") or "?")[:40])
                continue
            vals = dict(calories=est["kcal"], protein=est["protein"] or 0, carbs=est["carbs"] or 0, fat=est["fat"] or 0)
            label = str(it.get("name") or "?")[:40]
        if breakdown is not None:
            breakdown.append((key if key in FOODS else None, g or 0, vals["calories"]))
        for k in total:
            total[k] += vals[k]
        names.append(f"{label} {g:.0f}g" if g else label)
    record = {"food": "、".join(names)[:400] if lang == "zh" else ", ".join(names)[:400]}
    record.update({k: round(v, 1) for k, v in total.items()})
    if record["calories"] <= 0:
        raise BadReply(f"nothing usable in {len(items)} items, {len(left_out)} without numbers")
    if skipped is not None:
        skipped.extend(left_out)
    if groups:
        record["groups"] = sorted(groups)
    if keys:
        record["keys"] = sorted(keys)
    return record, matched, len(items) - len(left_out)


# the five parts of "today's plate" (balance theme), in display order
PLATE = ("grain", "protein", "veg", "fruit", "dairy")


def dish_groups(key):
    """Plate groups covered by a dish from the database (empty for unknown keys)."""
    d = next((x for x in DISHES if x["key"] == key), None)
    if not d:
        return []
    return sorted({FOODS[k]["group"] for k in d["ingredients"] if k in FOODS and FOODS[k]["group"] in PLATE})


def dish_entry(d, n, factor=1.0):
    """Fields stored for an entry logged from a database dish."""
    return dict(calories=round(n["kcal"], 1), protein=round(n["protein"], 1), carbs=round(n["carbs"], 1), fat=round(n["fat"], 1),
                groups=dish_groups(d["key"]), keys=sorted(k for k in d["ingredients"] if k in FOODS))


def dish_info(d):
    n = totals(d["ingredients"])
    return dict(d, n=n)


ALL = [dish_info(d) for d in DISHES]


# What each "I don't eat this" choice covers. Foods made with it count too: mayonnaise, croissants and the
# egg noodles behind noodles_cooked (USDA "Noodles, egg, enriched, cooked").
EXCLUDE_GROUPS = {
    "beef": lambda k: k.startswith("beef"),
    "pork": lambda k: k.startswith("pork") or k in ("ham", "sausage_pork", "morcilla"),
    "lamb": lambda k: k.startswith("lamb"),
    "poultry": lambda k: k.startswith(("chicken", "turkey", "duck")),
    "seafood": lambda k: k in ("salmon", "white_fish", "tuna_canned", "shrimp", "squid", "mussels"),
    "dairy": lambda k: k.startswith(("milk", "yogurt", "cheese")) or k in ("butter", "dulce_de_leche", "provolone", "ice_cream", "croissant", "cookies", "mashed_potato", "chocolate_dark"),
    "egg": lambda k: k.startswith("egg") and k != "eggplant" or k in ("mayonnaise", "noodles_cooked", "dumpling_wrapper", "croissant", "cookies"),
    "nuts": lambda k: k in ("peanuts", "walnuts", "almonds", "peanut_butter"),
}
MEAT = ("beef", "pork", "lamb", "poultry", "seafood")


def allowed(dish, exclude):
    bad = set(exclude or ())
    if "vegetarian" in bad:
        bad |= set(MEAT)
    return not any(EXCLUDE_GROUPS[g](k) for g in bad if g in EXCLUDE_GROUPS for k in dish["ingredients"])


def excluded(profile):
    return tuple((profile.get("plan_prefs") or {}).get("exclude") or ())


def recommend(theme, meal, remaining_kcal, protein_gap, eaten, zone="", k=3, exclude=()):
    """Pick k dishes for the next meal. eaten = dict(protein, carbs, fat) already logged today."""
    if meal not in MEAL_KCAL:
        return []
    goal = MEAL_KCAL[meal]
    room = max(remaining_kcal, 0)
    target = min(goal, room) if theme in ("light", "dog") else goal
    local = "uy" if "Montevideo" in zone else "cn" if "Shanghai" in zone else None
    scored = []
    for d in ALL:
        if meal not in d["meals"] or not allowed(d, exclude):
            continue
        n, tags = d["n"], d["tags"]
        s = 0.0
        if local and d["cuisine"] in (local, "both"):
            s += 0.8
        if theme in ("light", "dog"):
            s += -abs(n["kcal"] - target) / 60 + n["protein"] / 12 + ("lowcal" in tags) * 0.8
        elif theme == "power":
            s += min(n["protein"], max(protein_gap, 0)) / 5 + ("highprotein" in tags) - max(n["kcal"] - room - 150, 0) / 50
        elif theme == "balance":
            score, _ = macro_balance(eaten.get("protein", 0) + n["protein"], eaten.get("carbs", 0) + n["carbs"], eaten.get("fat", 0) + n["fat"])
            s += score * 1.5 - abs(n["kcal"] - target) / 80 + n["fiber"] / 4
        elif theme == "nourish":
            s += n["protein"] / 8 + min(n["calcium"], 500) / 250 + ("soft" in tags) * 1.5 + ("lowsalt" in tags) * 1.5 - n["sodium"] / 400 - max(n["kcal"] - room - 100, 0) / 60
        scored.append((round(s, 3), d["key"], d))
    if theme in ("light", "dog"):
        fits = [x for x in scored if x[2]["n"]["kcal"] <= room + 50]
        if fits:
            scored = fits
        else:  # nothing fits the remaining budget: offer the lightest options
            scored = [(-x[2]["n"]["kcal"], x[1], x[2]) for x in scored]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [d for _, _, d in scored[:k]]


def _food_index():
    names = {}
    for key, food in FOODS.items():
        for label in (food["zh"], food["es"]):
            for part in re.split(r"[/／]", label.split("（")[0]):
                if part.strip():
                    names.setdefault(part.strip().casefold(), set()).add(key)
    return {name:next(iter(options)) for name, options in names.items() if len(options)==1}


_FOOD_INDEX = _food_index()
_GENERIC_GROUPS = {**dict.fromkeys(("牛肉","猪肉","鸡肉","鱼肉","carne vacuna","carne de res","pollo","cerdo","pescado"),"protein"),
                   **dict.fromkeys(("牛奶","酸奶","leche","yogur"),"dairy")}


def with_food_tags(row):
    """Enrich untagged manual foods on read. Never replace recorded nutrients."""
    if row.get("kind")=="exercise" or row.get("keys") or row.get("groups"):
        return row
    keys, groups = set(), set()
    for part in re.split(r"[,，、+＋;；\n]", str(row.get("food","")).casefold()):
        label = re.sub(r"\s*\d+(?:\.\d+)?\s*(?:g|克|千克|kg|ml|毫升)\s*$","",part.strip()).strip()
        if label in _FOOD_INDEX:
            keys.add(_FOOD_INDEX[label])
        elif label in _GENERIC_GROUPS:
            groups.add(_GENERIC_GROUPS[label])
    if not keys and not groups:
        return row
    groups.update(FOODS[k]["group"] for k in keys if FOODS[k].get("group") in PLATE)
    return dict(row, keys=sorted(keys), groups=sorted(groups))


# Check compound names before a database key can replace the model's label.
def _compound(value, target=None):
    import unicodedata
    s = unicodedata.normalize("NFKC", str(value or "")).casefold()
    for kind, pattern in (
        ("cake", r"(芝士|起司|乳酪|奶酪)\s*蛋糕|cheese[ -]?cake|(?:tarta|pastel|torta) de queso"),
        ("creamcake", r"奶油蛋糕|cream cake|torta de crema"),
        ("powder", r"六黑粉|6黑粉"),
        ("sandwich", r"三明治|s[aá]ndwich"),
        ("burger", r"汉堡|hamburguesa|burger"),
        ("latte", r"奶咖|拿铁|咖啡牛奶|cortado|café con leche|cafe con leche|\blatte\b"),
    ):
        if (target is None or kind == target) and re.search(pattern, s):
            return kind
    return None


def review_foods(data, description, lang="zh"):
    """Return a copy and review prompts. Never infer which cheese belongs to which dish."""
    zh = lang == "zh"
    reasons = []
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return data, ["请核对整餐估算" if zh else "Revisá el total sin desglose"]
    # In Rioplatense Spanish "asado" alone identifies no specific cut.
    description_lower = (description or "").casefold()
    unspecified = re.search(r"\basado\b|烤牛肉", description_lower) and not re.search(
        r"asado de tira|tira de asado|t[- ]?bone|costilla|vac[ií]o|colita|entraña|牛肋|丁骨|菲力|眼肉",
        description_lower)
    if unspecified and any(isinstance(it,dict) and str(it.get("key","")).startswith("beef_") for it in items):
        reasons.append("烤牛肉部位未明确，请确认是牛排还是肋条，并核对去骨熟重" if zh else
                       "Confirmá el corte del asado y el peso cocido sin hueso")
    checked = []
    for item in items:
        if not isinstance(item, dict):
            checked.append(item)
            continue
        item = item.copy()
        key = item.get("key")
        if not isinstance(key, str):
            item["key"] = key = ""
        kind = _compound(item.get("name"))
        grams = _num(item.get("grams"), 3000)
        if kind == "cake" and grams and key in FOODS and _compound(FOODS[key]["zh"]) != kind:
            # USDA SR Legacy 18147, commercially prepared cheesecake, per 100 g.
            item.update(key="", name="芝士蛋糕（普通款估算）" if zh else "Cheesecake (estimado)")
            for field, value in zip(("kcal", "protein", "carbs", "fat"), (321, 5.5, 25.5, 22.5)):
                item[field] = round(grams * value / 100, 2)
            reasons.append("芝士蛋糕按普通款估算，请核对份量" if zh else "Revisá la porción de cheesecake estándar")
        elif kind and key in FOODS and _compound(FOODS[key]["zh"]) != kind:
            reasons.append(str(item["name"])[:40] + " ≠ " + FOODS[key]["zh" if zh else "es"])
            item["key"] = ""
        elif key in FOODS and item.get("name"):
            # Exact catalog synonyms can disprove the chosen key without fuzzy guessing.
            label = str(item["name"]).strip().casefold()
            candidates = {k for k, f in FOODS.items() if label in {
                str(v).casefold() for v in (f["zh"], f["es"], *f.get("alias_zh", []), *f.get("alias_es", []))}}
            if label != "asado" and len(candidates) == 1 and key not in candidates:
                item["key"] = next(iter(candidates))
                reasons.append(("已按名称更正，请核对：" if zh else "Corregido por nombre: ") + label[:40])
        checked.append(item)
    for kind, title in (("cake", "芝士蛋糕" if zh else "Cheesecake"), ("powder", "六黑粉" if zh else "Mezcla de cereales negros")):
        if _compound(description, kind) and not any(
                _compound(i.get("name"), kind) for i in checked if isinstance(i, dict)):
            reasons.append(title + ("可能漏算或被拆分，请核对配料" if zh else ": revisá si falta o está desglosado"))
    return {**data, "items": checked}, list(dict.fromkeys(reasons))
