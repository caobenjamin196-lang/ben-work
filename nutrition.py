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


class Part(tuple):
    """(key, grams, kcal) of one ingredient, plus the name the user saw and the official page behind it."""
    label = ""
    official = None

    def __new__(cls, key, grams, kcal, label="", official=None):
        part = super().__new__(cls, (key, grams, kcal))
        part.label, part.official = label, official
        return part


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
            label = str(it.get("name") or "?")[:100]  # Preserve product variants; full record remains capped at 400.
        if breakdown is not None:
            breakdown.append(Part(key if key in FOODS else None, g or 0, vals["calories"], label, it.get("_official")))
        for k in total:
            total[k] += vals[k]
        # A packaged drink with portion-level nutrition needs no density guess.
        ml = _num(it.get("ml"), 3000) if not key and it.get("grams") is None else None
        names.append(f"{label} {g:g}g" if g else f"{label} {ml:g}ml" if ml else label)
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


# Everyday names of catalog foods, only to tell a synonym from another food. They are not sent to the model.
_SAME = {key: names.split("|") for key, names in {
    "rice_cooked": "饭|白饭|arroz blanco", "noodles_cooked": "面|挂面|pasta", "pasta_cooked": "意面|通心粉|fideos|spaghetti|tallarines",
    "bread_white": "吐司|白吐司|pan de molde|pan francés", "bread_wholewheat": "全麦吐司|pan negro", "oats": "燕麦|麦片|avena arrollada",
    "corn": "甜玉米|elote|maíz dulce", "potato": "土豆|patata|patatas", "sweet_potato": "甘薯|红薯|camote",
    "egg": "鸡蛋液", "egg_boiled": "鸡蛋|蛋|huevo|huevos|huevos duros", "egg_fried": "荷包蛋|鸡蛋|huevo|huevos fritos",
    "chicken_breast": "鸡肉|鸡脯肉|pollo|pechuga de pollo", "chicken_thigh": "鸡肉|鸡大腿|pollo|pata de pollo",
    "beef_lean": "牛瘦肉|carne|carne de res|carne magra", "beef_ribeye": "牛肉|肋眼牛排|ojo de bife|bife ancho",
    "beef_ground": "牛肉碎|肉末|carne molida", "pork_lean": "猪肉|瘦肉|猪里脊|里脊|cerdo|lomo de cerdo", "pork_ground": "肉末|猪肉馅|猪肉碎",
    "ham": "火腿片|jamón cocido", "salmon": "salmón", "white_fish": "鱼肉|龙利鱼|bacalao|pescado blanco", "tuna_canned": "金枪鱼|atún",
    "shrimp": "虾仁|鲜虾|大虾|camarón|camarones|gambas", "tofu_firm": "豆腐|老豆腐|tofu", "tofu_soft": "豆腐|内酯豆腐|tofu",
    "milk_whole": "纯牛奶|鲜牛奶|鲜奶", "milk_skim": "脱脂奶|leche desnatada", "yogurt_plain": "酸奶|yogur|yogurt",
    "cheese_cheddar": "奶酪|芝士|硬奶酪|切达奶酪|queso|queso cheddar|cheddar", "cheese_mozzarella": "马苏里拉|马苏里拉芝士|queso mozzarella|queso muzzarella",
    "tomato": "西红柿|小番茄|圣女果|tomates|tomate cherry", "carrot": "红萝卜|zanahorias", "bok_choy": "油菜|上海青|绿叶菜", "napa_cabbage": "白菜",
    "cabbage": "包菜|卷心菜|洋白菜|col", "onion": "cebollas|cebolla morada", "zucchini": "zapallitos|zucchini|calabacín", "cauliflower": "花菜|花椰菜",
    "green_beans": "扁豆角|芸豆角|ejotes", "mushroom": "口蘑|champiñón|hongos", "beet": "remolacha|betarraga", "lentils": "小扁豆|lenteja",
    "peanuts": "花生米|花生仁|cacahuate|cacahuates", "avocado": "aguacates|paltas", "apple": "manzanas", "banana": "bananas|banano|plátano",
    "orange": "橙|naranjas", "mandarin": "橘|柑橘|mandarinas", "grapes": "uva", "pear": "peras", "strawberries": "fresas",
    "oil": "植物油|油|葵花籽油|花生油|菜籽油|玉米油|豆油|aceite de girasol|aceite vegetal", "olive_oil": "初榨橄榄油|aceite de oliva extra virgen",
    "sugar": "糖|砂糖|azúcar blanca", "soy_sauce": "生抽|老抽", "coffee": "咖啡|美式咖啡|café negro|café solo", "wine": "红酒|vino tinto|vino blanco",
    "tea": "绿茶|红茶|té verde|té negro", "cola": "可口可乐|coca cola|coca-cola", "duck": "鸭", "chicken_wing": "鸡翅膀|alitas",
    "pork_ribs": "排骨|猪肋排|costillas", "beef_tripe": "牛百叶", "cookies": "曲奇|galletas", "shiitake": "冬菇",
}.items()}
# Cutting, boiling, steaming or grilling does not make it another food. Frying, sauces and fillings do.
_STATE = re.compile(
    r"[（(].*?[)）]|(?:半|[一二两三四五六七八九十]|\d+)(?:个|根|只|碗|杯|份|颗|条|盒|瓶|勺|枚|片|块)|\d+(?:[.,]\d+)?\s*(?:克|千克|毫升|g|gr|kg|ml)?\b"
    r"|新鲜|无糖|低脂|焯水|去皮|去骨|无骨|无皮|水煮|白煮|清蒸|白灼|清炒|煮熟|[熟生煮蒸煎烤]|炒(?!饭|面|粉|米|河)|(?<=.)[片块丝丁]$"
    r"|\b(?:cocid|crud|hervid|fresc|grillad|rallad|congelad)[oa]s?\b|(?<!carne )(?<!cerdo )\bpicad[oa]s?\b"
    r"|\b(?:asad|magr)[oa]s?\b|\ba la (?:plancha|parrilla)\b|\bal (?:horno|vapor)\b|\bsin \w+|\bcon (?:piel|cascara|hueso|sal)\b|\ben (?:rodajas|cubos|agua)\b")


def _plain(name):
    import unicodedata
    s = "".join(c for c in unicodedata.normalize("NFKD", str(name).casefold()) if not unicodedata.combining(c))
    bare = " ".join(_STATE.sub(" ", s).split())
    return bare or " ".join(re.sub(r"[(（].*?[)）]", " ", s).split())


def _known_names(key):
    if key not in _KNOWN:
        f = FOODS[key]
        labels = [part for v in (f["zh"], f["es"]) for part in (v, *v.split("/"))]
        _KNOWN[key] = {_plain(v) for v in (*labels, *f.get("alias_zh", []), *f.get("alias_es", []), *_SAME.get(key, []))}
    return _KNOWN[key]


_KNOWN = {}


# Spanish names start with the food itself, after a cut or a measure. Chinese names end with it.
_MEASURE = set("de del la el los las un una rodaja rodajas filet filete filetes bife trozo trozos taza tazas vaso porcion plato feta fetas "
               "unidad unidades media medio mediana mediano grande grandes chica chico pequena pequeno cucharada cucharadas cucharadita".split())
_ANOTHER_ES = re.compile(r"\b(?:con|a|frit\w+|rellen\w+|empanad\w+|salsa|crema|dulce|condensad\w+|evaporad\w+|polvo|chocolatad\w+|seca|seco|almibar)\b")
_ANOTHER_ZH = "汁派饼茶酱饮干粉糕糖酥炸炒酒卷糊泥冻包饺粽肠醋罐松汤粥"


# Words that make it a dish or a product of its own, whatever food they are added to.
_DISH_ZH = re.compile(r"红烧|糖醋|宫保|麻婆|鱼香|酸菜|水煮(?=鱼|肉|牛)|葱油|拔丝|咖喱|照烧|干锅|辣子|番茄炒|蛋炒|炒(?=饭|面|粉|米|河)|炸|灌饼|油条|月饼|薯条|薯片|米花"
                      r"|巧克力|可乐|奶茶|奶昔|拿铁|炼乳|布丁|沙拉|蛋糕|汉堡|三明治|披萨|比萨|寿司|罐头|蜜饯|饺|包子|馄饨"
                      r"|面包|丸|香肠|肉松|西米|冰沙|果捞|盐酥|酥肉|火锅|烧烤|春卷|锅贴|煎饼|抓饼|凉皮|肉夹馍|盖饭|盖浇|焗|米线|汤面|拌面|肉面|拉面|年糕|汤圆|粽")
_DISH_ES = re.compile(r"\b(?:tartas?|tortas?|pastel(?:es)?|budin|pizzas?|empanadas?|milanesas?|licuado|batido|jugo|helado|sopa|ensalada|croquetas?|nuggets|ravioles"
                      r"|sorrentinos|noquis|panqueques?|flan|alfajor(?:es)?|hamburguesas?|tortillas?|guiso|pure|mermelada|pascualina"
                      r"|canelones|lasana|lasagna|risotto|sandwich(?:es)?|tostados?|caramelo|muffins?|paella|panchos?|tamal(?:es)?|arepas?|tacos?|burritos?|quesadillas?"
                      r"|ceviche|locro|puchero|cazuela|souffle|mousse|brownies?|cereal(?:es)?|barrita)\b")


def _unfamiliar(name, key):
    if key == "cola" and re.search(r"无糖|零度|zero|light|diet|sin az[uú]car", str(name).casefold()):
        return True
    n, names = _plain(name), _known_names(key)
    if not n or n in names:
        return False
    if re.search(r"[\u4e00-\u9fff]", n):
        inside = max((k for k in names if k in n), key=len, default="")
        if inside:
            rest = n.replace(inside, "", 1)
            return len(rest) > 1 or rest in _ANOTHER_ZH
        alike = max(len(set(n) & set(k)) / max(len(set(n)), len(set(k))) for k in names)
        return alike < .6 or n[-1] in _ANOTHER_ZH
    words = [w for w in re.findall(r"\w+", n) if w not in _MEASURE and not w.isdigit()]
    own = {w for k in names for w in re.findall(r"\w+", k)}
    if not words:
        return False
    mine = lambda w: any(w == o or min(len(w), len(o)) >= 4 and w[:max(4, len(w) - 2)] == o[:max(4, len(w) - 2)] for o in own)
    if not mine(words[0]) or any(not mine(w) for w in words if _ANOTHER_ES.fullmatch(w)):
        return True
    others = {k for f in FOODS for k in _known_names(f) if " " not in k}
    return any(w in others and not mine(w) for w in words[1:])


def name_check(name, key):
    """2: the name says another food than the one whose values are used. 1: just an unfamiliar wording. 0: the same."""
    f, n = FOODS[key], _plain(name)
    own = " ".join((*_known_names(key), f["zh"], f["es"].casefold()))
    if re.search(r"[\u4e00-\u9fff]", n):
        dish = [w for w in _DISH_ZH.findall("".join(str(name).casefold().split())) if w not in own]
    else:
        dish = [w for w in (*_DISH_ES.findall(n), *_ANOTHER_ES.findall(n)) if not re.search(rf"\b{re.escape(w)}\b", own)]
    if dish:
        return 2
    if not _unfamiliar(name, key):
        return 0
    return 2 if key == "cola" or n[-1] in _ANOTHER_ZH and n[-1] not in own else 1


_WATER = r"(矿泉|纯净|白开|温开|苏打|气泡|饮用)?水|开水|agua( mineral| con gas| sin gas| de la canilla| potable)*|[aá]gua( mineral| com g[aá]s| sem g[aá]s)*|soda"
_DIET = r"零度|零卡|零糖|无糖|0 ?糖|0 ?卡|zero|light|diet|sin az[uú]car|sem a[cç][uú]car"
_DRINK = r"可乐|雪碧|芬达|汽水|茶|咖啡|气泡水|苏打水|\bcoca\b|cola\b|pepsi|sprite|fanta|gaseosa|refresco|refrigerante|\bt[eé]\b|\bch[aá]\b|\bmate\b|caf[eé]"


def zero_drink(name):
    """A drink that really has no energy by its own name. "Cola" alone does not: 0 kcal there is worth a question."""
    name = str(name or "").strip().casefold()
    return bool(re.fullmatch(_WATER, name) or re.search(_DIET, name) and re.search(_DRINK, name) and not re.search(r"奶|leche|leite", name))


# Only specific variants have a comparable SR Legacy reference. A count alone
# does not imply a weight and a flavour does not identify a brand or recipe.
_CHOC_COOKIE = re.compile(
    r"巧克力(?:奶油夹心|豆|碎|味|夹心|威化|涂层|脆皮|软)*(?:饼干|曲奇|威化)|"
    r"(?:galletitas?|galletas?|biscoitos?|bolachas?|obleas?)\s+(?:de |con |com |rellenas? de |rechead[oa]s? de |con chips de )?chocolate\b|"
    r"\bchocolate[ -](?:(?:chip|sandwich|cream|coated|wafer)\s+)*(?:cookies?|biscuits?|wafers?)\b", re.I)


def cookie_needs_details(item):
    return bool(isinstance(item, dict) and _CHOC_COOKIE.search(str(item.get("name") or ""))
                and (not _num(item.get("grams"), 3000) or not _num(item.get("kcal"), 5000)))


def _cookie_review(item, description, single, zh):
    name = str(item.get("name") or "").strip()
    if not _CHOC_COOKIE.search(name):
        if not single or item.get("key") != "cookies" or not _CHOC_COOKIE.search(description) or re.search(r"不是巧克力|不要巧克力|sin chocolate", description):
            return None
        name = _CHOC_COOKIE.search(description).group()
    generic = item.get("key") in FOODS
    item.update(key="", name=name)
    grams = _num(item.get("grams"), 3000)
    # A complete serving estimate with no generic key is retained, including
    # when it was supplied alongside a package label.
    if grams and (generic or not _num(item.get("kcal"), 5000)):
        import usda_catalog
        code = None
        if re.fullmatch(r"巧克力威化(?:饼干)?|chocolate wafers?|obleas? de chocolate", name, re.I):
            code = "172714"
        elif re.fullmatch(r"巧克力奶油夹心饼干|chocolate sandwich cookies? with creme filling", name, re.I):
            code = "172718"
        elif re.fullmatch(r"软巧克力豆曲奇|soft chocolate chip cookies?", name, re.I):
            code = "172717"
        if code and (ref := usda_catalog.product(code)):
            for field, value in zip(("kcal", "protein", "carbs", "fat"), ref["values"]):
                item[field] = round(value * grams / 100, 2)
            return f"USDA FDC {code} · " + ("同类估算，请核对品种和总克重" if zh else "Estimación similar, revisá la variedad y los gramos totales")
    return ("巧克力饼干按整份估算，请核对包装营养表和总克重，只有块数时请补充每块重量"
            if zh else "Galletas de chocolate: verificá la etiqueta y el peso total o por unidad")


def review_foods(data, description, lang="zh"):
    """Return a copy and review prompts. Never infer which cheese belongs to which dish.

    An unfamiliar wording is no reason to stop anyone: it goes to the copy's "notes", to be shown without a confirmation.
    """
    zh = lang == "zh"
    reasons, notes = [], []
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
        if item.get("ml") is not None and (item.get("grams") is not None or key in FOODS
                                           or not _num(item["ml"],3000)):
            reasons.append("请核对毫升和克，不能直接等量换算" if zh else
                           "Revisá ml y gramos. No son intercambiables.")
        elif len(items)==1 and key not in FOODS:
            measure=r"(?<![\d.,])([0-9]+(?:[.,][0-9]+)?)\s*(毫升|克|ml(?![a-z])|g(?![a-z]))"
            quantities=re.findall(measure,description_lower)
            if len(quantities)>1:
                # A package size is not a second serving. Only use an explicit intake.
                quantities=re.findall(r"(?:吃了|喝了|食用了|饮用了|\bconsumí|\bcomí|\btomé|\bbebí)\s*"+measure,
                                      description_lower)
                if len(quantities)!=1:
                    reasons.append("有多个份量，请确认实际吃喝量" if zh else
                                   "Hay varias cantidades. Confirmá cuánto consumiste.")
            if len(quantities)==1:
                number,unit=quantities[0]
                actual=_num(item.get("ml"),3000) if unit in ("ml","毫升") else grams
                if actual != float(number.replace(",",".")):
                    reasons.append("估算用量与描述不一致，请核对实际用量和单位" if zh else
                                   "La cantidad estimada difiere del texto. Revisá cantidad y unidad.")
        cookie = _cookie_review(item, description_lower, len(items) == 1, zh)
        if cookie:
            reasons.append(cookie)
        elif kind == "cake" and grams and key in FOODS and _compound(FOODS[key]["zh"]) != kind:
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
            elif doubt := name_check(item["name"], key):
                used = re.sub(r"[（(].*", "", FOODS[key]["zh" if zh else "es"]).strip()
                shown = str(item["name"]).strip()[:40]
                if doubt == 2:
                    reasons.append(f"「{shown}」按「{used}」计算，请核对" if zh else f"«{shown}» se calculó como «{used}». Revisalo")
                else:
                    notes.append(f"「{shown}」按「{used}」计算" if zh else f"«{shown}» se calculó como «{used}»")
        checked.append(item)
    for kind, title in (("cake", "芝士蛋糕" if zh else "Cheesecake"), ("powder", "六黑粉" if zh else "Mezcla de cereales negros")):
        if _compound(description, kind) and not any(
                _compound(i.get("name"), kind) for i in checked if isinstance(i, dict)):
            reasons.append(title + ("可能漏算或被拆分，请核对配料" if zh else ": revisá si falta o está desglosado"))
    result = {**data, "items": checked}
    if notes:
        result["notes"] = list(dict.fromkeys(notes))
    return result, list(dict.fromkeys(reasons))
