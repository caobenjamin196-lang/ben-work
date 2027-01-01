"""Parallel synthetic checks only. Never advances the field-validation ledger."""
import json
import sys
from pathlib import Path
from review_gate import evaluate


def offline(rows, stage, revision):
    for row in rows:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k].startswith("offline-")
            for k in ("stage", "next_stage")
        ):
            return "BLOCKED"
    return evaluate(rows, stage, revision)


if __name__ == "__main__":
    try:
        stage, revision = sys.argv[1:]
        data = Path(__file__).with_name("offline_history.jsonl").read_text(encoding="utf8")
        action = offline([json.loads(s) for s in data.splitlines()], stage, revision)
    except (OSError, ValueError):
        action = "BLOCKED"
    print(action)
    raise SystemExit(0 if action == "ADVANCE" else 1)
