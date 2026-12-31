"""Run python market_benchmark.py [--misses]. Offline diagnostic, no model calls.
Each row has 16 category probes and four synthetic brand/recipe queries where
a generic substitution is undesirable. Labels are category cues, not FDC truth.
Market controls the query mix only. Sales filtering is tested separately.
"""
import sys
import unittest
from food_markets import MARKETS, restrict
from usda_catalog import norm, search

ROWS = {
    "CN": """糙米饭=brown rice cooked|生黄瓜=cucumber raw|蒸红薯=sweet potato cooked|水煮蛋=egg hard|纯牛奶=milk whole|烤鸭=duck roasted|生西红柿=tomatoes raw|小米粥=millet cooked|豆腐=tofu|生菠菜=spinach raw|熟玉米=corn cooked|苹果=apples raw|花生仁=peanuts|生虾=shrimp raw|烤土豆=potatoes baked|香蕉=bananas raw|伊利金典纯牛奶|蒙牛酸酸乳原味|自制麻辣香锅加宽粉|喜茶多肉葡萄少冰""",
    "UY": """boniato hervido=sweet potato boiled|zapallo al horno=squash baked|choclo hervido=corn boiled|huevo pasado por agua=egg cooked|leche entera UHT=milk whole|carne picada vacuna=beef ground|arroz integral cocido=rice brown cooked|porotos negros=beans black|frutilla fresca=strawberries raw|durazno=peaches raw|maní tostado=peanuts roasted|papa al horno=potatoes baked|merluza=hake|lentejas cocidas=lentils cooked|tomate fresco=tomatoes raw|pan integral=bread whole|Conaprole leche entera|Schneck Jamón Cocido|chivito canadiense con fritas|fernet con cola light doble""",
    "AR": """batata al horno=sweet potato baked|palta fresca=avocados raw|bife de vacío=beef flank|carne picada=beef ground|zapallito crudo=squash raw|mandarina=tangerines raw|frutillas=strawberries raw|maní sin sal=peanuts without salt|huevo hervido=egg hard|leche descremada UHT=milk nonfat|manteca sin sal=butter without salt|fideos cocidos=pasta cooked|garbanzos cocidos=chickpeas cooked|chauchas hervidas=beans snap boiled|cebolla cruda=onions raw|pera=pears raw|Chocolinas 250 g|La Serenísima leche entera|milanesa napolitana a caballo|choripán con chimichurri casero""",
    "MX": """aguacate fresco=avocados raw|elote cocido=corn cooked|tortillas de maíz=tortillas corn|frijoles negros cocidos=beans black cooked|jitomate crudo=tomatoes raw|calabacita cruda=squash raw|cacahuate tostado=peanuts roasted|plátano maduro=bananas raw|papaya fresca=papayas raw|piña fresca=pineapple raw|camote al horno=sweet potato baked|nopal crudo=nopales raw|atún en agua=tuna water|huevo cocido=egg cooked|pepino con cáscara=cucumber peel|pechuga asada=chicken breast roasted|Marías Gamesa 170 g|Bimbo pan blanco grande|tacos al pastor con todo|agua de horchata doble azúcar""",
    "BR": """arroz integral cozido=rice brown cooked|feijão carioca cozido=beans pinto cooked|batata doce assada=sweet potato baked|ovo cozido=egg hard|leite integral=milk whole|leite desnatado=milk nonfat|frango assado=chicken roasted|carne moída=beef ground|abacate=avocados raw|mandioca crua=cassava raw|milho cozido=corn cooked|amendoim torrado=peanuts roasted|maçã com casca=apples skin|morango=strawberries raw|pão integral=bread whole|cenoura crua=carrots raw|Nestlé Ninho integral|Guaraná Antarctica zero|feijoada completa da casa|açaí com leite condensado""",
    "CO": """aguacate hass=avocados raw|mazorca cocida=corn cooked|fríjol rojo cocido=beans red cooked|plátano verde crudo=plantains raw|banano=bananas raw|yuca fresca=cassava raw|papa hervida=potatoes boiled|ahuyama cocida=pumpkin cooked|arroz cocinado=rice cooked|carne molida de res=beef ground|piña=pineapple raw|mango maduro=mangos raw|leche baja en grasa=milk lowfat|huevos duros=egg hard|tomate rojo=tomatoes red|lenteja cocida=lentils cooked|Festival chocolate Noel|Alpina yogur fresa|bandeja paisa con extra chicharrón|arepa rellena de la casa""",
    "PE": """quinua hervida=quinoa cooked|camote sancochado=sweet potato boiled|palta fuerte=avocados raw|choclo sancochado=corn boiled|papa sancochada=potatoes boiled|yuca cruda pelada=cassava raw|frejol negro=beans black|zapallo hervido=squash boiled|pollo al horno=chicken roasted|leche evaporada=milk evaporated|maní crudo=peanuts raw|papaya=papayas raw|fresa=strawberries raw|huevo sancochado=egg hard|arroz blanco hervido=rice white cooked|atún en aceite=tuna oil|Inca Kola menos calorías|Gloria leche evaporada azul|lomo saltado con papas y arroz|ceviche mixto de la casa""",
    "CL": """palta hass madura=avocados raw|porotos negros hervidos=beans black boiled|choclo dulce=corn sweet|zapallo italiano crudo=squash zucchini raw|papas cocidas=potatoes cooked|maní salado=peanuts salt|frutilla=strawberries raw|damasco=apricots raw|durazno fresco=peaches raw|pan de molde blanco=bread white|leche sin grasa=milk nonfat|huevo a la copa=egg cooked|salmón al horno=salmon cooked|carne molida=beef ground|arvejas cocidas=peas cooked|betarraga cruda=beets raw|Tritón chocolate 126 g|Soprole leche entera|completo italiano con mayo casera|pastel de choclo familiar""",
    "VE": """caraotas negras cocidas=beans black|cambur maduro=bananas raw|lechosa fresca=papayas raw|patilla fresca=watermelon raw|aguacate crudo=avocados raw|yuca sancochada=cassava cooked|plátano maduro frito=plantains fried|auyama cocida=pumpkin cooked|arroz blanco sancochado=rice white cooked|maíz amarillo cocido=corn cooked|huevo duro de gallina=egg hard|carne de res molida=beef ground|pollo pechuga asada=chicken breast roasted|queso blanco fresco=cheese fresco|mango crudo=mangos raw|sardinas en aceite=sardines oil|Harina P.A.N. blanca precocida|chocolate Savoy de leche|arepa reina pepiada casera|pabellón criollo con tajadas""",
}


def cases(market):
    for cell in ROWS[market].split("|"):
        query, _, cues = cell.partition("=")
        yield query, set(cues.split())


class Coverage(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(set(ROWS), set(MARKETS))
        queries = []
        for market in ROWS:
            rows = list(cases(market))
            self.assertEqual(len(rows), 20)
            self.assertEqual(sum(bool(c) for _, c in rows), 16)
            queries.extend(norm(q) for q, _ in rows)
        self.assertEqual(len(set(queries)), 180)

    def test_sales(self):
        for market in ROWS:
            for listed in [*ROWS, None, "all"]:
                tags = ([v[2] for v in MARKETS.values()] if listed == "all"
                        else [MARKETS[listed][2]] if listed else [])
                fields = dict(unit="g", values=[100, 5, 20, 0], base=100, portion={})
                result = restrict(dict(code="fixture", status="preview", _sales=tags, **fields), market)
                with self.subTest(market=market, listed=listed):
                    ok = listed in (market, "all")
                    self.assertEqual(result["status"], "preview" if ok else "check_market")
                    self.assertEqual(result["market_status"], "listed" if ok else "unlisted" if tags else "unknown")
                    self.assertNotIn("_sales", result)
                    for key, value in fields.items():
                        if ok:
                            self.assertEqual(result[key], value)
                        else:
                            self.assertNotIn(key, result)


def measure():
    print("market top1/16 top5/16 empty_negative/4")
    for market in ROWS:
        first = hit = empty = 0
        for q, cues in cases(market):
            names = [r["name"] for r in search(q, 5)]
            if cues:
                flags = [cues <= set(norm(n).split()) for n in names]
                first += int(any(flags[:1]))
                hit += int(any(flags))
                passed = any(flags)
            else:
                empty += int(not names)
                passed = not names
            if not passed and "--misses" in sys.argv:
                print(market, q, names[:1])
        print(market, first, hit, empty)


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Coverage))
    if not result.wasSuccessful():
        raise SystemExit(1)
    measure()
