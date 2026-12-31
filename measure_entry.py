"""Synthetic AppTest timings after the form is ready. No real login, model, DB or human input."""
import json,time,statistics
import test_whole_app as a, portion_memory as pm
modes=['manual','grams','pieces']

def measure():
    if not __debug__:
        raise RuntimeError("run with assertions enabled")
    samples=[]
    for i in range(6):
        for mode in modes[i%3:]+modes[:i%3]:
            case=a.Whole()
            case.setUp()
            try:
                for at,root,day,say,lang in case.sessions():
                    product=dict(name="Test cookies",unit="g",base=100,values=[400,6,60,15],barcode="")
                    root.collection("personal_foods").document("cookie").set(product)
                    target=pm.token("personal","cookie",product["name"],"g",100,product["values"])
                    state=pm.transition({},None,"enable")
                    pref=dict(type="product",name=say("饼干","galletas"),amount=25.,unit="g",product=target)
                    doc=root.collection("portion_preferences").document("current")
                    doc.set(pm.transition(state,state["revision"],"save",pref))
                    at.session_state["nav_next"]="rec"
                    at.session_state["rec_kind"]="snacks"
                    at.session_state["rec_mode"]="manual" if mode=="manual" else "again"
                    case.ok(at.run())
                    entries=root.collection("entries")
                    assert not list(entries.stream())
                    expected=dict(food="Test cookies 72 g",calories=288.,protein=4.3,carbs=43.2,fat=10.8)
                    t=time.perf_counter()
                    if mode=='manual':
                        next(w for w in at.text_input if (w.key or "").startswith("manual_")).set_value(expected["food"])
                        for k in ('calories','protein','carbs','fat'):
                            next(w for w in at.number_input if (w.key or "").endswith(k)).set_value(expected[k])
                        case.click(at,say("确认记下","Guardar"))
                    else:
                        query=next(w for w in at.text_input if (w.key or "").startswith("usual_"))
                        q=say("今天吃了72克饼干","Hoy comí 72 g de galletas") if mode=="grams" else say("今天吃了九块饼干","Hoy comí 9 unidades de galletas")
                        case.ok(query.set_value(q).run())
                        if mode=="pieces":
                            grams=next(w for w in at.number_input if (w.key or "").endswith("each"))
                            case.ok(grams.set_value(8.).run())
                        case.click(at,say("确认记下本次用量","Confirmar esta cantidad"))
                    elapsed=(time.perf_counter()-t)*1000
                    item,=entries.stream()
                    row=item.to_dict()
                    assert all(row[k]==v for k,v in expected.items()),row
                    assert row["kind"]=="snacks" and row["date"]==day
                    assert next(iter(doc.get().to_dict()["items"].values()))==pref
                    samples.append(dict(i=i,mode=mode,lang=lang,ms=round(elapsed,3)))
            finally:
                case.doCleanups()
    return samples


if __name__=="__main__":
    samples=measure()
    for mode in modes:
        for lang in ("zh","es",None):
            ms=[s["ms"] for s in samples if s["mode"]==mode and (lang is None or lang==s["lang"])]
            print(json.dumps(dict(mode=mode,lang=lang,n=len(ms),median_ms=statistics.median(ms))))
