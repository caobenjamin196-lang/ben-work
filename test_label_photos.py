import json, unittest
import label_photos as L, personal_foods as pf

GOOD = dict(name="x", barcode=None, base=100, unit="g", energy=2139, energy_unit="kJ", protein=9.7, carbs=57.4, fat=26.1)

class LabelPhotos(unittest.TestCase):
    def test_answers(self):
        self.assertEqual(len(L.ANSWERS), 20)
        for key, columns in L.ANSWERS.items():
            self.assertEqual(L.which(key.upper() + "_foto.JPG"), key)
            for base, unit, kcal, kj, p, c, f in columns:
                if None in (p, c, f):
                    continue
                for energy, name in ((kcal, "kcal"), (kj, "kJ")):
                    if energy is None:
                        continue
                    raw = dict(name="x", base=base, unit=unit, energy=energy, energy_unit=name, protein=p, carbs=c, fat=f)
                    self.assertTrue(L.score(key, raw)["ok"], key)
                    self.assertEqual(pf.checked(raw)[1], key == "uruguay_04" and name == "kcal", key)      # that label contradicts itself
        self.assertIsNone(L.which("IMG_2201.jpg"))

    def test_marks(self):
        self.assertEqual(L.score("china_01", GOOD)["ok"], True)
        r = L.score("china_01", dict(GOOD, fat=28.1))
        self.assertEqual((r["marks"]["fat"], r["ok"], r["silent"]), ("wrong", False, True))
        r = L.score("china_01", dict(GOOD, energy_unit="kcal"))
        self.assertEqual((r["marks"]["energy"], r["silent"]), ("wrong", False))        # the app stops it
        self.assertEqual(L.score("china_01", dict(GOOD, fat=None))["marks"]["fat"], "missing")
        cut = dict(GOOD, energy=1574, protein=14, carbs=None, fat=None)
        self.assertTrue(L.score("china_02", cut)["ok"])
        self.assertEqual(L.score("china_02", dict(cut, carbs=50, fat=12))["marks"]["fat"], "invented")
        for nonsense in (None, [], "x", {}):
            self.assertFalse(L.score("china_01", nonsense)["ok"])
        t = L.totals([L.score("china_01", GOOD), L.score("china_01", dict(GOOD, fat=28.1))])
        self.assertEqual((t["perfect"], t["silent"], t["right"], t["wrong"]), (1, 1, 9, 1))

if __name__ == "__main__":
    unittest.main()
