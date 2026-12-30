import unittest
import flash_eval as ev
import market_reference as ref

class Region(unittest.TestCase):
    def test_targets(self):
        rows=list(ref.audit())
        self.assertEqual([round(r["target"][0],1) for r in rows],
                         [512.9,541,177,90,126,154,132,75,133])
        self.assertEqual(rows[2]["target"][1:],(9.9,13.95,9))
        self.assertEqual(sum(r["max_rounding_delta"] is not None for r in rows),5)

    def test_mismatch(self):
        for quantity,unit in [(200,"g"),(0,"ml"),(True,"ml"),(float("nan"),"ml")]:
            with self.assertRaises(ValueError):
                ref.portion(ref.ROWS[2],quantity,unit)

    def test_partial(self):
        def stub(cfg,prompt,json_mode):
            self.assertNotIn("https://",prompt)
            cfg["_meter"](dict(low_usd=.01,high_usd=.02))
            return '{"kcal":100,"protein":0,"fat":0,"carbs":10}'
        r=ev.evaluate("market",dict(provider="deepseek",model="deepseek-flash"),{},stub)
        m=r["metrics"]
        self.assertEqual((m["attempted"],m["complete"],m["kcal_count"]),(9,5,9))
        self.assertEqual(len(m["markets"]),8)
        self.assertEqual(m["markets"]["PE"]["attempted"],2)
        self.assertEqual(m["markets"]["CL"]["carbs_count"],0)
        self.assertIsNone(r["cost"]["total_usd"])
        self.assertEqual(r["cost"]["attempts"],9)
