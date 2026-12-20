# Builds data/foods.json from USDA SR28 ASCII files (public domain). Needs a local copy of the SR28 data; see sr28.py.
import json, sr28
F = sr28.load()
# key, zh, es, group, keywords (all must appear in USDA description, case-insensitive)
ITEMS = [
 # grains / staples
 ("rice_cooked","米饭","arroz cocido","grain",["Rice, white, long-grain, regular, enriched, cooked"]),
 ("brown_rice_cooked","糙米饭","arroz integral cocido","grain",["Rice, brown, long-grain, cooked"]),
 ("noodles_cooked","面条（煮熟）","fideos cocidos","grain",["Noodles, egg, cooked, enriched"]),
  ("rice_noodles_cooked","米粉/河粉（煮熟）","fideos de arroz cocidos","grain",["Rice noodles, cooked"]),
 ("bread_white","白面包","pan blanco","grain",["Bread, white, commercially prepared (includes soft bread crumbs)"]),
 ("bread_wholewheat","全麦面包","pan integral","grain",["Bread, whole-wheat, commercially prepared"]),
 ("steamed_bun","馒头（以小麦面包近似）","pan al vapor (aprox.)","grain",["Bread, wheat"]),
 ("oats","燕麦片","avena","grain",["Cereals, oats, regular and quick, not fortified, dry"]),
 ("corn","玉米","choclo","grain",["Corn, sweet, yellow, cooked, boiled, drained, without salt"]),
 ("potato","土豆（煮）","papa hervida","grain",["Potatoes, boiled, cooked without skin, flesh, without salt"]),
 ("sweet_potato","红薯（烤）","boniato asado","grain",["Sweet potato, cooked, baked in skin, flesh, without salt"]),
 ("taro","芋头（熟）","taro cocido","grain",["Taro, cooked, without salt"]),
 ("cornmeal_dry","玉米面（干）","harina de maíz (polenta seca)","grain",["Cornmeal, whole-grain, yellow"]),
 ("tortilla_flour","面饼","tortilla de harina","grain",["Tortillas, ready-to-bake or -fry, flour, refrigerated"]),
 ("pasta_cooked","意面（煮熟）","pasta cocida","grain",["Pasta, cooked, enriched, without added salt"]),
 ("dumpling_wrapper","饺子皮","masa de empanadilla","grain",["Wonton wrappers (includes egg roll wrappers)"]),
 ("quinoa","藜麦（熟）","quinoa cocida","grain",["Quinoa, cooked"]),
 ("millet_cooked","小米（熟）","mijo cocido","grain",["Millet, cooked"]),
 # protein
 ("egg","鸡蛋","huevo","protein",["Egg, whole, raw, fresh"]),
 ("egg_boiled","水煮蛋","huevo duro","protein",["Egg, whole, cooked, hard-boiled"]),
 ("egg_fried","煎蛋","huevo frito","protein",["Egg, whole, cooked, fried"]),
 ("chicken_breast","鸡胸肉（熟）","pechuga de pollo cocida","protein",["Chicken, broilers or fryers, breast, meat only, cooked, roasted"]),
 ("chicken_thigh","鸡腿肉（熟）","muslo de pollo cocido","protein",["Chicken, broilers or fryers, thigh, meat only, cooked, roasted"]),
 ("beef_lean","瘦牛肉（熟）","carne vacuna magra cocida","protein",["#23592"]),
 ("beef_ribeye","牛排/肋眼（熟）","bife ancho cocido","protein",["Beef, rib, eye, small end (ribs 10-12), separable lean and fat, trimmed to 0\" fat, choice, cooked, broiled"]),
 ("beef_ground","牛肉末（熟）","carne picada cocida","protein",["Beef, ground, 80% lean meat / 20% fat, crumbles, cooked, pan-browned"]),
 ("beef_asado","烤牛排/asado（熟）","asado (t-bone)","protein",["#13908"]),
 ("pork_lean","瘦猪肉（熟）","cerdo magro cocido","protein",["Pork, fresh, loin, center loin (chops), bone-in, separable lean only, cooked, broiled"]),
 ("pork_belly","五花肉（生）","panceta cruda","protein",["Pork, fresh, belly, raw"]),
 ("ham","火腿","jamón","protein",["Ham, sliced, regular (approximately 11% fat)"]),
 ("sausage_pork","香肠","chorizo/salchicha","protein",["#07019"]),
 ("lamb","羊肉（熟）","cordero cocido","protein",["Lamb, domestic, leg, whole (shank and sirloin), separable lean only, trimmed to 1/4\" fat, choice, cooked, roasted"]),
 ("salmon","三文鱼（熟）","salmón cocido","protein",["Fish, salmon, Atlantic, farmed, cooked, dry heat"]),
 ("white_fish","白肉鱼（熟）","merluza/pescado blanco cocido","protein",["Fish, cod, Atlantic, cooked, dry heat"]),
 ("tuna_canned","金枪鱼罐头（水浸）","atún en agua","protein",["Fish, tuna, light, canned in water, drained solids"]),
 ("shrimp","虾（熟）","camarones cocidos","protein",["Crustaceans, shrimp, cooked"]),
 ("tofu_firm","北豆腐","tofu firme","protein",["Tofu, firm, prepared with calcium sulfate"]),
 ("tofu_soft","嫩豆腐","tofu sedoso","protein",["Tofu, soft, prepared with calcium sulfate and magnesium chloride (nigari)"]),
 ("soy_milk","豆浆","leche de soja","dairy",["Soymilk, original and vanilla, unfortified"]),
 ("lentils","扁豆/小扁豆（熟）","lentejas cocidas","protein",["Lentils, mature seeds, cooked, boiled, without salt"]),
 ("black_beans","黑豆（熟）","porotos negros cocidos","protein",["Beans, black, mature seeds, cooked, boiled, without salt"]),
 ("chickpeas","鹰嘴豆（熟）","garbanzos cocidos","protein",["Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt"]),
 ("edamame","毛豆","edamame","protein",["Edamame, frozen, prepared"]),
 ("peanuts","花生","maní","fat",["Peanuts, all types, dry-roasted, without salt"]),
 ("walnuts","核桃","nueces","fat",["Nuts, walnuts, english"]),
 ("almonds","杏仁","almendras","fat",["Nuts, almonds"]),
 ("peanut_butter","花生酱","mantequilla de maní","fat",["Peanut butter, smooth style, without salt"]),
 # dairy
 ("milk_whole","全脂牛奶","leche entera","dairy",["Milk, whole, 3.25% milkfat, with added vitamin D"]),
 ("milk_skim","脱脂牛奶","leche descremada","dairy",["Milk, nonfat, fluid, with added vitamin A and vitamin D (fat free or skim)"]),
 ("yogurt_plain","原味酸奶","yogur natural","dairy",["Yogurt, plain, whole milk"]),
 ("yogurt_greek","希腊酸奶","yogur griego","dairy",["Yogurt, Greek, plain, nonfat"]),
 ("cheese_cheddar","奶酪（硬质）","queso duro","dairy",["Cheese, cheddar"]),
 ("cheese_mozzarella","马苏里拉奶酪","muzzarella","dairy",["Cheese, mozzarella, whole milk"]),
 ("cheese_cottage","茅屋奶酪","queso cottage","dairy",["Cheese, cottage, lowfat, 2% milkfat"]),
 ("dulce_de_leche","牛奶焦糖酱","dulce de leche","sweet",["Dulce de Leche"]),
 # vegetables
 ("tomato","番茄","tomate","veg",["Tomatoes, red, ripe, raw, year round average"]),
 ("cucumber","黄瓜","pepino","veg",["Cucumber, with peel, raw"]),
 ("carrot","胡萝卜","zanahoria","veg",["Carrots, raw"]),
 ("broccoli","西兰花（熟）","brócoli cocido","veg",["Broccoli, cooked, boiled, drained, without salt"]),
 ("spinach","菠菜（熟）","espinaca cocida","veg",["Spinach, cooked, boiled, drained, without salt"]),
 ("bok_choy","小白菜/青菜（熟）","bok choy cocido","veg",["Cabbage, chinese (pak-choi), cooked, boiled, drained, without salt"]),
 ("napa_cabbage","大白菜","repollo chino","veg",["Cabbage, chinese (pe-tsai), raw"]),
 ("cabbage","圆白菜","repollo","veg",["Cabbage, raw"]),
 ("lettuce","生菜","lechuga","veg",["Lettuce, green leaf, raw"]),
 ("onion","洋葱","cebolla","veg",["Onions, raw"]),
 ("green_pepper","青椒","morrón verde","veg",["Peppers, sweet, green, raw"]),
 ("red_pepper","红椒","morrón rojo","veg",["Peppers, sweet, red, raw"]),
 ("eggplant","茄子（熟）","berenjena cocida","veg",["Eggplant, cooked, boiled, drained, without salt"]),
 ("zucchini","西葫芦","zapallito","veg",["Squash, summer, zucchini, includes skin, raw"]),
 ("pumpkin","南瓜（熟）","zapallo cocido","veg",["Pumpkin, cooked, boiled, drained, without salt"]),
 ("mushroom","蘑菇","champiñones","veg",["Mushrooms, white, raw"]),
 ("shiitake","香菇（熟）","shiitake cocido","veg",["Mushrooms, shiitake, cooked, without salt"]),
 ("green_beans","四季豆（熟）","chauchas cocidas","veg",["Beans, snap, green, cooked, boiled, drained, without salt"]),
 ("bean_sprouts","豆芽","brotes de soja","veg",["Mung beans, mature seeds, sprouted, raw"]),
 ("celery","芹菜","apio","veg",["Celery, raw"]),
 ("cauliflower","菜花（熟）","coliflor cocida","veg",["Cauliflower, cooked, boiled, drained, without salt"]),
 ("lotus_root","莲藕（熟）","raíz de loto cocida","veg",["Lotus root, cooked, boiled, drained, without salt"]),
 ("seaweed_kelp","海带","alga kombu","veg",["Seaweed, kelp, raw"]),
 ("garlic","大蒜","ajo","veg",["Garlic, raw"]),
 ("beet","甜菜根（熟）","remolacha cocida","veg",["Beets, cooked, boiled, drained"]),
 ("peas","青豆（熟）","arvejas cocidas","veg",["Peas, green, cooked, boiled, drained, without salt"]),
 ("avocado","牛油果","palta","fat",["Avocados, raw, all commercial varieties"]),
 # fruit
 ("apple","苹果","manzana","fruit",["Apples, raw, with skin"]),
 ("banana","香蕉","banana","fruit",["Bananas, raw"]),
 ("orange","橙子","naranja","fruit",["Oranges, raw, all commercial varieties"]),
 ("mandarin","橘子","mandarina","fruit",["Tangerines, (mandarin oranges), raw"]),
 ("grapes","葡萄","uvas","fruit",["Grapes, red or green (European type, such as Thompson seedless), raw"]),
 ("strawberries","草莓","frutillas","fruit",["Strawberries, raw"]),
 ("pear","梨","pera","fruit",["Pears, raw"]),
 ("peach","桃子","durazno","fruit",["Peaches, yellow, raw"]),
 ("watermelon","西瓜","sandía","fruit",["Watermelon, raw"]),
 ("kiwi","猕猴桃","kiwi","fruit",["Kiwifruit, green, raw"]),
 ("mango","芒果","mango","fruit",["Mangos, raw"]),
 ("pineapple","菠萝","ananá","fruit",["Pineapple, raw, all varieties"]),
 ("blueberries","蓝莓","arándanos","fruit",["Blueberries, raw"]),
 ("dates","红枣/椰枣","dátiles","fruit",["Dates, medjool"]),
 # fats & condiments
 ("oil","食用油","aceite","fat",["Oil, soybean, salad or cooking"]),
 ("olive_oil","橄榄油","aceite de oliva","fat",["Oil, olive, salad or cooking"]),
 ("butter","黄油","manteca","fat",["Butter, salted"]),
 ("mayonnaise","蛋黄酱","mayonesa","fat",["Salad dressing, mayonnaise, regular"]),
 ("soy_sauce","酱油","salsa de soja","other",["Soy sauce made from soy (tamari)"]),
 ("sugar","白糖","azúcar","sweet",["Sugars, granulated"]),
 ("honey","蜂蜜","miel","sweet",["Honey"]),
 ("ketchup","番茄酱","kétchup","other",["Catsup"]),
 # drinks & sweets
 ("cola","可乐","refresco cola","drink",["Beverages, carbonated, cola, contains caffeine"]),
 ("orange_juice","橙汁","jugo de naranja","drink",["Orange juice, raw"]),
 ("beer","啤酒","cerveza","drink",["Alcoholic beverage, beer, regular, all"]),
 ("wine","葡萄酒","vino","drink",["Alcoholic beverage, wine, table, red"]),
 ("coffee","黑咖啡","café","drink",["Beverages, coffee, brewed, prepared with tap water"]),
 ("chocolate_dark","黑巧克力","chocolate amargo","sweet",["Chocolate, dark, 70-85% cacao solids"]),
 ("cookies","饼干","galletitas","sweet",["Cookies, butter, commercially prepared, enriched"]),
 ("ice_cream","冰淇淋","helado","sweet",["Ice creams, vanilla"]),
 ("potato_chips","薯片","papas fritas de paquete","sweet",["Snacks, potato chips, plain, salted"]),
 ("french_fries","炸薯条","papas fritas","grain",["#11360"]),
 ("croissant","可颂/羊角包","medialuna","grain",["Croissants, butter"]),
]
def find(desc):
    if desc.startswith("#"): return F.get(desc[1:])
    hits=[f for f in F.values() if f["desc"].lower()==desc.lower()]
    if hits: return hits[0]
    toks=[t.strip().lower() for t in desc.replace("(", " ").replace(")", " ").split(",")]
    hits=[f for f in F.values() if all(t in f["desc"].lower() for t in toks if t)]
    return min(hits, key=lambda f:len(f["desc"])) if hits else None
out=[]; miss=[]
for key,zh,es,grp,(desc,) in ITEMS:
    f=find(desc)
    if not f: miss.append((key,desc)); continue
    out.append(dict(key=key,zh=zh,es=es,group=grp,ndb=f["ndb"],usda=f["desc"],**{k:round(f.get(k,0),2) for k in ["kcal","protein","carbs","fat","fiber","sugar","sodium","calcium","iron"]}))
print(len(out),"found;", len(miss),"missing")
for m in miss: print("MISS",m)
json.dump(out,open("foods_draft.json","w"),ensure_ascii=False,indent=0)
