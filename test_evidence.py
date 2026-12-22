import unittest
from unittest.mock import patch
import budgets
import evidence
import nutrition


class Results(unittest.TestCase):
    def test_mixed(self):
        parts = []
        record, count, n = nutrition.from_ai({"items": [
            dict(key="rice_cooked", grams=150),
            dict(key="unmatched", grams=50, kcal=70)
        ]}, breakdown=parts)
        self.assertEqual((count,n),(1,2))
        self.assertEqual(parts,[("rice_cooked",150,195),(None,50,70)])
        self.assertEqual(sum(x[2] for x in parts),record["calories"])

    @patch("evidence.st")
    def test_activity(self, st):
        self.assertEqual(set(evidence.MET),set(budgets.ACTIVITIES))
        evidence.activity_note(lambda z,e:z,"jog",65,7.5,65)
        self.assertEqual(st.caption.call_count,2)
        self.assertIn("7.5 MET",st.caption.call_args_list[0].args[0])
        self.assertIn("19–59",st.caption.call_args.args[0])

    @patch("evidence.st")
    def test_profile(self, st):
        p=dict(gender="男",weight=65,height=170,age=25,activity="中度活动",goal="减脂")
        b,t,target,macros=budgets.calculate_metrics(**p)
        p.update(bmr=b,tdee=t,target=target,macros=macros)
        evidence.energy(lambda z,e:e,p)
        self.assertIn("-400 kcal",st.caption.call_args.args[0])
        st.reset_mock()
        evidence.energy(lambda z,e:e,dict(p,target=target+50))
        self.assertNotIn("Mifflin",st.caption.call_args.args[0])

    def test_context(self):
        zh = lambda z,e:z
        self.assertNotIn("USDA",evidence.food_note(zh, [(None,1,2)]))
        self.assertIn("另 1 项", evidence.food_note(zh, [("egg",100,143),(None,1,2)]))
        self.assertIn("超出",evidence.meal_fit(zh,200,400,30,20))
        self.assertIn("还差 10 g",evidence.meal_fit(zh,500,400,30,20))
        self.assertIn("补足",evidence.meal_fit(zh,500,400,20,21))
