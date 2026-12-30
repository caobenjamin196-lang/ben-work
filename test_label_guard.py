"""Synthetic label transcription fixtures. No real product or model claims."""
import unittest
import personal_foods as pf

# market, local food, basis, energy, total fat, parsed values
CASES = [
    ("CN", "藕粉", "100 g", "1500 kJ", "0.2 g", 100, "g", 1500, "kJ", .2),
    ("UY", "yogur", "200 ml", "134 kcal", "4,5 g", 200, "ml", 134, "kcal", 4.5),
    ("AR", "dulce de leche", "20g", "63 kcal", "1,2g", 20, "g", 63, "kcal", 1.2),
    ("MX", "horchata", "250 mL", "140 kcal", "3 g", 250, "ml", 140, "kcal", 3),
    ("BR", "pão de queijo", "50 g", "162kcal", "7,5 g", 50, "g", 162, "kcal", 7.5),
    ("CO", "arepa", "80 G", "184 kcal", "2,0 g", 80, "g", 184, "kcal", 2),
    ("PE", "chicha morada", "100ml", "42 kcal", "0g", 100, "ml", 42, "kcal", 0),
    ("CL", "leche", "200 ML", "502 kJ", "6,2g", 200, "ml", 502, "kJ", 6.2),
]


class Guard(unittest.TestCase):
    def test_markets(self):
        for market, name, b, e, f, base, unit, energy, eu, fat in CASES:
            with self.subTest(market=market):
                scan = dict(basis_text=b, energy_text=e, fat_text=f)
                product = dict(base=base, unit=unit, energy=energy,
                               energy_unit=eu, values=[None, None, None, fat])
                check = pf.label_conflicts
                self.assertEqual(check(product, scan), [])
                for change, key in [
                    (dict(unit="ml" if unit=="g" else "g"), "basis_text"),
                    (dict(base=base*2), "basis_text"),
                    (dict(energy_unit="kJ" if eu=="kcal" else "kcal"), "energy_text"),
                    (dict(energy=energy*10), "energy_text"),
                    (dict(values=[None,None,None,fat+1]), "fat_text")]:
                    self.assertEqual(check(dict(product, **change), scan), [key])
                self.assertEqual(check(product, dict(scan, fat_text="2,59")), ["fat_text"])
                self.assertEqual(check(product, {}), [])

    def test_no_storage_or_auto_conversion(self):
        scan = dict(name="sample", unit="g", base=100, energy=100,
                    energy_unit="kcal", protein=5, carbs=20, fat=0, basis_text="100 ml")
        product, _ = pf.checked(scan)
        self.assertEqual(pf.label_conflicts(product, scan), ["basis_text"])
        self.assertNotIn("basis_text", product)
        self.assertEqual(product["unit"], "g")

    def test_fault_injection_with_correct_transcription(self):
        import label_photos as lp
        counts = [0, 0]
        for key, columns in lp.ANSWERS.items():
            b,u,kcal,kj,p,c,f = columns[0]
            row = dict(base=b, unit=u, energy=kcal if kcal is not None else kj,
                       energy_unit="kcal" if kcal is not None else "kJ",
                       protein=p, carbs=c, fat=f, basis_text=f"{b} {u}",
                       fat_text=None if f is None else f"{f} g")
            self.assertTrue(lp.score(key, row)["ok"])
            swapped = dict(row, unit="g" if u=="ml" else "ml")
            self.assertFalse(lp.score(key, swapped)["silent"])
            counts[0] += 1
            if f is not None:
                self.assertFalse(lp.score(key, dict(row, fat=f+1))["silent"])
                counts[1] += 1
        self.assertEqual(counts, [20,19])
