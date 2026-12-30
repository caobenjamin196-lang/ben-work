"""Chinese reference portions. Never allocate daily oil across dishes."""
import csv
import sqlite3
from pathlib import Path
import nutrition as n
from usda_catalog import product

SOURCES={
 "A":("成人高血压食养指南（2023年版）","https://www.nhc.gov.cn/cms-search/downFiles/63f752a17cfd4b4781f744477561866f.pdf"),
 "B":("成人骨质疏松症食养指南（2026年版）","https://wjw.shanxi.gov.cn/tzgg/sjzcwj/202605/P020260507678794512347.pdf"),
 "APP":("App 配方，未核实","")}
# Oil grams here are editable examples, never extracted from the sources.
PROCESS={
 "egg":(10,"炒蛋盛出","炒蔬菜","回锅合炒"),
 "meat":(5,"处理肉和蔬菜","炒肉","加入蔬菜炒熟"),
 "rice":(5,"煮饭","炒蛋","加饭和蔬菜翻炒"),
 "braise":(5,"炒肉末","加主料焖煮"),
 "seafood":(5,"处理虾仁","加蔬菜炒熟"),
 "veg":(5,"切配","翻炒至熟"),
 "steam":(0,"备料","蒸熟","核对淋油"),
 "cold":(0,"切配","核对调味油和酱汁"),
 "soup":(0,"备料","加水煮熟","核对炝锅油和香油")}
RAW=dict(n.FOODS)
for line in """pork_lean 168249 猪里脊瘦肉 lomo_de_cerdo
beef_lean 173121 瘦牛肉 carne_magra
chicken_breast 171077 鸡胸肉 pechuga
spinach 168462 菠菜 espinaca
loofah 168414 丝瓜 lufa
bok_choy 170390 小白菜 pak_choi
broccoli 170379 西兰花 brócoli
eggplant 169228 茄子 berenjena
potato 170026 土豆 papa
shrimp 175179 虾仁 camarón
bitter_melon 168393 苦瓜 melón_amargo
cauliflower 169986 菜花 coliflor
lotus_root 169250 莲藕 raíz_de_loto
oyster_mushroom 168580 平菇 gírgola
water_spinach 169301 空心菜 espinaca_de_agua
okra 169260 秋葵 quimbombó
kailan 169404 芥蓝 brócoli_chino
green_beans 169961 四季豆 chauchas
rice_raw 168877 大米 arroz_crudo""".splitlines():
    key,fdc,zh,es=line.split()
    p=product(fdc)
    if "raw" not in p["name"]:
        raise ValueError(key)
    RAW[key]=dict(zip(("kcal","protein","carbs","fat"),p["values"]),
                  zh=zh,es=es.replace("_"," "),fdc=fdc,usda=p["name"])

MENU,ES,METHOD,REFS={},{},{},{}
with Path(__file__).with_name("cn_recipes.psv").open(encoding="utf8") as f:
    for row in csv.DictReader(f,delimiter="|"):
        k,s,m=row["id"],row["source"],row["method"]
        names=(row["name"],*filter(None,row["aliases"].split(",")))
        if k in MENU and (names[0]!=MENU[k][0] or m!=METHOD[k] or ES[k]!=row["es"] or len(names)>1):
            raise ValueError(k)
        MENU.setdefault(k,names)
        ES[k],METHOD[k]=row["es"],m
        title,url=SOURCES[s]
        grams={x:int(v) for x,v in (a.split(":") for a in row["ingredients"].split())}
        labels=list(filter(None,row["source_names"].split(",")))
        ref=dict(source=s,title=title,url=url,locator=row["locator"],grams=grams,
                 labels=dict(zip(grams,labels)))
        if (m not in PROCESS or len(grams)!=len(labels) or len(grams)!=len(row["ingredients"].split())
                or bool(grams)!=(s!="APP") or ref in REFS.setdefault(k,[])
                or any(x not in RAW or x=="oil" or v<=0 for x,v in grams.items())):
            raise ValueError(k)
        REFS[k].append(ref)
if len(set(sum(MENU.values(),())))!=sum(map(len,MENU.values())):
    raise ValueError("ambiguous name")


def export(path):
    import home_dish as h
    with sqlite3.connect(path) as db:
        from cn_index import export_index
        export_index(db)
        import regional_catalog
        regional_catalog.export(db)
        from latam_recipes import DISHES, URL, FOODS, Request, preview
        db.execute("CREATE TABLE regional(market PRIMARY KEY,name,zh,tip,local_tip,source)")
        db.execute("CREATE TABLE regional_food(market,food,required,zh,local,kcal,protein,carbs,fat,url,proxy,PRIMARY KEY(market,food))")
        for country,(name,zh,_,_,tip,local) in DISHES.items():
            db.execute("INSERT INTO regional VALUES(?,?,?,?,?,?)",(country,name,zh,tip,local,URL[country]))
            result=preview(Request(market=country,dish=name))
            for x in result["required"]+result["optional"]:
                a,b,values,url,proxy=FOODS[x]
                db.execute("INSERT INTO regional_food VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           (country,x,x in result["required"],a,b,*values,url,proxy))
        db.executescript("""
        CREATE TABLE dish(id TEXT PRIMARY KEY,zh,es,method,example_steps);
        CREATE TABLE alias(name TEXT PRIMARY KEY,dish);
        CREATE TABLE source(code TEXT PRIMARY KEY,title,url);
        CREATE TABLE variant(id INTEGER PRIMARY KEY,dish,source,locator);
        CREATE TABLE ingredient(variant,original_name,food,grams,proxy,PRIMARY KEY(variant,food));
        CREATE TABLE estimate(dish,food,grams,proxy,kcal_per_100g,PRIMARY KEY(dish,food));
        """)
        db.executemany("INSERT INTO source VALUES(?,?,?)",[(s,*v) for s,v in SOURCES.items()])
        for k,names in MENU.items():
            db.execute("INSERT INTO dish VALUES(?,?,?,?,?)",(k,names[0],ES[k],METHOD[k]," → ".join(h.STEPS[k])))
            db.executemany("INSERT INTO alias VALUES(?,?)",[(a,k) for a in names])
            for r in REFS[k]:
                i=db.execute("INSERT INTO variant(dish,source,locator) VALUES(?,?,?)",
                             (k,r["source"],r["locator"])).lastrowid
                for x,g in r["grams"].items():
                    db.execute("INSERT INTO ingredient VALUES(?,?,?,?,?)",(i,r["labels"][x],x,g,RAW[x]["usda"]))
            for x,g in h.BASE[k].items():
                p=h.foods(k)[x]
                db.execute("INSERT INTO estimate VALUES(?,?,?,?,?)",(k,x,g,p["usda"],p["kcal"]))


if __name__=="__main__":
    import sys
    export(sys.argv[1])
