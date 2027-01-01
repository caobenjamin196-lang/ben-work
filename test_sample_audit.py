import unittest
from datetime import date
from unittest.mock import Mock, patch
import sample_audit as audit

TODAY = date(2027, 1, 8)
DAY = "2027-01-01"
ROW = dict(date=DAY, kind="lunch", calories=20)


class Audit(unittest.TestCase):
    def test_boundaries(self):
        rows = [ROW, ROW, dict(ROW, date="2027-01-07"), dict(ROW, date=str(TODAY)),
                dict(ROW, date="2026-12-31"), dict(ROW, kind="snacks"),
                dict(ROW, kind="breakfast", removed=True)]
        self.assertEqual(audit.counts(TODAY, rows, [(DAY, dict(skipped=["breakfast"]))]),
                         dict(logged=2, skipped=1, unknown=18, conflict=0, invalid=0))

    def test_uncertain(self):
        for value in [False, -1, 0, "1", None, float("inf"), float("nan")]:
            rows = [ROW, dict(ROW, calories=value), dict(ROW, kind="dinner", calories=value)]
            self.assertEqual(audit.counts(TODAY, rows, [(DAY, dict(skipped=["dinner"]))]),
                             dict(logged=0, skipped=0, unknown=19, conflict=1, invalid=1))
        with self.assertRaises(ValueError):
            audit.counts(TODAY, [], [(DAY, dict(skipped="lunch"))])

    def test_scope(self):
        root = Mock()
        q, c = Mock(), Mock()
        q.select.return_value.stream.return_value = [Mock(to_dict=lambda: dict(ROW, name="secret"))]
        c.select.return_value.stream.return_value = []
        with patch("reliability.between", return_value=(None,q)) as a, patch(
                "reliability.days", return_value=(None,c)) as b:
            result = audit.read(root, TODAY)
        for fn in (a,b):
            self.assertEqual(fn.call_args.args[1:], (DAY,"2027-01-07"))
        q.select.assert_called_once_with(["date","kind","calories","removed"])
        c.select.assert_called_once_with(["skipped","removed"])
        self.assertEqual(result["logged"], 1)
        self.assertNotIn("secret", str(result))

    def test_opt_in_and_failure(self):
        ui = Mock()
        ctx = dict(tr=lambda a,b:a, today=TODAY, root=Mock())
        with patch("sample_audit.read", side_effect=RuntimeError("secret")) as read:
            ui.button.return_value = False
            self.assertFalse(audit.show(ui, ctx))
            read.assert_not_called()
            ui.button.return_value = True
            self.assertTrue(audit.show(ui, ctx))
            ui.warning.assert_called_once()
            ui.write.assert_not_called()
            self.assertNotIn("secret", str(ui.mock_calls))
