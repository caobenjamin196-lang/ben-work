"""Fetch what a page run needs in one go, and do not fetch it again until something was written.

A run used to ask the database seven to nine questions, one after another, and the server is far from the database.
app.py now says up front what the page will need (`want`), everything travels at the same time, and the code that
needs a document or a query collects it here (`get`, `rows`). Anything not asked for in advance, or that failed,
is read the ordinary way, so a wrong guess costs time and never correctness.

Answers are kept between runs as long as they must still be true. Every write of this app goes through one client in
one server process; `watch` puts a counter on it that goes up before and after each write, per person. An answer is
only reused while the counters stand where they stood when the question was sent. KEEP covers changes made elsewhere
(the Firebase console), and pulling to refresh skips the memory (`forget`).
"""
import collections
import threading
import time
from concurrent.futures import ThreadPoolExecutor

KEEP = 300              # seconds
PEOPLE = "nutrition_v2/"

_run = threading.local()        # one page run = one thread
_pool = ThreadPoolExecutor(max_workers=24, thread_name_prefix="ahead")
_kept = {}                      # {(owner, key): (answer, stamp, time)}


# ---------------------------------------------------------------- knowing when an answer is out of date
def owner_of(path):
    """Whose data a document path belongs to; "*" for everything shared (accounts, access lists, photos)."""
    return path[len(PEOPLE):].split("/", 1)[0] if path.startswith(PEOPLE) else "*"


def _note(marks, request):
    try:
        names = [w.delete or w.update.name for w in request["writes"]]
        owners = {owner_of(n.split("/documents/", 1)[1]) for n in names} or {"*"}
    except Exception:
        owners = {"*"}
    for o in owners:
        marks[o] += 1


def watch(db):
    """Count writes on this client. Kept on the client itself, so it survives a reload of this module."""
    marks = db.__dict__.get("_write_marks")
    if marks is None:
        marks = collections.Counter()
        try:
            api = db._firestore_api
            real = api.commit

            def commit(request=None, *args, **kwargs):
                _note(marks, request)
                try:
                    return real(request, *args, **kwargs)
                finally:
                    _note(marks, request)
            api.commit = commit
        except Exception:
            marks = False           # cannot see writes: keep nothing
        db.__dict__["_write_marks"] = marks
    return marks


def _stamp(owner):
    marks = getattr(_run, "marks", None)
    return (marks[owner], marks["*"]) if marks is not None and marks is not False else None


def _fresh(owner, key):
    hit = _kept.get((owner, key))
    return hit if hit and hit[1] is not None and hit[1] == _stamp(owner) and time.monotonic() - hit[2] < KEEP else None


def _keep(owner, key, answer, stamp):
    if stamp is None:
        return
    if len(_kept) > 4000:
        now = time.monotonic()
        for k in [k for k, v in list(_kept.items()) if now - v[2] > KEEP / 2]:
            _kept.pop(k, None)
    _kept[(owner, key)] = (answer, stamp, time.monotonic())


def forget(owner):
    """The person asked for fresh data."""
    for k in [k for k in list(_kept) if k[0] in (owner, "*")]:
        _kept.pop(k, None)


# ---------------------------------------------------------------- one page run
def clear():
    _run.docs, _run.queries, _run.owner, _run.marks = {}, {}, None, None


def _state():
    if not hasattr(_run, "docs"):
        clear()
    return _run


def want(db, refs=(), queries=None, owner=None):
    """refs: documents. queries: {key: query}, collected with rows(key, query).
    owner: the person whose page this is. Query answers are only kept under a name, never shared between people."""
    s = _state()
    if owner:
        s.owner, s.marks = owner, watch(db)
    refs = [r for r in refs if r.path not in s.docs and not _fresh(owner_of(r.path), r.path)]
    if refs:
        stamps = {r.path: _stamp(owner_of(r.path)) for r in refs}

        def fetch():
            found = {snap.reference.path: snap for snap in db.get_all(refs)}
            for path, snap in found.items():
                _keep(owner_of(path), path, snap, stamps.get(path))
            return found
        batch = _pool.submit(fetch)
        for r in refs:
            s.docs[r.path] = batch
    for key, query in (queries or {}).items():
        if key not in s.queries and not (s.owner and _fresh(s.owner, ("rows", key))):
            s.queries[key] = _pool.submit(_ask, s.owner, key, query, _stamp(s.owner) if s.owner else None)


def _ask(owner, key, query, stamp):
    found = list(query.stream())
    if owner:
        _keep(owner, ("rows", key), found, stamp)
    return found


def get(ref):
    s, path = _state(), getattr(ref, "path", None)
    hit = path and _fresh(owner_of(path), path)
    if hit:
        return hit[0]
    batch = s.docs.pop(path, None)
    if batch is not None:
        try:
            return batch.result()[path]
        except Exception:
            pass
    stamp = _stamp(owner_of(path)) if path else None
    snap = ref.get()
    if path:
        _keep(owner_of(path), path, snap, stamp)
    return snap


def rows(key, query):
    s = _state()
    hit = s.owner and _fresh(s.owner, ("rows", key))
    if hit:
        return hit[0]
    waiting = s.queries.pop(key, None)
    if waiting is not None:
        try:
            return waiting.result()
        except Exception:
            pass
    return _ask(s.owner, key, query, _stamp(s.owner) if s.owner else None)
