"""Market of sale, independent of UI language and GTIN prefix."""
MARKETS={
    "CN":("中国","China","en:china","煮鸡蛋 · 熟米饭 · 烤红薯"),
    "UY":("乌拉圭","Uruguay","en:uruguay","boniato al horno · zapallo cocido · choclo"),
    "AR":("阿根廷","Argentina","en:argentina","palta · batata · maní"),
    "MX":("墨西哥","México","en:mexico","aguacate · elote · tortilla de maíz"),
    "BR":("巴西","Brasil","en:brazil","arroz cozido · feijão preto cozido · peito de frango"),
    "CO":("哥伦比亚","Colombia","en:colombia","aguacate · yuca cruda · plátano verde"),
    "PE":("秘鲁","Perú","en:peru","quinua cocida · camote · palta"),
    "CL":("智利","Chile","en:chile","palta · choclo · porotos negros cocidos"),
    "VE":("委内瑞拉","Venezuela","en:venezuela","yuca cruda · aguacate · plátano verde"),
}


def restrict(item,market):
    result=dict(item)
    tags=result.pop("_sales",[])
    if not market or "code" not in result:
        return result
    result["requested_market"]=market
    result["market_status"]="listed" if MARKETS[market][2] in tags else ("unlisted" if tags else "unknown")
    if result["market_status"]!="listed":
        result["status"]="check_market"
        for field in ("unit","values","base","portion"):
            result.pop(field,None)
    return result
