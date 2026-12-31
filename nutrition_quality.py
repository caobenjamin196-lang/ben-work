"""Non-clinical quality checks. No raw prompts, photos or account IDs in telemetry."""
import datetime as dt
import math
import statistics

WINDOWS = (7, 30, 90)
# Research features are visible to testers; there is no paywall or subscription check.
CAPABILITIES = {
    "diary": "public", "history": "public", "food_sources": "public",
    "safety": "public", "rolling": "trial", "model_meter": "admin",
    "auto_adjust": "off", "billing": "off",
}


def enabled(feature, admin=False):
    mode = CAPABILITIES.get(feature)
    return mode in ("public", "trial") or (mode == "admin" and admin)


def usage_event(channel, response, vision, elapsed):
    usage = response.get("usage") or {}
    def count(key):
        value = usage.get(key)
        return value if type(value) is int and value >= 0 else None
    incoming, outgoing = count("prompt_tokens"), count("completion_tokens")
    hit = count("prompt_cache_hit_tokens")
    event = dict(provider=channel["provider"], model=channel["model"],
                 returned_model=response.get("model") or channel["model"],
                 model_reported=bool(response.get("model")),
                 route="photo" if vision else "text", ms=round(elapsed*1000),
                 incoming=incoming, outgoing=outgoing, hit=hit)
    # USD per million tokens. Save a range, not a reconstructed invoice.
    if (channel["provider"] == "deepseek" and channel["model"] == "deepseek-flash"
            and incoming is not None and outgoing is not None and (hit is None or hit <= incoming)):
        maximum_hit = incoming if hit is None else hit
        minimum_hit = hit or 0
        event.update(rate_date="2026-12-27",
                     low_usd=(maximum_hit*.003+(incoming-maximum_hit)*.15+outgoing*.6)/1e6,
                     high_usd=(minimum_hit*.006+(incoming-minimum_hit)*.3+outgoing*1.2)/1e6)
    return event


def _official(source, zh):
    grade, cn, es = {"personal":("C","我的食品标签","Etiqueta de Mis alimentos"), "manufacturer":("A","厂商标签","Ficha del fabricante"),
                     "stated":("C","你写的数值","Valores que escribiste")}.get(source.get("kind"), ("A","官网整份","Web oficial"))
    return " · ".join(x for x in (grade, cn if zh else es, source.get("checked_on")) if x)


def source_lines(parts, foods, zh):
    for part in parts:
        key, grams, kcal = part
        f = foods.get(key, {})
        label = f.get("zh" if zh else "es") or getattr(part, "label", "") or ("未匹配项" if zh else "Sin coincidencia")
        official = getattr(part, "official", None)
        ref = (_official(official, zh) if official else "B · USDA SR28 #" + str(f["ndb"]) if f.get("ndb") else
               ("E · 估算，请核对" if zh else "E · Estimación, revisar"))
        amount = f"{grams:g} g · " if grams else ""
        yield f"{label} · {amount}{kcal:.1f} kcal · {ref}"


def window_stats(rows, weights, today, span, checks=None):
    """Completed calendar days only. Require food and explicit records for each meal; never infer skipped meals."""
    if span not in WINDOWS:
        raise ValueError("Unsupported window")
    days = [(today-dt.timedelta(days=i)).isoformat() for i in range(span,0,-1)]
    by_day = {d:{} for d in days}
    for r in rows:
        k, d = r.get("kind"), r.get("date")
        if d not in by_day or r.get("removed") or k not in ("breakfast","lunch","dinner","snacks"):
            continue
        value = r.get("calories")
        if type(value) in (int,float) and math.isfinite(value) and value > 0:
            by_day[d][k] = by_day[d].get(k,0)+value
    required = {"breakfast","lunch","dinner"}
    meals, skipped_days = {}, 0
    for d, actual in by_day.items():
        if not actual:
            continue
        missing = required.difference(actual)
        skipped = ((checks or {}).get(d) or {}).get("skipped") or []
        if not isinstance(skipped, (list,tuple,set)):
            skipped = []
        if missing.issubset(skipped):
            meals[d] = sum(actual.values())
            skipped_days += int(bool(missing))
    w = {d:weights[d] for d in days if type(weights.get(d)) in (float,int) and 0 < weights[d] < 500}
    result = dict(span=span, logged=sum(bool(a) for a in by_day.values()), complete=len(meals),
                  skipped_days=skipped_days, weigh_ins=len(w), mean=round(statistics.mean(meals.values())) if len(meals) >= 2 else None,
                  change=None, stable_intake=None)
    if span < 30:
        return result
    first, last = ([w[d] for d in seq if d in w] for seq in (days[:7],days[-7:]))
    if min(len(first),len(last)) < 4:
        return result
    shift = statistics.median(last)-statistics.median(first)
    result["change"] = round(shift,2)
    # Conservative exploratory baseline. No fixed kcal/kg conversion or automatic diet change.
    if len(meals) >= .9*span and len(w) >= .6*span and abs(shift) <= .005*statistics.median(first):
        if all(abs(kg-statistics.median(first)) <= .02*statistics.median(first) for kg in w.values()):
            result["stable_intake"] = result["mean"]
    return result


# Evidence grades describe provenance, never a measured accuracy probability.
_LEVELS = {
    "manufacturer": ("A", "厂商标示值，核对市场、规格和用量", "Ficha del fabricante. Verificá país, presentación y cantidad"),
    "database": ("B", "数据库参考，核对品种、生熟和可食重量", "Base de datos. Revisá variedad, cocción y peso comestible"),
    "recipe": ("C", "按所填配料计算，假设整份混合均匀", "Cálculo con ingredientes indicados. Se supone mezcla uniforme"),
    "personal": ("C", "按自填标签换算，核对每份单位", "Etiqueta ingresada por vos. Verificá la unidad de la porción"),
    "template": ("D", "含参考用量，替换成实际克数可减少误差", "Incluye cantidades de referencia. Ingresá los pesos reales"),
    "estimated_amount": ("D", "食材已匹配数据库，份量仍需核对", "Ingredientes de la base. Revisá las cantidades"),
    "mixed": ("E", "部分食材未匹配，请逐项核对", "Hay ingredientes sin coincidencia. Revisá cada uno"),
    "estimate": ("E", "估算值，请核对营养表和份量", "Estimación. Verificá la etiqueta y la cantidad"),
    "incomplete": (None, "信息不全，不能当作完整摄入量", "Faltan datos. No usar como total consumido"),
}


def evidence(kind, *, reasons=(), defaults=()):
    grade, zh, es = _LEVELS[kind]
    amount = {"incomplete":"unresolved", "template":"includes_defaults",
              "estimated_amount":"check_amount", "mixed":"check_amount",
              "estimate":"check_amount"}.get(kind, "supplied")
    return dict(grade=grade, basis=kind, portion_basis=amount, reasons=list(dict.fromkeys(reasons)),
                defaults=sorted(set(defaults)), text=dict(zh=zh, es=es))


def caption(info, tr):
    prefix = tr("依据 ", "Fuente ") + info["grade"] + " · " if info["grade"] else ""
    return prefix + tr(info["text"]["zh"], info["text"]["es"])


def meal_evidence(matched, count, *, missing=False, review=False, ai=False):
    reasons = ["check_portion"]
    if review:
        reasons.append("review_ingredients")
    if missing:
        return evidence("incomplete", reasons=["omitted_items", *reasons])
    if not matched:
        kind = "estimate"
    elif matched < count:
        kind = "mixed"
    else:
        kind = "estimated_amount" if ai or review else "database"
    info = evidence(kind, reasons=reasons)
    # An agent can supply estimated grams. No measurement can be inferred.
    info["portion_basis"] = "ai_estimate" if ai else "check_amount"
    return info


def recipe_evidence(result):
    if not result.get("portion") or result.get("status") not in ("estimate", "preview"):
        return evidence("incomplete", reasons=["resolve_questions"])
    if result.get("source_type") == "manufacturer":
        return evidence("manufacturer", reasons=["check_market_and_size"])
    if result.get("source_type") == "user_reported":
        return evidence("personal", reasons=["check_label"])
    basis = result.get("basis", {})
    defaults = {k for k,v in basis.items() if v not in ("input","sum_of_two_steps")} if isinstance(basis,dict) else set()
    if "overrides" in result:
        defaults.update(set(result["grams"]) - set(result["overrides"]))
    info = evidence("template" if defaults else "recipe", defaults=defaults,
                    reasons=["check_ingredients"] if defaults else ["uniform_share"])
    # Explicit oil scenarios from the calculator, not statistical confidence limits.
    scenarios = result.get("oil_scenarios", [])
    if "oil" in defaults and len(scenarios) >= 2:
        info["oil_comparison"] = [dict(batch_oil_g=s["oil_g"],portion_kcal=s["portion_kcal"])
                                  for s in scenarios]
    return info


def label_evidence(result):
    if result.get("status")!="matched" or not result.get("record"):
        return evidence("incomplete", reasons=["verify_product_and_unit"])
    return evidence({"manufacturer":"manufacturer","USDA SR Legacy":"database",
                     "user_confirmed":"personal"}.get(result.get("source"),"estimate"),
                    reasons=["check_portion"])


def with_quality(result, kind="recipe"):
    if kind=="label":
        info=label_evidence(result)
    elif kind=="chain":
        info=evidence("manufacturer",reasons=["check_market_and_size"]) if result.get("portion") else evidence("incomplete")
    elif kind=="drink":
        info=evidence("personal") if result.get("total_kcal") is not None else evidence("incomplete",reasons=["partial_energy"])
    else:
        info=recipe_evidence(result)
    return dict(result, quality=info)
