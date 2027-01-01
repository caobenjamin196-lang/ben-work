import unittest
from decimal import Decimal
from monthly_cost import report, OVERHEAD, unique


def example():
    return dict(expected=dict(text=1, vision=1), saved=2, mau=4,
                overhead=dict.fromkeys(OVERHEAD, 1),
                attempts=[dict(route="text", failed=True, retry=False, low_usd=.1, high_usd=.2),
                          dict(route="vision", failed=False, retry=True, low_usd=.3, high_usd=.4)])


class Monthly(unittest.TestCase):
    def test_all_attempts(self):
        r = report(example())
        self.assertEqual(r["total_usd"], ["6.4","6.6"])
        self.assertEqual(r["per_saved_usd"], ["3.2","3.3"])
        self.assertEqual(r["per_mau_usd"], ["1.6","1.65"])
        self.assertEqual((r["failed"],r["retries"]),(1,1))

    def test_no_imputation(self):
        for k in OVERHEAD:
            x = example()
            del x["overhead"][k]
            self.assertIsNone(report(x)["total_usd"])
        for n in [None, 0, 2]:
            x = example()
            x["expected"]["vision"] = n
            self.assertIsNone(report(x)["per_saved_usd"])
        x = example()
        x["attempts"][0]["low_usd"] = None
        self.assertIsNone(report(x)["per_mau_usd"])
        for n in (0, None):
            r = report(dict(example(), saved=n, mau=n))
            self.assertIsNone(r["per_mau_usd"])
            self.assertIsNone(r["per_saved_usd"])

    def test_invalid(self):
        for value in (-1, True, float("inf"), Decimal("NaN"), .5, "2"):
            with self.assertRaises(ValueError):
                report(dict(example(), saved=value))
        for value in (-1, True, float("inf"), Decimal("NaN"), .5, "2"):
            x = example()
            x["attempts"][0]["low_usd"] = value
            with self.assertRaises(ValueError):
                report(x)
        with self.assertRaises(ValueError):
            unique([("fixed", 1), ("fixed", 2)])
        with self.assertRaises(ValueError):
            report(dict(example(), user="private"))
