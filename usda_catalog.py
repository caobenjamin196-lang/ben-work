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


# How it is cooked, in the three languages, and words that do not change the food.
STATES = [(state,re.compile(pattern)) for state,pattern in (
    ("f",r"^(?:油炸|香煎|[炸煎])|(?:油炸|[炸煎])$|\b(?:frit[oa]s?|en freidora)\b"),
    ("o",r"^(?:炭烤|烧烤|[烤烘])|[烤烘]$|\b(?:al horno|horneado?a?s?|asad[oa]s?|assad[oa]s?|tostad[oa]s?|torrad[oa]s?|rostizad[oa]s?|a la (?:plancha|parrilla|brasa)|grillad[oa]s?|grelhad[oa]s?|na (?:chapa|brasa)|ao forno)\b"),
    ("b",r"^(?:水煮|清蒸|白灼|焯水|煮熟|红焖|清炖|[熟煮蒸炖焖])|(?:煮熟|[熟煮])$|\b(?:cocid[oa]s?|cocinad[oa]s?|hervid[oa]s?|sancochad[oa]s?|guisad[oa]s?|estofad[oa]s?|al vapor|cozid[oa]s?|no vapor|refogad[oa]s?)\b"),
    ("c",r"^(?:罐头|罐装)|罐头$|\b(?:en lata|enlatad[oa]s?|en conserva|em lata|em conserva|al natural)\b"),
    ("d",r"^[干乾]|[干乾]$|\b(?:sec[oa]s?|deshidratad[oa]s?|desidratad[oa]s?)\b"),
    ("r",r"^[生鲜]|(?:刺身|[生鲜])$|\b(?:crud[oa]s?|cru|crua|crus|cruas)\b"))]
PLAIN = re.compile(r"新鲜|有机|冷冻|速冻|散装|凉拌|无糖|原味|去皮|带皮|去骨|无骨|无盐|切[片块丝丁]|(?<=.)[片块丝丁]$|^[大小]"
                   r"|\b(?:fresc[oa]s?|madur[oa]s?|organic[oa]s?|congelad[oa]s?|pelad[oa]s?|descascad[oa]s?|grandes?|chic[oa]s?|pequen[oa]s?|median[oa]s?|(?<!carne )(?<!cerdo )(?<!res )picad[oa]s?|de (?:la )?olla"
                   r"|rallad[oa]s?|ralad[oa]s?|cortad[oa]s?|deshuesad[oa]s?|desossad[oa]s?|entier[oa]s?|granead[oa]s?|desfiad[oa]s?|deshebrad[oa]s?|desmenuzad[oa]s?|desmechad[oa]s?|caser[oa]s?|caseir[oa]s?|comun|comum|tradicional(?:es)?|magr[oa]s?|en (?:cubos|rodajas|trozos|tiras)|em (?:cubos|rodelas|tiras)|uht|larga vida|longa vida"
                   r"|(?:sin|con|sem|com) (?:sal|piel|cascara|hueso|semillas|pele|casca|osso|sementes|azucar anadida))\b")


def key(name):
    """A name without plural endings, so that "papas fritas" and "papa frita" meet."""
    return " ".join(w[:-1] if len(w)>3 and w.endswith("s") and w.isascii() else w for w in norm(name).split())


@lru_cache(maxsize=1)
def names():
    """Name to foods. A food is its entries as (state, FDC number), the usual one first."""
    table={"zh":{},"es":{},"pt":{}}
    for line in (FILE.parent/"data"/"food_names.txt").read_text(encoding="utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        entries,*cells=[c.strip() for c in line.split(" | ")]
        food=[(e[0],e[1:]) for e in entries.split()]
        for lang,cell in zip(table,cells):
            for name in cell.split(","):
                known=table[lang].setdefault(key(name),[])
                if food not in known:
                    known.append(food)
    return table


def by_name(text,market=None):
    return _resolve_names(text,market)[0]


def product_question(text):
    """Do not substitute a raw mix for a ready-to-eat product."""
    return {
        "tortilla de harina de trigo": ("confirm_tortilla_state",
            "小麦饼是待加热的生饼还是即食熟饼？请按包装标签核对。",
            "¿La tortilla está cruda para cocinar o lista para comer? Revisá la etiqueta."),
        "harina de maiz amarilla": ("confirm_corn_flour_type",
            "黄玉米粉是全粒、脱胚还是预煮的？请核对标签，全粒可搜 harina de maíz amarilla integral。",
            "¿Es integral, desgerminada o precocida? Revisá la etiqueta. Si es integral, buscá harina de maíz amarilla integral."),
    }.get(key(text))


def preparation_conflict(text, market=None):
    return bool(preparation_reason(text,market))


def preparation_reason(text,market=None):
    return _resolve_names(text,market)[1] or None


def _resolve_names(text,market=None):
    """FDC numbers for an everyday name, the asked state of cooking first. Nothing when a word is left over: a brand,
    a dish or a word we do not know must not end as a plain ingredient."""
    order=("zh","pt","es") if market=="BR" else ("zh","es","pt")
    def foods(q):
        found=[]
        for lang in order:
            found+=[f for f in names()[lang].get(key(q),[]) if f not in found]
        return found
    q=norm(text)
    tries=[(q,None)]
    kind,_,rest=q.partition(" ")
    if kind in ("pan","queso","pescado","pao","queijo","peixe"):       # "pan marraqueta" is marraqueta
        tries.append((rest,None))
    bare=" ".join(PLAIN.sub(" ",q).split())
    tries.append((bare,None))
    for state,pattern in STATES:
        for form in (q,bare):
            if pattern.search(form):
                rest=" ".join(pattern.sub(" ",form,count=1).split())
                tries+=[(rest,state),(" ".join(PLAIN.sub(" ",rest).split()),state)]
    for form,state in tries:
        found=foods(form) if form else []
        if found:
            break
    else:
        return [], False
    conflict=False
    hits=[]
    for food in found:
        have={s for s,_ in food}
        if state=="f" and "f" not in have:
            continue        # grilled chicken is no stand-in for fried chicken
        if state=="d" and "d" not in have and not any(i in index() and index()[i][1][0]>300 for _,i in food):
            continue        # nor a fresh peach for a dried one; dry beans are listed as raw
        near={"o":"ob","b":"bo","f":"f","c":"c","d":"dr","r":"rp"}.get(state,"")
        for tag, code in sorted(food,key=lambda e:near.index(e[0]) if e[0] in near else 9):
            if state in ("b","o","c") and code=="169985":  # SR Legacy has raw cassava only.
                conflict="confirm_preparation"
                continue
            # Never fill a missing cooked fish with its raw, canned, dried or fried form.
            if (state in ("b","o","r","c") and tag not in near and code in index()
                    and index()[code][2].startswith(("fish ","mollusks ","crustaceans "))):
                conflict="confirm_seafood_preparation"
                continue
            hits.append(code)
    return list(dict.fromkeys(hits)), conflict if not hits else False


SHOWN={"zh":dict(r="生",b="煮熟",o="烤/煎",f="油炸",c="罐头",d="干",p="去皮生"),
       "es":dict(r="crudo",b="cocido",o="al horno/plancha",f="frito",c="en lata",d="seco",p="pelado, crudo")}


@lru_cache(maxsize=1)
def _labels():
    labels={}
    for line in (FILE.parent/"data"/"food_names.txt").read_text(encoding="utf8").splitlines():
        if line and not line.startswith("#"):
            entries,zh,es,*_=[c.strip() for c in line.split(" | ")]
            for e in entries.split():
                labels.setdefault(e[1:],(e[0],zh.split(",")[0],es.split(",")[0]))
    return labels


def local_name(code,lang="zh"):
    """The everyday name and state of an entry, for people who do not read the English description. May be empty."""
    if code in _BEEF.values():
        pct=next(k for k,v in _BEEF.items() if v==code)
        return f"生牛肉末 · {pct}%脂肪" if lang=="zh" else f"Carne vacuna molida cruda · {pct}% grasa"
    specific={
        "171474":("带皮鸡胸 · 生","Pechuga con piel · cruda"),
        "171075":("带皮鸡胸 · 烤","Pechuga con piel · asada"),
        "171076":("带皮鸡胸 · 炖煮","Pechuga con piel · guisada"),
        "171478":("去皮鸡胸 · 炖煮","Pechuga sin piel · guisada"),
        "168249":("猪小里脊 · 生","Solomillo de cerdo · crudo"),
        "168250":("猪小里脊 · 烤","Solomillo de cerdo · asado"),
        "168313":("猪小里脊 · 上火烤","Solomillo de cerdo · a la parrilla"),
    }
    if code in specific:
        return specific[code][0 if lang=="zh" else 1]
    if code not in _labels() and code in candidate_index()[2]:
        return candidate_index()[2][code][{"zh":0,"es":1,"pt":2}.get(lang,1)]
    if code not in _labels():
        return ""
    state,zh,es=_labels()[code]
    return " · ".join(x for x in ((zh if lang=="zh" else es),SHOWN["zh" if lang=="zh" else "es"].get(state)) if x)


# Narrow exact grammar. None delegates to ordinary search, [] means the requested
# preparation is unsupported or conflicting. Never strip unknown brand words.
_CUTS = {
    "breast": ("鸡胸肉", "鸡胸", "鸡脯肉", "pechuga de pollo", "pechuga", "peito de frango"),
    "belly": ("猪五花", "猪五花肉", "五花肉", "panceta de cerdo", "barriga de porco"),
    "loin": ("猪里脊", "猪里脊肉", "猪小里脊", "solomillo de cerdo", "file mignon suino"),
    "ground": ("牛肉末", "牛肉馅", "牛绞肉", "carne picada vacuna", "carne molida de res",
               "carne bovina moida", "carne moida", "carne picada"),
}
_BEEF = {3:"173111", 5:"171790", 7:"173110", 10:"174030",
         20:"174036", 25:"174037", 30:"168652"}
_PREP = {
    "grill": r"炭烤|\b(?:a la plancha|a la parrilla|grelhad[oa]s?|na chapa)\b",
    "fried": r"油炸|炸|\bfrit[oa]s?\b",
    "raw": r"生重|生的|生|\b(?:crud[oa]s?|cru[as]?|cruas)\b",
    "wet": r"水煮|煮熟|煮|炖|\b(?:hervid[oa]s?|sancochad[oa]s?|cozid[oa]s?|cocid[oa]s?)\b",
    "roast": r"烤制|烤|\b(?:al horno|ao forno|asad[oa]s?|assad[oa]s?)\b",
    "cooked": r"熟重|熟",
    "skin": r"带皮|有皮|\b(?:con piel|com pele)\b",
    "plain": r"去皮|无皮|\b(?:sin piel|sem pele)\b",
}
_PREP = {k:re.compile(v) for k,v in _PREP.items()}


def cut_candidates(text):
    q=norm(text)
    if not any(alias in q for group in _CUTS.values() for alias in group):
        return None
    # norm removes percent signs, so require an actual percentage in the input.
    ratio=re.search(r"(?<![0-9.,])([0-9]{1,2})\s*%",unicodedata.normalize("NFKC",text))
    fat=None
    if ratio:
        fat=int(ratio[1])
        q=re.sub(r"(?:脂肪含量|脂肪|含脂)\s*"+ratio[1]+r"(?![0-9])|(?<![0-9])"+ratio[1]+
                 r"\s*(?:脂肪|de grasa\b|grasa\b|de gordura\b|gordura\b)", " ",q,count=1)
    flags=set()
    for flag,pattern in _PREP.items():
        if pattern.search(q):
            flags.add(flag)
            q=pattern.sub(" ",q)
    if not flags and not ratio:
        return None
    q=" ".join(q.split())
    cut=next((k for k,v in _CUTS.items() if q in v),None)
    if not cut:
        return [] if ratio or flags & {"skin","plain"} else None
    modes=flags-{"skin","plain"}
    if len(modes)>1 or {"plain","skin"} <= flags:
        return []
    mode=next(iter(modes),None)
    if cut!="breast" and flags & {"plain","skin"}:
        return []
    if fat is not None:
        return [_BEEF[fat]] if cut=="ground" and mode=="raw" and fat in _BEEF else []
    if cut=="ground":
        return list(_BEEF.values()) if mode=="raw" else []
    if cut=="breast":
        if mode in ("fried","grill"):
            if "skin" in flags:
                return []
            return ["171078" if mode=="fried" else "171534"]
        raw,wet,roast=("171474","171076","171075") if "skin" in flags else ("171077","171478","171477")
        return {"raw":[raw],"wet":[wet],"roast":[roast],"cooked":[wet,roast],None:[raw,wet,roast]}[mode]
    if cut=="belly":
        return ["167812"] if mode=="raw" else []
    return {"raw":["168249"],"roast":["168250"],"cooked":["168250","168313"]}.get(mode,[])


@lru_cache(maxsize=1)
def candidate_index():
    """Separate candidates from the curated everyday names."""
    path=FILE.parent/"alias_candidates.json"
    if not path.is_file():
        return {},{},{}
    records=json.loads(path.read_text(encoding="utf8"))
    exact,facets,labels={},{},{}
    for code,(english,*translations) in records.items():
        if code not in index() or index()[code][0]!=english:
            continue
        labels[code]=translations
        for lang,label in zip(("zh","es","pt"),translations):
            exact.setdefault(norm(label),set()).add(code)
            for term in label.split(" · "):
                facets.setdefault((lang,norm(term)),set()).add(code)
    return exact,facets,labels


def candidate_matches(text,limit):
    exact,facets,labels=candidate_index()
    codes=exact.get(norm(text),set())
    if not codes and "·" in text:
        parts=[norm(part) for part in text.split("·")]
        if len(set(parts))>=2:
            codes=set()
            for lang in ("zh","es","pt"):
                codes.update(set.intersection(*(facets.get((lang,part),set()) for part in parts)))
    return [dict(name=index()[i][0],query="FDC:"+i,unit="g",source="USDA SR Legacy",
                 review_required=True,labels=dict(zip(("zh","es","pt"),labels[i])))
            for i in sorted(codes)[:limit]]


def search(text,limit=15,market=None):
    if "·" in text or "+" in text:
        return candidate_matches(text.replace("+","·"),limit)
    strict=cut_candidates(text)
    if strict is not None:
        return [dict(name=index()[i][0], query="FDC:"+i, unit="g", source="USDA SR Legacy")
                for i in strict if i in index()][:limit]
    named, conflict = _resolve_names(text,market)
    if conflict:
        return []
    first=[i for i in named if i in index()]
    others=[r for r in _words(text,limit) if r["query"][4:] not in first]
    return ([dict(name=index()[i][0],query="FDC:"+i,unit="g",source="USDA SR Legacy") for i in first]+others)[:limit]


def similar(text,lang="zh",limit=3):
    """Names inside a query that was not found, only as a hint what to search for: "papa nativa" holds "papa"."""
    q=key(text)
    held=[]
    for language in ("zh","es","pt"):
        for name,foods in names()[language].items():
            inside=len(name)>1 and name in q if language=="zh" else len(name)>2 and f" {name} " in f" {q} "
            if inside and name!=q:
                held.append((-len(name),_labels()[foods[0][0][1]][1 if lang=="zh" else 2]))
    return list(dict.fromkeys(label for _,label in sorted(held)))[:limit]


def _words(text,limit):
    """Match on the English words of the entries, for whatever the table of names does not know."""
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
