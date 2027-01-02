"""Export one user's data to JSON and restore it (adds what is missing, never overwrites)."""
import datetime as dt
import json
from google.api_core.exceptions import AlreadyExists

VERSION = 1
# collection -> its sub-collections
TREE = {"entries": {}, "weights": {}, "checks": {}, "plans": {}, "agent_log": {}, "agent_requests": {}, "personal_foods": {}, "portion_preferences": {},
        "kids": {"days": {}, "foods": {}, "growth": {}}}


def _dump_collection(col, tree):
    out = {}
    for doc in col.stream():
        item = {"data": doc.to_dict() or {}}
        sub = {name: _dump_collection(doc.reference.collection(name), t) for name, t in tree.items()}
        sub = {k: v for k, v in sub.items() if v}
        if sub:
            item["sub"] = sub
        out[doc.id] = item
    return out


def export(root, email=""):
    """Return a JSON string with the profile and every record under this user."""
    snap = root.get()
    data = {
        "app": "nutrition-diary", "version": VERSION, "email": email,
        "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "profile": snap.to_dict() if snap.exists else None,
        "collections": {name: _dump_collection(root.collection(name), t) for name, t in TREE.items()},
    }
    return json.dumps(data, ensure_ascii=False, indent=1, default=str)


def summary(data):
    """Counts per collection (top level), for a preview before restoring."""
    return {name: len(docs) for name, docs in data.get("collections", {}).items() if docs}


def load(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("app") != "nutrition-diary" or data.get("version") != VERSION:
        raise ValueError("not a backup from this app")
    if any(not isinstance(data.get(k,""),str) for k in ("email","exported_at")):
        raise ValueError("invalid metadata")
    _validate(data)
    return data


def _validate(data):
    def check(groups, tree):
        if not isinstance(groups, dict) or groups.keys() - tree.keys():
            raise ValueError("unexpected collection")
        for name, docs in groups.items():
            if not isinstance(docs, dict):
                raise ValueError("invalid collection")
            for key, item in docs.items():
                if (not isinstance(key, str) or not key or "/" in key or key in (".", "..")
                        or len(key.encode()) > 1500 or (key.startswith("__") and key.endswith("__"))):
                    raise ValueError("invalid document ID")
                if not isinstance(item, dict) or not isinstance(item.get("data"), dict):
                    raise ValueError("invalid document")
                check(item.get("sub", {}), tree[name])
    if data.get("profile") is not None and not isinstance(data["profile"], dict):
        raise ValueError("invalid profile")
    check(data.get("collections"), TREE)


def _restore_collection(col, docs, tree, stats, name):
    for doc_id, item in docs.items():
        ref = col.document(doc_id)
        try:
            ref.create(item["data"])
        except AlreadyExists:
            stats["skipped"] += 1
        else:
            stats["added"] += 1
            stats["by"][name] = stats["by"].get(name, 0) + 1
        for sub_name, sub_docs in (item.get("sub") or {}).items():
            if sub_name in tree:
                _restore_collection(ref.collection(sub_name), sub_docs, tree[sub_name], stats, f"{name}/{sub_name}")


def restore(root, data):
    """Add records that are missing; existing ones are left untouched. Returns stats."""
    _validate(data)
    stats = {"added": 0, "skipped": 0, "by": {}, "profile": False}
    if data.get("profile"):
        try:
            root.create(data["profile"])
            stats["profile"] = True
        except AlreadyExists:
            pass
    # Reserve cross-assistant IDs before exposing any restored entries.
    # A failed restore can be retried. Never trust input collection ordering.
    groups = data["collections"]
    for name in sorted(groups, key=lambda key: key != "agent_requests"):
        docs = groups[name]
        # Export for portability; a backup cannot grant opt-in or revive deleted preferences.
        if name == "portion_preferences":
            continue
        if name in TREE:
            _restore_collection(root.collection(name), docs, TREE[name], stats, name)
    return stats
