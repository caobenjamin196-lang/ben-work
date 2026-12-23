"""Importing our own modules while the host may be installing an update. In a file of its own so that a server still
holding older copies of the other modules finds it."""
import importlib
import time


def load(names, tries=5, wait=.3):
    """Import our modules. While an update is being installed, Streamlit drops changed modules from sys.modules, and an
    import caught in the middle of that ends in KeyError. It is over in a moment, so try again."""
    for left in range(tries - 1, -1, -1):
        try:
            for name in names:
                importlib.import_module(name)
            return
        except KeyError:
            if not left:
                raise
            time.sleep(wait)
