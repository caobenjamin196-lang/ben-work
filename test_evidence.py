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
        evidence.met_details(lambda z,e:z,"jog",65,30,7.5,211.2,65)
        st.warning.assert_called_once()
        self.assertIn("12020",st.markdown.call_args.args[0])
        self.assertIn("211.2 kcal",st.write.call_args.args[0])

    @patch("evidence.st")
    def test_profile(self, st):
        p=dict(gender="男",weight=65,height=170,age=25,activity="中度活动",goal="减脂")
        b,t,target,macros=budgets.calculate_metrics(**p)
        p.update(bmr=b,tdee=t,target=target,macros=macros)
        evidence.energy(lambda z,e:e,p)
        self.assertIn(f"-400 = {target}",st.write.call_args.args[0])
        st.reset_mock()
        evidence.energy(lambda z,e:e,dict(p,target=target+50))
        st.write.assert_not_called()
