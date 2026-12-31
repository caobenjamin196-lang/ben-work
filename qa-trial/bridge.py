"""One-shot pull worker. Only an explicitly pinned ticket can supply test code."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

REPO = "caobenjamin196-lang/ben-work"
BRANCH = "nutrition-phase1-test"
RAW = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/qa-trial/"
PIN = "6788c1d15a8d4bcb4c6b157a4a2149cca64456e1726ae2244be5785bff62b981"
CHECKS = ["smoke", "core", "test_agent_inbox", "test_agent_ledger", "test_leave",
          "test_trends", "test_ui_v3", "test_whole_app"]


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def get(url, limit):
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(limit+1)
    check(len(data) <= limit, "download too large")
    return data


def prepare(ticket, folder):
    raw = get(RAW+"files.json", 100000)
    check(digest(raw) == ticket["manifest"], "manifest changed")
    files = json.loads(raw)
    rev = ticket["revision"]
    archive = get(f"https://codeload.github.com/{REPO}/zip/{rev}", 25000000)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for name, sha in files.items():
            path = Path(name)
            check(not path.is_absolute() and ".." not in path.parts, "invalid path")
            info = z.getinfo(f"ben-work-{rev}/{name}")
            check(info.file_size <= 5000000, "large member")
            data = z.read(info)
            check(digest(data) == sha, "snapshot mismatch")
            target = folder/path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def validate(rows, code, rev):
    check([r["check"] for r in rows] == CHECKS, "missing or reordered groups")
    statuses = [r["status"] for r in rows]
    check(all(s in ("passed", "failed", "blocked") for s in statuses), "unknown status")
    expected = 1 if "failed" in statuses else 2 if "blocked" in statuses else 0
    check(code == expected, "inconsistent exit status")
    for r in rows[1:]:
        if r["status"] == "passed":
            check(type(r["tests"]) is int and r["tests"] >= {"core": 342, "test_whole_app": 12}.get(r["check"], 1),
                  "incomplete tests")
    return dict(revision=rev, automated=dict(zip(CHECKS, statuses)))


def isolated(ticket, job, setup):
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        folder = home/"qa"
        prepare(ticket, folder)
        env = dict(PATH=os.environ["PATH"], HOME=temp, TMPDIR=temp, PYTHONUTF8="1",
                   PYTHONDONTWRITEBYTECODE="1", STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
        python = sys.executable
        if setup:
            subprocess.run([python, "-I", "-m", "venv", str(home/"env")], env=env, check=True)
            python = str(home/"env/bin/python")
            subprocess.run([python, "-I", "-m", "pip", "--isolated", "install", "--only-binary=:all:",
                            "-q", "-r", "requirements.txt", "-r", "requirements-agent.txt"],
                           cwd=folder, env=env, check=True, timeout=900)
        with (job/"private.log").open("xb") as log:
            code = subprocess.run([python, "-I", "qa_runner.py", "--report", str(job/"automated.json")],
                                  cwd=folder, env=env, timeout=1750, stdout=log).returncode
        return code


def publish(summary):
    rev = summary["revision"]
    path = f"qa-trial/result-{rev}.json"
    actor = dict(name="QA runner", email="qa@users.noreply.github.com")
    payload = dict(branch=BRANCH, author=actor, committer=actor, message=f"QA summary for {rev[:8]}",
                   content=base64.b64encode(json.dumps(summary, indent=2).encode()).decode())
    args = ["gh", "api", "--hostname", "github.com", "-X", "PUT",
            f"repos/{REPO}/contents/{path}", "--input", "-"]
    result = subprocess.run(args, input=json.dumps(payload), text=True, capture_output=True, timeout=60)
    check(result.returncode == 0 and json.loads(result.stdout)["content"]["path"] == path,
          "upload unconfirmed; no overwrite")


def once(root, options):
    raw = get(RAW+"current.json", 4096)
    check(digest(raw) == PIN, "unknown ticket; stopped before execution")
    ticket = json.loads(raw)
    rev = ticket["revision"]
    job = root/rev
    job.mkdir(parents=True, exist_ok=True)
    receipt = job/"exit-code"
    if not receipt.exists():
        try:
            (job/"claimed").mkdir()
        except FileExistsError:
            raise SystemExit("任务已领取，未重复执行。请查看本地任务目录。")
        try:
            code = isolated(ticket, job, options.setup)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError):
            if not (job/"private.log").exists():
                (job/"claimed").rmdir()
            raise
        receipt.write_text(str(code))
    code = int(receipt.read_text())
    rows = json.loads((job/"automated.json").read_bytes())
    summary = validate(rows, code, rev)
    print(json.dumps(summary, indent=2), flush=True)
    if options.review and not (job/"review.log").exists():
        message = "仅复核以下自动化状态，中文回复风险与待验项。不要调用工具、再次执行测试、读取文件、外发消息或创建任务。"+json.dumps(summary)
        with (job/"review.log").open("xb") as out:
            response = subprocess.run(["openclaw", "agent", "--agent", "xiejiang", "--message",
                                       message, "--json", "--timeout", "180"], stdout=out, stderr=out, timeout=210)
            print("复核调用返回码", response.returncode, "请在本机检查 review.log")
    if options.publish and not (job/"uploaded").exists():
        publish(summary)
        (job/"uploaded").touch()
        print("GitHub 已接收自动化状态")
    return code


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", action="store_true", help="Install dependencies in a temporary venv")
    parser.add_argument("--review", action="store_true", help="Ask the local xiejiang agent to review statuses")
    parser.add_argument("--publish", action="store_true", help="Publish statuses to the public test branch via gh")
    args = parser.parse_args()
    for enabled, tool in [(args.review, "openclaw"), (args.publish, "gh")]:
        if enabled and not shutil.which(tool):
            parser.error("Missing "+tool)
    raise SystemExit(once(Path.home()/".nutrition-qa", args))
