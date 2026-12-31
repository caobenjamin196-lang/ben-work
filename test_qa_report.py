import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import qa_runner as qa


class Report(unittest.TestCase):
    def test_combined_console_does_not_pollute_file(self):
        for status, code in (("passed", 0), ("failed", 1), ("blocked", 2), ("timeout", 1)):
            def fake(name, *args):
                if status == "timeout" and name == "core":
                    raise subprocess.TimeoutExpired("core", 200)
                print("diagnostic", file=qa.sys.stderr)
                return dict(check=name, status=status if name == "test_leave" and status != "timeout" else "passed", tests=None)

            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "out.json"
                console = io.StringIO()
                with redirect_stderr(console), redirect_stdout(console), patch.object(qa, "run", fake):
                    self.assertEqual(qa.main(["--report", str(path)]), code)
                raw = path.read_text()
                self.assertNotIn("diagnostic", raw)
                self.assertIn("[8/8]", console.getvalue())
                self.assertEqual(len(json.loads(raw)), 8)
                if status == "timeout":
                    self.assertEqual(json.loads(raw)[1]["status"], "failed")

    def test_reject_previous_result_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            path = Path(tmp) / "done.json"
            path.write_text("original")
            with patch.object(qa, "run") as run, self.assertRaises(SystemExit):
                qa.main(["--report", str(path)])
            run.assert_not_called()
            self.assertEqual(path.read_text(), "original")
