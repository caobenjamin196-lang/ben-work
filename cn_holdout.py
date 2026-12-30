"""Published school-menu examples only. No weights inferred from a diary."""
import json
from cn_index import INDEX, Query, lookup

SOURCE="https://jyt.jiangsu.gov.cn/module/download/downfile.jsp?classid=0&filename=74496a57be7b40ac95a969671505f8a6.pdf"
# Print p.93, before 7.4.3. Edible raw weights, vegetable oil in grams.
ROWS=[("小学1–3",50,10,3),("小学4–6",50,10,3),("初中",75,15,4),("高中",75,15,4)]


def run():
    dish="西红柿炒鸡蛋"
    variant=next(iter(INDEX[dish]))
    rows=[]
    for group,t,e,o in ROWS:
        def calc(oil):
            return lookup(Query(dish=dish,variant=variant,grams={"西红柿":t,"鸡蛋":e},
                                oil_g=oil,sugar_g=0,fraction=1.,checked=True))["batch"]["kcal"]
        rows.append(dict(group=group,tomato=t,egg=e,oil=o,with_oil=calc(o),without_oil=calc(0),
                         omitted_kcal=round(calc(o)-calc(0),2),fixed_10g_excess=round(calc(10)-calc(o),2)))
    return dict(source=SOURCE,page=93,distinct_recipes=len(set(r[1:] for r in ROWS)),
                assumed_no_added_sugar=True,model_run=False,examples=rows)


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
