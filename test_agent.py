import asyncio, datetime as dt, hashlib, tempfile, unittest, uuid
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from agent_api import Demo, make_app
from agent_mcp import mcp

class AgentTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store=Demo(temp.name+"/test.db")
        grants={}
        def account(uid,scopes,year="2099"):
            token=uuid.uuid4().hex
            grants[hashlib.sha256(token.encode()).hexdigest()]=dict(uid=uid,agent="qa",scopes=scopes,expires=year+"-01-01T00:00:00+00:00")
            return {"Authorization":"Bearer "+token}
        self.a=account("a",["entries:undo","entries:edit","meals:write","preview","exercise:write","summary:read"])
        self.external=account("a",["preview","barcode:external"])
        self.reader=account("a",["labels:read"])
        self.b=account("b",["summary:read"])
        self.expired=account("a",["summary:read"],"2001")
        self.c=TestClient(make_app(self.store,grants))
        self.first=dt.date.today()-dt.timedelta(days=40)      # entries must be recent
        self.day=self.first.isoformat()
        self.url="/v1/summary/"+self.day
        self.meal=dict(description="芝士蛋糕",items=[dict(name="芝士蛋糕",grams=110,key="cheese_cheddar")])
        self.exercise=dict(day=self.day,request_id=str(uuid.uuid4()),activity="walk",burned=200)
    def post(self,data,auth=None,path="/v1/exercise"):
        return self.c.post(path,json=data,headers=auth or self.a)
    def test_access(self):
        self.assertEqual(self.c.get(self.url).status_code,401)
        self.assertEqual(self.c.get(self.url,headers=self.expired).status_code,401)
        self.assertEqual(self.post(self.exercise,self.b).status_code,403)
        self.assertEqual(self.post(dict(self.exercise,uid="b")).status_code,422)
    def test_retry(self):
        with ThreadPoolExecutor(4) as workers:
            results=list(workers.map(lambda _:self.post(self.exercise).json()["created"],range(6)))
        self.assertEqual(sum(results),1)
        self.assertEqual(self.post(dict(self.exercise,burned=202)).status_code,409)
        self.assertEqual(self.c.get(self.url,headers=self.b).json()["count"],0)
        self.assertEqual(self.c.get(self.url,headers=self.a).json()["burned"],200)
    def test_review(self):
        preview=self.post(self.meal,path="/v1/preview").json()
        self.assertTrue(preview["review"])
        entry=dict(self.meal,day=self.day,kind="lunch",request_id=str(uuid.uuid4()))
        for body in (entry,dict(entry,reviewed=True)):       # the Agent's word that it was checked is not enough
            self.assertEqual(self.post(body,path="/v1/meals").json()["status"],"pending")
            self.assertEqual(self.c.get(self.url,headers=self.a).json()["count"],0)
    def test_wrong_key(self):
        meal=dict(description="全脂牛奶",items=[dict(name="全脂牛奶",key="coffee",grams=100)])
        result=self.post(meal,path="/v1/preview").json()
        self.assertTrue(result["review"])
        self.assertEqual(result["record"]["calories"],61)
    def test_partial(self):
        self.meal["items"].append(dict(name="六黑粉",grams=30))
        self.assertEqual(self.post(self.meal,path="/v1/preview").status_code,422)
    def test_notes_do_not_block(self):
        def log(name,key):
            entry=dict(description=name,items=[dict(name=name,key=key,grams=100)],day=self.day,kind="lunch",request_id=str(uuid.uuid4()))
            return self.post(entry,path="/v1/meals").json()["status"]
        self.assertEqual((log("法棍","bread_white"),log("炸鸡","chicken_breast")),("saved","pending"))
        meal=dict(description="法棍",items=[dict(name="法棍",key="bread_white",grams=100)])
        self.assertTrue(self.post(meal,path="/v1/preview").json()["notes"])
    def test_zero_energy_drink(self):
        drink=dict(name="零度可乐",grams=330,kcal=0,protein=0,carbs=0,fat=0)
        rice=dict(name="米饭",key="rice_cooked",grams=150)
        result=self.post(dict(description="米饭和零度可乐",items=[rice,drink]),path="/v1/preview")
        self.assertEqual((result.status_code,result.json()["record"]["calories"],result.json()["count"]),(200,195,2))
        for name,ask in (("零度可乐",False),("矿泉水",False),("Coca Zero",False),("agua mineral",False),("无糖绿茶",False),("té sin azúcar",False),
                         ("可乐",True),("Coca Cola",True),("无糖奶茶",True),("无糖饼干",True),("肘子",True),("椰子水",True),("agua de coco",True)):
            found=self.post(dict(description=name,items=[rice,dict(drink,name=name)]),path="/v1/preview").json()
            self.assertEqual(bool(found["review"]),ask,name)
        self.assertEqual(self.post(dict(description="米饭和可乐",items=[rice,dict(name="某饮料",grams=330)]),path="/v1/preview").status_code,422)
        self.assertEqual(self.post(dict(description="零度可乐",items=[drink]),path="/v1/preview").status_code,422)
        self.assertEqual(self.post(dict(description="米饭和可乐",items=[rice,dict(drink,carbs=35)]),path="/v1/preview").status_code,422)
    def test_lookup(self):
        def lookup(q, unit="ml", **extra):
            return self.c.post("/v1/labels/lookup", headers=self.a,
                               json=dict(query=q,unit=unit,amount=300,**extra))
        result=lookup("Conaprole 常温全脂奶").json()
        self.assertEqual(result["record"]["calories"],186)
        self.assertEqual(result["source"],"manufacturer")
        self.assertEqual(lookup("Conaprole Leche larga vida entera","g").json()["status"],"unit_mismatch")
        self.assertEqual(len(lookup("Conaprole").json()["candidates"]),5)
        self.assertEqual(lookup("山姆六黑粉","g").json()["status"],"not_found")
        self.assertEqual(lookup("12345678").status_code,422)
        self.assertEqual(lookup("Conaprole",personal=True).status_code,403)
        self.assertEqual(lookup("Conaprole",uid="b").status_code,422)

    def test_market_and_units(self):
        def find(name,unit="serving",amount=1):
            return self.c.post("/v1/labels/lookup",headers=self.a,
                json=dict(query=name,unit=unit,amount=amount))
        self.assertEqual(find("麦当劳中国巨无霸",amount=.5).json()["record"]["calories"],256.5)
        self.assertEqual(find("巨无霸").json()["status"],"clarify")
        self.assertEqual(find("麦当劳中国 巨无霸","g").json()["status"],"unit_mismatch")
        self.assertEqual(find("麦当劳中国 巨无霸",amount=21).status_code,422)
        self.assertEqual(find("Conaprole Dulce","g").json()["status"],"clarify")
        for name in ("Schneck Jamón Cocido Extra","Schneck 熟火腿Extra版","Schneck 咸血肠"):     # no source to check any more
            self.assertNotIn("record",find(name,"g",40).json())

    def test_usda(self):
        def lookup(name,unit="g",auth=None):
            return self.c.post("/v1/labels/lookup",headers=auth or self.a,
                               json=dict(query=name,unit=unit,amount=150))
        self.assertEqual(lookup("米饭",auth=self.b).status_code,403)
        found=lookup("米饭").json()
        self.assertEqual(found["status"],"clarify")
        key=found["candidates"][0]["query"]
        self.assertEqual(key,"FDC:168878")
        self.assertEqual(lookup(key).json()["record"]["calories"],195)
        self.assertEqual(lookup(key,"ml").json()["status"],"unit_mismatch")
        self.assertEqual(lookup("FDC:999999999").json()["status"],"not_found")
        self.assertEqual(lookup("鸡胸肉").json()["candidates"][0]["query"],"FDC:171477")
        self.assertNotIn("leaves",lookup("红薯").json()["candidates"][0]["name"])
        self.assertTrue(lookup("boniato").json()["candidates"])
        self.assertEqual(lookup("4006381333931").json()["status"],"not_found")

    def test_short_words(self):
        import usda_catalog as usda
        for q,word in (("agua","water"),("sal","salt"),("食盐","salt"),("pan","bread"),("té","tea")):
            self.assertIn(word,usda.search(q,1)[0]["name"].lower(),q)
        for q in ("agua","sal","res","col"):
            self.assertFalse([r for r in usda.search(q) if any(w in r["name"].lower() for w in ("avocado","salmon","soy sauce"))],q)
        self.assertIn("avocado",usda.search("aguaca",1)[0]["name"].lower())

    def test_everyday_names(self):
        import usda_catalog as usda
        def first(q,market=None):
            found=usda.search(q,1,market)
            return usda.product(found[0]["query"][4:]) if found else None
        for q,word,low,high in (("豆腐","tofu",50,150),("cenoura","carrots",35,50),("jitomate","tomatoes",14,25),("betarraga","beets",40,50),
                                ("quinua","quinoa",110,130),("生花生","peanuts",550,580),("frijoles negros","beans, black",125,140),("papaya","papayas, raw",40,46),
                                ("carne picada magra","beef, ground",200,290),("papas fritas","french fried",280,330),("pan marraqueta","bread, french",260,280)):
            food=first(q)
            self.assertIsNotNone(food,q)
            self.assertIn(word,food["name"].lower(),q)
            self.assertTrue(low<=food["values"][0]<=high,(q,food))
        self.assertIn("raw",first("生虾")["name"])
        self.assertIn("cooked",first("熟虾")["name"])
        self.assertIn("Sweet potato",first("batata")["name"])
        self.assertIn("Potatoes",first("batata","BR")["name"])

    def test_unknown_names_stay_unknown(self):
        import usda_catalog as usda
        for q in ("伊利金典纯牛奶","Bimbo pan blanco grande","arroz con pollo","喜茶多肉葡萄少冰","pollo frito","桃子干","皮蛋","arracacha","老干妈"):
            self.assertEqual(usda.search(q,5),[],q)
        self.assertEqual(usda.similar("伊利金典纯牛奶"),["牛奶"])
        self.assertEqual(usda.similar("arroz con pollo","es"),["arroz","pollo"])
        self.assertEqual(usda.similar("老干妈"),[])

    def test_name_table(self):
        import usda_catalog as usda
        from pathlib import Path
        rows=[l.split(" | ",4) for l in (Path(usda.__file__).parent/"data"/"food_names.txt").read_text(encoding="utf8").splitlines() if l[0]!="#"]
        self.assertGreater(len(rows),500)
        for entries,zh,es,pt,english in rows:
            foods=[(e[0],usda.product(e[1:])) for e in entries.split()]
            self.assertTrue(all(food and state in "rbofcdpn" for state,food in foods),zh)
            self.assertEqual(foods[0][1]["name"],english)
            for names in (zh,es,pt):        # each name finds its own food
                for name in names.split(", "):
                    self.assertIn(entries.split()[0][1:],usda.by_name(name,"BR" if names is pt else None),name)

    def test_barcode_permission(self):
        from unittest.mock import patch
        def lookup(query,auth,**kw):
            return self.c.post("/v1/labels/lookup",headers=auth,
                               json=dict(query=query,amount=15,unit="g",**kw))
        with patch("barcode_preview.fetch",return_value=dict(status="preview",unit="g",name="demo",values=[100,5,20,0])) as call:
            code="4006381333931"
            self.assertEqual(lookup(code,self.a,external=True).status_code,403)
            self.assertEqual(lookup(code,self.external).json()["status"],"not_found")
            self.assertEqual(lookup("rice",self.external,external=True).status_code,422)
            self.assertEqual(lookup(code,self.external,external=True,personal=True).status_code,403)
            call.assert_not_called()
            result=lookup(code,self.external,external=True).json()
            self.assertTrue(result["requires_package_check"])
            self.assertEqual(result["portion"]["calories"],15)
            call.assert_called_once_with(code)

    def test_barcode_data(self):
        import barcode_preview as off
        code="4006381333931"
        n={"energy-kcal_100g":100,"proteins_100g":5,"carbohydrates_100g":20,"fat_100g":0}
        p=dict(product_name="Demo",code=code,nutriments=n,product_quantity_unit="g",nutrition_data_per="100g")
        def parse(**kw):
            return off.parse(dict(product=dict(p,**kw)),code)
        self.assertEqual(parse()["status"],"preview")
        self.assertEqual(parse(code="wrong")["status"],"unverified")
        self.assertRaises(ValueError,off.portion,parse(),20,"ml")
        for bad in [dict(nutriments={}),dict(product_quantity_unit=""),dict(nutrition_data_per="serving"),
                    dict(data_quality_errors_tags=["bad"]),dict(nutriments=dict(n,fat_100g=float("nan"))),
                    dict(nutriments=dict(n,fat_100g=38)),dict(nutriments=dict(n,fat_modifier="<"))]:
            self.assertEqual(parse(**bad)["status"],"check_package")

    def test_private_lookup(self):
        from personal_foods import identity
        body=dict(query="Conaprole 常温全脂奶",unit="ml",amount=300,personal=True)
        def query():
            return self.c.post("/v1/labels/lookup",headers=self.reader,json=body)
        self.assertEqual(query().status_code,503)
        food=dict(name=body["query"],barcode="",unit="ml",base=200,values=[120,6,10,6])
        def get(uid,key):
            self.assertEqual(uid,"a")
            return food if key==identity(food) else None
        self.store.personal_label=get
        self.assertEqual(query().json()["record"]["calories"],180)
        food["barcode"]="4006381333931"
        body["query"]="04006381333931"
        self.assertEqual(query().json()["source"],"user_confirmed")
        body["query"]="4006381333932"
        self.assertEqual(query().status_code,422)

    def test_recipe_routes(self):
        path="/v1/recipes/preview"
        body={"text":"200克熟米饭和10克橄榄油"}
        self.assertEqual(self.c.post(path,headers=self.reader,json=body).status_code,403)
        result=self.c.post(path,headers=self.a,json=body).json()
        self.assertEqual(len(result["items"]),2)
        self.assertNotIn("portion",result)
        drink=self.c.post("/v1/drinks/preview",headers=self.a,json={"ethanol_g":10})
        self.assertIsNone(drink.json()["total_kcal"])
        self.assertEqual(self.c.post("/v1/drinks/preview",headers=self.a,
                         json={"ethanol_g":10,"label_kcal_per_100ml":40,"consumed_ml":100}).status_code,422)

    def test_home_dish_preview(self):
        path="/v1/home-dishes/preview"
        body={"dish":"番茄炒蛋"}
        self.assertEqual(self.c.post(path,headers=self.reader,json=body).status_code,403)
        result=self.c.post(path,headers=self.a,json=body).json()
        self.assertIsNone(result["portion"])
        self.assertEqual(result["ingredients"]["oil"],10)
        body.update(eggs=3,oil_steps=[6,4],fraction=.5,grams={"sugar":0,"tomato":200})
        self.assertEqual(self.c.post(path,headers=self.a,json=body).json()["portion"]["kcal"],169.45)
        body["grams"]["oil"]=10
        self.assertEqual(self.c.post(path,headers=self.a,json=body).status_code,422)

    def test_cn_reference(self):
        path="/v1/home-dishes/reference"
        body={"dish":"土豆炖牛肉"}
        self.assertEqual(self.c.post(path,headers=self.reader,json=body).status_code,403)
        data=self.c.post(path,headers=self.a,json=body).json()
        self.assertEqual(data["status"],"choose")
        body.update(variant=data["variants"][0]["id"],oil_g=0,sugar_g=0,fraction=.5,checked=True)
        self.assertEqual(self.c.post(path,headers=self.a,json=body).json()["status"],"estimate")
        body["variant"]="stale"
        self.assertEqual(self.c.post(path,headers=self.a,json=body).status_code,422)

    def test_regional(self):
        path="/v1/latam/preview"
        body=dict(market="VE",dish="Arepa reina pepiada")
        self.assertEqual(self.c.post(path,headers=self.reader,json=body).status_code,403)
        self.assertEqual(self.c.post(path,headers=self.a,json=body).json()["status"],"clarify")
        body.update(grams=dict(maiz=50,pollo=60,palta=25,oil=0,sugar=0),checked=True,fraction=.5)
        self.assertEqual(self.c.post(path,headers=self.a,json=body).json()["status"],"estimate")
        body["grams"]["extra"]=3
        self.assertEqual(self.c.post(path,headers=self.a,json=body).status_code,422)

    def test_directory(self):
        path="/v1/latam/catalog/preview"
        body=dict(market="UY",dish="Fainá",grams=dict(garbanzo=100,oil=5,sugar=0),fraction=.5,checked=True)
        self.assertEqual(self.c.post(path,headers=self.reader,json=body).status_code,403)
        self.assertEqual(self.c.post(path,headers=self.a,json=body).json()["status"],"estimate")
        body["context"]="restaurant"
        self.assertEqual(self.c.post(path,headers=self.a,json=body).status_code,422)

    def test_local_product(self):
        path="/v1/latam/brand/preview"
        body=dict(market="UY",item="big-mac",units=.5,confirmed=True)
        self.assertEqual(self.c.post(path,headers=self.reader,json=body).status_code,403)
        self.assertEqual(self.c.post(path,headers=self.a,json=body).json()["portion"]["kcal"],266)
        body["grams"]=108
        self.assertEqual(self.c.post(path,headers=self.a,json=body).status_code,422)

    def test_tools(self):
        self.assertEqual({x.name for x in asyncio.run(mcp.list_tools())},{"local_brands","preview_local_product","regional_directory","preview_directory_entry","regional_menu","preview_regional_dish","reference_dish","list_home_dishes","preview_home_dish","preview_recipe","preview_drink","lookup_food_label","period_summary","revise_entry","daily_summary","log_meal","log_exercise","preview_meal"})
    def test_range(self):
        self.post(self.exercise)
        url="/v1/range/"+self.day+"/"
        r=self.c.get(url+(self.first+dt.timedelta(days=2)).isoformat(),headers=self.a).json()
        self.assertEqual((r["days_with_entries"],r["days_with_meals"],r["totals"]["burned"]),(1,0,200))
        self.assertEqual(self.c.get(url+(self.first+dt.timedelta(days=45)).isoformat(),headers=self.a).status_code,422)
    def test_dates(self):
        today=dt.datetime.now(dt.timezone.utc).date()
        def at(days,path="/v1/exercise",**kw):
            day=(today+dt.timedelta(days=days)).isoformat()
            return self.post(dict(self.exercise,day=day,request_id=str(uuid.uuid4()),**kw),path=path).status_code
        self.assertEqual([at(d) for d in (0,1,-1,-365)],[200]*4)
        self.assertEqual([at(d) for d in (3,400,-400,-40000)],[422]*4)
        meal=dict(description="米饭",items=[dict(name="米饭",key="rice_cooked",grams=100)],kind="lunch",day="2099-12-31",request_id=str(uuid.uuid4()))
        self.assertEqual(self.post(meal,path="/v1/meals").status_code,422)
        self.post(self.exercise)
        edit=dict(request_id=self.exercise["request_id"],expected_version=1,replacement=dict(self.exercise,day="1900-01-01"))
        self.assertEqual(self.post(edit,path="/v1/revise").status_code,422)
        self.assertEqual(self.c.get(self.url,headers=self.a).json()["burned"],200)
    def test_revision(self):
        self.post(self.exercise)
        edit=dict(request_id=self.exercise["request_id"],expected_version=1,replacement=dict(self.exercise,burned=222))
        def revise(payload):
            return self.post(payload,path="/v1/revise")
        self.assertEqual(self.post(edit,self.b,"/v1/revise").status_code,403)
        self.assertEqual(revise(edit).json()["version"],2)
        self.assertEqual(revise(edit).json()["version"],2)
        self.assertEqual(self.c.get(self.url,headers=self.a).json()["burned"],222)
        self.assertEqual(revise(dict(edit,replacement=None)).status_code,409)
        self.assertTrue(revise(dict(edit,replacement=None,expected_version=2)).json()["removed"])
        self.assertEqual(self.c.get(self.url,headers=self.a).json()["count"],0)
        self.assertEqual(self.post(self.exercise).status_code,409)
