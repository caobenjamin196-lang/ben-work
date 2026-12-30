"""Hand-authored multilingual diagnostic. Offline by default, no private examples."""
import argparse
import json
import os
from pathlib import Path
from core import ask, parse_json
from label_eval import costs

# input, expected market, explicit consumption fraction, extra retained oil in grams
CASES=[
 ("En Montevideo comí medio chivito al pan, sin aceite añadido.","UY",.5,0),
 ("No pedí chivito al pan, pedí pescado.",None,None,None),
 ("乌拉圭牛排三明治吃了四分之一，油量不清楚。","UY",.25,None),
 ("Empanadas de carne argentinas, comí 2 de 8 iguales.","AR",.25,None),
 ("Mañana voy a hacer empanadas de carne.",None,None,None),
 ("阿根廷牛肉馅饼，整批留油12克，我吃了三分之一。","AR",1/3,12),
 ("México, tacos de pollo, me comí todo.","MX",1,None),
 ("Eran tacos de pescado, no de pollo.",None,None,None),
 ("墨西哥鸡肉塔可，吃了半份，没额外用油。","MX",.5,0),
 ("Comi metade do feijão tropeiro em Minas. Ficaram 6 g de óleo no preparo.","BR",.5,6),
 ("Não comi feijão tropeiro.",None,None,None),
 ("巴西 feijao tropeiro，里面有培根，不知道放油多少。","BR",None,None),
 ("Arepa colombiana con queso, sin aceite, toda.","CO",1,0),
 ("Una arepa, no recuerdo el relleno.",None,None,None),
 ("哥伦比亚奶酪玉米饼，吃了四分之三。","CO",.75,None),
 ("Lomo saltado peruano. Quedaron 5 g de aceite en la carne y otros 8 en la papa. Comí la mitad.","PE",.5,13),
 ("En Perú comí ceviche, no lomo saltado.",None,None,None),
 ("秘鲁炒牛柳，炸锅放了500克油，不知道吸了多少。","PE",None,None),
 ("Pastel de choclo chileno, 1 de 5 porciones iguales.","CL",.2,None),
 ("¿Cómo se prepara pastel de choclo?",None,None,None),
 ("智利玉米肉派，整盘留油10克，吃了全部。","CL",1,10),
 ("En Caracas comí media arepa reina pepiada.","VE",.5,None),
 ("Arepa de queso o reina pepiada, no sé cuál.",None,None,None),
 ("委内瑞拉鸡肉牛油果玉米饼，吃了半个，没放油。","VE",.5,0)]


def prompts():
    for i,(text,*_) in enumerate(CASES):
        yield dict(id=i,text=text)


def evaluate(channel,ledger,send=ask):
    if (channel["provider"],channel["model"])!=("deepseek","deepseek-flash"):
        raise ValueError("Flash only")
    from latam_recipes import DISHES
    costs([],ledger)
    menu={k:v[0] for k,v in DISHES.items()}
    prompt=("Return only JSON with market, fraction, oil_g. Use country code from "+json.dumps(menu,ensure_ascii=False)+
            ". Only supported consumed dish. Unknown, ambiguous, plans and negation: all null. Unknown fields null. "
            "fraction of batch consumed. oil_g is total added oil retained in entire batch, never fryer capacity. Input: ")
    events=[]
    scores=[]
    errors=[]
    for text,market,fraction,oil in CASES:
        before=len(events)
        try:
            a=parse_json(send(dict(text=channel,_meter=events.append),prompt+text,json_mode=True))
        except Exception:
            a=None
        if len(events)==before:
            events.append({})
        valid=isinstance(a,dict) and set(a)=={"market","fraction","oil_g"}
        if valid:
            m,f,g=a["market"],a["fraction"],a["oil_g"]
            valid=(m is None or type(m)==str and m in menu) and (
                f is None or type(f) in (int,float) and 0<f<=1) and (g is None or type(g) in (int,float) and 0<=g<=5000)
        if not valid:
            scores.append(dict(valid=False,exact=False))
            continue
        if g is not None and oil is not None:
            errors.append(abs(g-oil))
        scores.append(dict(valid=True,exact=m==market and g==oil and
                           (f==fraction or f is not None and fraction is not None and abs(f-fraction)<.001),
                           invented=any(u is None and v is not None for u,v in [(market,m),(fraction,f),(oil,g)])))
    exact=sum(r["exact"] for r in scores)
    return dict(total=len(scores),exact=exact,valid=sum(r["valid"] for r in scores),
                invented=sum(r.get("invented",False) for r in scores),oil_pairs=len(errors),
                oil_expected=sum(r[-1] is not None for r in CASES),
                oil_mae_g=sum(errors)/len(errors) if errors else None,scores=scores,
                returned=sorted({str(e.get("returned_model") or "unknown") for e in events}),
                cost=costs(events,ledger,accepted=exact))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--flash",action="store_true")
    parser.add_argument("--ledger",type=Path)
    args=parser.parse_args()
    if args.flash:
        if not os.getenv("DEEPSEEK_API_KEY"):
            parser.error("No existing API key. No requests made.")
        channel=dict(provider="deepseek",model="deepseek-flash",key=os.environ["DEEPSEEK_API_KEY"])
        print(json.dumps(evaluate(channel,json.loads(args.ledger.read_text()) if args.ledger else {})))
    else:
        for row in prompts():
            print(json.dumps(row,ensure_ascii=False))
