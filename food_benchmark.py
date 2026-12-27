"""Run offline checks with python food_benchmark.py. No credentials, network or user records."""
from collections import Counter
from statistics import mean
import nutrition

TARGETS = {"cn":250,"latam":200,"packaged":150,"recipe":200,"sport":100,"drink":100}
# Synthetic fixtures with precomputed values frozen against SR28; no independent validation.
# Prompt, expected components, expected calories. Holdout annotations must come from separate evidence.
SEEDS = [
 ("cn","水煮蛋100克、熟白米饭150克",{"egg_boiled":100,"rice_cooked":150},350),
 ("cn","烤红薯200克",{"sweet_potato":200},180),
 ("cn","全脂牛奶200克，水煮蛋100克",{"milk_whole":200,"egg_boiled":100},277),
 ("latam","Asado de T-bone cocido 150 g y boniato al horno 200 g",{"beef_asado":150,"sweet_potato":200},621),
 ("latam","Una naranja de 150 g sin cáscara",{"orange":150},70.5),
 ("latam","Arroz blanco cocido 150 g y huevo duro 100 g",{"rice_cooked":150,"egg_boiled":100},350),
 ("recipe","熟瘦猪肉150克，胡萝卜100克，橄榄油5克，熟米饭100克",{"pork_lean":150,"carrot":100,"olive_oil":5,"rice_cooked":100},485.2),
 ("recipe","Pan blanco 70 g, jamón 50 g, mozzarella 40 g, manteca 5 g",{"bread_white":70,"ham":50,"cheese_mozzarella":40,"butter":5},423.55),
 ("sport","香蕉100克和全脂牛奶250克",{"banana":100,"milk_whole":250},241.5),
 ("sport","Huevo duro 100 g y banana 120 g",{"egg_boiled":100,"banana":120},261.8),
 ("drink","Cortado con 30 g de café negro y 30 g de leche entera",{"coffee":30,"milk_whole":30},18.6),
 ("drink","黑咖啡300克，不加糖不加奶",{"coffee":300},3),
]
def score(samples):
    """Each sample has an answer or None. Report coverage separately from conditional MAPE."""
    errors, exact, failed, flagged = [], 0, 0, 0
    for (_,prompt,expected,calories), answer in samples:
        try:
            data, warnings = nutrition.review_foods(answer,prompt)
            skipped=[]
            row,_,_=nutrition.from_ai(data,skipped=skipped)
            if skipped:
                raise ValueError("partial")
            actual=Counter()
            for i in data["items"]:
                actual[i["key"]] += float(i["grams"])
            exact+=int(dict(actual)==expected)
            flagged+=bool(warnings)
            errors.append(abs(row["calories"]-calories)/calories)
        except (ValueError,KeyError,TypeError,AttributeError):
            failed+=1
    return dict(n=len(errors)+failed,failed=failed,review=flagged,exact=exact,
                mape_pct=round(mean(errors)*100,3) if errors else None)

def offline():
    return score([(s,{"items":[{"key":k,"grams":g,"name":nutrition.FOODS[k]["zh"]}
                                for k,g in s[2].items()]}) for s in SEEDS])

if __name__ == "__main__":
    print("Arithmetic only, no model",offline())
    print("Target",sum(TARGETS.values()),"synthetic seeds",len(SEEDS))
