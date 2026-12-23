"""Atomic short-window deduplication, scoped to one user's Firestore path."""
import ahead
import hashlib
import json
import time
import uuid
from contextlib import contextmanager
from google.cloud import firestore as fs


class Repeated(Exception):
    pass


class Limit(Exception):
    pass


def fingerprint(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def reserve(tx, guard, nonce, seconds, usage=None, limit=None, entry=None):
    previous = guard.get(transaction=tx).to_dict() or {}
    now = time.time()
    if previous.get("until",0)>now:
        if previous.get("nonce")==nonce:
            return
        raise Repeated()
    if usage is not None:
        count = (usage.get(transaction=tx).to_dict() or {}).get("ai",0)
        if count>=limit:
            raise Limit()
        tx.set(usage, {"ai":count+1}, merge=True)
    if entry is not None:
        tx.create(*entry)
    tx.set(guard, {"until":now+seconds,"nonce":nonce})


def release(tx, guard, nonce, usage):
    if (guard.get(transaction=tx).to_dict() or {}).get("nonce")==nonce:
        count = (usage.get(transaction=tx).to_dict() or {}).get("ai",0)
        tx.set(usage, {"ai":max(count-1,0)}, merge=True)
        tx.delete(guard)


@contextmanager
def charge(db, usage, limit, key):
    guard = usage.collection("requests").document(key)
    nonce = uuid.uuid4().hex
    fs.transactional(reserve)(db.transaction(),guard,nonce,75,usage,limit)
    try:
        yield
    except Exception:
        fs.transactional(release)(db.transaction(),guard,nonce,usage)
        raise


def save_entry(ctx, item):
    import streamlit as st
    tr = ctx["tr"]
    key = fingerprint(item["date"],item["kind"],item["food"].strip(),item.get("calories",item.get("burned")))
    guard = ctx["root"].collection("entry_guards").document(key)
    try:
        fs.transactional(reserve)(ctx["db"].transaction(),guard,uuid.uuid4().hex,10,
                                  entry=(ctx["entries"].document(),item))
    except Repeated:
        st.info(tr("刚刚已记过这项。如需再记一份，请等 10 秒。","Ya se registró. Esperá 10 segundos para agregar otra porción."))
        st.stop()
    except Exception:
        st.warning(tr("无法确认保存结果，请刷新查看后再试。","No se confirmó el guardado. Actualizá y revisá antes de reintentar."))
        st.stop()
    st.session_state["just_saved"] = {k: item[k] for k in ("food","kind","date","calories","burned") if k in item}


def where(query, field, op, value):
    from google.cloud.firestore_v1.base_query import FieldFilter
    return query.where(filter=FieldFilter(field, op, value))


def between(entries, low, high):
    """Entries from day low to day high as (key, query), for ahead.want and ahead.rows."""
    # a real collection reference has no .path, only documents do
    return (entries.parent.path, low, high), where(where(entries,"date",">=",low),"date","<=",high)


def days(collection, low, high):
    """Documents named by date (checks, weights) from low to high, as (key, query)."""
    ref = collection.document(low)
    return (ref.path, high), collection.order_by("__name__").start_at([ref]).end_at([collection.document(high)])


def window(today, page, theme):
    """First day a page needs."""
    import datetime as dt
    days = 61 if page=="rec" else 60 if page=="today" and theme=="dog" else 7
    if page=="trend":
        days = max(30,today.day)
    return today-dt.timedelta(days=days-1)


def read_entries(entries, today, chosen, page, theme):
    """Query the display window plus a single historical date, never all intervening days."""
    low = window(today, page, theme)
    rows = {doc.id:doc.to_dict() for doc in ahead.rows(*between(entries, low.isoformat(), today.isoformat()))}
    if chosen < low:
        extra = where(entries,"date","==",chosen.isoformat())
        rows.update({doc.id:doc.to_dict() for doc in extra.stream()})
    return rows
