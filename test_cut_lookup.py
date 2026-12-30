"""Targeted regression cases, not a blind benchmark."""
import unittest
import usda_catalog as u

EXACT = {
    "水煮鸡胸":"171478", "水煮带皮鸡胸肉":"171076", "生去皮鸡胸":"171077",
    "带皮烤鸡胸肉":"171075", "生猪小里脊":"168249", "生五花肉":"167812",
    "生牛肉末10%脂肪":"174030", "生牛肉馅脂肪5%":"171790",
    "pechuga de pollo cruda con piel":"171474", "pechuga sin piel al horno":"171477",
    "pechuga de pollo hervida con piel":"171076", "solomillo de cerdo crudo":"168249",
    "solomillo de cerdo al horno":"168250", "panceta de cerdo cruda":"167812",
    "carne picada vacuna cruda 20% grasa":"174036","carne molida de res cruda 7% de grasa":"173110",
    "peito de frango cru com pele":"171474", "peito de frango sem pele assado":"171477",
    "peito de frango cozido com pele":"171076", "filé mignon suíno cru":"168249",
    "filé mignon suíno assado":"168250", "barriga de porco crua":"167812",
    "carne moída crua 10% de gordura":"174030","carne bovina moída crua 3% gordura":"173111",
}
REJECT = ("烤五花肉","生熟鸡胸","去皮带皮鸡胸","生牛肉末12%脂肪","熟牛肉末10%脂肪",
          "panceta de cerdo al horno","pechuga cruda asada","barriga de porco assada",
          "peito de frango com pele sem pele","carne moída crua 15% de gordura",
          "品牌甲烤鸡胸肉","Demo peito de frango cru")

class Cuts(unittest.TestCase):
    def test_exact(self):
        for query,code in EXACT.items():
            with self.subTest(query=query):
                self.assertEqual([x["query"] for x in u.search(query)],["FDC:"+code])

    def test_negative(self):
        for query in REJECT:
            self.assertFalse(u.search(query),query)

    def test_unspecified(self):
        self.assertEqual(len(u.search("生牛肉末")),7)
        self.assertTrue(all("meat and skin" in x["name"] for x in u.search("带皮鸡胸")))
        self.assertIn("10%",u.local_name("174030"))
        self.assertIn("con piel",u.local_name("171474","es"))

    def test_api(self):
        from agent_api import LabelQuery, lookup_label
        def get(q):
            return lookup_label(None,None,LabelQuery(query=q,amount=100,unit="g"))
        self.assertEqual(get("烤五花肉")["status"],"clarify")
        self.assertFalse(get("烤五花肉")["candidates"])
        self.assertEqual(get("水煮鸡胸")["candidates"][0]["query"],"FDC:171478")

    def test_heat(self):
        for q,i in [("pechuga a la plancha","171534"),("peito de frango grelhado","171534"),
                    ("炸鸡胸肉","171078"),("pechuga frita","171078")]:
            self.assertEqual([r["query"] for r in u.search(q)],["FDC:"+i])
        self.assertFalse(u.search("带皮炸鸡胸"))
