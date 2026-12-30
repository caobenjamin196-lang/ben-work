"""2026-12-29 public manufacturer snapshots for evaluation only.
Nullable values are unverified, not zero. Not a blind set or a SKU lookup.
"""
from decimal import Decimal as D
from math import isfinite

COKE = "https://www.coca-cola.com/{}/es/brands/coca-cola"
# market, exact description, unit, basis, energy unit, energy, P,C,F, test amount, source
ROWS = (
 ("CN","麦当劳 巨无霸","serving",1,"kJ",2146,27,42,26,1,
  "https://www.mcdonalds.com.cn/product/Big-Mac%26wd%3D%26eqid%3D9b7e633500010c3b0000000264619d12"),
 ("MX","McDonald's Big Mac","serving",1,"kcal",541,None,None,None,1,
  "https://www.mcdonalds.com.mx/menu/hamburguesas/big-mac"),
 ("BR","Itambé Leite UHT Integral 1 L","ml",200,"kcal",118,6.6,9.3,6,300,
  "https://www.itambe.com.br/portal/produto/leite-uht-integral-1l"),
 ("AR","Coca-Cola Sabor Original","ml",200,"kcal",60,None,15,None,300,COKE.format("ar")+"/original"),
 ("UY","Coca-Cola Sabor Original","ml",200,"kcal",84,None,22,None,300,COKE.format("uy")),
 ("CO","Coca-Cola Original 350 mL retornable","ml",100,"kcal",44,0,11,0,350,COKE.format("co")),
 ("CL","Coca-Cola Sabor Original","ml",200,"kcal",88,0,None,0,300,COKE.format("cl")),
 ("PE","Coca-Cola Sabor Original Menos Azúcar","ml",240,"kcal",60,0,15.6,0,300,COKE.format("pe")),
 ("PE","Coca-Cola Original botella de vidrio 300 ml","ml",300,"kcal",133,0,33,0,300,COKE.format("pe")),
)

def portion(row, amount, unit):
    if unit != row[2] or type(amount) not in (int,float) or not 0 < amount <= (20 if unit=="serving" else 3000):
        raise ValueError("Check quantity and label unit")
    values = [None if v is None else D(str(v))*D(str(amount))/D(row[3]) for v in row[5:9]]
    if row[4]=="kJ":
        values[0] /= D("4.184")
    elif row[4]!="kcal":
        raise ValueError("Energy unit")
    return tuple(None if v is None else float(v) for v in values)

def cases():
    for i,row in enumerate(ROWS,1):
        yield (f"M{i:02}",f"{row[0]} · {row[1]}",row[9],*portion(row,row[9],row[2]),row[-1],row[2])

def audit():
    # Compare full references with the app's independent portion arithmetic.
    from label_eval import Label
    for row in ROWS:
        goal=portion(row,row[9],row[2])
        diff=None
        if None not in goal:
            vals=portion(row,row[3],row[2])
            actual=Label(row[1],"",row[-1],row[2],row[3],vals,row[9]).portion(row[9])
            diff=max(abs(actual[k]-v) for k,v in zip(("calories","protein","carbs","fat"),goal))
            if not isfinite(diff) or diff>0.050001:
                raise ValueError(row[1])
        yield dict(market=row[0],name=row[1],target=goal,max_rounding_delta=diff,source=row[-1])

if __name__=="__main__":
    import json
    print(json.dumps(list(audit()),ensure_ascii=False,indent=2))
