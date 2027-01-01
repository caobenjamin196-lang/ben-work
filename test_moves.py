"""Exercise estimates with the cases that went wrong. Simulated model replies, no network, no personal records."""
import unittest

import budgets
import moves

KG = 90


def zh(a, b):
    return a


def read(info, items, **more):
    return moves.read(dict(items=items, **more), info, KG, zh)


class Cases(unittest.TestCase):
    def test_strength_by_repetitions(self):
        """The same work was 55 kcal in one reply and 420 in the next."""
        info = "分腿蹲后脚搭椅子 5 公斤左右各 50 个；臀桥 20 公斤 100 个"
        items = [dict(move="split_squat", reps=100, kg=5), dict(move="bridge", reps=100, kg=20)]
        r = read(info, items)
        self.assertTrue(50 <= r["burned"] <= 80, r)
        self.assertTrue(r["low"] < r["burned"] < r["high"])
        # minutes the model made up change nothing: the text has no duration
        self.assertEqual(read(info, [dict(items[0], minutes=70), dict(items[1], minutes=40)])["burned"], r["burned"])
        self.assertEqual(read(info, items, total_minutes=110)["burned"], r["burned"])

    def test_names_for_the_same_movement_stay_close(self):
        values = [read("左右各 50 个", [dict(move=k, name="单腿蹲", reps=100)])["burned"] for k in ("split_squat", "lunge", "squat", "deadlift")]
        self.assertLessEqual(max(values), min(values) * 1.15)

    def test_slow_walk(self):
        r = read("慢走 9 公里，用时 2 小时", [dict(move="walk", km=9, minutes=120)])
        self.assertTrue(360 <= r["burned"] <= 505, r)
        self.assertEqual(r["moves"][0]["basis"], "speed")

    def test_warm_up(self):
        r = read("自重热身，增高运动，十三分钟", [dict(move="jump_warmup", minutes=13)])
        self.assertTrue(55 <= r["burned"] <= 127, r)

    def test_matches_the_presets(self):
        for key, mine in (("bike", "bike"), ("jog", "run"), ("lift", "weights")):
            self.assertEqual(read("40 分钟", [dict(move=mine, minutes=40)])["burned"], budgets.active_kcal(key, 40, KG))


class Time(unittest.TestCase):
    def test_durations(self):
        for text, want in (("十三分钟", [13]), ("两个小时", [120]), ("一个半小时", [90]), ("1小时20分", [80]), ("半小时", [30]),
                           ("1h30", [90]), ("1 h 30 min", [90]), ("media hora", [30]), ("2 horas y media", [150]), ("1.5 小时", [90]),
                           ("1,5 horas", [90]), ("una hora", [60]), ("二十五分钟", [25]), ("跑 10 分钟再走 20 min", [10, 20]),
                           ("分腿蹲 50 个", []), ("每公里 6 分钟", []), ("6 min/km", []), ("3 x 20", []), ("13 分 15 秒", [13])):
            self.assertEqual(moves.stated_minutes(text), want, text)

    def test_no_duration_is_asked_for(self):
        for move in ("run", "rope", "bike", "weights"):
            with self.assertRaises(moves.Unclear):
                read("做了一会儿", [dict(move=move, name="x", minutes=45)])
        with self.assertRaises(moves.Unclear):
            read("游泳", [dict(move="", name="游泳", met=5.8, minutes=40)])

    def test_one_duration_for_several(self):
        items = [dict(move="squat", minutes=30), dict(move="bridge", minutes=30)]
        r = read("深蹲和臀桥，左右各 50 个，一共 30 分钟", items)
        self.assertEqual(sum(m["minutes"] for m in r["moves"]), 30)
        self.assertEqual(r["burned"], read("深蹲和臀桥 30 分钟", [dict(move="squat"), dict(move="bridge")], total_minutes=30)["burned"])
        self.assertEqual(sum(m["minutes"] for m in read("深蹲、臀桥各 30 分钟", items)["moves"]), 60)

    def test_total_includes_the_timed_part(self):
        r = read("共 40 分钟，其中跑步 30 分钟，然后拉伸", [dict(move="run", minutes=30), dict(move="stretch")], total_minutes=40)
        self.assertEqual(sum(m["minutes"] for m in r["moves"]), 40)

    def test_longer_than_the_text_is_refused(self):
        with self.assertRaises(ValueError):
            read("跑步 20 分钟", [dict(move="run", minutes=200)])
        read("跑 1 分钟走 1 分钟，重复 10 次", [dict(move="run", minutes=10), dict(move="walk", minutes=10)])

    def test_pace_and_usual_speed(self):
        self.assertEqual(read("跑步 5 公里，每公里 6 分钟", [dict(move="run", km=5)])["moves"][0]["minutes"], 30)
        r = read("跑步 5 公里", [dict(move="run", km=5, minutes=12)])
        self.assertEqual(r["moves"][0]["basis"], "pace")
        self.assertTrue(r["notes"])
        with self.assertRaises(moves.Unclear):
            read("走了 9 公里 10 分钟", [dict(move="walk", km=9, minutes=10)])


class Reply(unittest.TestCase):
    def test_unusable(self):
        for data in ({}, dict(items=[]), dict(items="x"), dict(items=[1]), dict(items=[dict(move="nope")]),
                     dict(items=[dict(move="run", minutes="mucho")]), dict(items=[dict(move="run", minutes=-5)]),
                     dict(items=[dict(move="", name="x", minutes=30, met=25)]), dict(items=[dict(move="run", minutes=float("nan"))])):
            with self.assertRaises(ValueError, msg=data):
                moves.read(data, "30 分钟", KG, zh)

    def test_every_exercise_is_in_range(self):
        for key, m in moves.MOVES.items():
            for effort in (None, "low", "mid", "high"):
                r = read("30 分钟", [dict(move=key, minutes=30, effort=effort)])
                self.assertTrue(0 < r["burned"] <= (11 - 1) * KG / 2, (key, effort))
            self.assertTrue(m.low <= m.mid <= m.high and m.zh and m.es, key)
            self.assertIn(key + "=", moves.prompt("x", "zh"))
        for points in moves.PACE.values():
            self.assertEqual(list(points), sorted(points))
            self.assertEqual([p[1] for p in points], sorted(p[1] for p in points))

    def test_other_activity_is_flagged(self):
        r = read("游泳 40 分钟", [dict(move="", name="游泳", met=5.8, minutes=40)])
        self.assertIn("强度由 AI 给出", "".join(r["notes"]))

    def test_written_kcal_is_mentioned_not_used(self):
        r = read("热身 13 分钟，139 千卡", [dict(move="jump_warmup", minutes=13)])
        self.assertIn("没有采用", "".join(r["notes"]))

    def test_names_cannot_add_markup(self):
        r = read("30 分钟", [dict(move="run", name="[x](http://a)<b>`", minutes=30)])
        self.assertFalse(set("[]<>`") & set(r["food"]))


if __name__ == "__main__":
    unittest.main()
