import unittest
from unittest.mock import MagicMock, patch
import budgets as b
import reliability as r
import home_page
import record_page
import backup
from test_backup import seeded, Doc, Store


class PhaseOne(unittest.TestCase):
    def test_training_not_added_twice(self):
        day = "2026-12-21"
        rows = [dict(date=day,kind="exercise",burned=400),dict(date=day,kind="dinner",burned=400,calories=100)]
        for goal, adjustment, exercise in [("减脂",-400,200),("增肌",300,280),("维持",0,280)]:
            _, tdee, target, macro = b.calculate_metrics("男",75,178,30,"轻度活动",goal)
            self.assertEqual(target,tdee+adjustment)
            self.assertIn(target-4*(macro["protein"]+macro["carbs"])-9*macro["fat"],range(4))
            p=dict(target=target,goal=goal,train_day=day)
            self.assertEqual(b.total(p,day,[]),target)
            self.assertEqual(b.total(p,day,rows),target+exercise)
            d=home_page.day_data(dict(enumerate(rows)),day,p,b.base(p,day))
            self.assertEqual(d["remaining"],target+exercise-100)
            self.assertEqual(b.total(p,day,[dict(rows[0],removed=True)]),target)
            self.assertEqual(b.total(p,"2026-12-22",rows),target)
            self.assertEqual(b.total(dict(p,bonus_day=day),day,rows),target+exercise+150)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            b.calculate_metrics("女",30,100,100,"几乎不运动","减脂")

    def test_repeat_and_limit(self):
        guard,tx,use = MagicMock(), MagicMock(), MagicMock()
        guard.get.return_value.to_dict.return_value={"nonce":"other","until":9999999999}
        with self.assertRaises(r.Repeated):
            r.reserve(tx,guard,"new",10,entry=(MagicMock(),{}))
        tx.create.assert_not_called()
        guard.get.return_value.to_dict.return_value={}
        use.get.return_value.to_dict.return_value={"ai":5}
        with self.assertRaises(r.Limit):
            r.reserve(tx,guard,"new",75,use,5)
        tx.set.assert_not_called()
        r.reserve(tx,guard,"new",75,use,6)
        tx.set.assert_any_call(use,{"ai":6},merge=True)

    def test_timeout_refund(self):
        db,use=MagicMock(),MagicMock()
        guard=use.collection.return_value.document.return_value
        guard.get.return_value.to_dict.side_effect=[{},{"nonce":"id"}]
        use.get.return_value.to_dict.side_effect=[{"ai":1},{"ai":2}]
        with patch.object(r.fs,"transactional",lambda f:f),patch.object(r.uuid,"uuid4",return_value=MagicMock(hex="id")):
            with self.assertRaises(TimeoutError):
                with r.charge(db,use,5,"key"):
                    raise TimeoutError()
        tx=db.transaction.return_value
        tx.set.assert_any_call(use,{"ai":1},merge=True)
        tx.delete.assert_called_once_with(guard)

    def test_invalid_image_before_quota(self):
        spend=MagicMock()
        ctx=dict(tr=lambda a,b:a,cfg={},profile={},th_key="light",me={"role":"user"},ai_spend=spend)
        with patch.object(record_page,"st"),patch.object(record_page,"compress",side_effect=ValueError):
            record_page.estimate(ctx,"",[object()],False,"scope")
        spend.assert_not_called()

    def test_backup_recovery(self):
        store,root=seeded()
        data=backup.load(backup.export(root))
        target=Doc(Store(),"nutrition_v2/other")
        backup.restore(target,data)
        self.assertEqual(backup.restore(target,data)["added"],0)
        self.assertEqual(backup.load(backup.export(target))["collections"],data["collections"])

    def test_offline(self):
        import core
        with patch("urllib.request.urlopen",side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                core.ask(dict(text=dict(provider=next(iter(core.ENDPOINTS)),model="demo",key="test")),"sample")

    def test_windows(self):
        import datetime as dt
        date=dt.date(2026,12,31)
        q=MagicMock()
        q.where.return_value=q
        q.stream.return_value=[]
        r.read_entries(q,date,date,"trend","light")
        q.where.assert_any_call("date",">=","2026-12-01")
        q.reset_mock()
        r.read_entries(q,date,dt.date(2025,1,1),"today","light")
        q.where.assert_any_call("date",">=","2026-12-25")
        q.where.assert_any_call("date","==","2025-01-01")

    def test_duplicate_does_not_charge_again(self):
        tx,usage,guard=MagicMock(),MagicMock(),MagicMock()
        guard.get.return_value.to_dict.return_value=dict(nonce="original",until=9999999999)
        with self.assertRaises(r.Repeated):
            r.reserve(tx,guard,"another",75,usage,30)
        usage.get.assert_not_called()
        tx.set.assert_not_called()
        r.release(tx,guard,"different",usage)
        tx.delete.assert_not_called()

    def test_weighed_bones(self):
        self.assertEqual(b.edible(320,80),240)
        self.assertEqual(b.edible(240,0),240)
        for x in [-1,320,321]:
            with self.assertRaises(ValueError):
                b.edible(320,x)

    def test_account_logout(self):
        import auth
        from test_auth import FakeCollection
        sessions=FakeCollection()
        first=auth.new_session(sessions,"a","a@example.org")
        second=auth.new_session(sessions,"b","b@example.org")
        auth.end_session(sessions,first)
        self.assertIsNone(auth.resume(sessions,first))
        self.assertEqual(auth.resume(sessions,second)["uid"],"b")
