"""Validate a chronological stage ledger. Only ADVANCE exits zero."""
import argparse
import json
import re
from pathlib import Path


def evaluate(rows, stage=None, revision=None):
    seen = set()
    current = None
    action = "BLOCKED"
    count = 0
    for row in rows:
        required = {"stage","revision","round","reviewer","verdict","evidence","next_stage"}
        if not isinstance(row,dict) or row.keys()!=required:
            raise ValueError("invalid receipt schema")
        if not all(isinstance(row[k],str) and row[k].strip()==row[k] and row[k] for k in required-{"round"}):
            raise ValueError("invalid receipt text")
        if row["stage"] != current:
            if current is not None and (action!="ADVANCE" or row["stage"]!=following):
                raise ValueError("previous stage not cleared or wrong successor")
            if row["stage"] in seen:
                raise ValueError("reopened stage")
            current,following,count = row["stage"],row["next_stage"],0
            seen.add(current)
        elif action!="FIX":
            raise ValueError("terminal stage")
        if following!=row["next_stage"] or following in seen:
            raise ValueError("invalid successor")
        count += 1
        if type(row["round"]) is not int or count!=row["round"] or count>3:
            raise ValueError("incorrect round")
        if row["reviewer"]!="nutrition_reviewer" or not re.fullmatch("[0-9a-f]{40}",row["revision"]):
            raise ValueError("reviewer or revision mismatch")
        if count>1 and row["revision"] in attempts:
            raise ValueError("missing new candidate")
        if count==1:
            attempts=set()
        attempts.add(row["revision"])
        action={"PASS":"ADVANCE","FAIL":"STOP" if count==3 else "FIX"}.get(row["verdict"])
        if not action:
            raise ValueError("only completed reviews enter ledger")
    if not current or current!=stage or row["revision"]!=revision:
        return "BLOCKED"
    return action


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage")
    parser.add_argument("--revision")
    args=parser.parse_args()
    try:
        lines=Path(__file__).with_name("review_history.jsonl").read_text(encoding="utf8").splitlines()
        rows=[json.loads(s) for s in lines]
        if args.stage is None and args.revision is None and rows:
            last=rows[-1]
            if isinstance(last,dict):
                print("STATUS ONLY",last.get("stage"),last.get("round"),last.get("verdict"))
        action=evaluate(rows,args.stage,args.revision)
    except (OSError,ValueError):
        action="BLOCKED"
    print(action)
    raise SystemExit(0 if action=="ADVANCE" else 1)
