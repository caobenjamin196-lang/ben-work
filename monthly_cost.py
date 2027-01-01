"""Offline USD reconciliation. One complete month, aggregates and anonymous attempts only."""
import json
import sys
from pathlib import Path
from decimal import Decimal, InvalidOperation, localcontext

OVERHEAD = ("cloud", "storage", "network", "human_review", "fixed", "other")


def require(condition):
    if not condition:
        raise ValueError("Invalid monthly input")


def amount(x):
    if x is None:
        return None
    require(type(x) in (int, float, Decimal))
    d = Decimal(str(x))
    require(d.is_finite() and 0 <= d <= 10**15 and d.as_tuple().exponent >= -18)
    return d


def report(data):
    with localcontext() as ctx:
        ctx.prec = 60
        return reconcile(data)


def reconcile(data):
    require(type(data) is dict and set(data) == {"attempts", "expected", "overhead", "saved", "mau"})
    rows, expected, overhead = data["attempts"], data["expected"], data["overhead"]
    require(type(rows) is list and type(overhead) is dict and set(overhead) <= set(OVERHEAD))
    require(type(expected) is dict and set(expected) == {"text", "vision"})
    for n in [data["saved"], data["mau"], *expected.values()]:
        require(n is None or (type(n) is int and 0 <= n <= 10**15))
    require(not (data["saved"] and data["mau"] == 0))
    missing = []
    total = [Decimal(0), Decimal(0)]
    for k in OVERHEAD:
        value = amount(overhead.get(k))
        if value is None:
            missing.append(k)
        else:
            total = [v + value for v in total]
    counts = {"text": 0, "vision": 0}
    failed = retries = unknown = 0
    for row in rows:
        require(type(row) is dict and set(row) == {"route","failed","retry","low_usd","high_usd"})
        route = row["route"]
        require(type(route) is str and route in counts)
        require(type(row["failed"]) is bool and type(row["retry"]) is bool)
        counts[route] += 1
        failed += row["failed"]
        retries += row["retry"]
        lo, hi = amount(row["low_usd"]), amount(row["high_usd"])
        if lo is None or hi is None:
            unknown += 1
            continue
        require(lo <= hi)
        total[0] += lo
        total[1] += hi
    for route, count in counts.items():
        if expected[route] != count:
            missing.append(route + "_reconciliation")
    if unknown:
        missing.append("attempt_prices")

    def unit(n):
        return [str(v / n) for v in total] if n and not missing else None

    return dict(counts=counts, failed=failed, retries=retries, unpriced=unknown, missing=missing,
                total_usd=unit(1), per_saved_usd=unit(data["saved"]), per_mau_usd=unit(data["mau"]))


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


if __name__ == "__main__":
    try:
        path, = sys.argv[1:]
        payload = json.loads(Path(path).read_text(encoding="utf8"), parse_float=Decimal,
                             object_pairs_hook=unique)
        print(json.dumps(report(payload)))
    except (OSError, ValueError, RecursionError, InvalidOperation):
        sys.exit("Invalid monthly input")
