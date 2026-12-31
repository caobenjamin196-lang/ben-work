import unittest

import phase1_check as p


class PhaseOne(unittest.TestCase):
    def test_frozen_screen(self):
        r=p.evaluate(p.PROBES.read_bytes())
        self.assertEqual(r["dataset_sha256"],"749612ea89a10a787f2280b7428ce2ce9313822125127dd53b116f92e43f1f10")
        self.assertEqual(r["totals"]["negative_empty"],27)
        self.assertEqual(r["totals"]["positive"],153)
        self.assertGreaterEqual(r["totals"]["top5"],151)
        self.assertTrue(all(m["retrieval_target_met"] for m in r["markets"].values()))
        self.assertNotIn("cambur",str(r))

    def test_no_partial_or_duplicate_dataset(self):
        raw=p.PROBES.read_bytes()
        for bad in (raw.splitlines()[0]+b"\n"+raw, raw.splitlines()[0],
                    b"CN|a|egg|100-0",b"CN|a|xxx_unavailable|0-2",b"XX|a|egg|0-200"):
            with self.assertRaises(ValueError):
                p.load(bad)

    def test_thresholds_and_denominators(self):
        def score(n,w):
            return p.summarize([dict(result=x) for x in ["later"]*n+["wrong"]*w+
                                ["empty"]*(20-n-w)+["abstain"]*80])
        self.assertTrue(score(17,1)["retrieval_target_met"])
        self.assertFalse(score(16,1)["retrieval_target_met"])
        self.assertFalse(score(17,2)["retrieval_target_met"])
        self.assertEqual(score(17,1)["wrong_pct"],5)

    def test_no_guess_for_ambiguous_products(self):
        from agent_api import lookup_label,LabelQuery
        for m,q,expected in [("MX","tortilla de harina de trigo","confirm_tortilla_state"),
                             ("VE","harina de maíz amarilla","confirm_corn_flour_type")]:
            self.assertFalse(p.usda.search(q,market=m))
            for phrase in [q,q+" 100 g"]:
                answer=lookup_label(None,"demo",LabelQuery(market=m,query=phrase,amount=100,unit="g"))
                self.assertEqual(answer.get("reason"),expected,answer)
                self.assertNotIn("portion",answer)
        self.assertEqual(p.usda.search("harina de maíz amarilla integral")[0]["query"],"FDC:170290")

    def test_explicit_preparation_and_region(self):
        for q,code in [("habas frescas crudas","170377"),("naranja de ombligo","169917"),
                       ("avena arrollada seca","173904"),("almendras tostadas","170158"),
                       ("salmão do atlântico cru","173686"),("salmón del atlántico al horno","171998")]:
            self.assertEqual(p.usda.search(q,market="BR")[0]["query"],"FDC:"+code)
