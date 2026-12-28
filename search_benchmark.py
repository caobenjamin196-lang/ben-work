"""Bilingual retrieval regression set. Not an independent accuracy estimate."""
from usda_catalog import search
CASES=[
("煮鸡蛋","huevo duro",("173424",)),
("烤红薯","boniato al horno",("168483",)),
("熟米饭","arroz blanco cocido",("168878","169757")),
("全脂牛奶","leche entera",("171265",)),
("鸡胸肉","pechuga de pollo",("171477",)),
("芝士蛋糕","torta de queso",("172711",)),
("黑咖啡","café negro",("171890","171881")),
("橙子","naranja",("169097","169918")),
("熟牛肉","carne vacuna cocida",("168610",)),
("咸血肠","morcilla salada",()),
("山姆六黑粉","polvo seis negros de Sam's Club",()),
]


def measure():
    for column in (0,1):
        hit=top=abstain=0
        for row in CASES:
            ids=[x["query"][4:] for x in search(row[column],5)]
            if not row[2]:
                abstain+=int(not ids)
            else:
                top+=int(bool(ids) and ids[0] in row[2])
                hit+=int(bool(set(ids).intersection(row[2])))
        print(("zh","es")[column],"top1",top,"top5",hit,"of 9; abstained",abstain,"of 2")


if __name__=="__main__":
    measure()

# Additional probes scored by category terms, separate from the tuned cases.
PROBES=[
("生胡萝卜","zanahoria cruda",{"carrots","raw"}),
("烤鸡胸肉","pechuga de pollo al horno",{"chicken","breast","roasted"}),
("熟土豆","papa cocida",{"potato","cooked"}),
("生三文鱼","salmón crudo",{"salmon","raw"}),
("脱脂牛奶","leche descremada",{"milk","nonfat"}),
("生猪肉","carne de cerdo cruda",{"pork","raw"}),
("白面包","pan blanco",{"bread","white"}),
("燕麦片","avena en hojuelas",{"oats"}),
]

if __name__=="__main__":
    from usda_catalog import norm
    for col in (0,1):
        hits=0
        for case in PROBES:
            rows=search(case[col],5)
            ok=any(case[2]<=set(norm(r['name']).split()) for r in rows)
            hits+=ok
            if not ok:
                print("miss",case[col])
        print(("zh","es")[col],"category top5",hits,"of",len(PROBES))
