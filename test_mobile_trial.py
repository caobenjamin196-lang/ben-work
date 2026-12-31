import json
import unittest

import mobile_trial as m


class Mobile(unittest.TestCase):
    def test_order_and_pairing(self):
        for reverse in (True, False):
            state = m.begin(reverse)
            for i in range(4):
                m.start(state,1)
                m.submit(state,2)
            self.assertEqual(state["order"],"BAAB" if reverse else "ABBA")
            for mode in "AB":
                self.assertEqual(sorted(r["grams"] for r in state["rows"] if r["mode"] == mode),[20,40])
                self.assertIsNone(m.report(state)[mode]["median_seconds"])
                self.assertEqual(m.report(state)[mode]["abandoned"],2)
            with self.assertRaises(ValueError):
                m.start(state,3)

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
        values = dict(food="Dulce 20 g",calories=130,protein=3.2,carbs=22,fat=3.2)
        self.assertFalse(m.submit(state,3,values))
        self.assertFalse(m.submit(state,4,dict(values,food="dulce40g",fat=1)))
        m.submit(state,5)
        result = m.report(state)["B"]
        self.assertEqual((result["errors"],result["old_portions"],result["abandoned"]),(2,1,1))
