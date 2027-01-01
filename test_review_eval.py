from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from review_cases import fixtures, row
from review_eval import predict, read, score
from diary_review import review
from review_cases import TODAY


class Eval(TestCase):
    def test_matrix(self):
        cases,truth=fixtures()
        results=predict(cases)
        for key in cases:
            with self.subTest(key=key):
                self.assertIn(results[key]["code"],truth[key]["acceptable"] or [None])
        self.assertEqual(score(truth,results)["n"],34)

    def test_repeat_counter(self):
        a=row(1)
        r=review([a,a,row(8),row(8)],{},{},TODAY)
        self.assertEqual(r["week"]["repeats"],1)
        self.assertEqual(r["week"]["logged"],1)

    def test_repeated_segment(self):
        cases,_=fixtures()
        c=cases["segmented"]
        for value in (1,None,"",False):
            c["rows"][1]["segment_key"]=value
            self.assertEqual(predict({"a":c})["a"]["code"],"exercise")

    def test_wrong_topic_and_missing(self):
        truth={"a":{"acceptable":["drink"]}}
        result=score(truth,{"a":{"code":"oil"}})
        self.assertEqual(result["wrong_topic"],1)
        self.assertIsNone(result["false_positive_rate"])
        self.assertEqual(result["missed_or_wrong_rate"],1)
        self.assertIsNone(score(truth,{"a":{"code":None}})["relevant_per_prompt"])
        with self.assertRaises(ValueError):
            score(truth,{})

    def test_separate_inputs(self):
        cases,_=fixtures()
        with self.assertRaises(ValueError):
            predict({"a":dict(cases["regular"],acceptable=[])})
        with TemporaryDirectory() as t:
            p=Path(t)/"cases.jsonl"
            p.write_text('{"id":"a"}\n'*2)
            with self.assertRaises(ValueError):
                read(p)
