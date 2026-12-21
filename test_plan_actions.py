import unittest
from copy import deepcopy
from unittest.mock import MagicMock
from google.api_core.exceptions import AlreadyExists

import weekly as W
from plan_page import record_once, restore_edit
from test_weekly import MON, P


class PlanActions(unittest.TestCase):
    def setUp(self):
        self.days = W.build(P,"light",MON)
        self.day = self.days[0]

    def test_ranked_options(self):
        for order in ("light","protein","favorite"):
            picks = W.candidates(self.days,0,"lunch",P,"light",{"exclude":["beef"]},order)
            self.assertTrue(0 < len(picks) <= 5)
            self.assertTrue(all(W._allowed(W.DISH[m["key"]],["beef"]) for m in picks))
            self.assertNotIn(self.day["meals"]["lunch"]["key"],[m["key"] for m in picks])
            if order != "favorite":
                values = [m["n"]["kcal" if order=="light" else "protein"] for m in picks]
                self.assertEqual(values, sorted(values,reverse=order=="protein"))

    def test_portions(self):
        lunch = self.day["meals"]["lunch"]
        self.day["meals"]["lunch"] = W.portion(lunch["key"],.5)
        W.recount(self.day)
        for k,v in self.day["totals"].items():
            self.assertAlmostEqual(v,sum(m["n"][k] for m in self.day["meals"].values()))

    def test_preserve_and_undo(self):
        meals = self.day["meals"]
        meals["lunch"]["locked"] = True
        meals["breakfast"]["skip"] = True
        taken = {(self.day["date"],"dinner")}
        new = W.build(P,"light",MON,seed=23)
        merged = W.merge_days(self.days,new,[self.day["date"]],taken,{})
        self.assertEqual(merged[1]["meals"], self.days[1]["meals"])
        for kind in ("lunch","breakfast","dinner"):
            self.assertEqual(merged[0]["meals"][kind],meals[kind])
        prior = deepcopy(self.days)
        prior[0]["meals"]["dinner"] = {}
        self.assertEqual(restore_edit(prior,merged,taken)[0]["meals"]["dinner"],meals["dinner"])

    def test_prevent_duplicate_and_wrong_date(self):
        ref = MagicMock()
        item = dict(date=self.day["date"])
        with self.assertRaises(ValueError):
            record_once(ref,item,self.days[1]["date"])
        self.assertFalse(ref.mock_calls)
        ref.get.return_value.exists = False
        record_once(ref,item,item["date"])
        ref.get.return_value.exists = True
        ref.get.return_value.to_dict.return_value = item
        with self.assertRaises(AlreadyExists):
            record_once(ref,item,item["date"])
        ref.create.assert_called_once_with(item)
