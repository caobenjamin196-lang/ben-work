import unittest
from ideas_page import next_meal

E = {}
def logged(*meals):
    return {m: [{"food": "x"}] for m in meals}

class NextMealTest(unittest.TestCase):
    def test_follows_the_clock(self):
        self.assertEqual(next_meal(8, E), ("breakfast", False))
        self.assertEqual(next_meal(12, E), ("lunch", False))
        self.assertEqual(next_meal(18, E), ("dinner", False))

    def test_skipped_meal_is_never_suggested_later(self):
        # breakfast eaten, lunch skipped, it is evening: suggest dinner, not lunch
        self.assertEqual(next_meal(19, logged("breakfast")), ("dinner", False))
        # dinner and a snack logged, lunch skipped: never fall back to lunch
        self.assertEqual(next_meal(20, logged("breakfast", "dinner", "snacks")), ("breakfast", True))
        self.assertEqual(next_meal(23, logged("dinner", "snacks"), remaining=600), ("breakfast", True))

    def test_moves_on_when_current_meal_logged(self):
        self.assertEqual(next_meal(9, logged("breakfast")), ("lunch", False))
        self.assertEqual(next_meal(13, logged("lunch")), ("dinner", False))
        self.assertEqual(next_meal(19, logged("dinner")), ("snacks", False))

    def test_late_evening(self):
        self.assertEqual(next_meal(21, logged("dinner"), remaining=400), ("snacks", False))
        self.assertEqual(next_meal(21, logged("dinner"), remaining=80), ("breakfast", True))
        self.assertEqual(next_meal(23, logged("dinner"), remaining=400), ("breakfast", True))

if __name__ == "__main__":
    unittest.main()
