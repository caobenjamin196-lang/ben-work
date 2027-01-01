"""Local prompt evaluation. Run and score are separate; never emit raw inputs."""
import argparse
import json
from datetime import date
from pathlib import Path
from diary_review import PROMPTS, review


def read(path):
    data = {}
    for line in Path(path).read_text(encoding="utf8").splitlines():
        r = json.loads(line)
        key = r.pop("id")
        if not isinstance(key,str) or not key.strip() or key in data:
            raise ValueError("invalid or duplicate case id")
        data[key] = r
    return data


def predict(cases, engine=review):
    out = {}
    for key, case in cases.items():
        if set(case)-{"rows","checks","weights","today","forecast","dismissed"}:
            raise ValueError("unexpected inputs, keep labels separate")
        args = dict(case,today=date.fromisoformat(case["today"]))
        question = engine(**args)["question"]
        out[key] = {"code":question["code"] if question else None}
    return out


def score(labels, predictions):
    if not labels or labels.keys()!=predictions.keys():
        raise ValueError("require all cases, including silent responses")
    hits = wrong = silent = false = quiet = 0
    for key, truth in labels.items():
        targets = truth["acceptable"]
        pred = predictions[key]["code"]
        if not isinstance(targets,list) or any(x not in PROMPTS for x in targets):
            raise ValueError("bad reference")
        if pred is not None and pred not in PROMPTS:
            raise ValueError("bad prediction")
        if not targets:
            if pred is None:
                quiet += 1
            else:
                false += 1
        elif pred in targets:
            hits += 1
        elif pred is None:
            silent += 1
        else:
            wrong += 1
    def ratio(x,n):
        return round(x/n,4) if n else None
    asked = hits+false+wrong
    return dict(n=len(labels),asked=asked,hits=hits,wrong_topic=wrong,
                false_prompts=false,correct_silence=quiet,missed_silent=silent,
                false_positive_rate=ratio(false,false+quiet),
                missed_or_wrong_rate=ratio(silent+wrong,hits+silent+wrong),
                relevant_per_prompt=ratio(hits,asked))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode",choices=("run","score"))
    cli.add_argument("source")
    cli.add_argument("predictions")
    args = cli.parse_args()
    if args.mode=="run":
        results = predict(read(args.source))
        with open(args.predictions,"x",encoding="utf8") as f:
            for key, result in results.items():
                print(json.dumps(dict(id=key,**result)),file=f)
    else:
        print(json.dumps(score(read(args.source),read(args.predictions)),indent=2))
