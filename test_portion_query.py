import unittest
from portion_query import parse, edible, equivalent
from agent_api import LabelQuery, lookup_label


def query(text,amount,market="UY"):
    return lookup_label(None,None,LabelQuery(query=text,amount=amount,market=market,unit="g"))


class Portion(unittest.TestCase):
    def test_language(self):
        for q,amount,code in [
            ("我吃了200克水煮鸡胸",200,"171478"),
            ("Comí 0,25 kg de pechuga de pollo sin piel al horno",250,"171477"),
            ("eu comi 150 g de peito de frango grelhado",150,"171534"),
            ("生牛肉末10%脂肪 0.5公斤",500,"174030"),
        ]:
            answer=query(q,amount)
            self.assertEqual(answer["status"],"clarify")
            self.assertEqual(answer["edible_g"],amount)
            self.assertEqual(answer["candidates"][0]["query"],"FDC:"+code)

    def test_conflicts(self):
        for text in ["350克烤牛肋排","350 g de costillas de res","350g de costela com osso",
                     "熟鸡胸100克生重","100克米饭和200克肉","没吃100克米饭",
                     "1,000 g de carne","0克米饭","4kg de pollo"]:
            self.assertIn("reason",parse(text),text)
            self.assertEqual(query(text,100)["candidates"],[])
        self.assertEqual(query("200克米饭",100)["reason"],"weight_conflict")

    def test_package(self):
        result=query("Conaprole Dulce de Leche Clásico 970g",30)
        self.assertEqual(result["status"],"matched")
        self.assertEqual(result["amount"],30)

    def test_conversion(self):
        self.assertEqual(edible(350,80),270)
        self.assertEqual(equivalent(270,from_batch=540,to_batch=700),350)
        self.assertEqual(equivalent(350,from_batch=700,to_batch=540),270)
        self.assertEqual(equivalent(100,from_batch=200,to_batch=550),275)
        for bad in [0,-1,True,float("nan"),301]:
            with self.assertRaises(ValueError):
                equivalent(bad,from_batch=300,to_batch=500)
        for bad in [True,-1,350,400]:
            with self.assertRaises(ValueError):
                edible(350,bad)

    def test_ui_calculator(self):
        from portion_query import calculator
        from unittest.mock import MagicMock
        st=MagicMock()
        st.number_input.side_effect=[350.,80.,700.,540.]
        st.radio.return_value=1
        calculator(st,lambda zh,es:zh,"mock")
        st.write.assert_called_once_with("对应可食克数",350.)
        self.assertEqual(parse("牛奶粉500克装")["reason"],"confirm_consumed_quantity")
