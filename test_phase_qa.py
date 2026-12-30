from pathlib import Path
import tempfile
import unittest
from chain_menu import Serving,preview
import regional_catalog as catalog
import six_cuisines
import portion_audit


class PhaseQA(unittest.TestCase):
    def test_markets(self):
        for m,n in six_cuisines.VARIANTS:
            r=catalog.preview(catalog.Entry(market=m,dish=n))
            self.assertTrue(r["required"] and r["recipe_source"].startswith("https://"))
            self.assertEqual(r["status"],"clarify")
            self.assertNotIn("portion",r)
        self.assertEqual(len(six_cuisines.VARIANTS),48)
        for m,rows in catalog.MENU.items():
            self.assertEqual(sum(bool(x["required"]) for x in rows.values()),50 if m in ("UY","AR") else 10)

    def test_noninterchangeable(self):
        for market,kcal in [("UY",532),("BR",524),("MX",541)]:
            self.assertEqual(preview(Serving(market=market,item="big-mac",confirmed=True,units=1))["portion"]["kcal"],kcal)
        self.assertNotIn("portion",preview(Serving(market="PE",item="big-mac",confirmed=True,units=1)))
        self.assertNotIn("portion",preview(Serving(market="BR",item="big-mac",confirmed=True,grams=100)))

    def test_missing_weight(self):
        with tempfile.TemporaryDirectory() as tmp:
            truth=Path(tmp)/"a"
            pred=Path(tmp)/"b"
            truth.write_text("id,market,basis,measured_g\na,UY,weighed_edible,100\nb,AR,weighed_edible,120\n")
            pred.write_text("id,estimated_g\na,90\n")
            stats=portion_audit.evaluate(truth,pred)
            self.assertEqual(stats["all"]["coverage"],.5)
            self.assertEqual(stats["all"]["mae_g"],10)
            self.assertIsNone(stats["AR"]["mape_pct"])
            for bad in ("a,90\na,95","x,95","a,nan","a,-1"):
                pred.write_text("id,estimated_g\n"+bad+"\n")
                with self.assertRaises(ValueError):
                    portion_audit.evaluate(truth,pred)
