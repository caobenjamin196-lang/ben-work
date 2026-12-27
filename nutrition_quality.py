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


def source_lines(parts, foods, zh):
    for key, grams, kcal in parts:
        f = foods.get(key, {})
        label = f.get("zh" if zh else "es") or ("未匹配项" if zh else "Sin coincidencia")
        ref = ("B · USDA SR28 #" + str(f["ndb"]) if f.get("ndb") else
               ("E · 估算，请核对" if zh else "E · Estimación, revisar"))
        yield f"{label} · {grams:g} g · {kcal:.1f} kcal · {ref}"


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
