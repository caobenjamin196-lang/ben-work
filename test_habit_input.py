import unittest
from unittest.mock import MagicMock

import habit_input as h
import home_dish as home
import portion_memory as pm
from label_eval import CATALOG


class Habits(unittest.TestCase):
    def setUp(self):
        self.names={"a":"饼干","b":"奶咖","c":"café","d":"galletas"}
        self.tr=lambda a,b:a
        self.st=MagicMock()
        self.ctx=dict(tr=self.tr,day="2026-01-01",rows_all={})
        self.row=dict(food="西红柿炒鸡蛋（估算） 10%",date="2025-12-31",kind="lunch",
                      origin="home_dish_estimate",recipe_fraction=.1,
                      recipe_grams=dict(home.BASE[home.TOMATO],oil=12),
                      recipe_basis={"oil":"sum_of_two_steps"})

    def parse(self,text):
        return h.parse(text,"breakfast",self.names)

    def test_meal(self):
        self.assertEqual(self.parse("早上还是老样子"),("menu",))
        self.assertEqual(self.parse("Lo de siempre."),("menu",))
        for q in ("晚餐老样子","cena como siempre"):
            self.assertEqual(self.parse(q),("wrong_meal",))

    def test_explicit(self):
        for q in ("今天奶咖 260 毫升","260ml奶咖"):
            self.assertEqual(self.parse(q),("amount","b",260.,"ml"))
        self.assertEqual(self.parse("café 125,5 ml"),("amount","c",125.5,"ml"))
        self.assertEqual(self.parse("平时的奶咖"),("usual","b",None,None))

    def test_quantity_word_orders(self):
        aliases={"c":"饼干","g":"galletas","l":"牛奶","m":"leche"}
        for phrases,expected in [
            (['饼干72克', '72克饼干', '今天吃了72克饼干', '我吃了饼干72克'], ('amount', 'c', 72.0, 'g')),
            (['galletas 72 g', '72 g de galletas', 'comí 72 g de galletas', 'hoy comí galletas 72 g'], ('amount', 'g', 72.0, 'g')),
            (['牛奶250毫升', '250ml牛奶', '喝了250毫升牛奶', '我喝了牛奶250ml'], ('amount', 'l', 250.0, 'ml')),
            (['leche 250 ml', '250 ml de leche', 'tomé 250 ml de leche', 'hoy tomé leche 250 ml'], ('amount', 'm', 250.0, 'ml')),
            (['没吃饼干72克', '打算吃饼干72克', '没喝牛奶250ml', '明天喝牛奶250ml'], None),
            (['no comí 72 g de galletas', 'voy a comer 72 g de galletas', 'no tomé 250 ml de leche', 'mañana voy a tomar 250 ml de leche'], None),
        ]:
            for q in phrases:
                with self.subTest(text=q):
                    self.assertEqual(h.parse(q,"snacks",aliases),expected)

    def test_past_verbs_do_not_imply_amount(self):
        for q in ("今天吃了饼干","我喝了奶咖","comí galletas","yo tomé café",
                  "我吃了饼干72克和苹果","喝了奶咖250ml，不对，是200ml",
                  "tomé café 100 ml y leche","mi amigo comió 9 unidades de galletas",
                  "我打算吃了饼干72克","no comí galletas 72 g"):
            self.assertIsNone(self.parse(q),q)

    def test_spoken_counts(self):
        self.assertEqual(self.parse("我吃了九块饼干"),("pieces","a",9.,"块"))
        self.assertEqual(self.parse("Hoy comí 9 unidades de galletas"),("pieces","d",9.,"unidades"))
        self.assertEqual(self.parse("yo bebí 250 ml de café"),("amount","c",250.,"ml"))

    def test_no_guess(self):
        for q in ("没吃饼干","打算喝奶咖","奶咖一杯加饼干","no tomé café","café 4 ml y galletas",
                  "饼干-3克","昨天奶咖","奶咖 10 ml 20 ml","奶咖换了牌子","跟昨天一样，少糖"):
            self.assertIsNone(self.parse(q),q)

    def test_collision(self):
        self.names["x"]="奶咖"
        self.assertEqual(self.parse("奶咖250ml"),("ambiguous",))

    def test_count(self):
        self.assertEqual(self.parse("还是那个牌子的饼干，今天吃了九块"),("pieces","a",9.,"块"))
        self.assertEqual(self.parse("9 unidades de galletas"),("pieces","d",9.,"unidades"))

    def test_cup_no_assumed_size(self):
        p=CATALOG[0]
        row=dict(product=pm.catalog_id(p),amount=300.,unit="ml")
        self.st.number_input.return_value=None
        result=h.product_panel(self.st,self.ctx,self.parse("今天奶咖换了个大杯"),{"b":row},"k")
        self.assertIsNone(result)
        self.assertIsNone(self.st.number_input.call_args.kwargs["value"])

    def test_units(self):
        row=dict(product=pm.catalog_id(CATALOG[0]),amount=300.,unit="ml")
        for q in ("奶咖 250g","奶咖 3块","奶咖 0ml","奶咖 3001ml"):
            self.assertIsNone(h.product_panel(self.st,self.ctx,self.parse(q),{"b":row},"k"))
        self.st.number_input.assert_not_called()

    def test_half_scope(self):
        for q in ("跟昨天一样，但是少放了一半油","igual que ayer con la mitad de aceite"):
            self.assertEqual(self.parse(q),("half",))
        for change in (dict(removed=True),dict(date="2026-01-01"),dict(kind="dinner"),
                       dict(origin="manual"),dict(recipe_basis={"oil":"template"})):
            self.assertIsNone(h.half_source([dict(self.row,**change)],self.ctx["day"],"lunch"))
        self.assertIsNone(h.half_source([self.row,self.row],self.ctx["day"],"lunch"))

    def test_half_requires_today_fraction(self):
        self.ctx["rows_all"]={"r":self.row}
        self.st.number_input.side_effect=[6.,None]
        self.assertIsNone(h.half_panel(self.st,self.ctx,"lunch","k"))
        self.assertEqual(self.st.number_input.call_args_list[0].args[3],6.)
        self.assertIsNone(self.st.number_input.call_args_list[1].kwargs["value"])

    def test_only_oil_halved(self):
        self.ctx["rows_all"]={"r":self.row}
        self.st.number_input.side_effect=[6.,50.]
        item=h.half_panel(self.st,self.ctx,"lunch","k")
        self.assertEqual(item["recipe_grams"],dict(self.row["recipe_grams"],oil=6))
        self.assertEqual(item["recipe_fraction"],.5)
        self.assertEqual(self.row["recipe_grams"]["oil"],12)
