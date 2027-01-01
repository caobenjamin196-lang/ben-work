import unittest
from review_gate import evaluate


def row(n,verdict="FAIL",stage="a",following="b"):
    return dict(stage=stage,revision=str(n)*40,round=n,reviewer="nutrition_reviewer",
                verdict=verdict,evidence="synthetic test",next_stage=following)


class Gate(unittest.TestCase):
    def test_no_stale_pass(self):
        rows=[row(1,"PASS")]
        for s,v in [(None,None),("a",None),("a",""),("", "1"*40),("b","1"*40),("a","2"*40)]:
            self.assertEqual(evaluate(rows,s,v),"BLOCKED")
        self.assertEqual(evaluate(rows,"a","1"*40),"ADVANCE")

    def test_ceiling(self):
        rows=[]
        for n,action in enumerate(["FIX","FIX","STOP"],1):
            rows.append(row(n))
            self.assertEqual(evaluate(rows,"a",str(n)*40),action)
        for extra in [row(4,"PASS"),row(1,"PASS","b","c")]:
            with self.assertRaises(ValueError):
                evaluate(rows+[extra],"a","4"*40)

    def test_next_stage(self):
        rows=[row(1),row(2),row(3,"PASS")]
        self.assertEqual(evaluate(rows,"a","3"*40),"ADVANCE")
        self.assertEqual(evaluate(rows+[row(1,"PASS","b","c")],"b","1"*40),"ADVANCE")
        for second in [row(1),row(3),dict(row(2),revision="1"*40),dict(row(2),reviewer="author")]:
            with self.assertRaises(ValueError):
                evaluate([row(1),second],"a","1"*40)


class Parallel(unittest.TestCase):
    def test_isolation(self):
        from offline_gate import offline
        r = row(1, "PASS", "offline-handoff", "offline-revocation")
        self.assertEqual(offline([r], r["stage"], r["revision"]), "ADVANCE")
        self.assertEqual(offline([r], "independent-field-validation", r["revision"]), "BLOCKED")
        self.assertEqual(offline([dict(r,next_stage="independent-field-validation")], r["stage"], r["revision"]), "BLOCKED")
