"""What an Agent may do to a diary, and what only the person may do.

An Agent's clean entry is saved. A doubtful one waits in its own collection, where no page or total can count it by
mistake, until the person decides in the app. Every change keeps the version before it, so that it can be undone.

Each function gets a `tx` with get(collection, id), put(collection, id, data) and drop(collection, id), and does all its
reading before its first write, as Firestore asks. The sandbox and the cloud run the same code.
"""
import datetime as dt
import uuid

ENTRIES, WAITING, LOG = "entries", "agent_pending", "agent_log"


class Refused(Exception):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code, self.detail = code, detail


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _log(tx, op, actor, key, before, after, **more):
    at = stamp()
    tx.put(LOG, at.replace(":", "").replace("+0000", "") + "_" + uuid.uuid4().hex[:8],
           dict(more, at=at, op=op, actor=actor, entry=key, before=before, after=after))


def _version(row):
    return row.get("agent_version", 1)


# ---------------------------------------------------------------- the Agent
def submit_once(tx, operation, key, row, reasons=()):
    """A per-diary reservation survives rejection, removal and manual edits."""
    claim = tx.get("agent_requests", operation)
    if claim is not None:
        if claim.get("owner") != key or (tx.get(ENTRIES, key) is None and tx.get(WAITING, key) is None):
            raise Refused(409, "Request ID unavailable")
    result = submit(tx, key, row, reasons)
    if claim is None:
        tx.put("agent_requests", operation, {"owner": key})
    return result


def submit(tx, key, row, reasons=()):
    """A new entry. The same request again changes nothing, whatever became of the first one."""
    old, wait = tx.get(ENTRIES, key), tx.get(WAITING, key)
    if old is not None:
        if old.get("agent_request") != row["agent_request"] or old.get("removed"):
            raise Refused(409, "Request ID conflict or removed entry")
        return dict(status="saved", created=False, version=_version(old))
    if wait is not None:
        if wait["request"] != row["agent_request"]:
            raise Refused(409, "Request ID conflict or removed entry")
        if wait["state"] != "waiting":
            raise Refused(409, "The user turned this entry down" if wait["state"] == "rejected" else "This entry was withdrawn")
        return dict(status="pending", created=False, version=_version(wait["entry"]), review=wait["reasons"])
    if reasons:
        tx.put(WAITING, key, dict(state="waiting", op="add", entry=row, reasons=list(reasons), agent=row["agent_id"],
                                  request=row["agent_request"], at=stamp()))
        return dict(status="pending", created=True, version=1, review=list(reasons))
    tx.put(ENTRIES, key, row)
    _log(tx, "add", row["agent_id"], key, None, row)
    return dict(status="saved", created=True, version=1)


def revise(tx, key, agent, tag, expected, replacement, reasons=()):
    """Replace or (replacement None) remove an entry of this Agent, or one that still waits."""
    old, wait = tx.get(ENTRIES, key), tx.get(WAITING, key)
    waiting = wait is not None and wait["state"] == "waiting"
    if old is None and not (waiting and wait["agent"] == agent) or old is not None and old.get("agent_id") != agent:
        raise Refused(404, "Agent entry not found")
    if old is not None and old.get("origin") != "agent":
        raise Refused(409, "The user has edited this entry in the app")
    row = old if old is not None else wait["entry"]
    if row.get("agent_change") == tag:
        return dict(status="saved" if old is not None else "pending", version=_version(row), removed=bool(row.get("removed")))
    if old is not None and wait is not None and wait.get("tag") == tag:
        if not waiting:
            raise Refused(409, "The user turned this change down")
        return dict(status="pending", version=_version(old), removed=False, review=wait["reasons"])
    if _version(row) != expected or row.get("removed"):
        raise Refused(409, "Stale revision or removed entry")
    if replacement is None:
        if old is None:
            tx.put(WAITING, key, dict(state="withdrawn", request=wait["request"], agent=agent, at=stamp()))
            return dict(status="withdrawn", version=_version(row), removed=True)
        new = dict(old, removed=True)
    else:
        if (replacement["kind"] == "exercise") != (row["kind"] == "exercise"):
            raise Refused(409, "Cannot change entry type")
        new = dict(replacement, origin="agent", agent_id=agent, created=row["created"], agent_request=row["agent_request"])
    new.update(agent_version=_version(row) + 1, agent_change=tag, agent_updated=stamp())
    if reasons:
        # what is in the diary stays as it is until the person has agreed
        tx.put(WAITING, key, dict(state="waiting", op="add" if old is None else "edit", entry=new, reasons=list(reasons), agent=agent,
                                  request=row["agent_request"], tag=tag, base=None if old is None else _version(old), before=old, at=stamp()))
        return dict(status="pending", version=_version(new if old is None else old), removed=False, review=list(reasons))
    tx.put(ENTRIES, key, new)
    if wait is not None:
        tx.drop(WAITING, key)
    _log(tx, "remove" if new.get("removed") else "add" if old is None else "edit", agent, key, old, new)
    return dict(status="saved", version=_version(new), removed=bool(new.get("removed")))


# ---------------------------------------------------------------- the person, in the app only
def decide(tx, key, accept):
    """Returns saved, rejected, stale (the entry changed since the Agent asked) or gone (already decided)."""
    wait, old = tx.get(WAITING, key), tx.get(ENTRIES, key)
    if wait is None or wait["state"] != "waiting":
        return "gone"
    new = wait["entry"]
    if not accept:
        tx.put(WAITING, key, dict(state="rejected", request=wait["request"], tag=wait.get("tag"), agent=wait["agent"], at=stamp()))
        _log(tx, "reject", "user", key, old, old, food=new["food"])
        return "rejected"
    if wait["op"] == "add" and old is not None or wait["op"] == "edit" and (
            old is None or old.get("removed") or old.get("origin") != "agent" or _version(old) != wait["base"]):
        tx.drop(WAITING, key)
        return "stale"
    new = dict(new, user_confirmed=stamp())
    tx.put(ENTRIES, key, new)
    tx.drop(WAITING, key)
    _log(tx, "confirm", "user", key, old, new)
    return "saved"


def restore(tx, log_id):
    """Put an entry back to what it was before one logged change. Returns restored, changed or gone."""
    record = tx.get(LOG, log_id)
    if record is None or record.get("undone") or record["op"] == "reject":
        return "gone"
    now = tx.get(ENTRIES, record["entry"])
    if now is None or now != record["after"]:
        return "changed"        # something newer would be lost
    back = dict(record["before"] or dict(now, removed=True))
    back.update(agent_version=_version(now) + 1, origin="manual")      # the person decided: the Agent cannot change it again
    back.pop("agent_change", None)
    tx.put(ENTRIES, record["entry"], back)
    tx.put(LOG, log_id, dict(record, undone=True))
    _log(tx, "restore", "user", record["entry"], now, back)
    return "restored"


# ---------------------------------------------------------------- the cloud
class CloudTx:
    def __init__(self, root, transaction):
        self.root, self.transaction = root, transaction

    def _ref(self, collection, key):
        return self.root.collection(collection).document(key)

    def get(self, collection, key):
        return self._ref(collection, key).get(transaction=self.transaction).to_dict()

    def put(self, collection, key, data):
        self.transaction.set(self._ref(collection, key), data)

    def drop(self, collection, key):
        self.transaction.delete(self._ref(collection, key))


def in_cloud(db, root, action, *args):
    """Run one of the functions above as a single Firestore transaction."""
    from google.cloud import firestore
    return firestore.transactional(lambda transaction: action(CloudTx(root, transaction), *args))(db.transaction())
