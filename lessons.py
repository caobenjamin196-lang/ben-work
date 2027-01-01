"""Lessons from real estimation mistakes, applied to every AI meal estimate. No network, no diary access.

One lesson = what went wrong, the general rule, an optional line for the prompt and the check that enforces it.
To add one: append to LESSONS, write the check, add a case to test_lessons.py. See ESTIMATE_LESSONS.md.
"""
import re
import unicodedata
from decimal import Decimal

import chain_menu
import nutrition

LESSONS = (
    dict(id="L1", title=("连锁成品先查官网", "Productos de cadena: primero la web oficial"),
         rule=("连锁餐厅的成品有官网整份数值时直接采用，不拆配料，也不用 AI 估值。规格对不上就不套用。",
               "Si la cadena publica los valores de la porción, se usan enteros. No se desglosa ni se estima con IA."),
         prompt="连锁餐厅的成品（汉堡、三明治、薯条等）例外：每款整份列一项，不拆配料，name 只写品牌和菜单原名，key 留空，另加 units 填实际吃下的份数。"),
    dict(id="L2", title=("一种肉只算一次", "Cada carne se cuenta una vez"),
         rule=("连着写的两个肉名常指同一样东西。拆成两份时必须请用户核对。",
               "Dos nombres de carne seguidos suelen ser un solo ingrediente. Si se separan, hay que confirmarlo."),
         prompt="连写的肉名（如里脊火腿、猪肉香肠）指一种食材，只列一次。乌拉圭三明治和 tostado 里的 lomito 是熟火腿片，按火腿计。"),
    dict(id="L3", title=("整份和配料不能同时算", "No sumar el producto entero y sus partes"),
         rule=("已按整份计入的成品，不再另加它的面包、肉、奶酪或蛋。",
               "Si el producto ya está entero, no se suman aparte su pan, carne, queso o huevo."), prompt=""),
    dict(id="L4", title=("AI 的数字要自洽", "Los números de la IA deben cerrar"),
         rule=("没有数据来源的食物，热量要和三大营养素大致对得上，每克不超过 9 千卡。含酒精的除外。",
               "Sin fuente, las kcal deben coincidir con los macros y no superar 9 kcal/g. Se exceptúa el alcohol."), prompt=""),
    dict(id="L5", title=("大头没有来源要说清楚", "Avisar si lo principal no tiene fuente"),
         rule=("一餐四成以上热量来自没有来源的单项时，写明是哪一样、占多少。",
               "Si un ítem sin fuente aporta 40 % o más de la comida, se indica cuál y cuánto."), prompt=""),
    dict(id="L6", title=("包装食品先查标签", "Envasados: primero la etiqueta"),
         rule=("同名产品在「我的食品」或厂商标签里时，按实际克数或毫升换算，不用 AI 估值。名称、规格或单位对不上就不套用。",
               "Si el producto está en Mis alimentos o en fichas del fabricante, se usa esa etiqueta según la cantidad. Si no coincide, no se aplica."),
         prompt="包装食品只列一项，不拆配料，name 只写完整的品牌、品名、口味和规格，不加说明；净重或毫升以用户写的为准。"),
    dict(id="L7", title=("写了标签数值就照用", "Usar los valores escritos"),
         rule=("用户为单项食物写明整份的热量或营养素时，直接采用，不重新估。写的是每 100 克时不直接套用。",
               "Si el texto indica los valores totales de un solo alimento, se usan tal cual. Los valores por 100 g no se copian."), prompt=""),
    dict(id="L8", title=("热量对，不等于营养素也对", "Acertar las kcal no valida los macros"),
         rule=("脂肪估高、碳水估低会互相抵消。准确率要把热量、蛋白质、碳水、脂肪分开算。",
               "Un exceso de grasa y un defecto de carbohidratos se compensan. Cada valor se mide por separado."), prompt=""),
)


def prompt_rules():
    return "".join(x["prompt"] for x in LESSONS)


# --- Which country's menu applies: the text first, then the diary's time zone. Never another country's values. ---
_COUNTRY = (("UY", r"乌拉圭|uruguay|montevideo"), ("AR", r"阿根廷|argentina|buenos aires"), ("MX", r"墨西哥|mexico"),
            ("PE", r"秘鲁|\bperu\b"), ("BR", r"巴西|bra[sz]il"), ("OTHER", r"中国|\bchina\b|智利|\bchile\b|哥伦比亚|colombia|委内瑞拉|venezuela|美国|estados unidos|西班牙|espana"))
_ZONES = {"America/Montevideo": "UY", "America/Buenos_Aires": "AR", "America/Mexico_City": "MX", "America/Lima": "PE", "America/Sao_Paulo": "BR"}


def _fold(text):
    text = unicodedata.normalize("NFKD", str(text or "").casefold())
    return unicodedata.normalize("NFKC", "".join(c for c in text if not unicodedata.combining(c))).replace("’", "'")


def market_of(info, zone=""):
    named = {m for m, pattern in _COUNTRY if re.search(pattern, _fold(info))}
    if named:
        return next(iter(named)) if len(named) == 1 else None
    return "AR" if str(zone).startswith("America/Argentina/") else _ZONES.get(zone)


# --- Menu names. Every word must be explained, so "doble", "bacon" or "sin queso" never gets the plain product's values. ---
_BRAND = r"mc ?donald'?s?|麦当劳"
_PLAIN = r"乌拉圭|阿根廷|墨西哥|秘鲁|巴西|uruguay|argentina|mexico|peru|brasil|约|大约|吃了|\b(?:un|una|de|del|la|el|en|comi)\b"
_AMOUNT = r"(?P<n>\d+(?:[.,]\d+)?|半|一|两|二|三)\s*(?:个|份|unidad(?:es)?\b)|\b(?P<lead>\d+(?:[.,]\d+)?)\s+(?=[a-z])|\d+(?:[.,]\d+)?\s*(?:克|gr?\b)"
_NUMBER = {"半": .5, "一": 1., "两": 2., "二": 2., "三": 3.}
_BURGER = r"单层|牛肉|芝士|奶酪|汉堡包?|hamburguesa|burger"
_BUN = {"bread_white", "bread_wholewheat", "beef_ground", "beef_lean", "cheese_cheddar", "cheese_mozzarella"}
# item: (needs the brand to be named, words that must all appear, words that may appear, its ingredients)
_NAMES = {
    "mcnifica": (False, (r"mcnifica",), _BURGER, _BUN),
    "big-mac": (False, (r"big ?mac|巨无霸",), r"牛肉|汉堡包?|hamburguesa|burger", _BUN),
    "hamburguesa": (True, (r"hamburguesa",), r"(?!)", _BUN),
    "papas-m": (True, (r"papas medianas|中薯条?|中份薯条",), r"fritas", {"potato"}),
    "papas-g": (True, (r"papas grandes|大薯条?|大份薯条",), r"fritas", {"potato"}),
    "criollo-lomito": (True, (r"criollo", r"lomito|火腿", r"queso|芝士|奶酪", r"huevo|鸡?蛋"),
                       r"tostado|sandwich|三明治|里脊|\b(?:con|y)\b",
                       {"bread_white", "ham", "pork_lean", "cheese_cheddar", "cheese_mozzarella", "egg", "egg_boiled", "egg_fried"}),
}


def product(text, market, branded=False):
    """(menu item, stated units or None) when the text names exactly one menu product, else None."""
    text = _fold(text)
    branded = branded or bool(re.search(_BRAND, text))
    for item, (needs_brand, required, allowed, _) in _NAMES.items():
        if item not in chain_menu.ITEMS.get(market, {}) or needs_brand and not branded:
            continue
        if not all(re.search(r, text) for r in required):
            continue
        units = None
        rest = text
        for pattern in (_BRAND, *required, allowed, _PLAIN):
            rest = re.sub(pattern, " ", rest)
        for m in re.finditer(_AMOUNT, text):
            if value := m["n"] or m["lead"]:
                units = _NUMBER.get(value) or float(value.replace(",", "."))
        rest = re.sub(_AMOUNT, " ", rest)
        if not re.search(r"[^\W_]", re.sub(r"\b\d+(?:[.,]\d+)?\b" if units else r"(?!)", " ", rest)):
            return item, units
    return None


def _segments(info):
    """Pieces of the description with whether a chain was named for them ("麦当劳：A；B" covers A and B)."""
    out = []
    for sentence in re.split(r"[。\n]", str(info or "")):
        head = re.match(r"[^：:；;，,、]*[：:]", sentence)
        scope = bool(head and re.search(_BRAND, _fold(head.group())))
        body = sentence[head.end():] if scope else sentence
        for group in re.split(r"[；;]", body):
            # Keep decimal commas in Spanish quantities.
            pieces = re.split(r"[，、+＋]|(?<!\d),|,(?!\d)", group)
            conjunction = r"(?:和|\sy\s)(?=\s*(?:双层\s*|doble\s+)?(?:mcnifica|big ?mac|巨无霸))"
            parts = [p.strip() for piece in pieces for p in re.split(conjunction, _fold(piece)) if p.strip()]
            out.extend((part, scope, index == 0) for index, part in enumerate(parts))
    return out


# Never trust the model to preserve recipe changes in a menu title.
_VARIANT = re.compile(
    r"双层|双份肉|三层|培根|套餐|(?:去|不加|不要|无)(?:芝士|奶酪|酱汁?)|自制|家里做|自己做|在家做|自家做|"
    r"\b(?:doble|triple|combo|caser[ao]s?|bacon|panceta|sin (?:queso|salsa)|hech[oa] en casa)\b"
)


_HALF = re.compile(r"(?:只)?吃了(?:一半|半个|半份)|(?:solo )?(?:comi )?la mitad|半份|半个")


def _menu_scope(segments, market):
    """Associate modifiers by menu identity, never by model reply order."""
    mentioned, own, variants = {}, set(), set()
    previous = None
    for n, (part, scope, reset) in enumerate(segments):
        if reset:
            previous = None
        text = part
        if _VARIANT.search(text):
            names = {code for code, (_, patterns, _, _) in _NAMES.items()
                     if all(re.search(pattern, text) for pattern in patterns)}
            # Only a detached modifier can refer back to the preceding food.
            if not names and previous and re.fullmatch(r"(?:加了?|con )?(?:" + _VARIANT.pattern + r")", text):
                names.add(previous)
            variants.update(names or {"*"})
            previous = None
            continue
        if previous is None and _HALF.fullmatch(text):
            variants.add("*")
            continue
        if previous and _HALF.fullmatch(text):
            if mentioned[previous][-1] in (None, 1, .5):
                mentioned[previous][-1] = .5
                own.add(n)
            else:
                variants.add(previous)
            previous = None
            continue
        half = _HALF.search(text)
        hit = product(_HALF.sub(" ", text) if half else text, market, scope)
        previous = None
        if hit:
            code, count = hit
            if half and count not in (None, 1):
                variants.add(code)
                continue
            mentioned.setdefault(code, []).append(.5 if half else count)
            previous = code
            own.add(n)
    return mentioned, own, variants


def _units(item, grams, stated):
    """Portions actually eaten. The model has read the whole text ("ate half"), so its figure goes first."""
    given = nutrition._num(item.get("units"), 50)
    if given:
        return given
    weight = nutrition._num(item.get("grams"), 3000)
    if weight and grams:
        ratio = weight / grams
        near = round(ratio * 2) / 2
        return near if near and abs(ratio - near) <= .1 * near else ratio
    return stated


_FAMILIES = (("pork", "ham", "sausage_pork"), ("beef",), ("chicken",), ("lamb",), ("turkey",), ("duck",))
_ALCOHOL = r"酒|vino|cerveza|whisky|fernet|licor|vodka|\bron\b|\bgin\b|pisco|tequila|cachaca|caipi|aperol|champ|beer|wine|sidra|medio y medio"


def _known(key):
    return {n for n in nutrition._known_names(key) if len(n) > 1}


def _split_meat(items, info):
    """Pairs of the same animal's meats that the description wrote as one word, or as "lomito"."""
    text = re.sub(r"\s", "", _fold(info))
    keys = list(dict.fromkeys(i.get("key") for i in items if isinstance(i.get("key"), str) and i["key"] in nutrition.FOODS))
    for family in _FAMILIES:
        found = [k for k in keys if k.startswith(family) and nutrition.FOODS[k].get("group") == "protein"]
        for n, a in enumerate(found):
            for b in found[n + 1:]:
                one, two = _known(a), _known(b)
                joined = any(x + y in text or y + x in text for x in one for y in two if re.search(r"[\u4e00-\u9fff]", x + y))
                if joined or "lomito" in text and "ham" in (a, b):
                    yield a, b


# --- L6. Packaged products: the user's own verified labels first, then the makers' sheets of the same market. ---
_FILLER = r"(?:净重|约|一|两|半|\d+(?:[.,]\d+)?)\s*(?:个|份|支|包|袋|盒|瓶|块|unidad(?:es)?\b)|\d+(?:[.,]\d+)?\s*(?:kg|g|gr|ml|cc|l|克|千克|毫升|升)(?![a-z])|净重|peso neto"


def _words(name):
    """Latin words (with figures such as 3,2 % that tell variants apart) and the Chinese part, without sizes."""
    text = re.sub(_FILLER, " ", _fold(name))
    return frozenset(re.findall(r"[a-z]+|\d+(?:[.,]\d+)?", text)) - {"de", "la", "el", "con", "y"}, \
        "".join(re.findall(r"[\u4e00-\u9fff]+", text))


def same_product(a, b):
    """The same name in every script both use. "Sin azúcar" or another flavour is another product."""
    (la, za), (lb, zb) = _words(a), _words(b)
    if la and lb and la != lb or za and zb and za != zb:
        return False
    return bool(la and lb and (len(la) > 1 or za and zb) or za and zb and len(za) > 2)


def _labels(foods, market):
    for p in foods or ():
        try:
            base, values = float(p["base"]), [float(v) for v in p["values"]]
            if p["unit"] not in ("g", "ml") or not base > 0 or len(values) != 4:
                continue
            row = (p["name"],), p["unit"], base, values, dict(kind="personal", item=p["name"], url="", checked_on="")
        except (KeyError, TypeError, ValueError):
            continue
        yield row
    from label_eval import CATALOG
    for p in CATALOG:
        if p.market == market:
            yield (p.title, p.zh), p.unit, float(p.base), [float(v) for v in p.values], \
                dict(kind="manufacturer", item=p.title, url=p.url, checked_on="")


def _from_label(item, foods, market):
    """(status, title). Changes the item only for one clear product with an amount in the label's own unit."""
    own = isinstance(item.get("key"), str) and item["key"] in nutrition.FOODS
    hits = [x for x in _labels(foods, market) if any(same_product(item.get("name"), n) for n in x[0])]
    hits = [x for x in hits if x[4]["kind"] == "personal"] or ([] if own else hits)
    if not hits:
        latin = _words(item.get("name"))[0]
        near = [x[0][0] for x in _labels(foods, market) if x[4]["kind"] == "personal" and len(latin) > 1 and _words(x[0][0])[0] == latin]
        return ("near", near[0]) if near else (None, "")
    if len(hits) > 1:
        return "several", hits[0][0][0]
    names, unit, base, values, source = hits[0]
    amount = nutrition._num(item.get({"g": "grams", "ml": "ml", "serving": "units"}[unit]), 3000)
    if not amount:
        return "unit", names[0]
    scaled = [float(round(Decimal(str(v)) * Decimal(str(amount)) / Decimal(str(base)), 2)) for v in values]
    item.update(zip(("kcal", "protein", "carbs", "fat"), scaled))
    item.update(key="", name=names[0], _official=source)
    return "used", names[0]


# --- L7. Figures the person copied into the text. ---
_FIELD = {"kcal": r"(\d+(?:[.,]\d+)?)\s*(?:kcal|千卡|大卡)",
          "protein": r"(?:蛋白质?|proteinas?)\s*[:：]?\s*(\d+(?:[.,]\d+)?)\s*(?:g|克)",
          "carbs": r"(?:碳水(?:化合物)?|carbohidratos|carbos)\s*[:：]?\s*(\d+(?:[.,]\d+)?)\s*(?:g|克)",
          "fat": r"(?<!饱和)(?<!反式)(?:总?脂肪|grasas?(?: totales)?)\s*[:：]?\s*(\d+(?:[.,]\d+)?)\s*(?:g|克)"}
_NOT_TOTAL = r"每\s*(?:份|个|块|\d)|/\s*100|por\s*(?:100|porcion|unidad)|cada|预算|目标|还能|剩|不超过|最多|约|大概|估|aprox|limite|meta|presupuesto"


def stated_values(info):
    """Whole-portion figures written once each. Empty when they might be per 100 g, a budget or a guess."""
    text = _fold(info)
    if re.search(_NOT_TOTAL, text):
        return {}
    found = {k: re.findall(p, text) for k, p in _FIELD.items()}
    if len(found["kcal"]) != 1 or any(len(v) > 1 for v in found.values()):
        return {}
    return {k: float(v[0].replace(",", ".")) for k, v in found.items() if v}


# --- L8. Compare field by field. ---
MACROS = ("protein", "carbs", "fat")


def gap(estimate, truth):
    """Estimate minus verified value for each field, for the accuracy log."""
    return {k: round(float(estimate.get(k) or 0) - float(truth.get(k) or 0), 1) for k in ("calories", *MACROS)}


def hidden_error(difference, truth):
    """Fields that are clearly off although the energy looks right."""
    if abs(difference["calories"]) > .1 * max(float(truth.get("calories") or 0), 1):
        return []
    return [k for k in MACROS if abs(difference[k]) > max(2, .2 * float(truth.get(k) or 0))]


def accuracy(rows):
    """Mean absolute error of the entries whose figures the person copied from a label."""
    log = [(r["ai_gap"], r) for r in rows if isinstance(r.get("ai_gap"), dict) and not r.get("removed")
           and all(type(r["ai_gap"].get(k)) in (int, float) for k in ("calories", *MACROS))]
    if not log:
        return None
    return dict(n=len(log), hidden=sum(bool(hidden_error(g, r)) for g, r in log),
                **{k: round(sum(abs(g[k]) for g, _ in log) / len(log), 1) for k in ("calories", *MACROS)})


def apply(data, info, lang="zh", zone="", foods=()):
    """(corrected copy, reasons to confirm, notes). Reasons need the user's confirmation, notes do not."""
    # record_page.py may append yesterday's foods for reference. They were not named as eaten today.
    info = str(info or "").split(" 前一天同餐内容为")[0]
    zh = lang == "zh"
    say = lambda a, b: a if zh else b
    name = lambda key: re.sub(r"[（(].*", "", nutrition.FOODS[key]["zh" if zh else "es"]).strip()
    raw = data.get("items") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return data, [], []
    # "_official" is only ever set here, never taken from the model.
    items = [{k: v for k, v in i.items() if k != "_official"} if isinstance(i, dict) else i for i in raw]
    foods_ = [i for i in items if isinstance(i, dict)]
    reasons, notes = [], []
    market = market_of(info, zone)
    menu = chain_menu.ITEMS.get(market, {})

    # L1
    segments = _segments(info)
    mentioned, own, variants = _menu_scope(segments, market)
    used, held, groups = {}, set(), {}
    for item in foods_:
        hit = product(item.get("name"), market)
        if not hit:
            hit = product(item.get("name"), market, True)
            hit = hit if hit and hit[0] in mentioned else None
        if not hit:
            continue
        groups.setdefault(hit[0], []).append((item, hit[1]))
    for code, matches in groups.items():
        title, grams, values, _, url = menu[code]
        if "*" in variants or code in variants:
            held.update(id(item) for item, _ in matches)
            reasons.append(say(f"请核对「{title}」的做法、套餐或份量，未套用标准单品",
                               f"Revisá la preparación, el combo o la porción de «{title}». No se usó la unidad estándar"))
            continue
        counts = mentioned.get(code, [])
        stated = sum(counts) if counts and all(counts) else None
        # Never multiply a combined user quantity by the number of model rows.
        if len(matches) == 1 and len(counts) > 1 and not stated:
            reasons.append(say(f"「{title}」提到多次，请核对总份量",
                               f"«{title}» se mencionó varias veces. Revisá la cantidad total"))
        if len(matches) > 1 and (len(matches) != len(counts) or not stated):
            reasons.append(say(f"「{title}」出现多次，请核对是否重复及总份量",
                               f"«{title}» aparece varias veces. Revisá duplicados y cantidad total"))
        for index, (item, named_units) in enumerate(matches):
            if len(matches) == 1 and stated and (not float(stated).is_integer() or len(counts) > 1):
                units = stated
            elif len(matches) == len(counts) > 1 and stated:
                units = counts[index]
            else:
                units = _units(item, grams, (stated if len(matches) == 1 else None) or named_units)
            if not units:
                units = 1
                reasons.append(say(f"「{title}」按 1 份计算，请核对份数", f"«{title}» se calculó como 1 unidad. Revisá la cantidad"))
            item.update(zip(("kcal", "protein", "carbs", "fat"), (round(v * units, 2) for v in values)))
            item.update(key="", name=title + ("" if units == 1 else f" × {units:.2g}"),
                        _official=dict(item=code, url=url, checked_on=chain_menu.checked_on(market, code)))
            item.pop("ml", None)
            item["grams"] = round(grams * units, 1) if grams else None
            used[code] = used.get(code, 0) + units
    for code, eaten in used.items():
        counts = mentioned.get(code, [])
        if counts and all(counts) and abs(eaten - sum(counts)) > .1 * sum(counts):
            title = menu[code][0]
            reasons.append(say(f"「{title}」按 {eaten:.2g} 份计算，描述里写的是 {sum(counts):g} 份，请核对",
                               f"«{title}» se calculó como {eaten:.2g}, pero el texto dice {sum(counts):g}. Revisalo"))
    for code in [c for c in mentioned if c not in used and c not in groups]:
        title, _, values, _, _ = menu[code]
        reasons.append(say(f"「{title}」官网整份为 {values[0]:g} kcal，本次估算没有采用，请核对",
                           f"«{title}»: la web oficial indica {values[0]:g} kcal por unidad y no se usó. Revisalo"))

    # L6
    for item in foods_:
        if item.get("_official") or id(item) in held:
            continue
        status, title = _from_label(item, foods, market)
        if status == "several":
            reasons.append(say(f"「{title}」有多个同名标签，请到「标签」里选定规格", f"Hay varias etiquetas de «{title}». Elegila en Etiquetas"))
        elif status == "near":
            notes.append(say(f"和「我的食品」里的「{title}」名称相近，如果是同一款，请到「标签」里选",
                             f"Se parece a «{title}» de Mis alimentos. Si es el mismo, elegilo en Etiquetas"))
        elif status == "unit":
            reasons.append(say(f"「{title}」有标签，但缺少同单位的用量，请补充克数或毫升", f"«{title}» tiene etiqueta, pero falta la cantidad en su unidad"))

    # L7
    if len(foods_) == 1 and not foods_[0].get("_official") and (stated := stated_values(info)):
        only = foods_[0]
        if isinstance(only.get("key"), str) and only["key"] in nutrition.FOODS:
            # The model gives no figures of its own for a catalog food: keep the database values nobody restated.
            grams = nutrition._num(only.get("grams"), 3000) or 0
            only.update({k: round(nutrition.FOODS[only["key"]][k] * grams / 100, 2) for k in ("kcal", *MACROS)})
        only.update(stated, key="")
        if len(stated) == 4:
            only["_official"] = dict(kind="stated", item="", url="", checked_on="")

    # L2
    for a, b in _split_meat(foods_, info):
        reasons.append(say(f"「{name(a)}」和「{name(b)}」可能是同一样，请核对是否重复计算",
                           f"«{name(a)}» y «{name(b)}» pueden ser lo mismo. Revisá que no estén duplicados"))

    # L3. If a named product was left out, these may be its parts, and the reason above already covers them.
    others = " ".join(_fold(part) for n, (part, _, _) in enumerate(segments) if n not in own)
    parts = set().union(*(_NAMES[c][3] for c in used)) if used else set()
    repeated = [i["key"] for i in foods_ if isinstance(i.get("key"), str) and i["key"] in parts
                and not any(n in others for n in _known(i["key"]))]
    if repeated and not mentioned.keys() - used.keys():
        reasons.append(say("可能重复计算：", "Posible duplicado: ") + say("、", ", ").join(map(name, dict.fromkeys(repeated)))
                       + say("。整份成品里已经包含", ". Ya está incluido en el producto entero"))

    # L4 and L5
    energy = lambda i: (nutrition.FOODS[i["key"]]["kcal"] * (nutrition._num(i.get("grams"), 3000) or 0) / 100
                        if isinstance(i.get("key"), str) and i["key"] in nutrition.FOODS else nutrition._num(i.get("kcal"), 5000) or 0)
    total = sum(map(energy, foods_))
    for item in foods_:
        if item.get("_official") or isinstance(item.get("key"), str) and item["key"] in nutrition.FOODS:
            continue
        label = str(item.get("name") or "?").strip()[:40]
        kcal, p, c, f = (nutrition._num(item.get(k), 5000) for k in ("kcal", "protein", "carbs", "fat"))
        if not kcal:
            continue
        grams = nutrition._num(item.get("grams"), 3000)
        if grams and kcal > 9.2 * grams:
            reasons.append(say(f"「{label}」每克超过 9 千卡，请核对热量或克数", f"«{label}» supera 9 kcal por gramo. Revisá kcal o gramos"))
        elif None not in (p, c, f) and p + c + f and not re.search(_ALCOHOL, _fold(label)):
            expected = 4 * p + 4 * c + 9 * f
            if abs(kcal - expected) > max(40, .25 * max(kcal, expected)):
                reasons.append(say(f"「{label}」写的是 {kcal:.0f} kcal，按营养素算约 {expected:.0f} kcal，请核对",
                                   f"«{label}» dice {kcal:.0f} kcal, pero sus macros suman unas {expected:.0f}. Revisalo"))
        if len(foods_) > 1 and kcal >= 300 and kcal >= .4 * total:
            notes.append(say(f"这一餐约 {100 * kcal / total:.0f}% 的热量来自「{label}」，是 AI 估值，没有数据来源",
                             f"Cerca del {100 * kcal / total:.0f} % de las kcal viene de «{label}», estimado por IA sin fuente"))
    return {**data, "items": items}, list(dict.fromkeys(reasons)), list(dict.fromkeys(notes))


def panel(st, tr, rows=()):
    """Read-only list for admins."""
    if a := accuracy(rows):
        st.write(tr(f"按包装标签核对过 {a['n']} 条。平均差：热量 {a['calories']:g} kcal，蛋白质 {a['protein']:g} g，碳水 {a['carbs']:g} g，脂肪 {a['fat']:g} g。"
                    f"其中 {a['hidden']} 条热量对、营养素不对。",
                    f"{a['n']} registros verificados con etiqueta. Error medio: {a['calories']:g} kcal, proteína {a['protein']:g} g, "
                    f"carbohidratos {a['carbs']:g} g, grasa {a['fat']:g} g. En {a['hidden']} las kcal coinciden y los macros no."))
    for x in LESSONS:
        st.markdown(f"**{x['id']} · {tr(*x['title'])}**")
        st.caption(tr(*x["rule"]))
