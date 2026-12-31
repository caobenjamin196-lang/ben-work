import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import alias_batch as batch
import usda_catalog as u


class Multilingual(unittest.TestCase):
    def test_roundtrip(self):
        rows=json.loads((batch.ROOT/"alias_candidates.json").read_text(encoding="utf8"))
        # Three former candidates now have explicit multilingual USDA mappings.
        promoted={"169283":"熟毛豆","173686":"salmão do atlântico cru",
                  "171998":"salmón del atlántico al horno"}
        self.assertTrue(set(promoted).isdisjoint(rows))
        self.assertEqual(len(rows)+len(promoted),1137)
        for code,name in promoted.items():
            self.assertIn(code,u.by_name(name))
        for code,(english,*labels) in rows.items():
            self.assertEqual(len(labels),3)
            for label in labels:
                result=u.search(label)
                self.assertEqual([x["query"] for x in result],["FDC:"+code],label)
                self.assertTrue(result[0]["review_required"])
                self.assertEqual(result[0]["name"],english)

    def test_filters(self):
        ids=lambda text:[r["query"] for r in u.search(text)]
        self.assertTrue(ids("鸡肉+翅+生"))
        self.assertEqual(ids("鸡肉+翅+生"),ids("pollo+ala+crudo"))
        self.assertEqual(ids("鸡肉+翅+生"),ids("frango + asa + cru"))
        self.assertEqual(len(u.search("牛肉+生",3)),3)
        for q in ("牛肉+生+熟","Demo+pollo+crudo","鸡肉+翅+某品牌","猪肉+鸡肉","牛肉+生+未知"):
            self.assertFalse(ids(q),q)

    def test_api(self):
        from agent_api import LabelQuery,lookup_label
        result=lookup_label(None,None,LabelQuery(query="frango+asa+cru",amount=150,unit="g",market="BR"))
        self.assertEqual(result["status"],"clarify")
        self.assertTrue(result["candidates"][0]["review_required"])

    def test_reproduce(self):
        import catalog_sources
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"reference.sqlite"
            catalog_sources.build(db)
            target=Path(tmp)/"test.json"
            batch.build(db,target,Path(tmp)/"audit.csv")
            self.assertEqual(target.read_bytes(),(batch.ROOT/"alias_candidates.json").read_bytes())
