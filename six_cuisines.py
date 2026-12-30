"""Editable variants for six regional menus. No guessed gram weights."""
import json
from pathlib import Path
from usda_catalog import product

SOURCES=json.loads(Path(__file__).with_name("six_sources.json").read_text(encoding="utf8"))
FOODS={}
for line in """pina 169124 生菠萝 piña_fresca
negros 173735 熟黑豆 frijoles_negros_cocidos
cocoseco 170170 无糖干椰蓉 coco_seco_sin_azúcar
cocoleche 170172 椰浆 leche_de_coco
coco 170169 鲜椰肉 pulpa_de_coco
camaron 175179 生虾仁 camarón_crudo
corvina 175142 生海鲈近似 pescado_blanco_crudo
albahaca 172232 罗勒 albahaca
cerdo 167818 猪腰脊带脂生重 lomo_de_cerdo_crudo
mechada 168610 熟炖瘦牛腹肉 falda_magra_cocida
maizcocido 168525 熟玉米粒 maíz_dulce_cocido
verdeo 170005 青葱 cebolla_de_verdeo
seca 170604 风干牛肉近似 carne_seca_aproximada
granados 173736 熟花豆 porotos_cocidos
verde 169961 生四季豆 porotos_verdes_crudos
picanha 173062 生带脂臀腰盖肉 picanha_crua
muslo 172385 带皮生鸡腿 carne_de_muslo_con_piel_cruda
polvo 172803 泡打粉 polvo_de_hornear
arvejascocidas 170102 熟豌豆 arvejas_cocidas""".splitlines():
    k,code,zh,es=line.split()
    ref=product(code)
    FOODS[k]=(zh,es.replace("_"," "),ref["values"],ref["url"],ref["name"])
# Entries are keyed by country even where two dishes have the same spelling.
VARIANTS={}
for line in """MX|Tacos al pastor|cerdo tortilla|pina cebolla cilantro aji lima
MX|Quesadillas|tortilla queso|hongos pollo salsa
MX|Chiles rellenos|aji queso|huevo harina salsa cebolla
MX|Esquites|maizcocido|mayonesa queso lima aji manteca
MX|Churros|harina|manteca huevo chocolate
MX|Arroz con leche|seco leche|condensada pasas
MX|Huevos rancheros|huevo tortilla tomate|cebolla aji negros palta
MX|Frijoles refritos|feijao|grasa cebolla queso
BR|Feijoada|negros cerdo|linguica panceta arroz couve mandioca
BR|Pão de queijo|fecula queso huevo|leche parmesano
BR|Arroz carreteiro|seco seca|cebolla ajo tomate panceta
BR|Picanha|picanha|ajo
BR|Coxinha|harina pollo crumb|huevo leche manteca untable
BR|Beijinho|condensada cocoseco|manteca
BR|Bolo de cenoura|zanahoria harina huevo|polvo chocolate condensada manteca
BR|Farofa|mandioca|manteca cebolla panceta huevo
PE|Ceviche|corvina lima cebolla|aji cilantro batata maizcocido
PE|Pollo a la brasa|muslo|ajo soja vinagre papa
PE|Arroz chaufa|arroz huevo soja|pollo cerdo verdeo
PE|Arroz con pollo|seco muslo cilantro|arvejas zanahoria morron cebolla
PE|Tallarines verdes|pasta albahaca espinaca|queso leche ajo parmesano
PE|Chupe de camarones|camaron papa leche|huevo queso seco choclo cebolla
PE|Papa rellena|papa picada|huevo cebolla aceitunas harina pasas
PE|Arroz con leche|seco leche|condensada pasas
CL|Completo italiano|pan frank palta tomate mayonesa|
CL|Barros Luco|pan carne queso|manteca
CL|Barros Jarpa|pan jamon queso|manteca
CL|Chacarero|pan carne verde tomate|aji mayonesa
CL|Empanada de pino|harina picada cebolla|grasa aceitunas huevo pasas
CL|Porotos granados|granados zapallo choclo|cebolla albahaca ajo
CL|Leche asada|huevo leche|condensada
CL|Arroz con leche|seco leche|
CO|Arepa de huevo|maiz huevo|
CO|Arepa de choclo|choclo queso|leche manteca maiz
CO|Arroz con coco|seco cocoleche|coco pasas
CO|Papas chorreadas|papa tomate cebolla queso|crema verdeo
CO|Changua|leche huevo verdeo|cilantro pan
CO|Caldo de costilla|costilla papa|cilantro cebolla
CO|Buñuelos|queso almidon|fecula huevo leche polvo
CO|Bandeja paisa|arroz feijao huevo carne|cerdo palta chorizo maiz
VE|Pabellón criollo|mechada arroz negros platano|cebolla tomate morron
VE|Cachapa|choclo|queso leche manteca huevo
VE|Tequeños|harina queso|huevo manteca
VE|Arepa dominó|maiz negros queso|manteca
VE|Arepa pelúa|maiz mechada queso|manteca
VE|Quesillo|huevo condensada leche|
VE|Arroz con leche|seco leche|condensada
VE|Guasacaca|palta cilantro vinagre|cebolla ajo perejil morron""".splitlines():
    m,n,main,extra=line.split("|")
    VARIANTS[m,n]=(main,extra,SOURCES[m][n])
