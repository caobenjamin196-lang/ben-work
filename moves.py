"""Exercise estimates. The model only says what was done. The app works out the energy.

kcal = (MET - 1) * body weight * hours, the same formula as budgets.active_kcal.
MET values: 2024 Adult Compendium of Physical Activities, pacompendium.com.
No network, no diary access. To add an exercise: one line in MOVES and a case in test_moves.py.
"""
import math
import re
from collections import namedtuple

Move = namedtuple("Move", "zh es kind usual low mid high rep hint", defaults=(None, ""))
# kind: speed = by pace when there is a distance, time = needs minutes, sets = minutes or repetitions
# rep: MET while the repetitions are being done. Minutes of strength training include the pauses, so they use usual/high.
MOVES = {
    "walk": Move("走路", "Caminata", "speed", 3.8, 2.8, 3.8, 4.8),
    "run": Move("跑步", "Correr", "speed", 7.5, 6.5, 7.5, 9.3),
    "bike": Move("骑行", "Bicicleta", "speed", 4.0, 4.0, 7.0, 9.0),
    "hike": Move("徒步", "Senderismo", "time", 5.3, 3.8, 5.3, 6.0),
    "stairs": Move("爬楼梯", "Escaleras", "time", 6.8, 4.5, 6.8, 9.3),
    "rope": Move("跳绳", "Saltar la soga", "time", 11.0, 9.0, 11.0, 11.0),
    "elliptical": Move("椭圆机", "Elíptico", "time", 5.0, 5.0, 5.0, 9.0),
    "row": Move("划船机", "Remo en máquina", "time", 5.0, 5.0, 5.0, 7.5),
    "hiit": Move("高强度间歇", "HIIT", "time", 7.0, 7.0, 7.0, 11.0),
    "jump_warmup": Move("跳跃类热身", "Entrada en calor con saltos", "time", 6.0, 3.8, 6.0, 7.5, None, "增高运动、开合跳等自重跳跃组合"),
    "stretch": Move("拉伸", "Estiramiento", "time", 2.3, 2.3, 2.3, 2.3),
    "yoga": Move("瑜伽", "Yoga", "time", 2.3, 2.0, 2.3, 4.0),
    "pilates": Move("普拉提", "Pilates", "time", 2.8, 1.8, 2.8, 2.8),
    "weights": Move("力量训练", "Pesas", "sets", 3.5, 3.5, 3.5, 6.0, 3.5, "没有单独列出的器械或哑铃动作"),
    "squat": Move("深蹲", "Sentadilla", "sets", 3.5, 3.5, 3.5, 6.0, 5.0),
    "split_squat": Move("保加利亚分腿蹲", "Sentadilla búlgara", "sets", 3.5, 3.5, 3.5, 6.0, 5.0, "后脚搭在椅子或凳子上，单腿下蹲"),
    "lunge": Move("弓步蹲", "Estocada", "sets", 3.5, 3.5, 3.5, 6.0, 5.0, "双脚都在地面，前后开立下蹲"),
    "deadlift": Move("硬拉", "Peso muerto", "sets", 3.5, 3.5, 3.5, 6.0, 5.0, "含罗马尼亚硬拉、单腿硬拉，屈髋俯身"),
    "bridge": Move("臀桥", "Puente de glúteos", "sets", 3.5, 2.8, 3.5, 3.8, 3.5, "含臀推"),
    "pushup": Move("俯卧撑", "Flexiones", "sets", 3.8, 2.8, 3.8, 7.5, 3.8),
    "pullup": Move("引体向上", "Dominadas", "sets", 3.8, 2.8, 3.8, 7.5, 3.8),
    "core": Move("腹部训练", "Abdominales", "sets", 2.8, 2.8, 2.8, 3.8, 2.8, "卷腹、仰卧起坐、平板支撑"),
    "burpee": Move("波比跳", "Burpees", "sets", 7.5, 7.5, 7.5, 7.5, 7.5),
    "swing": Move("壶铃摆动", "Swing con pesa rusa", "sets", 7.5, 7.5, 7.5, 7.5, 9.8),
}
# (mph, MET), middle of each Compendium band. Joined by straight lines so that 4.5 and 4.6 km/h do not jump a step.
PACE = {
    "walk": ((1.5, 2.3), (2.2, 2.8), (2.5, 3.0), (3.1, 3.8), (3.7, 4.8), (4.2, 5.5), (4.7, 7.0), (5.25, 8.5)),
    "run": ((3.15, 3.3), (4.1, 6.5), (4.55, 7.8), (5.1, 8.5), (5.65, 9.0), (6.15, 9.3), (6.7, 10.5), (7.0, 11.0), (7.5, 11.8),
            (8.0, 12.0), (8.6, 12.5), (9.0, 13.0), (9.45, 14.8), (10.0, 14.8), (11.0, 16.8), (12.0, 18.5)),
    "bike": ((5.5, 3.5), (9.4, 5.8), (10.95, 6.8), (12.95, 8.0), (14.95, 10.0)),
}
TOP_KMH = {"walk": 9, "run": 22, "bike": 45}
USUAL_KMH = {"walk": 4.8, "run": 8.0}       # only when there is a distance and no time
REP = (3, 4, 5)                             # seconds per repetition: low, used, high
MILE = 1.609344


class Unclear(Exception):
    """Something only the person knows is missing. Not a bad reply, so it is not asked twice."""
    def __init__(self, zh, es):
        super().__init__(zh)
        self.pair = (zh, es)


# --- What the person actually wrote. A duration the model made up must never reach the sum. ---
_DIGIT = dict(zip("零一二两三四五六七八九", (0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9)))
_N = r"(\d+(?:[.,]\d+)?|[零一二两三四五六七八九十百]+)"
_HOUR, _MIN = r"(?:小时|钟头|horas?|hours?|hs?(?![a-z]))", r"(?:分钟|分(?![之腿组])|minutos?|minutes?|mins?\b|['′](?!\w))"


_PACE_TEXT = re.compile(rf"(?:每|一)\s*(?:公里|千米|km)\s*{_N}\s*{_MIN}|{_N}\s*{_MIN}\s*(?:/|每|por|al?)\s*(?:公里|千米|km)", re.I)


def _number(s):
    if re.match(r"\d", s):
        return float(s.replace(",", "."))
    total = part = 0
    for c in s:
        if c in "十百":
            total += (part or 1) * (10 if c == "十" else 100)
            part = 0
        else:
            part = _DIGIT[c]
    return float(total + part)


def stated_minutes(text):
    """Every duration in the text, in minutes. 1小时20分 is one duration."""
    t = text.lower()
    found = []

    def take(pattern, value):
        nonlocal t
        for m in re.finditer(pattern, t):
            found.append(value(m))
        t = re.sub(pattern, " ; ", t)
    # "minutos por km", "每公里6分钟" and "6分钟/公里" are paces, not durations.
    t = _PACE_TEXT.sub(" ; ", t)
    take(rf"{_N}\s*个?半\s*{_HOUR}", lambda m: _number(m[1]) * 60 + 30)
    take(rf"{_N}\s*个?\s*{_HOUR}\s*(?:半|y media)", lambda m: _number(m[1]) * 60 + 30)
    take(rf"{_N}\s*个?\s*{_HOUR}\s*(?:零|又|y)?\s*{_N}\s*(?:{_MIN})?", lambda m: _number(m[1]) * 60 + _number(m[2]))
    take(r"三刻钟|tres cuartos de hora", lambda m: 45)
    take(r"一刻钟|(?:un )?cuarto de hora", lambda m: 15)
    take(rf"半\s*个?\s*{_HOUR}|media hora", lambda m: 30)
    take(rf"{_N}\s*个?\s*{_HOUR}", lambda m: _number(m[1]) * 60)
    take(r"\buna? hora\b", lambda m: 60)
    take(rf"{_N}\s*(?:多\s*)?{_MIN}", lambda m: _number(m[1]))
    return [m for m in found if m > 0]


# The duration itself is repeated: "各 30 分钟", "5 组 × 2 分钟", "20 min cada uno", intervals.
_EACH = re.compile(rf"(?:各|每|分别|组|cada|[x×*])[^，。；;,\d]{{0,8}}?{_N}\s*个?\s*(?:{_HOUR}|{_MIN})|{_MIN}\s*(?:cada|c/u|每)|重复|循环|repet|intervalo", re.I)
_KCAL = re.compile(r"\d\s*(?:kcal|千卡|大卡|卡路里|cal\b|calor)|[十百]\S{0,6}(?:千卡|大卡)", re.I)
_DISTANCE = re.compile(r"公里|千米|\bkm\b|\dkm|kil[oó]metro|\d\s*(?:米|metros?\b|m\b)|[一二两三四五六七八九十]里|\d\s*里|英里|mill?as?\b|miles?\b", re.I)
_COUNT = re.compile(r"[\d一二两三四五六七八九十百]\s*(?:个(?!半|小时|钟头)|次|下|组)|repeticion|\breps?\b|\bveces\b|\bseries?\b|\d\s*[x×*]\s*\d", re.I)


def prompt(info, lang):
    names = "；".join(f"{k}={m.zh}" + (f"（{m.hint}）" if m.hint else "") for k, m in MOVES.items())
    return ("整理用户做过的运动。只返回 JSON 对象 {\"items\":[...],\"total_minutes\":数字或null}，不要计算热量。每个动作一项，字段："
            "move（下表中最贴合的代码，都不合适就留空字符串）、name（动作名称，用" + ("中文" if lang == "zh" else "西班牙语") + "）、"
            "minutes（这个动作自己的分钟数）、km（公里数）、reps（总次数，两条腿或多组要加总）、kg（配重）、"
            "effort（low、mid 或 high，只在用户说了快慢或累不累时填）、met（仅当 move 为空时，按成人活动汇编填该活动的 MET）。"
            "用户没写的一律填 null，不要猜时长、距离或次数。几个动作共用一个总时长时，只填 total_minutes。"
            "按动作描述判断 move，不只看用户用的名称；描述和名称不一致时以描述为准。不是运动就返回空 items。\n"
            "代码表：" + names + "\n用户描述：" + info)


def _optional(value, top):
    if value is None or value == "":
        return None
    if isinstance(value, str):
        value = value.strip().replace(",", ".")
        if not re.fullmatch(r"\d+(?:\.\d+)?", value):
            raise ValueError("not a number")
        value = float(value)
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= top:
        raise ValueError("number out of range")
    return float(value) or None


def _by_pace(move, mph):
    points = PACE[move]
    if mph <= points[0][0]:
        return points[0][1]
    for (a, x), (b, y) in zip(points, points[1:]):
        if mph <= b:
            return x + (y - x) * (mph - a) / (b - a)
    return points[-1][1]


def _items(data, info):
    rows = data.get("items")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 20 or not all(isinstance(r, dict) for r in rows):
        raise ValueError("no exercises")
    times = stated_minutes(info)
    far, counted = bool(_DISTANCE.search(info)), bool(_COUNT.search(info))
    out = []
    for r in rows:
        move = r.get("move") if r.get("move") in MOVES else ""
        name = r.get("name")
        name = " ".join(re.sub(r"[\[\]*_`<>\\$~#|]", " ", name).split())[:60] if isinstance(name, str) and name.strip() else ""
        if not name and not move:
            raise ValueError("unnamed exercise")
        out.append(dict(move=move, name=name, effort=r.get("effort") if r.get("effort") in ("low", "mid", "high") else None,
                        minutes=_optional(r.get("minutes"), 1440) if times else None,
                        km=_optional(r.get("km"), 400) if far else None,
                        reps=_optional(r.get("reps"), 20000) if counted else None,
                        kg=_optional(r.get("kg"), 500), met=None if move else _optional(r.get("met"), 30)))
    pace = _PACE_TEXT.search(info)
    for r in out:
        if pace and r["move"] in ("walk", "run") and r["km"] and not r["minutes"]:
            r["minutes"] = round(r["km"] * _number(next(g for g in pace.groups() if g)), 1)
    total = _optional(data.get("total_minutes"), 1440) if times else None
    each = bool(_EACH.search(info))
    own = [r["minutes"] for r in out if r["minutes"]]
    if len(own) > 1 and len(own) == len(out) and len(set(own)) == 1 and len(times) == 1 and not each:
        # "深蹲和臀桥，30 分钟": one duration copied to every exercise
        total = own[0]
        for r in out:
            r["minutes"] = None
        own = []
    if total and own:       # the total includes the exercises that have their own time
        total = total - sum(own) if total - sum(own) > .5 and len(own) < len(out) else None
    # An invented duration inflates the sum even when the text has a real one somewhere else.
    if times and not each and sum(own) + (total or 0) > sum(times) * 1.05 + .5:
        raise ValueError("longer than the text says")
    return out, total


def _one(r, kg):
    """(net MET, minutes, low minutes, high minutes, spread, note) for one exercise, or None without a duration."""
    m = MOVES.get(r["move"])
    label = r["name"] or m.zh
    if not m:
        if not r["met"]:
            return None
        if not 1.3 <= r["met"] <= 15:
            raise ValueError("MET out of range")
        return (r["met"], r["minutes"], .3, "ai") if r["minutes"] else None
    met = {"low": m.low, "mid": m.mid, "high": m.high}.get(r["effort"], m.usual)
    if m.kind == "speed" and r["km"]:
        guessed = not r["minutes"]
        if guessed and r["move"] not in USUAL_KMH:
            return None
        minutes = r["minutes"] or r["km"] / USUAL_KMH[r["move"]] * 60
        kmh = r["km"] / minutes * 60
        if kmh > TOP_KMH[r["move"]]:
            raise Unclear(f"{label}的平均时速算出来是 {kmh:.0f} 公里，请核对距离和时间。",
                          f"{label}: la velocidad media da {kmh:.0f} km/h. Revisá distancia y tiempo.")
        return _by_pace(r["move"], kmh / MILE), minutes, .25 if guessed else .15, "pace" if guessed else "speed"
    if m.kind == "sets" and r["reps"] and (not r["minutes"] or r["minutes"] * 60 < r["reps"] * REP[2]):
        # Repetitions alone. Written minutes win unless they are longer than the work itself and so include the pauses.
        return m.rep, r["minutes"] or r["reps"] * REP[1] / 60, .25, "reps" if not r["minutes"] else "time"
    return (met, r["minutes"], .3, "time") if r["minutes"] else None


def _title(r, tr):
    m = MOVES.get(r["move"])
    bits = [r["name"] or tr(m.zh, m.es)]
    if r["kg"]:
        bits.append(f"{r['kg']:g} kg")
    if r["km"]:
        bits.append(f"{r['km']:g} km")
    if r["reps"]:
        bits.append(tr(f"{r['reps']:g} 次", f"{r['reps']:g} reps"))
    if r["minutes"]:
        bits.append(f"{r['minutes']:g} min")
    return " ".join(bits)


def read(data, info, kg, tr):
    """Model reply -> dict(food, burned, low, high, moves, notes). ValueError: unusable reply. Unclear: ask the person."""
    if not 0 < kg <= 500:
        raise ValueError("invalid weight")
    rows, shared = _items(data, info)
    work = []
    if shared:
        open_rows = [r for r in rows if not r["minutes"]]
        mets = []
        for r in open_rows:
            m = MOVES.get(r["move"])
            if m:
                mets.append({"low": m.low, "mid": m.mid, "high": m.high}.get(r["effort"], m.usual))
            elif r["met"] and 1.3 <= r["met"] <= 15:
                mets.append(r["met"])
            else:
                raise ValueError("exercise without an intensity")
        for r, met in zip(open_rows, mets):
            work.append((r, (met, shared / len(open_rows), .3, "shared" if MOVES.get(r["move"]) else "ai")))
        rows = [r for r in rows if r["minutes"]]
    missing = []
    for r in rows:
        found = _one(r, kg)
        if found:
            work.append((r, found))
        else:
            missing.append(r["name"] or tr(MOVES[r["move"]].zh, MOVES[r["move"]].es))
    if missing:
        names = "、".join(missing)
        raise Unclear(f"{names}做了多久？写上分钟数（力量动作也可以写次数）再估算。",
                      f"¿Cuánto duró? ({', '.join(missing)}) Agregá los minutos o, en fuerza, las repeticiones.")
    if sum(w[1] for _, w in work) > 1440:
        raise ValueError("more than a day")
    moves, low, high, total = [], 0, 0, 0
    notes = set()
    for r, (met, minutes, spread, basis) in work:
        burned = (met - 1) * kg * minutes / 60
        total += burned
        low += burned * (1 - spread)
        high += burned * (1 + spread)
        notes.add(basis)
        moves.append(dict(move=r["move"] or "other", name=_title(r, tr), minutes=round(minutes, 1), met=round(met, 1),
                          kcal=round(burned), basis=basis))
    say = {"reps": tr("没写时长的力量动作按每次 3–5 秒算，不含组间休息", "Fuerza sin duración: 3–5 s por repetición, sin contar pausas"),
           "pace": tr("没写时长，按常见速度算", "Sin duración: se usó un ritmo habitual"),
           "shared": tr("总时长平均分给各个动作", "La duración total se repartió por igual"),
           "ai": tr("有动作不在强度表里，强度由 AI 给出，请核对", "Hay ejercicios fuera de la tabla. Intensidad según la IA: revisala")}
    extra = [tr("你写的热量没有采用。手表或其他 App 的数请在下面直接改", "Las kcal del texto no se usaron. Si son del reloj u otra app, corregí el valor abajo")] if _KCAL.search(info) else []
    food = " + ".join(x["name"] for x in moves)
    if shared:
        food += f" · {sum(w[1] for _, w in work):g} min"
    return dict(food=food[:400], burned=round(total, 1), low=round(low), high=round(high), moves=moves,
                notes=[say[k] for k in say if k in notes] + extra)


def lines(moves, kg, tr):
    """How each number was worked out, for the draft and for the saved entry."""
    return [tr(f"{x['name']}：强度 {x['met']:g} MET × {x['minutes']:g} 分钟 ≈ {x['kcal']:g} kcal",
               f"{x['name']}: {x['met']:g} MET × {x['minutes']:g} min ≈ {x['kcal']:g} kcal") for x in moves] + [
        tr(f"按 {kg:g} kg 计算，已扣除静息消耗。", f"Para {kg:g} kg, sin el gasto en reposo.") +
        " [2024 Compendium](https://pacompendium.com/)"]
