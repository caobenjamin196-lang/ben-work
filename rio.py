"""Editable ingredient hypotheses. Sources indicate examples, not default weights."""
import json
from pathlib import Path
from usda_catalog import product

SOURCES=json.loads(Path(__file__).with_name("rio_sources.json").read_text(encoding="utf8"))
EXTRA={"MX":"https://www.gob.mx/cms/uploads/attachment/file/800692/Brochure_Aguacate_2023__1_.pdf#page=6","BR":"https://www.receitasnestle.com.br/receitas/brigadeiro","PE":"https://www.peru.travel/es/inspirate/papa-a-la-huancaina-orgullo-y-tradicion-de-la-cocina-peruana","CL":"https://www.recetasnestle.cl/recetas/ensalada-a-la-chilena","CO":"https://www.recetasnestle.com.co/index.php/recetas/arroz-y-pollo","VE":"https://www.univision.com/delicioso/perico-exquisitos-huevos-revueltos-de-venezuela"}
MANUAL={"platano":("熟度已确认的大蕉","plátano maduro"),"intestino":("牛小肠","chinchulines"),"membrillo":("榅桲果膏","dulce de membrillo"),
        "colonia":("科洛尼亚奶酪","queso Colonia")}
FOODS={k:(zh,es,None,None,"label required") for k,(zh,es) in MANUAL.items()}
FOODS["fecula"]=("木薯淀粉","fécula de mandioca",[345,1.5,84.5,0],
    "https://morixe.com.ar/productos/f%C3%A9cula-de-mandioca-1kg-2/","Morixe 1 kg · AR · 20 g × 5")
for line in """costilla 170826 牛肋肉去骨生重 costilla_vacuna_sin_hueso_cruda
vacio 168609 瘦牛腹肉生重 falda_magra_cruda
bife 168719 西冷牛排生重 bife_de_chorizo_crudo
morcilla 171618 血肠 morcilla
molleja 170194 牛胸腺生重 molleja_de_corazón_cruda
entrana 172137 去脂横膈膜生重 entraña_magra_cruda
piel 171062 带皮鸡白肉生重 carne_blanca_de_pollo_con_piel_cruda
grasa 171401 猪油 grasa_de_cerdo
levadura 175043 干酵母 levadura_seca
ricota 170851 全脂乳清奶酪 ricota_entera
durazno 168181 糖水黄桃沥干 durazno_en_almíbar_escurrido
mani 172430 花生生重 maní_crudo
vinagre 172240 红酒醋 vinagre_de_vino_tinto
batata 168482 红薯生重 boniato_crudo
zapallo 169295 奶油南瓜生重 zapallo_anco_crudo
zanahoria 170393 胡萝卜生重 zanahoria_cruda
arvejas 170419 青豆生重 arvejas_crudas
untable 173418 奶油奶酪 queso_crema
galletas 172714 巧克力薄饼干 galletas_de_chocolate
almidon 169698 玉米淀粉 almidón_de_maíz
pasas 168164 葡萄干 pasas
porotos 175203 熟白豆 porotos_blancos_cocidos
cordero 172488 羊腿肉生重 pierna_de_cordero_cruda
morron 170108 红甜椒 morrón_rojo
gelatina 169599 无糖明胶粉 gelatina_sin_sabor
dulce 173461 牛奶焦糖酱 dulce_de_leche
bizcochuelo 172706 海绵蛋糕 bizcochuelo
clara 172183 生蛋白 clara_cruda
yema 172184 生蛋黄 yema_cruda
chocolate 170271 黑巧克力 chocolate_negro
espinaca 168462 生菠菜 espinaca_cruda
blandomaiz 169701 白玉米去皮罐装 maíz_blanco_en_conserva
nata 170859 高脂鲜奶油 crema_para_batir
lima 168156 青柠汁 jugo_de_lima
cilantro 169997 香菜 cilantro
cacao 168774 无糖可可粉 cacao_sin_azúcar
aji 170497 鲜辣椒近似 ají_fresco_aproximado
saladas 167942 全麦咸饼干 galletas_saladas_integrales""".splitlines():
    k,code,zh,es=line.split()
    ref=product(code)
    FOODS[k]=(zh,es.replace("_"," "),ref["values"],ref["url"],ref["name"])

# Each entry is a particular variant. Main ingredients are mandatory. Extras are opt-in.
TEMPLATES={}
for line in """Asado|costilla|chorizo morcilla vacio molleja
Asado con cuero|costilla|vacio
Matambre a la leche|vacio leche|ajo parmesano
Morcilla|morcilla|
Chorizo|chorizo|
Pamplona|piel jamon queso|panceta morron aceitunas
Entraña|entrana|ajo
Mollejas|molleja|
Chinchulines|intestino|
Pollo a la parrilla|piel|ajo
Pancho|pan frank|mayonesa mozzarella
Torta frita|harina grasa|levadura
Churros|harina|dulce manteca
Empanada|tapa picada cebolla|huevo aceitunas morron
Pizza|harina salsa|mozzarella levadura aceitunas
Fugazzeta|harina cebolla mozzarella|levadura jamon
Pizza a caballo|harina salsa garbanzo|mozzarella levadura
Bizcochos|harina grasa|levadura leche queso
Medialunas|harina manteca|leche levadura huevo
Pan con grasa|harina grasa levadura|
Ñoquis|papa harina|huevo parmesano salsa
Capeletis a la caruso|harina huevo jamon nata hongos|ricota parmesano manteca leche almidon
Puchero|carne papa|zapallo zanahoria choclo cebolla chorizo
Alfajor|harina manteca dulce|chocolate huevo almidon
Chajá|bizcochuelo durazno nata clara|dulce
Massini|bizcochuelo nata yema|chocolate
Pasteles criollos|harina membrillo|grasa manteca
Martín Fierro|queso membrillo|
Pastafrola|harina manteca huevo membrillo|
Garrapiñada|mani|
Dulce de leche|leche|
Isla flotante|clara|yema leche
Pionono|harina huevo|dulce nata
Panqueques|harina huevo leche|manteca dulce
Queso Colonia|colonia|
Chimichurri|perejil ajo vinagre|aji
Salsa criolla|cebolla morron tomate|vinagre
Provoleta|provo|
Bife de chorizo|bife|
Vacío|vacio|
Tira de asado|costilla|
Cordero patagónico|cordero|ajo
Locro|blandomaiz porotos zapallo|costilla chorizo panceta cebolla
Carbonada|carne zapallo|papa batata choclo zanahoria cebolla tomate
Guiso de lentejas|lentejas cebolla|papa panceta zanahoria chorizo salsa
Curanto|carne papa|cordero piel batata zapallo
Humita|choclo cebolla|queso zapallo leche
Tamales|polenta carne|cebolla grasa huevo
Sorrentinos|harina huevo jamon mozzarella|ricota salsa
Ravioles|harina huevo ricota|espinaca salsa parmesano
Canelones|harina huevo leche ricota|espinaca parmesano salsa
Ensalada rusa|papa zanahoria arvejas mayonesa|huevo
Pizza a la piedra|harina salsa|levadura mozzarella
Chipa|fecula queso huevo|manteca leche
Sopa paraguaya|polenta cebolla queso huevo|leche manteca
Alfajores|almidon manteca dulce|harina huevo
Pastelitos|harina membrillo|manteca grasa
Chocotorta|galletas dulce untable|leche
Dulce de batata|batata|gelatina
Pan dulce|harina huevo manteca levadura|leche pasas chocolate
Guacamole|palta|tomate cebolla lima cilantro aji
Brigadeiro|condensada cacao manteca|chocolate
Papa a la huancaína|papa queso aji|leche saladas huevo aceitunas
Ensalada chilena|tomate cebolla|cilantro
Arroz con pollo|arroz pollo|zanahoria arvejas morron
Perico|huevo tomate cebolla|manteca""".splitlines():
    name,main,extras=line.split("|")
    TEMPLATES[name]=(main,extras)
OTHERS={"MX":"Guacamole","BR":"Brigadeiro","PE":"Papa a la huancaína","CL":"Ensalada chilena","CO":"Arroz con pollo","VE":"Perico"}


def recipe(market,name):
    if market in ("UY","AR") and name in SOURCES:
        return (*TEMPLATES[name],SOURCES[name])
    if OTHERS.get(market)==name:
        return (*TEMPLATES[name],EXTRA[market])
