import unittest
from unittest.mock import MagicMock
from regional_catalog import MENU,Entry,preview,INGREDIENTS,PRODUCTS,panel
from cooking import Label100


class Directory(unittest.TestCase):
    def test_entries(self):
        self.assertEqual(len(MENU),8)
        for market,rows in MENU.items():
            self.assertEqual(len(rows),50)
            for row in rows.values():
                for context in ("home","restaurant","chain"):
                    q=Entry(market=market,dish=row["dish"],context=context)
                    r=preview(q)
                    self.assertEqual(r["status"],"clarify")
                    self.assertNotIn("portion",r)
                if row["required"]:
                    self.assertTrue(set(row["required"]+row["optional"])<=INGREDIENTS.keys())
                    grams=dict.fromkeys(row["required"],10)
                    p=preview(Entry(market=market,dish=row["dish"],grams=grams,checked=True,fraction=.25))
                    if p["label_required"]:
                        self.assertEqual(p["status"],"clarify")
                        self.assertNotIn("portion",p)
                        labels={x:Label100(kcal=230,protein=10,carbs=25,fat=10) for x in p["label_required"]}
                        p=preview(Entry(market=market,dish=row["dish"],grams=grams,labels=labels,checked=True,fraction=.25))
                    self.assertEqual(p["status"],"estimate")
                    self.assertAlmostEqual(p["batch"]["kcal"],p["portion"]["kcal"]*4,delta=.03)

    def test_products(self):
        for m,cal in [("AR",61),("UY",65)]:
            sku=PRODUCTS[m,"dulce de leche"][0]
            q=Entry(market=m,context="chain",dish="Dulce de leche",sku=sku,size_g=40,fraction=.5,checked=True)
            self.assertEqual(preview(q)["portion"]["kcal"],cal)
            q.market="AR" if m=="UY" else "UY"
            with self.assertRaises(ValueError):
                preview(q)

    def test_restaurant(self):
        q=Entry(market="UY",dish="Choripan",context="restaurant",size_g=200,fraction=.5,checked=True)
        self.assertNotIn("portion",preview(q))
        q.label=Label100(kcal=230,protein=10,fat=10,carbs=25)
        self.assertNotIn("portion",preview(q))
        q.reference="Synthetic test only"
        self.assertEqual(preview(q)["portion"]["kcal"],230)
        q.context="chain"
        self.assertNotIn("portion",preview(q))
        q.brand="Sample"
        self.assertEqual(preview(q)["status"],"estimate")
        q.grams={"oil":5}
        with self.assertRaises(ValueError):
            preview(q)

    def test_unmapped(self):
        q=Entry(market="BR",dish="Feijoada",grams={"oil":0,"sugar":0},fraction=.5,checked=True)
        self.assertNotIn("portion",preview(q))
        q.grams["unknown"]=200
        self.assertNotIn("portion",preview(q))
        q.dish="Não comi feijoada"
        self.assertEqual(preview(q)["status"],"unknown")

    def test_panel(self):
        for mode in ("home","restaurant","chain"):
            st=MagicMock()
            st.selectbox.side_effect=["UY","faina" if mode=="home" else "dulce de leche"]
            st.radio.return_value=mode
            st.multiselect.return_value=[]
            st.text_input.return_value="Sample"
            st.checkbox.side_effect=lambda *a,key:not "lab" in key
            st.number_input.side_effect=lambda *a,key,**kw:0 if key.endswith("more") else 170 if key.endswith("kcal") else 10
            panel(st,lambda a,b:a,"test")
            self.assertEqual(st.write.call_count,2)
            st.button.assert_not_called()
