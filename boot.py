"""Things that must happen once per server, not once per visitor.

When the app wakes up, several visits (or one phone reconnecting) can run app.py at the same moment. "Is it done yet?
No: do it" is then true for both, and the second one fails or repeats the work. Whoever comes first takes the lock;
the others wait and find it done. This module is deliberately not in app.py's reload list: a reload would make new locks.
"""
import threading

START, PHOTOS = threading.RLock(), threading.RLock()


def database(config):
    """The Firestore client. config: function returning the service account, called only if there is no connection yet."""
    import firebase_admin
    from firebase_admin import credentials, firestore
    with START:
        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(config()))
        return firestore.client()
