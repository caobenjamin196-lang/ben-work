import unittest
from unittest.mock import Mock
import personal_foods as pf
from label_eval import card, LABELS

class TestPersonal(unittest.TestCase):
    def setUp(self):
        self.raw=dict(name="Demo",barcode="4006381333931",unit="g",base=100,energy="418,4",
                      energy_unit="kJ",protein=5,carbs=20,fat=0)
    def test_conversion(self):
        p,w=pf.checked(self.raw)
        self.assertFalse(w)
        self.assertEqual(pf.portion(p,30)["calories"],30)
        self.assertEqual(pf.portion(p,30)["protein"],1.5)
    def test_known_products(self):
        for l in LABELS:
            raw=dict(self.raw,unit=l.unit,base=l.base,energy=l.values[0],energy_unit="kcal",
                     protein=l.values[1],carbs=l.values[2],fat=l.values[3])
            p,w=pf.checked(raw)
            self.assertFalse(w)
            self.assertEqual(pf.portion(p,l.sample)["calories"],l.portion(l.sample)["calories"])
    def test_malformed(self):
        for field,bad in (("barcode","4006381333932"),("unit","oz"),("base",0),("fat",None),
                          ("carbs",100),("energy","NaN"),("protein",-1),("fat","<0.5"),("energy_unit","")):
            self.assertRaises(ValueError,pf.checked,dict(self.raw,**{field:bad}))
        self.assertTrue(pf.checked(dict(self.raw,energy=1900))[1])
    def test_kj_called_kcal(self):
        with self.assertRaisesRegex(ValueError,"kJ"):
            pf.checked(dict(self.raw,energy=2139,energy_unit="kcal",protein=9.7,carbs=57.4,fat=26.1))
        self.assertFalse(pf.checked(dict(self.raw,energy=2139,protein=9.7,carbs=57.4,fat=26.1))[1])
    def test_zero_energy(self):
        tea=dict(self.raw,unit="ml",energy=0,protein=0,carbs=0,fat=0)
        product,warn=pf.checked(tea)
        self.assertEqual((product["values"],warn),([0,0,0,0],False))
        self.assertRaises(ValueError,pf.checked,dict(tea,carbs=10))
    def test_store(self):
        p,_=pf.checked(dict(self.raw,image="drop",uid="ignore"))
        self.assertNotIn("image",p)
        self.assertNotIn("uid",p)
        self.assertEqual(pf.identity(p),pf.identity(dict(p,name="Other")))
        self.assertEqual(pf.identity(p),pf.identity(dict(p,barcode="0"+p["barcode"])))
        root=Mock()
        pf.save(root,p)
        root.collection.assert_called_once_with("personal_foods")
        root.collection.return_value.document.return_value.create.assert_called_once_with(p)
    def test_image(self):
        self.assertTrue(pf.jpeg(card(LABELS[1])).startswith(b"\xff\xd8"))
        with self.assertRaises(Exception):
            pf.jpeg(b"bad")
    def test_reuse(self):
        p,_=pf.checked(self.raw)
        class Store:
            def collection(self,name):
                return self
            def stream(self):
                d=Mock(id="demo")
                d.to_dict.return_value=p
                return [d]
        st=Mock()
        st.session_state={}
        st.text_input.return_value="400638"
        st.selectbox.return_value="demo"
        st.number_input.return_value=60.
        st.button.return_value=False
        ctx=dict(root=Store(),tr=lambda a,b:a)
        self.assertIsNone(pf.choose(ctx,st,"lunch"))
        st.button.return_value=True
        item=pf.choose(ctx,st,"lunch")
        self.assertEqual(item["calories"],60)
        self.assertEqual(item["personal_food_id"],"demo")
