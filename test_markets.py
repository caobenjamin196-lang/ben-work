"""Run offline checks with unittest. Explicit --live sends only public sample GTINs."""
import sys
import time
import unittest
from unittest.mock import patch
from food_markets import MARKETS,restrict
from personal_foods import barcode
import barcode_preview as off
import usda_catalog

SAMPLES=[
  ["VE","7591002000011","https://shelfpedia.com/es-ve/producto/7591002000011-harina-pan/"],
  [
    "AR",
    "7790040143234",
    "https://tuchanguito.com.ar/productos/galletitas-chocolinas-250-gr/"
  ],
  [
    "MX",
    "7501000658923",
    "https://shelfpedia.com/es-mx/producto/7501000658923-galletas-marias-170-grs/"
  ],
  [
    "BR",
    "7891991294218",
    "https://global.si5.com.br/produtos/7891991294218"
  ],
  [
    "CO",
    "7702025103904",
    "https://jotajotafoods.com/wp-content/uploads/2022/05/GAL00056-GALLETAS-FESTIVAL-CHOCOLATE-403gr-NOEL.pdf#page=1"
  ],
  [
    "PE",
    "7750236173896",
    "https://shelfpedia.com/es-pe/producto/7750236173896-inca-kola-500-ml-menos-calorias/"
  ],
  [
    "CL",
    "8445291719736",
    "https://www.santaisabel.cl/galleta-triton-cho-2033067/p"
  ],
  [
    "UY",
    "7730105001291",
    "https://www.eldorado.com.uy/leche-conaprole-uht-primeros-pasos-caja-1lt/p"
  ],
  [
    "CN",
    "6907992502052",
    "https://tiaoma.22tool.com/detail/5504c2af62254caa880b8166c5073342"
  ]
]


class Markets(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(set(MARKETS),{m for m,c,url in SAMPLES})
        for m,c,url in SAMPLES:
            self.assertEqual(barcode(c),c)
            for q in MARKETS[m][3].split(" · "):
                self.assertTrue(usda_catalog.search(q,1),q)

    def test_local_terms(self):
        for q,word in [("feijão preto cozido","black"),("quinua cocida","quinoa"),
                       ("palta","avocados"),("aguacate","avocados"),("choclo","corn"),
                       ("elote","corn"),("leite integral","milk"),("yuca cruda","cassava")]:
            self.assertIn(word,usda_catalog.search(q,1)[0]["name"].lower())

    def test_venezuela_requires_sales_evidence(self):
        from agent_api import LabelQuery
        q=LabelQuery(market="VE",query="7591002000011",amount=40,unit="g")
        item=dict(code=q.query,status="preview",values=[1,2,3,4])
        for tags,ok in [([],False),(["en:colombia"],False),(["en:venezuela"],True)]:
            result=restrict(dict(item,_sales=tags),q.market)
            self.assertEqual("values" in result,ok)
            self.assertNotIn("_sales",result)

    def test_cooked_cassava_does_not_use_raw(self):
        from agent_api import lookup_label,LabelQuery
        for q in ("yuca sancochada","mandioca cozida","熟木薯"):
            self.assertEqual(usda_catalog.search(q),[])
            self.assertTrue(usda_catalog.preparation_conflict(q))
            reply=lookup_label(None,"demo",LabelQuery(market="VE",query=q,unit="g",amount=100))
            self.assertEqual(reply.get("reason"),"confirm_preparation")
        self.assertEqual(usda_catalog.search("yuca cruda",1)[0]["query"],"FDC:169985")

    def test_filter(self):
        original=dict(status="preview",code="123",values=[100,1,1,1],_sales=["en:chile"])
        for m in MARKETS:
            item=restrict(original,m)
            self.assertEqual(item["status"],"preview" if m=="CL" else "check_market")
            self.assertEqual("values" in item,m=="CL")
        self.assertNotIn("_sales",restrict(original,None))
        self.assertEqual(restrict(dict(original,_sales=[]),"AR")["market_status"],"unknown")
        self.assertEqual(restrict(dict(status="not_found"),"BR")["status"],"not_found")

    def test_agent(self):
        from agent_api import lookup_label,LabelQuery
        def run(m,q,external=False):
            return lookup_label(None,"demo",LabelQuery(market=m,query=q,external=external,unit="g",amount=40))
        self.assertEqual(run("UY","Conaprole Dulce de Leche Clásico 970g")["status"],"matched")
        self.assertNotEqual(run("AR","Conaprole Dulce de Leche Clásico 970g")["status"],"matched")
        with patch.object(off,"fetch",return_value=dict(status="preview",code=SAMPLES[0][1],
                name="demo",_sales=["en:argentina"],unit="g",values=[100,5,20,0])) as fetch:
            self.assertEqual(run("AR",SAMPLES[0][1],True)["portion"]["calories"],40)
            self.assertNotIn("portion",run("BR",SAMPLES[0][1],True))
            fetch.assert_called_with(SAMPLES[0][1])


if __name__=="__main__":
    if sys.argv[1:]==["--live"]:
        for m,code,url in SAMPLES:
            result=restrict(off.fetch(code),m)
            print(m,code,result["status"],result.get("market_status","-"),url,flush=True)
            time.sleep(2.1)
    else:
        unittest.main()
