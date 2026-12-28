"""A small stand-in for a Firestore client, for tests only. It keeps the rules our code has to live with: reads before
writes inside a transaction, and a commit that fails with Aborted when something it read has changed."""
import copy
import threading

from google.api_core.exceptions import Aborted, AlreadyExists, NotFound


class Snap:
    def __init__(self, ref, data, version):
        self.reference, self.id, self.exists, self.update_time, self._data = ref, ref.id, data is not None, version, data

    def to_dict(self):
        return copy.deepcopy(self._data)

    def get(self, field):
        return self.to_dict()[field]


class Doc:
    def __init__(self, db, path):
        self.db, self.path, self.id = db, path, path.rsplit("/", 1)[-1]

    @property
    def parent(self):
        return Col(self.db, self.path.rsplit("/", 1)[0])

    def collection(self, name):
        return Col(self.db, self.path + "/" + name)

    def collections(self):
        n = len(self.path) + 1
        return [Col(self.db, self.path + "/" + c) for c in sorted({p[n:].split("/")[0] for p in self.db.docs if p.startswith(self.path + "/")})]

    def get(self, transaction=None):
        if transaction is not None:
            return transaction.read(self)
        with self.db.lock:
            return Snap(self, copy.deepcopy(self.db.docs.get(self.path)), self.db.versions.get(self.path, 0))

    def set(self, data, merge=False, **_):
        self.db.apply([("merge" if merge else "set", self.path, data)])

    def update(self, data, **_):
        self.db.apply([("update", self.path, data)])

    def create(self, data):
        self.db.apply([("create", self.path, data)])

    def delete(self):
        self.db.apply([("delete", self.path, None)])


class Col:
    def __init__(self, db, path, filters=(), order=None, count=None):
        self.db, self.path, self.id, self.filters, self.order, self.count = db, path, path.rsplit("/", 1)[-1], filters, order, count

    @property
    def parent(self):
        return Doc(self.db, self.path.rsplit("/", 1)[0])

    def document(self, key=None):
        self.db.auto += 1
        return Doc(self.db, f"{self.path}/{key or 'auto%06d' % self.db.auto}")

    def where(self, filter):
        return Col(self.db, self.path, (*self.filters, filter), self.order, self.count)

    def order_by(self, field, direction="ASCENDING"):
        return Col(self.db, self.path, self.filters, (field, direction), self.count)

    def limit(self, count):
        return Col(self.db, self.path, self.filters, self.order, count)

    def start_at(self, *_):
        return self

    end_at = start_at

    def stream(self):
        tests = {"==": lambda a, b: a == b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
        with self.db.lock:
            found = [Snap(Doc(self.db, p), copy.deepcopy(d), 0) for p, d in self.db.docs.items() if p.rsplit("/", 1)[0] == self.path]
        for f in self.filters:
            found = [s for s in found if f.field_path in s._data and tests[f.op_string](s._data[f.field_path], f.value)]
        if self.order and self.order[0] != "__name__":
            found = sorted((s for s in found if self.order[0] in s._data), key=lambda s: s._data[self.order[0]], reverse=self.order[1] == "DESCENDING")
        else:
            found.sort(key=lambda s: s.id)
        return found[:self.count]


class Transaction:
    _max_attempts, _read_only = 5, False

    def __init__(self, db):
        self.db = db
        self._clean_up()

    def _clean_up(self):
        self._id, self.reads, self.writes = None, {}, []

    def _begin(self, retry_id=None):
        self._id = b"t"

    def _rollback(self):
        self._clean_up()

    def read(self, ref):
        assert not self.writes, "Firestore refuses a read after a write in one transaction"
        snap = ref.get()
        self.reads[ref.path] = snap.update_time
        return snap

    def set(self, ref, data, merge=False):
        self.writes.append(("merge" if merge else "set", ref.path, data))

    def create(self, ref, data):
        self.writes.append(("create", ref.path, data))

    def update(self, ref, data):
        self.writes.append(("update", ref.path, data))

    def delete(self, ref):
        self.writes.append(("delete", ref.path, None))

    def _commit(self):
        self.db.apply(self.writes, self.reads)
        self._clean_up()


class Client:
    def __init__(self):
        self.docs, self.versions, self.lock, self.auto = {}, {}, threading.RLock(), 0

    def collection(self, path):
        return Col(self, path)

    def document(self, path):
        return Doc(self, path)

    def transaction(self, **_):
        return Transaction(self)

    def get_all(self, refs, **_):
        return [r.get() for r in refs]

    def recursive_delete(self, ref, **_):
        gone = [p for p in self.docs if p == ref.path or p.startswith(ref.path + "/")]
        self.apply([("delete", p, None) for p in gone])
        return len(gone)

    def apply(self, writes, reads=None):
        with self.lock:
            for path, version in (reads or {}).items():
                if self.versions.get(path, 0) != version:
                    raise Aborted("contention")
            for op, path, _ in writes:
                if op == "create" and path in self.docs:
                    raise AlreadyExists(path)
                if op == "update" and path not in self.docs:
                    raise NotFound(path)
            for op, path, data in writes:
                self.versions[path] = self.versions.get(path, 0) + 1
                if op == "delete":
                    self.docs.pop(path, None)
                elif op in ("merge", "update"):
                    self.docs[path] = {**self.docs.get(path, {}), **copy.deepcopy(data)}
                else:
                    self.docs[path] = copy.deepcopy(data)
