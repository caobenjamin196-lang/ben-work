"""Read legacy cup counts without rewriting historical data."""
CUP_ML = 250
GOAL_ML = 8 * CUP_ML


def water_ml(doc):
    if doc.get("water_ml") is not None:
        return int(doc["water_ml"])
    if doc.get("water") is not None:
        return int(doc["water"] * CUP_ML)
    return None


def estimated(doc):
    return doc.get("water_ml") is None and bool(doc.get("water"))
