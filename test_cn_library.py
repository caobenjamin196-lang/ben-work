import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock
import cn_library as lib
import home_dish as h
import cn_eval as ev


class Library(unittest.TestCase):
    def test_sql(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"library.db"
            lib.export(path)
            db=sqlite3.connect(path)
            self.assertEqual(db.execute("select count(*) from dish").fetchone()[0],41)
            self.assertEqual(db.execute("select count(*) from variant where source!='APP'").fetchone()[0],52)
            self.assertEqual(db.execute("select count(*) from ingredient where food='oil'").fetchone()[0],0)
            db.close()

    def test_evidence(self):
        self.assertEqual(lib.REFS[h.TOMATO][0]["grams"],dict(tomato=70,egg=50))
        self.assertEqual([r["grams"]["bitter_melon"] for r in lib.REFS["bitter_melon_egg"]],[150,50])
        self.assertIsNone(h.identify("西兰花炒肉"))
        self.assertEqual(h.preview(h.Dish(dish="洋葱炒牛肉",grams={"oil":0}))["batch"]["kcal"],78.7)
        self.assertEqual(h.preview(h.Dish(dish="洋葱炒牛肉"))["cooked_grams"],[])
        self.assertEqual(h.preview(h.Dish(dish="菠菜炒蛋",oil_steps=(4,0)))["ingredients"]["oil"],4)

    def test_new_ui(self):
        for k in lib.MENU.keys()-h.LEGACY:
            for oil in (None,0):
                st=MagicMock()
                st.selectbox.return_value=k
                st.checkbox.side_effect=lambda *a,key: not key.endswith(("net","split"))
                st.number_input.side_effect=lambda *a,key,**kw: 50 if key.endswith("pct") else oil if key.endswith("oil") else None
                r=h.panel(st,lambda a,b:a,"x")
                self.assertEqual(r is None,oil is None)
                if oil is None:
                    st.button.assert_not_called()

    def test_replay(self):
        self.assertEqual(ev.baseline()["half_portion_checks"],219)
        self.assertIsNone(ev.score([])["oil_mae_g"])
        r=dict(id=0,dish="西红柿炒鸡蛋",oil_g=5,fraction=None)
        self.assertEqual(ev.score([r])["invented_fields_cases"],1)
        with self.assertRaises(ValueError):
            ev.score([r,r])
