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

    def test_nested_labels_and_duplicate_json(self):
        cases,_=fixtures()
        case=cases["regular"]
        case["rows"][0]["acceptable"]=["oil"]
        with self.assertRaises(ValueError):
            predict({"a":case})
        with self.assertRaises(ValueError):
            score({"a":{"acceptable":["oil"]}},{"a":{"code":"oil","acceptable":["oil"]}})
        with TemporaryDirectory() as t:
            p=Path(t)/"p"
            p.write_text('{"id":"a","code":null,"code":"oil"}')
            with self.assertRaises(ValueError):
                read(p)

    def test_mixed_types_and_decimal_edge(self):
        a=row(1,oil_status="pending")
        for x,y in [(True,1),(1,True)]:
            with self.assertRaises(ValueError):
                review([dict(a,calories=x),dict(a,calories=y)],{},{},TODAY)
        cases,_=fixtures()
        for r in cases["portion"]["rows"]:
            r.update(estimate_g=65.18,measured_g=74.957)
        self.assertEqual(predict(cases)["portion"]["code"],"portion")

    def test_cli_redacts(self):
        import subprocess,sys
        with TemporaryDirectory() as t:
            p=Path(t)/"bad"
            p.write_text('{"id":"a","today":"PRIVATE_BAD_DATE","rows":[],"checks":{},"weights":{}}')
            r=subprocess.run([sys.executable,str(Path(__file__).with_name("review_eval.py")),
                              "run",str(p),str(p)+"-out"],capture_output=True)
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn(b"PRIVATE_BAD_DATE",r.stderr+r.stdout)
