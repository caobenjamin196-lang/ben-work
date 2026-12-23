import threading
import time
import types
import unittest
from unittest.mock import patch

import firebase_admin
from firebase_admin import credentials, firestore

import boot
import imports
import dish_photos


def together(work, n=12):
    """Run work in n threads that start at the same moment; return (results, errors)."""
    gate, out, bad = threading.Barrier(n), [], []

    def one():
        gate.wait()
        try:
            out.append(work())
        except Exception as e:
            bad.append(e)
    threads = [threading.Thread(target=one) for _ in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out, bad


class ColdStart(unittest.TestCase):
    def test_visitors_arriving_together_share_one_connection(self):
        """The crash of 2026-12-23: two visits woke the app and both called initialize_app."""
        apps, read = {}, []

        def config():
            read.append(1)
            time.sleep(.05)
            return {}

        def init(cred):
            if "[DEFAULT]" in apps:
                raise ValueError("The default Firebase app already exists.")
            time.sleep(.02)
            apps["[DEFAULT]"] = cred
        with patch.object(firebase_admin, "_apps", apps), patch.object(firebase_admin, "initialize_app", init), \
                patch.object(credentials, "Certificate", lambda c: c), patch.object(firestore, "client", lambda: "db"):
            out, bad = together(lambda: boot.database(config))
        self.assertEqual((out, bad, len(read)), (["db"] * 12, [], 1))

    def test_photos_are_prepared_once(self):
        calls = []

        class DB:
            def collection(self, name):
                calls.append(name)
                time.sleep(.05)
                return types.SimpleNamespace(stream=lambda: iter(()))
        with patch.object(dish_photos, "_CACHE", {"t": 0.0, "urls": None}):
            out, bad = together(lambda: dish_photos.sync(DB()))
        self.assertEqual((out, bad, len(calls)), ([{}] * 12, [], 1))

    def test_import_during_an_update(self):
        """KeyError: 'stage' in the log of 2026-12-23, in the second an update was installed."""
        tries = []

        def flaky(name):
            tries.append(name)
            if len(tries) < 3:
                raise KeyError(name)
        with patch.object(imports.importlib, "import_module", flaky):
            imports.load(["stage", "ui"], wait=0)
            self.assertEqual(tries, ["stage", "stage", "stage", "ui"])
        with patch.object(imports.importlib, "import_module", side_effect=KeyError("x")), self.assertRaises(KeyError):
            imports.load(["stage"], tries=2, wait=0)
        with patch.object(imports.importlib, "import_module", side_effect=ModuleNotFoundError("x")) as once, self.assertRaises(ModuleNotFoundError):
            imports.load(["stage"], wait=0)
        self.assertEqual(once.call_count, 1)


if __name__ == "__main__":
    unittest.main()
