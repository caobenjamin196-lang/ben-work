"""Load the heavy libraries while the first visitor is still on the opening screen.

Streamlit pulls in pandas, pyarrow and altair the first time a page needs them. Without this, whoever opens the
record or trends page first after the server woke up waits several seconds for a tap to do anything.
"""
import importlib
import sys
import threading
import time


def start(db=None):
    """Once per server process. Never raises and never blocks the page."""
    if getattr(sys, "_nutrition_warm", False):
        return
    sys._nutrition_warm = True
    threading.Thread(target=_load, args=(db,), daemon=True, name="warm").start()


def _load(db):
    time.sleep(.8)                      # the opening screen first
    for name in ("PIL.Image", "pandas", "pyarrow.compute", "altair", "streamlit.dataframe_util", "streamlit.elements.vega_charts"):
        try:
            importlib.import_module(name)
        except Exception as e:
            print("warm", name, type(e).__name__, file=sys.stderr)
        time.sleep(.02)                 # let page runs in between
    try:
        import dish_photos
        dish_photos.sync(db)
    except Exception as e:
        print("warm photos", type(e).__name__, file=sys.stderr)


def slow(page, started, limit=2.5):
    """One line in the server log for a page that took long. No names, no data."""
    took = time.perf_counter() - started
    if took > limit:
        print(f"slow page {page} {took:.1f}s", file=sys.stderr)
