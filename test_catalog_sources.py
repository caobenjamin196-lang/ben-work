import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import catalog_sources as cs


class Snapshot(unittest.TestCase):
    def test_bundle(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"review.sqlite"
            stats=cs.build(path)
            self.assertEqual((stats["source_rows"],stats["eligible"],stats["excluded"]),(7793,7591,202))
            self.assertEqual(stats["matched"],154)
            self.assertEqual(stats["differing"],16)
            self.assertEqual(len(stats["kcal_review"]),8)
            self.assertEqual(sum(x["released_skus"] for x in stats["manufacturer_review"].values()),0)
            with self.assertRaises(FileExistsError):
                cs.build(path)
            db=sqlite3.connect(path)
            try:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
                self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
                self.assertEqual(db.execute("SELECT count(*) FROM eligible_reference WHERE review IS NOT NULL OR ndb='7019'").fetchone(),(0,))
                self.assertEqual(db.execute("SELECT count(*) FROM reference_food WHERE source IS NULL").fetchone(),(0,))
                self.assertEqual(db.execute("SELECT count(*) FROM eligible_reference JOIN legacy_review USING(fdc) WHERE differences!=''").fetchone(),(0,))
            finally:
                db.close()

    def test_source_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"output"
            with patch.object(cs,"DIGEST","bad"), self.assertRaises(ValueError):
                cs.build(path)
            self.assertFalse(path.exists())

    def test_identifiers(self):
        self.assertEqual(cs.ndb_key("07019"),"7019")
        for x in ("70.19","",None,"12 3"):
            with self.assertRaises(ValueError):
                cs.ndb_key(x)

    def test_values(self):
        self.assertEqual(cs.reason([10,None,0,0]),"missing_or_invalid")
        self.assertEqual(cs.reason([200,0,0,0]),"energy_review")
        self.assertEqual(cs.reason([10,102,0,0]),"range")
        self.assertIsNone(cs.reason([0,0,0,0]))
