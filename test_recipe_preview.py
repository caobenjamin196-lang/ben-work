import unittest
from unittest.mock import MagicMock
from pydantic import ValidationError
from recipe_preview import Recipe,Drink,preview,panel


class Batch(unittest.TestCase):
    def setUp(self):
        self.text="200克熟米饭和100克生胡萝卜、橄榄油10克，5克酱油"
        rows=preview(Recipe(text=self.text))["items"]
        self.choices={i:dict(fragment=row["fragment"],fdc="FDC:"+code) for i,(row,code) in
                      enumerate(zip(rows,["168878","170393","171413","174277"]))}

    def test_total(self):
        r=preview(Recipe(text=self.text,choices=self.choices,fraction=.5,extras_checked=True))
        self.assertEqual(r["batch"]["kcal"],392.05)
        self.assertEqual(r["portion"]["kcal"],196.02)
        self.assertEqual(r["portion"]["fat"],5.41)
        self.assertTrue(all(row["source"].startswith("https://fdc.") for row in r["items"]))

    def test_no_partial(self):
        for kw in [dict(choices=self.choices),dict(extras_checked=True,fraction=.25),
                   dict(choices=self.choices,extras_checked=True),dict(choices=self.choices,fraction=1)]:
            self.assertNotIn("portion",preview(Recipe(text=self.text,**kw)))
        self.choices[0]["fdc"]="FDC:171413"
        r=preview(Recipe(text=self.text,choices=self.choices,fraction=1,extras_checked=True))
        self.assertEqual(r["items"][0]["reason"],"invalid_selection")
        self.assertNotIn("batch",r)

    def test_changes(self):
        with self.assertRaises(ValidationError):
            Recipe(text=self.text.replace("200","100"),choices=self.choices)
        for f in (True,0,-1,1.01,float("nan")):
            with self.assertRaises(ValidationError):
                Recipe(text=self.text,fraction=f)

    def test_ambiguity(self):
        rows=preview(Recipe(text="生猪肉460克，一根胡萝卜，一块方便面，咖喱块，没放油，啤酒300ml"))["items"]
        self.assertEqual([r["reason"] for r in rows],["specify_cut_or_product"]+
                         ["need_edible_grams"]*3+["confirm_intent","separate_drink_check_total_label"])

    def test_languages(self):
        for q in ("0,2 kg de arroz cocido y 5 g de aceite de oliva","200g de arroz cozido e 5g de azeite de oliva"):
            r=preview(Recipe(text=q))
            self.assertEqual([i["edible_g"] for i in r["items"]],[200,5])

    def test_drink(self):
        self.assertEqual(Drink(ethanol_g=12).result()["ethanol_kcal"],84)
        self.assertEqual(Drink(label_kcal_per_100ml=42,consumed_ml=250).result()["total_kcal"],105)
        for args in ({},{"consumed_ml":100},{"ethanol_g":10,"consumed_ml":150}):
            with self.assertRaises(ValidationError):
                Drink(**args)

    def test_controls(self):
        st=MagicMock()
        st.text_area.return_value=self.text
        st.selectbox.side_effect=[c["fdc"] for c in self.choices.values()]
        st.number_input.return_value=50.
        st.radio.return_value=0
        st.checkbox.return_value=True
        panel(st,lambda zh,es:zh,"test","CN")
        self.assertIn("196.02 kcal",st.text.call_args.args[0])
