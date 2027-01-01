"""Public synthetic regression cases. Not an independent holdout."""
from datetime import date, timedelta
from review_eval import predict, score

TODAY = date(2027,1,4)


def day(i):
    return str(TODAY-timedelta(days=i))


def row(i,k="lunch",**kw):
    return dict(id=f"{i}-{k}",date=day(i),kind=k,calories=400,**kw)


def fixtures():
    cases, truth = {}, {}
    def add(name, rows, expected=None, **options):
        args = dict(rows=rows,checks={},weights={},today=str(TODAY))
        args.update(options)
        cases[name] = args
        truth[name] = dict(acceptable=[expected] if expected else [])
    full = [row(i,k) for i in range(1,29) for k in ("breakfast","lunch","dinner")]
    add("no-data",[])
    add("regular",full)
    add("skipped",[],checks={day(1):dict(skipped=["lunch"])})
    add("conflict",full,"conflict",checks={day(1):dict(skipped=["lunch"])})
    for field in ("oil","sauce","drink"):
        rows = [row(i,**{field+"_status":"pending"}) for i in (1,2)]
        add(field,rows,field)
        add(field+"-dismiss",rows,dismissed=[field])
        add(field+"-one",rows[:1])
        add(field+"-resolved",[rows[0],dict(rows[1],**{field+"_status":"included"})])
    add("priority",[row(i,oil_status="pending",drink_status="pending") for i in (1,2)],"oil")
    a = dict(id="a",date=day(1),kind="exercise",burned=200,session_key="x")
    b = dict(a,id="b")
    add("exercise",[a,b],"exercise")
    add("retry",[a,a])
    add("other-session",[a,dict(b,session_key="y")])
    add("segmented",[dict(r,segment_key=k) for k,r in enumerate((a,b),1)])
    portions=[row(i,estimate_g=100,measured_g=115,unit="g",weighed_confirmed=True,
                  vessel_key="same",product_key="cooked") for i in (1,2,3)]
    add("portion",portions,"portion")
    for name,change in [("changed",dict(vessel_key="new")),("volume",dict(unit="ml")),
                        ("small",dict(measured_g=114)),("withdrawn",dict(removed=True))]:
        add(name,portions[:2]+[dict(portions[2],**change)])
    weekends=[r for r in full if date.fromisoformat(r["date"]).weekday()>=5]
    weekdays=[r for r in full if r not in weekends]
    def take(rows,n):
        return sorted(rows,key=lambda r:r["kind"])[:n]
    add("weekend-edge",take(weekdays,40)+take(weekends,10),"weekend")
    add("weekend-below",take(weekdays,40)+take(weekends,11))
    add("weekend-absent",weekdays)
    for name,kg,expected in [("above",81,"trend"),("edge",80.8,"trend"),
                             ("lower",79.2,"trend"),("below",80.79,None),("steady",80,None)]:
        add(name,full,expected,weights={day(i):kg for i in range(1,8)},
            forecast=dict(issued=day(8),end=day(1),median_kg=80))
    return cases,truth


if __name__=="__main__":
    cases,truth=fixtures()
    print(score(truth,predict(cases)))
