import json
import unittest

import mobile_trial as m


class Mobile(unittest.TestCase):
    def test_order_and_pairing(self):
        for reverse in (True, False):
            for swap in (True, False):
                state = m.begin(reverse,swap)
                for i in range(8):
                    m.start(state,1)
                    m.submit(state,2)
                self.assertEqual(state["order"],"BAABABBA" if reverse else "ABBABAAB")
                for mode in "AB":
                    rows = [r for r in state["rows"] if r["mode"] == mode]
                    self.assertEqual({(r["unit"],r["changed"]) for r in rows},
                                     {(u,c) for u in ("ml","g") for c in (True,False)})
                    self.assertIsNone(m.report(state)[mode]["median_seconds"])
                    self.assertEqual(m.report(state)[mode]["abandoned"],4)
                for a,b in zip(state["rows"],state["rows"][4:]):
                    self.assertNotEqual(a["mode"],b["mode"])
                    self.assertEqual((a["product"],a["amount"]),(b["product"],b["amount"]))
                with self.assertRaises(ValueError):
                    m.start(state,3)

    def test_label_references(self):
        from label_eval import CATALOG
        for sample in m.SAMPLES.values():
            label, = [p for p in CATALOG if p.title == sample.title]
            self.assertEqual(label.unit,sample.unit)
            for n,ref in sample.labels.items():
                self.assertEqual(tuple(label.portion(n)[k] for k in m.FIELDS),ref)

    def test_pair_deltas_and_missing(self):
        state = m.begin()
        for i,seconds in enumerate([15,5,18,10,3,8,2,11]):
            m.start(state,0)
            task = state["active"]
            sample = m.SAMPLES[task["product"]]
            n = task["amount"]
            values = dict(zip(m.FIELDS,sample.labels[n]),food=sample.aliases[0]+str(n)+sample.unit)
            self.assertTrue(m.submit(state,seconds,values if i != 6 else None))
        result = m.report(state)["paired"]
        self.assertEqual(result["usual"],dict(pairs=1,median_manual_minus_saved_s=12,abandoned={"A":1,"B":0}))
        self.assertEqual(result["changed"]["median_manual_minus_saved_s"],1)
        self.assertEqual(result["changed"]["pairs"],2)

    def test_wrong_unit_and_product(self):
        state = m.begin()
        for i in range(3):
            m.start(state,0)
            if i<2:
                m.submit(state,1)
        for food in ("全脂奶200g","脱脂奶200ml"):
            self.assertFalse(m.submit(state,1,dict(food=food,calories=124,protein=6.8,carbs=9.7,fat=6.4)))
        self.assertEqual(state["active"]["errors"],2)
        self.assertTrue(m.submit(state,2,dict(food="全脂奶 200 毫升",calories=124,protein=6.8,carbs=9.7,fat=6.4)))

    def test_retry_time_and_privacy(self):
        state = m.begin()
        m.start(state,2)
        with self.assertRaises(ValueError):
            m.start(state,3)
        self.assertFalse(m.submit(state,4,{"food":"private"}))
        self.assertTrue(m.submit(state,8,dict(food="奶酱20g",calories=65,protein=1.6,carbs=11,fat=1.6)))
        r = m.report(state)
        self.assertNotIn("private",json.dumps(r))
        self.assertNotIn("started",json.dumps(r))
        self.assertEqual(r["A"]["median_seconds"],6)
        self.assertEqual(r["A"]["first_pass"],0)
        self.assertEqual(r["A"]["errors"],1)
        with self.assertRaises(ValueError):
            m.submit(state,9)

    def test_old_portion_and_wrong_macros(self):
        state = m.begin()
        m.start(state,0)
        m.submit(state,1)
        m.start(state,2)
        values = dict(food="Polvo 18 g",calories=130,protein=3.2,carbs=22,fat=3.2)
        self.assertFalse(m.submit(state,3,values))
        self.assertFalse(m.submit(state,4,dict(values,food="polvo36g",calories=128,protein=12.2,carbs=19,fat=1)))
        m.submit(state,5)
        result = m.report(state)["B"]
        self.assertEqual((result["errors"],result["old_portions"],result["abandoned"]),(2,1,1))
