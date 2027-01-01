"""Offline process sensitivity, never a model score. Run directly for gap counts."""
from collections import Counter
import json
import unittest

import cn_index as cn
import regional_catalog as reg
import meal_questions as mq

# Per 100 g, FDC 171411 and 169655. Synthetic perturbations, not serving defaults.
OIL = (884, 0, 0, 100)
SUGAR = (387, 0, 99.98, 0)
FIELDS = ("kcal", "protein", "carbs", "fat")


def gaps():
    rows = [v["missing"] for variants in cn.INDEX.values() for v in variants.values()]
    only = Counter(r[0] for r in rows if len(r) == 1)
    return dict(variants=len(rows), blocked=sum(map(bool, rows)),
                state_hints=sum(bool(set(r) & mq.STATE_HINTS.keys()) for r in rows),
                single_gap=only.most_common(),
                regional={m:dict(total=len(v), with_required=sum(bool(r["required"]) for r in v.values()))
                          for m,v in reg.MENU.items()})


class CookingMatrix(unittest.TestCase):
    def compare(self, run, fried=False):
        base = run(0, 0, 0, 1)
        self.assertEqual(base["status"], "estimate")
        for oil, sugar, fry in [(5,0,0),(0,5,0),(5,5,3 if fried else 0)]:
            out = run(oil, sugar, fry, .5)
            for k, fat_value, sugar_value in zip(FIELDS, OIL, SUGAR):
                total = base["batch"][k] + ((oil+fry)*fat_value + sugar*sugar_value)/100
                self.assertAlmostEqual(out["batch"][k], total, delta=.011)
                self.assertAlmostEqual(out["portion"][k], total/2, delta=.011)

    def test_cn(self):
        for dish, variants in cn.INDEX.items():
            for key, row in variants.items():
                with self.subTest(dish=dish, variant=key):
                    def run(oil, sugar, fry, share):
                        return cn.lookup(cn.Query(dish=dish, variant=key, grams=row["grams"],
                            net_oil_confirmed=True, oil_g=oil, sugar_g=sugar, fraction=share, checked=True))
                    if row["missing"]:
                        result = run(0,0,0,1)
                        self.assertNotIn("portion", result)
                        hint = result["next_question"]
                        self.assertEqual(hint["field"], "labels")
                        for lang, words in zip(("zh","es"), mq.state_hint(hint["ingredient"])):
                            self.assertIn(words, hint["text"][lang])
                        continue
                    self.assertNotIn("portion", run(None,0,0,1))
                    self.assertNotIn("portion", run(0,None,0,1))
                    self.compare(run)

    def test_regions(self):
        self.assertEqual(set(reg.MENU), set("UY AR MX BR CO CL PE VE".split()))
        for market, entries in reg.MENU.items():
            for row in entries.values():
                with self.subTest(market=market, dish=row["dish"]):
                    def preview(g, fraction=1):
                        return reg.preview(reg.Entry(market=market,dish=row["dish"],
                            grams=g, fraction=fraction, checked=True))
                    required = row["required"]
                    if not required:
                        result = preview({"oil":0,"sugar":0})
                        self.assertNotIn("portion", result)
                        self.assertEqual(result["next_question"]["field"], "grams")
                        continue
                    grams = {x:0 if x in ("oil","fry","sugar") else 40 for x in required}
                    for item in set(grams) & {"oil","sugar","fry"}:
                        partial = preview({x:v for x,v in grams.items() if x!=item})
                        self.assertNotIn("portion", partial)
                        self.assertEqual(partial["next_question"]["ingredient"], item)
                    if preview(grams)["label_required"]:
                        self.assertNotIn("portion", preview(grams))
                        continue
                    def run(oil, sugar, fry, fraction):
                        g = dict(grams, oil=oil, sugar=sugar)
                        if "fry" in g:
                            g["fry"] = fry
                        return preview(g, fraction)
                    self.compare(run, "fry" in grams)


if __name__ == "__main__":
    print(json.dumps(gaps(), ensure_ascii=False))
    unittest.main()
