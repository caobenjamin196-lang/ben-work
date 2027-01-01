import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from field_trial import aggregate, load


class FieldTrial(unittest.TestCase):
    def setUp(self):
        self.plan={str(i):dict(pair=str(i//2),arm="ask" if i%2 else "direct",recent_g=100)
                   for i in range(6)}
        self.logs={str(i):dict(status="saved",final_g=120 if i%2 else 100,seconds=5+i)
                   for i in range(4)}
        self.truth={str(i):dict(weighed_g=130) for i in range(3)}

    def test_matched(self):
        r=aggregate(self.plan,self.logs,self.truth)
        self.assertEqual((r["pairs"],r["scored_pairs"],r["paired_advantage_g"]),(3,1,20))
        self.assertEqual((r["ask"]["edited"],r["ask"]["missing"],r["prompts_shown"]),(2,1,2))
        self.assertEqual(r["direct"]["mae_g"],30)

    def test_attrition(self):
        self.logs["1"]=dict(status="unanswered",seconds=20,final_g=None)
        self.logs["3"]=dict(status="abandoned",seconds=30,final_g=None)
        r=aggregate(self.plan,self.logs,self.truth)
        self.assertIsNone(r["paired_advantage_g"])
        self.assertIsNone(r["ask"]["mae_g"])
        self.assertEqual([r["ask"][k] for k in ("assigned","unanswered","abandoned","missing")],[3,1,1,1])

    def test_invalid(self):
        for bad in (False,-5,float("inf"),float("nan")):
            with self.assertRaises(ValueError):
                aggregate(self.plan,self.logs,{"1":{"weighed_g":bad}})
        for bad in [dict(self.logs,unknown={}),{"0":dict(self.logs["0"],weighed_g=120)},
                    {"0":dict(status="unanswered",seconds=3,final_g=None)}]:
            with self.assertRaises(ValueError):
                aggregate(self.plan,bad,self.truth)
        self.plan["1"]["arm"]="direct"
        with self.assertRaises(ValueError):
            aggregate(self.plan,{},{})

    def test_duplicate(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"in"
            for data in ['{"id":"a","id":"b"}','{"id":"a"}\n{"id":"a"}']:
                p.write_text(data)
                with self.assertRaises(ValueError):
                    load(p)
