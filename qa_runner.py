"""Local release gate. Never silently count blocked modules as passes."""
import argparse
import tempfile
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
BLOCKABLE={"test_agent_inbox","test_agent_ledger","test_leave","test_trends","test_ui_v3","test_whole_app"}


def run(name,*args):
    env={k:v for k,v in os.environ.items() if k in {"HOME","PATH","LANG","TMPDIR","VIRTUAL_ENV","PYTHONUTF8","LC_ALL","SYSTEMROOT"}}
    env.update(STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    proc=subprocess.run([sys.executable,*args],cwd=ROOT,env=env,stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,text=True,timeout=200)
    log=proc.stdout
    total=re.search(r"Ran (\d+) tests?",log)
    status="passed" if proc.returncode==0 else "failed"
    if name=="smoke" and ("Regional MCP smoke OK" not in log or "MCP demo OK" not in log):
        status="failed"
    if name in BLOCKABLE and proc.returncode and "ModuleNotFoundError:" in log:
        status="blocked"
    if status!="passed":
        print(name,log[-1200:],file=sys.stderr)
    return dict(check=name,status=status,tests=int(total[1]) if total and status=="passed" else None)


def save_report(path, payload):
    """Publish only complete JSON. Never replace an earlier run or a symlink."""
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / "report.json"
        temp.write_text(payload, encoding="utf-8")
        os.link(temp, path)


def main(argv=None):
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, help="Write a new JSON file, separate from diagnostic logs")
    report = parser.parse_args(argv).report
    if report and (not report.parent.is_dir() or os.path.lexists(report)):
        parser.error("Choose an unused report filename in an existing directory")
    tests = sorted(p.stem for p in ROOT.glob("test_*.py") if p.stem not in BLOCKABLE)
    checks = [("smoke", "smoke_agent.py"), ("core", "-m", "unittest", *tests)]
    checks.extend((module, "-m", "unittest", module) for module in sorted(BLOCKABLE))
    results = []
    for i, (name, *args) in enumerate(checks, 1):
        print(f"[{i}/{len(checks)}] {name}", file=sys.stderr, flush=True)
        try:
            result = run(name, *args)
        except subprocess.TimeoutExpired:
            print(f"{name} timed out", file=sys.stderr)
            result = dict(check=name, status="failed", tests=None)
        results.append(result)
    payload = json.dumps(results, indent=2) + "\n"
    if report:
        save_report(report, payload)
    sys.stdout.write(payload)
    return (1 if any(r["status"] == "failed" for r in results)
            else 2 if any(r["status"] == "blocked" for r in results) else 0)


if __name__ == "__main__":
    raise SystemExit(main())
