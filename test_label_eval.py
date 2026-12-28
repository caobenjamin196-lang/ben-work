import unittest
import label_eval as le


class Labels(unittest.TestCase):
    def test_independent_targets(self):
        self.assertEqual([x.portion(x.sample)["calories"] for x in le.LABELS],[186,115,85,96])
        self.assertEqual(le.LABELS[3].portion(27)["protein"],9.2)
        self.assertRaises(ValueError,le.LABELS[0].portion,0)

    def test_catalog(self):
        self.assertEqual(len(set(x.url for x in le.CATALOG)),len(le.CATALOG))
        self.assertEqual([x.portion(x.sample)["calories"] for x in le.CATALOG[4:]],[97.5,512.9,484.9])
        self.assertEqual([x.portion(x.sample)["calories"] for x in le.READING],[97.5,144,184,208.5])
        self.assertFalse(set(le.CATALOG).intersection(le.RETIRED))
        self.assertEqual(le.CATALOG[-1].portion(0.5)["protein"],12)
        self.assertEqual(le.CATALOG[-2].portion(2)["calories"],1025.8)

    def test_modalities(self):
        for x in le.LABELS:
            a,b=le.request(x,False)
            self.assertFalse(b)
            prompt,photos=le.request(x,True)
            self.assertTrue(photos[0].startswith(b"\xff\xd8"))
            self.assertNotIn(str(x.portion(x.sample)["calories"]),prompt)

    def test_score(self):
        x=le.LABELS[3]
        a=dict(base=18,unit="g",calories=64,protein=6.1,carbs=9.5,fat=0,total=96)
        self.assertTrue(le.score(x,a)["fields_ok"])
        self.assertFalse(le.score(x,dict(a,unit="ml"))["base_ok"])
        self.assertFalse(le.score(x,dict(a,total=64))["math_ok"])
        self.assertFalse(le.score(x,dict(a,fat=None))["fields_ok"])
        self.assertIsNone(le.score(x,None)["error_pct"])

    def test_unknown_cost(self):
        e=[dict(low_usd=.01,high_usd=.02)]
        self.assertIsNone(le.costs(e,{})["total_usd"])
        ledger=dict(cloud=1,storage=0,network=0,human_review=0,other=0)
        self.assertEqual(le.costs(e,ledger)["total_usd"],[1.01,1.02])
        self.assertIsNone(le.costs(e+[{}],ledger)["total_usd"])
