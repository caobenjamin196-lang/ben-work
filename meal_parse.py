"""Shared production and evaluation parsing. No network or diary access."""
from dataclasses import dataclass
import lessons
import nutrition
from core import parse_json, validate, num, FIELDS, BadReply

QUESTIONS={
    "portion":("实际吃了多少，或占整份的几成？","¿Cuánto comiste o qué fracción del total?"),
    "weight":("实际吃下的可食部分有多少克？","¿Cuántos gramos comiste sin huesos ni cáscaras?"),
    "oil":("吃下的这份大约含多少克油？","¿Cuántos gramos de aceite quedaron en tu porción?"),
    "product":("请补充品牌、具体规格或营养标签。","Indicá marca, presentación o etiqueta nutricional."),
    "state":("这个重量是生重还是熟重？","¿Es el peso crudo o cocido?"),
}


@dataclass(frozen=True)
class Decision:
    action: str
    field: str | None = None

    def message(self):
        if self.action=="skip":
            return ("没有识别到已吃下的食物，未新增记录。","No se detectó consumo. No se agregó nada.")
        return QUESTIONS[self.field]


class CookieDetailsNeeded(Exception):
    pass


def food_prompt(info, lang):
    return ("辨认中国及拉美各国常见饮食，拆成配料并估算每样可食部分克数。未给出生熟状态时标明假设。"
                          "只返回 JSON：{\"items\":[{\"key\":\"配料清单里的 key，没有合适的就留空\",\"name\":\"配料名\",\"grams\":数字,"
                          "\"kcal\":数字,\"protein\":数字,\"carbs\":数字,\"fat\":数字}]}。"
                          "有品牌的包装成品请保留厂商、完整品名、口味和规格，key 留空。用实际吃喝量，不用整包规格代替。"
                          "清单外包装成品按克给出时填 grams；按毫升给出时只填 ml 数字，不填 grams，不假定密度。营养值按本次用量填写。"
                          "仅名称与配料完全相符才填 key。巧克力饼干不能使用通用 cookies，保留具体品种、品牌和包装信息。芝士蛋糕、六黑粉等清单外成品保留原名，key 留空，营养值填整份，不得重复拆算。三明治、咖喱饭拆出主食和配料，饮品分别计入奶、粉和酒精。" + lessons.prompt_rules() + "炒菜记得把食用油单独列出（清单里注明已含油或黄油的不用再列）。"
                          "照片和用户描述都要看：描述里另外写到的食物也要算进去，描述给出的克数以描述为准。只计算明确已经吃下的食物，排除否定、计划和他人的份量，改口时以后一次为准。若明确未进食或仅为计划，改为只返回 {\"action\":\"skip\"}。若未说明个人份量、共享比例或关键规格且无法可靠换算，禁止捏造克重，不给数字，改为只返回 {\"action\":\"clarify\",\"field\":\"portion\"}。field 可选 portion、weight、oil、product、state，选最影响结果的一项。"
                          "按用户说明区分生熟重。只计可食部分，去掉骨重；已去骨不重复扣除。不得把生重直接套用熟食数据，无法匹配则留空 key。配料清单（key=名称）：" + nutrition.catalog(lang) + "。用户描述：" + info)


def read(raw, info, lang, *, audit=None, zone="", foods=()):
    data, parts, skipped = parse_json(raw), [], []
    action=data.get("action") if isinstance(data,dict) else None
    if action in ("clarify","skip"):
        allowed={"action","field"} if action=="clarify" else {"action"}
        field=data.get("field","portion")
        if set(data)-allowed or not isinstance(field,str) or field not in QUESTIONS:
            raise BadReply("mixed or invalid decision")
        return Decision(action,field if action=="clarify" else None)
    if action not in (None,"estimate"):
        raise BadReply("unknown action")
    data, review = nutrition.review_foods(data, info, lang)
    data, doubts, notes = lessons.apply(data, info, lang, zone, foods)
    review = list(dict.fromkeys([*review, *doubts]))
    if notes:
        data["notes"] = list(dict.fromkeys([*data.get("notes", []), *notes]))
    if isinstance(data, dict) and isinstance(data.get("items"), list) and any(
            nutrition.cookie_needs_details(i) for i in data["items"]):
        raise CookieDetailsNeeded()
    try:
        found = nutrition.from_ai(data, lang, breakdown=parts, skipped=skipped)
    except ValueError:
        if review or "calories" not in data:
            raise
        found = {**data, **{k: num(data.get(k) or 0) for k in FIELDS}}, 0, 0
    if audit is not None:
        # The diary has historically filled missing macros with zero. Do not
        # treat these placeholders as measured values when scoring.
        items=data.get("items") or []
        for field in ("protein","carbs","fat"):
            if not items or any(not isinstance(i,dict) or
                                (i.get("key") not in nutrition.FOODS and nutrition._num(i.get(field),5000) is None)
                                for i in items):
                audit.add(field)
    validate(found[0])
    return (*found, parts, skipped, review, data.get("notes", []))
