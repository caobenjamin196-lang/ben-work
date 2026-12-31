import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bridge as b


class Bridge(unittest.TestCase):
    def test_once(self):
        raw = Path(__file__).with_name("current.json").read_bytes()
        opts = argparse.Namespace(setup=False, review=True, publish=True)
        def run(ticket, job, setup):
            rows = [dict(check=k, status="passed", tests=342, extra="private") for k in b.CHECKS]
            (job/"automated.json").write_text(json.dumps(rows))
            return 0
        with tempfile.TemporaryDirectory() as t, patch.object(b, "get", return_value=raw) as get, \
                patch.object(b, "isolated", side_effect=run) as runner, patch.object(b, "publish") as send, \
                patch.object(b.subprocess, "run") as agent:
            for i in range(2):
                self.assertEqual(b.once(Path(t), opts), 0)
            get.return_value = b"{}"
            with self.assertRaises(ValueError):
                b.once(Path(t), opts)
            runner.assert_called_once()
            send.assert_called_once()
            agent.assert_called_once()
            self.assertNotIn("private", str(send.call_args)+str(agent.call_args))

    def test_invalid(self):
        rows = [dict(check=k, status="passed", tests=342) for k in b.CHECKS]
        for data, code in [(rows[:-1],0), (rows,2), (rows[::-1],0)]:
            with self.assertRaises(ValueError):
                b.validate(data, code, "test")
        rows[-1]["tests"] = 1
        with self.assertRaises(ValueError):
            b.validate(rows, 0, "test")
        rows[-1]["tests"] = 12
        rows[1]["tests"] = 341
        with self.assertRaises(ValueError):
            b.validate(rows, 0, "test")

    def test_upload_is_create_only(self):
        summary = {"revision": "a"*40, "automated": dict.fromkeys(b.CHECKS, "passed")}
        path = "qa-trial/result-" + summary["revision"] + ".json"
        with patch.object(b.subprocess, "run") as api:
            api.return_value.returncode = 0
            api.return_value.stdout = json.dumps(dict(content=dict(path=path)))
            b.publish(summary)
            payload = json.loads(api.call_args.kwargs["input"])
            self.assertNotIn("sha", payload)
            self.assertEqual(payload["branch"], "nutrition-phase1-test")
            self.assertEqual(json.loads(b.base64.b64decode(payload["content"])), summary)
            api.return_value.returncode = 1
            with self.assertRaises(ValueError):
                b.publish(summary)
