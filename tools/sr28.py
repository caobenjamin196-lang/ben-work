"""Parse USDA SR28 ASCII files (fields separated by ^, text wrapped in ~)."""
import os
D = "/home/claude/ext/usda/data"
NUTR = {"208":"kcal","203":"protein","205":"carbs","204":"fat","291":"fiber","269":"sugar","307":"sodium","301":"calcium","303":"iron"}
def rows(name):
    with open(os.path.join(D,name), encoding="latin-1") as f:
        for line in f:
            yield [x.strip("~") for x in line.rstrip("\r\n").split("^")]
def load():
    foods = {r[0]: dict(ndb=r[0], group=r[1], desc=r[2]) for r in rows("FOOD_DES.txt")}
    for r in rows("NUT_DATA.txt"):
        k = NUTR.get(r[1])
        if k and r[0] in foods:
            foods[r[0]][k] = float(r[2])
    return foods
