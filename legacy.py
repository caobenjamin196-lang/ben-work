"""Read-only import from the old production project (salud app / benyagnesclaw).

The test service account only has the "Cloud Datastore Viewer" role there, so
nothing in the old project can be changed from here.
"""
import ahead
from core import legacy_days

DEFAULT_PROJECT = "benyagnesclaw"


def client(secrets):
    """Firestore client for the old project, using the test service account (read-only role)."""
    from google.cloud import firestore as gfs
    from google.oauth2.service_account import Credentials
    from probe import firebase_config, normalized
    creds = Credentials.from_service_account_info(firebase_config(normalized(secrets)))
    return gfs.Client(project=secrets.get("LEGACY_PROJECT", DEFAULT_PROJECT), credentials=creds)


def profiles(src):
    return sorted(d.id for d in src.collection("users").stream())


def load(src, name):
    """Return (old_profile_dict_or_None, list_of_entries)."""
    if not name or "/" in name:
        return None, []
    old = src.collection("users").document(name).get().to_dict()
    history = src.collection("records").document(name).get().to_dict() or {}
    return old, list(legacy_days(history))


def copy_entries(db, entries, rows):
    """Write rows with stable ids (legacy-0, legacy-1, ...) so a repeated import overwrites instead of duplicating."""
    for i in range(0, len(rows), 300):
        batch = db.batch()
        for j, row in enumerate(rows[i:i + 300], i):
            batch.set(entries.document("legacy-" + str(j)), dict(row, source="legacy"))
        batch.commit()
    return len(rows)


def bindings(db, secrets):
    """email -> old profile name, from Secrets [bindings] plus the admin panel (config/bindings)."""
    out = {k.lower(): v for k, v in dict(secrets.get("bindings", {})).items()}
    for item in (ahead.get(db.collection("config").document("bindings")).to_dict() or {}).get("items", []):
        out[item["email"]] = item["name"]
    return out


def save_binding(db, email, name):
    doc = db.collection("config").document("bindings")
    items = [i for i in (doc.get().to_dict() or {}).get("items", []) if i["email"] != email]
    if name:
        items.append({"email": email, "name": name})
    doc.set({"items": sorted(items, key=lambda i: i["email"])})
