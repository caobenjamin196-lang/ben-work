"""Child nutrition tracking (0–10 years). General guidance only; no calorie targets for children."""
import datetime as dt

STAGES = {
    "milk":    dict(zh="奶为主阶段", es="Etapa de leche"),
    "wean":    dict(zh="辅食添加期", es="Alimentación complementaria"),
    "toddler": dict(zh="幼儿期", es="Primera infancia"),
    "school":  dict(zh="学龄期", es="Edad escolar"),
}

CHECKS = {
    "milk": [("vitd", "☀️ 按医嘱补充维生素 D", "☀️ Vitamina D según indicación médica")],
    "wean": [("iron", "🥩 吃了富含铁的辅食", "🥩 Comida rica en hierro"),
             ("vegfruit", "🥕 吃了蔬菜或水果泥", "🥕 Puré de verdura o fruta"),
             ("milk_ok", "🍼 奶量正常", "🍼 Leche como siempre"),
             ("no_salt", "🧂 没加盐、糖、蜂蜜", "🧂 Sin sal, azúcar ni miel")],
    "toddler": [("grain", "🍚 谷薯类", "🍚 Cereales y tubérculos"),
                ("veg", "🥬 蔬菜", "🥬 Verduras"),
                ("fruit", "🍎 水果", "🍎 Frutas"),
                ("protein", "🥚 肉蛋鱼豆", "🥚 Carne, huevo, pescado o legumbres"),
                ("dairy", "🥛 奶或奶制品", "🥛 Leche o lácteos"),
                ("water", "💧 喝白开水", "💧 Agua"),
                ("no_sugar", "🚫 没喝含糖饮料", "🚫 Sin bebidas azucaradas")],
    "school": [("breakfast", "🍳 吃了早餐", "🍳 Desayunó"),
               ("dairy", "🥛 喝奶或吃奶制品", "🥛 Leche o lácteos"),
               ("veg", "🥬 每餐有蔬菜", "🥬 Verduras en cada comida"),
               ("fruit", "🍎 吃了水果", "🍎 Fruta"),
               ("protein", "🥚 肉蛋鱼豆", "🥚 Carne, huevo, pescado o legumbres"),
               ("no_sugar", "🚫 没喝含糖饮料", "🚫 Sin bebidas azucaradas"),
               ("outdoor", "🏃 户外活动", "🏃 Juego al aire libre")],
}

TIPS = {
    "milk": [("6 个月内以母乳或配方奶为主，按需喂养。", "Hasta los 6 meses, leche materna o fórmula a demanda."),
             ("维生素 D 等补充剂请按儿科医生的建议。", "Suplementos como la vitamina D, según el pediatra.")],
    "wean": [("满 6 个月开始添加辅食，先从富含铁的泥糊状食物开始。", "Desde los 6 meses, empezar con purés ricos en hierro."),
             ("每次只加一种新食物，观察几天有没有过敏反应。", "Un alimento nuevo a la vez; observar unos días si hay reacción."),
             ("1 岁以内不加盐、糖，不吃蜂蜜。", "Antes del año: sin sal, sin azúcar y sin miel.")],
    "toddler": [("每天尽量吃到五大类食物，种类多比数量多更重要。", "Intentar los cinco grupos cada día; la variedad importa más que la cantidad."),
                ("少给零食和含糖饮料，口渴喝白开水。", "Pocos snacks y nada de bebidas azucaradas; para la sed, agua."),
                ("鼓励孩子自己吃饭，不追着喂。", "Animar a comer solo, sin perseguirlo con la cuchara.")],
    "school": [("每天吃早餐，早餐里有谷物、蛋白质和奶。", "Desayunar todos los días: cereal, proteína y lácteo."),
               ("少喝含糖饮料，零食选水果、奶、坚果。", "Pocas bebidas azucaradas; snacks de fruta, lácteos o frutos secos."),
               ("每天到户外活动、玩耍。", "Jugar al aire libre todos los días.")],
}

REACTIONS = {
    "none": ("没有不适", "Sin reacción"),
    "rash": ("起疹子", "Sarpullido"),
    "gut": ("腹泻或呕吐", "Diarrea o vómitos"),
    "other": ("其他不适", "Otra molestia"),
}

DISCLAIMER = ("仅作记录和一般参考。喂养、过敏和生长发育问题请咨询儿科医生。",
              "Solo registro y orientación general. Consulta al pediatra sobre alimentación, alergias o crecimiento.")


def months_old(birth, today):
    m = (today.year - birth.year) * 12 + today.month - birth.month
    if today.day < birth.day:
        m -= 1
    return m


def stage(birth, today):
    """Return a stage key, or None when the child is not yet born or older than 10."""
    if birth > today:
        return None
    m = months_old(birth, today)
    if m < 6:
        return "milk"
    if m < 12:
        return "wean"
    if m < 60:
        return "toddler"
    if m < 132:
        return "school"
    return None


def age_text(birth, today, es=False):
    m = months_old(birth, today)
    y, mm = divmod(m, 12)
    if es:
        if y == 0:
            return f"{m} meses" if m != 1 else "1 mes"
        return f"{y} año{'s' if y > 1 else ''}" + (f" y {mm} mes{'es' if mm != 1 else ''}" if mm else "")
    if y == 0:
        days = (today - birth).days
        return f"{m} 个月" if m else f"{days} 天"
    return f"{y} 岁" + (f" {mm} 个月" if mm else "")


def parse_date(value):
    return value if isinstance(value, dt.date) else dt.date.fromisoformat(value)
