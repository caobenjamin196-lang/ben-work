"""Local release gate. Never silently count blocked modules as passes."""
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


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    tests=sorted(p.stem for p in ROOT.glob("test_*.py") if p.stem not in BLOCKABLE)
    results=[run("smoke","smoke_agent.py"),run("core","-m","unittest",*tests)]
    for module in sorted(BLOCKABLE):
        results.append(run(module,"-m","unittest",module))
    print(json.dumps(results,indent=2))
    raise SystemExit(1 if any(r["status"]=="failed" for r in results)
                     else 2 if any(r["status"]=="blocked" for r in results) else 0)
