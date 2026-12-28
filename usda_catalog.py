"""USDA FoodData Central SR Legacy, April 2018. Public domain (CC0).
Rebuild: python usda_catalog.py /path/to/FoodData_Central_sr_legacy_food_csv_2018-04.zip
"""
import csv
import gzip
import io
import json
import math
import re
import sys
import unicodedata
import zipfile
from collections import Counter
from functools import lru_cache
from pathlib import Path

SOURCE = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"
FILE = Path(__file__).with_name("sr_legacy.json.gz")
KEYS = ("1008","1003","1005","1004")


def build(path):
    counts = Counter()
    with zipfile.ZipFile(path) as z:
        def rows(table):
            member, = [p for p in z.namelist() if p.split("/")[-1] == table+".csv"]
            with z.open(member) as raw:
                yield from csv.DictReader(io.TextIOWrapper(raw,encoding="utf-8-sig"))
        units = {r["id"]:r["unit_name"] for r in rows("nutrient")}
        if [units[k] for k in KEYS] != ["KCAL","G","G","G"]:
            raise ValueError("Unexpected units")
        ndb = {r["fdc_id"]:str(int(r["NDB_number"])) for r in rows("sr_legacy_food")}
        foods, conflicts = {}, set()
        for r in rows("food"):
            if r["data_type"] != "sr_legacy_food":
                raise ValueError("Not SR Legacy")
            i = r["fdc_id"]
            if i in foods and foods[i][0] != r["description"]:
                conflicts.add(i)
            foods[i] = (r["description"],{})
        for r in rows("food_nutrient"):
            i,k = r["fdc_id"],r["nutrient_id"]
            if k not in KEYS:
                continue
            data = foods[i][1]
            v = float(r["amount"] or "nan")
            if k in data and data[k] != v:
                conflicts.add(i)
            data[k] = v
        result = []
        counts["distinct"] = len(foods)
        for i,(name,data) in sorted(foods.items()):
            if i in conflicts or not name.strip() or not i.isdigit():
                counts["conflict"] += 1
            elif not all(k in data and math.isfinite(data[k]) for k in KEYS):
                counts["missing"] += 1
            else:
                kcal,p,c,f = [data[k] for k in KEYS]
                if not (0 <= kcal <= 930 and min(p,c,f)>=0 and max(p,c,f)<=100 and p+c+f<=102):
                    counts["range"] += 1
                    continue
                result.append([i,ndb[i],name,kcal,p,c,f])
        counts["accepted"] = len(result)
        if len(result)<7000:
            raise ValueError("Incomplete release")
        payload = json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)
        temp = FILE.with_suffix(".tmp")
        temp.write_bytes(gzip.compress(payload.encode(),mtime=0))
        temp.replace(FILE)
        print(dict(counts))


def norm(s):
    s = unicodedata.normalize("NFKD",s.casefold())
    return " ".join(re.findall(r"\w+", "".join(x for x in s if not unicodedata.combining(x))))


TERMS = {}
for line in """beef 牛肉 carne_de_res carne_vacuna vacuno
avocados_raw aguacate palta abacate
sweet_corn elote choclo milho_verde mazorca
beans_black_cooked feijao_preto_cozido porotos_negros_cocidos frijoles_negros_cocidos frijol_negro_cocido
beans_pinto_cooked frijoles_pintos_cocidos
cassava_raw yuca_cruda mandioca_crua aipim_cru
plantains_green_raw platano_verde
quinoa_cooked quinua_cocida quinoa_cocida quinoa_cozida
sweet_potato camote batata_doce
pumpkin_cooked zapallo_cocido abobora_cozida
peanuts mani cacahuate amendoim
tortillas_corn tortilla_de_maiz tortillas_de_maiz
rice_white_cooked arroz_cozido arroz_branco_cozido
egg_whole_hard_boiled ovo_cozido ovos_cozidos
chicken_breast peito_de_frango
chicken_breast_cooked peito_de_frango_cozido
chicken frango
beef carne_bovina carne_de_boi
beef_cooked carne_bovina_cozida
milk_whole leite_integral
milk leite
cheese queijo
coffee_brewed cafe_preto cafe_coado
bread pao
oats aveia
oranges laranja
pork 猪肉 cerdo carne_de_porco
chicken 鸡肉 pollo
chicken_breast 鸡胸肉 鸡胸 pechuga_de_pollo
cheesecake 芝士蛋糕 奶酪蛋糕
coffee 咖啡 cafe
coffee_brewed 黑咖啡 cafe_negro cafe_solo
egg_whole_hard_boiled 煮鸡蛋 水煮蛋 白煮蛋 水煮鸡蛋 huevos_duros huevo_hervido huevos_hervidos
sweet_potato_baked boniato_al_horno batata_al_horno 烤地瓜 烤红薯
rice_white_cooked 白米饭 熟白米饭 arroz_blanco_cocido arroz_blanco
beef_cooked carne_vacuna_cocida carne_de_res_cocida
cheesecake torta_de_queso tarta_de_queso 蛋糕芝士
chicken_breast_cooked 熟鸡胸肉 pechuga_de_pollo_cocida
pork_loin_raw 生猪里脊 lomo_de_cerdo_crudo
ham 火腿 jamon
breast pechuga
fish 鱼 pescado
salmon 三文鱼 salmon
tuna 金枪鱼 atun
egg 鸡蛋 huevo huevos
milk 牛奶 leche
cheese 奶酪 芝士 queso
yogurt 酸奶 yogur
rice 大米 米饭 arroz
potato 土豆 papa patata
sweet_potato 红薯 地瓜 boniato batata
carrots 胡萝卜 zanahoria
apples 苹果 manzana
oranges 橙子 naranja
bananas 香蕉 banana
oats 燕麦 avena
bread 面包 pan
water_tap agua agua_potable 饮用水 自来水
salt_table sal sal_de_mesa sal_fina 食盐 食用盐
raw 生 crudo cruda
cooked 熟 cocido cocida
roasted 烤 asado asada""".splitlines():
    english,*aliases=line.split()
    for alias in aliases:
        TERMS[alias.replace("_"," ")]=english.replace("_"," ")


@lru_cache(maxsize=1)
def index():
    with gzip.open(FILE,"rt",encoding="utf8") as f:
        rows=json.load(f)
    aliases={}
    source=FILE.parent/"data"/"foods.json"
    for item in json.loads(source.read_text(encoding="utf8"))["foods"]:
        if str(item.get("ndb","")).isdigit():
            aliases.setdefault(str(int(item["ndb"])),[]).extend(
                [item["zh"],item["es"],*item.get("alias_zh",[]),*item.get("alias_es",[])])
    return {i:(name,values,norm(name),{norm(s) for s in aliases.get(ndb,[])})
            for i,ndb,name,*values in rows}


def search(text,limit=15):
    q=norm(text)
    if len(q)<2:
        return []
    if q not in TERMS and q[:1] in ("生","熟","烤") and q[1:] in TERMS:
        q=q[0]+" "+q[1:]
    phrase=q.replace("carne de cerdo","cerdo").replace("en hojuelas","").strip()
    if phrase.endswith(" al horno"):
        base=phrase[:-9].strip()
        phrase=base+" "+("baked" if base in ("boniato","batata","papa") else "roasted")
    translated=TERMS.get(q) or TERMS.get(phrase)
    if not translated:
        tokens=phrase.split()
        parts=[]
        while tokens:
            for n in range(min(4,len(tokens)),0,-1):
                term=" ".join(tokens[:n])
                if term in TERMS or n==1:
                    parts.append(TERMS.get(term,term))
                    del tokens[:n]
                    break
        translated=" ".join(parts)
    words=set(translated.split())
    hits=[]
    for i,(name,_,english,aliases) in index().items():
        if q in aliases or q==english:
            rank=0
        elif any(a.startswith(q+" ") for a in aliases):
            rank=1
        elif words.issubset(english.split()):
            rank=2 if english.startswith(translated+" ") else 3
            for meat in ("beef","chicken","pork"):
                if meat in words and (not english.startswith(meat+" ") or "separable fat" in english or "fat only" in english):
                    rank+=5
            if {"frozen","cured","processed","sausage","babyfood","fast","breaded","ground","variety","organs","liver"}.intersection(english.split()) - words:
                rank+=3
            if "roll" in english and "roll" not in words:
                rank+=3
            if "steak" in english and "beef" in words:
                rank-=1
            if "without salt" in english:
                rank-=1
            if "leaves" in english and "leaves" not in words:
                rank+=4
        elif len(q)>=(5 if q.isascii() else 2) and any(a.startswith(q) for a in aliases):
            # Part of a word: "agua" is not "aguacate" and "sal" is not "salmon". Chinese names are short, two characters are enough.
            rank=4
        else:
            continue
        hits.append((rank,len(name),name,i))
    return [dict(name=name,query="FDC:"+i,unit="g",source="USDA SR Legacy")
            for _,_,name,i in sorted(hits)[:limit]]


def product(code):
    row=index().get(code)
    if row is None:
        return None
    return dict(name=row[0],values=row[1],unit="g",base=100,
                url="https://fdc.nal.usda.gov/food-details/"+code+"/nutrients")


if __name__=="__main__":
    build(sys.argv[1])
