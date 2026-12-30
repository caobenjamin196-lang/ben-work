import unittest
from unittest.mock import MagicMock
from chain_menu import ITEMS,Serving,preview,panel
import regional_catalog as catalog
import rio


class River(unittest.TestCase):
    def test_coverage(self):
        rows=[r for d in catalog.MENU.values() for r in d.values() if r["required"]]
        self.assertEqual(len(rows),160)
        self.assertEqual(sum(bool(set(r["required"]) & rio.MANUAL.keys()) for r in rows),8)
        for m in ("UY","AR"):
            self.assertTrue(all(r["required"] and r["recipe_source"] for r in catalog.MENU[m].values()))
        self.assertAlmostEqual(catalog.INGREDIENTS["fecula"][2][0]*.2,69)

    def test_missing(self):
        q=catalog.Entry(market="UY",dish="Pastafrola",checked=True,fraction=1,
                        grams={"harina":50,"manteca":30,"huevo":20,"membrillo":40,"oil":0,"sugar":15})
        self.assertNotIn("portion",catalog.preview(q))
        self.assertEqual(catalog.preview(q)["label_required"],["membrillo"])

    def test_product_math(self):
        for m,products in ITEMS.items():
            for code,(_,g,v,per100,_) in products.items():
                q=Serving(market=m,item=code,units=.5)
                self.assertNotIn("portion",preview(q))
                q.confirmed=True
                self.assertEqual(preview(q)["portion"]["kcal"],v[0]/2)
                q.units=None
                q.grams=100
                if g is None:
                    self.assertEqual(preview(q)["reason"],"unit_only")
                    self.assertNotIn("portion",preview(q))
                else:
                    self.assertEqual(preview(q)["portion"]["kcal"],per100[0] if per100 else round(v[0]*100/g,2))
                q.market="UY" if m=="AR" else "AR"
                self.assertNotIn("portion",preview(q))
        for args in [dict(units=1,grams=50),dict(grams=-1),dict(units=True),dict(grams=float("nan"))]:
            with self.assertRaises(ValueError):
                Serving(market="UY",item="big-mac",**args)

    def test_label_rounding(self):
        q=Serving(market="AR",item="crocante",units=1,confirmed=True)
        self.assertEqual(preview(q)["portion"]["kcal"],188)
        q.units=None
        q.grams=70
        self.assertEqual(preview(q)["portion"]["kcal"],187.6)

    def test_ui(self):
        for m,rows in ITEMS.items():
            for code in rows:
                st=MagicMock()
                st.selectbox.return_value=code
                st.checkbox.side_effect=[False,True] if rows[code][1] else [True]
                st.number_input.return_value=.5
                panel(st,lambda a,b:a,m,"demo")
                st.write.assert_called_once()
                st.button.assert_not_called()
