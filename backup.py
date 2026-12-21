"""Export one user's data to JSON and restore it (adds what is missing, never overwrites)."""
import datetime as dt
import json

VERSION = 1
# collection -> its sub-collections
TREE = {"entries": {}, "weights": {}, "checks": {}, "plans": {},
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
    return data


def _restore_collection(col, docs, tree, stats, name):
    for doc_id, item in docs.items():
        ref = col.document(doc_id)
        if ref.get().exists:
            stats["skipped"] += 1
        else:
            ref.set(item.get("data", {}))
            stats["added"] += 1
            stats["by"][name] = stats["by"].get(name, 0) + 1
        for sub_name, sub_docs in (item.get("sub") or {}).items():
            if sub_name in tree:
                _restore_collection(ref.collection(sub_name), sub_docs, tree[sub_name], stats, f"{name}/{sub_name}")


def restore(root, data):
    """Add records that are missing; existing ones are left untouched. Returns stats."""
    stats = {"added": 0, "skipped": 0, "by": {}, "profile": False}
    if data.get("profile") and not root.get().exists:
        root.set(data["profile"])
        stats["profile"] = True
    for name, docs in data.get("collections", {}).items():
        if name in TREE:
            _restore_collection(root.collection(name), docs, TREE[name], stats, name)
    return stats
