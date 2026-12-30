import unittest
from unittest.mock import MagicMock
from pydantic import ValidationError
import home_dish as h


class Home(unittest.TestCase):
    def calc(self,**kwargs):
        return h.preview(h.Dish(dish="西红柿炒鸡蛋",**kwargs))

    def test_reference(self):
        result=self.calc()
        self.assertEqual(result["ingredients"],dict(oil=10,egg=100,tomato=200,sugar=3))
        self.assertEqual(result["batch"]["kcal"],279.01)
        self.assertIsNone(result["portion"])
        self.assertEqual(len(result["questions"]),5)
        self.assertEqual(result["oil_kcal_per_5g"],44.2)
        self.assertFalse(result["includes_rice"])
        self.assertEqual([s["batch_kcal"] for s in result["oil_scenarios"]],[234.81,279.01,323.21])
        self.assertFalse(self.calc(oil_steps=(5,0))["oil_scenarios"])
        self.assertEqual(self.calc(oil_steps=(5,0))["batch"]["kcal"],234.81)

    def test_actual(self):
        r=self.calc(eggs=3,oil_steps=(6,4),grams={"tomato":200,"sugar":0},fraction=.5)
        self.assertEqual(r["questions"],[])
        self.assertEqual(r["portion"]["kcal"],169.45)
        self.assertEqual(r["basis"]["egg"],"count_times_50g_estimate")
        self.assertEqual(r["ingredients"]["oil"],10)
        self.assertEqual(self.calc(grams={"sugar":0,"oil":0})["batch"]["kcal"],179)
        self.assertEqual(self.calc(grams={"egg":90})["ingredients"]["egg"],90)
        self.assertEqual(self.calc()["ingredients"]["egg"],100)

    def test_all(self):
        for k,names in h.MENU.items():
            for name in names:
                r=h.preview(h.Dish(dish=name,fraction=1))
                self.assertEqual(r["includes_rice"],k=="egg_fried_rice")
                self.assertEqual(r["batch"],r["portion"])
        self.assertEqual(h.identify("我吃了一盘番茄炒蛋。"),h.TOMATO)
        for name in ("没吃番茄炒蛋","番茄炒蛋盖饭","番茄炒蛋加肉","番茄炒蛋和米饭"):
            self.assertIsNone(h.identify(name))

    def test_bad(self):
        for kwargs in [dict(eggs=3,grams={"egg":150}),dict(grams={"oil":1},oil_steps=[1,2]),
                       dict(grams={"egg":0}),dict(grams={"oil":-1}),dict(fraction=True),
                       dict(fraction=1.2),dict(grams={"rice_cooked":80}),dict(oil_steps=[10])]:
            with self.assertRaises(ValidationError):
                self.calc(**kwargs)

    def test_confirm(self):
        def run(pct,checked):
            st=MagicMock()
            st.selectbox.return_value=h.TOMATO
            st.checkbox.side_effect=[False,True,checked]
            st.number_input.side_effect=[pct,3,6.,4.,200.,0.]
            st.button.return_value=True
            out=h.panel(st,lambda zh,es:zh,"mock")
            if not pct or not checked:
                st.button.assert_not_called()
                self.assertIsNone(out)
            return out
        run(None,False)
        run(50,False)
        self.assertEqual(run(50,True)["portion"]["kcal"],169.45)
