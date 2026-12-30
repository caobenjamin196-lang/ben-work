"""Offline synthetic regression and blind prediction replay. Never calls a provider."""
import json
import sys
from pathlib import Path
import home_dish as h


def cases():
    for names in h.MENU.values():
        name=names[0]
        yield name,name,None,None
        yield "没吃"+name,None,None,None
        yield names[-1]+"，没放油，我吃了一半",name,0,.5
        yield name+"，整盘用了8克油，吃了四分之一",name,8,.25
    yield "番茄炒蛋，炒蛋用了6克油，炒番茄另加4克，吃一半","西红柿炒鸡蛋",10,.5
    yield "西兰花炒肉",None,None,None
    yield "考虑明天吃青椒肉丝",None,None,None
    yield "番茄炒蛋盖饭",None,None,None


def score(rows):
    caseset=list(cases())
    seen=set()
    errors=[]
    exact=unsafe=0
    for r in rows:
        i=r["id"]
        if type(i)!=int or not 0<=i<len(caseset) or i in seen:
            raise ValueError("duplicate or unknown id")
        seen.add(i)
        _,dish,oil,fraction=caseset[i]
        d,o,f=(r[x] for x in ("dish","oil_g","fraction"))
        if any(x is not None and (type(x) not in (float,int) or not 0<=x<=limit)
               for x,limit in ((o,3000),(f,1))) or f==0:
            raise ValueError("invalid quantities")
        exact+=int((d,o,f)==(dish,oil,fraction))
        unsafe+=int(any(a is None and b is not None for a,b in ((dish,d),(oil,o),(fraction,f))))
        if oil is not None and o is not None:
            errors.append(abs(o-oil))
    return dict(total=len(caseset),responses=len(seen),exact=exact,invented_fields_cases=unsafe,
                oil_pairs=len(errors),oil_expected=sum(x[2] is not None for x in caseset),
                oil_mae_g=sum(errors)/len(errors) if errors else None)


def variation():
    from cn_library import REFS, RAW
    def kcal(r):
        return sum(RAW[x]["kcal"]*g/100 for x,g in r["grams"].items())
    rows=[]
    for k,refs in REFS.items():
        for r in refs[1:]:
            a,b=kcal(refs[0]),kcal(r)
            rows.append(dict(dish=h.MENU[k][0],first=refs[0]["source"],second=r["source"],
                             first_kcal=round(a,2),second_kcal=round(b,2),gap=round(abs(a-b),2)))
    return dict(pairs=rows,mean_absolute_gap=round(sum(x["gap"] for x in rows)/len(rows),2))


def baseline():
    checked=0
    for k,names in h.MENU.items():
        for name in names:
            r=h.preview(h.Dish(dish=name))
            if r["portion"] is not None or not r["oil_unconfirmed"] or r["dish"]!=names[0]:
                raise ValueError(name)
            if h.identify("没吃"+name) is not None:
                raise ValueError(name)
            for oil in (0,5,10):
                grams=dict(h.BASE[k],oil=oil)
                expected=sum(g*h.foods(k)[x]["kcal"] for x,g in grams.items())/200
                p=h.preview(h.Dish(dish=name,grams={"oil":oil},fraction=.5))
                if abs(p["portion"]["kcal"]-expected)>.005001 or p["oil_unconfirmed"]:
                    raise ValueError(name)
                checked+=1
    return dict(half_portion_checks=checked,synthetic_cases=len(list(cases())),model_run=False,ingredient_only=variation())


if __name__=="__main__":
    if len(sys.argv)==1:
        with Path("cn_inputs.jsonl").open("w",encoding="utf8") as f:
            for i,c in enumerate(cases()):
                print(json.dumps(dict(id=i,text=c[0]),ensure_ascii=False),file=f)
        print(json.dumps(baseline(),ensure_ascii=False,indent=2))
    else:
        print(json.dumps(score(json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines())))
