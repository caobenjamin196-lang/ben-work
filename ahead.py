"""Fetch what a page run needs in one go.

A run used to ask the database seven to nine questions, one after another, and the server is far from the database.
app.py now says up front what the page will need (`want`), everything travels at the same time, and the code that
needs a document or a query collects it here (`get`, `rows`). Anything not asked for in advance, or that failed,
is read the ordinary way, so a wrong guess costs time and never correctness.

Each result is handed out once: a second read in the same run goes to the database again.
"""
import threading
from concurrent.futures import ThreadPoolExecutor

_run = threading.local()        # one page run = one thread
_pool = ThreadPoolExecutor(max_workers=24, thread_name_prefix="ahead")


def clear():
    _run.docs, _run.queries = {}, {}


def _state():
    if not hasattr(_run, "docs"):
        clear()
    return _run


def want(db, refs=(), queries=None):
    """refs: documents. queries: {key: query}, collected with rows(key, query)."""
    s = _state()
    refs = [r for r in refs if r.path not in s.docs]
    if refs:
        batch = _pool.submit(lambda: {snap.reference.path: snap for snap in db.get_all(refs)})
        for r in refs:
            s.docs[r.path] = batch
    for key, query in (queries or {}).items():
        if key not in s.queries:
            s.queries[key] = _pool.submit(lambda q=query: list(q.stream()))


def get(ref):
    batch = _state().docs.pop(getattr(ref, "path", None), None)
    if batch is not None:
        try:
            return batch.result()[ref.path]
        except Exception:
            pass
    return ref.get()


def rows(key, query):
    waiting = _state().queries.pop(key, None)
    if waiting is not None:
        try:
            return waiting.result()
        except Exception:
            pass
    return list(query.stream())
