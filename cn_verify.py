"""Recheck source transcriptions from whitespace-tolerant PDF text exports."""
import re
import sys
from pathlib import Path
from cn_library import REFS


def verify(texts):
    texts={k:re.sub(r"\s+","",v) for k,v in texts.items()}
    count=0
    for dish,refs in REFS.items():
        for r in refs:
            if r["source"]=="APP":
                continue
            expected=sorted(f'{r["labels"][x]}{g}g' for x,g in r["grams"].items())
            candidates=re.findall(re.escape(r["locator"])+r"（([^）]+)）",texts[r["source"]])
            if not any(sorted(c.split("，"))==expected for c in candidates):
                raise ValueError((dish,r["source"],expected))
            count+=1
    return count


if __name__=="__main__":
    print(verify({k:Path(sys.argv[i]).read_text(encoding="utf8") for i,k in enumerate("AB",1)}))
