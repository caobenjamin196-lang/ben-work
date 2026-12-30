"""Manufacturer references, separate from USDA and the model's context."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import io
import math

FIELDS = ("calories", "protein", "carbs", "fat")


@dataclass(frozen=True)
class Label:
    name: str
    zh: str
    slug: str
    unit: str
    base: int
    values: tuple
    sample: int
    brand: str = "Conaprole"
    market: str = "UY"

    @property
    def title(self):
        return self.brand + " " + self.name

    @property
    def url(self):
        if self.slug.startswith("https://"):
            return self.slug
        return "https://www.conaprole.uy/producto/producto-leche-leche-" + self.slug + "/"

    def portion(self, amount):
        if not 0 < amount <= (20 if self.unit == "serving" else 3000):
            raise ValueError("invalid amount")
        return {k: float((Decimal(str(x))*Decimal(str(amount))/self.base).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP)) for k,x in zip(FIELDS,self.values)}

    def description(self):
        return f"{self.title} {self.sample} {self.unit}"


# Checked 2026-12-27. Prefer explicit kcal over inconsistent kJ on the UHT page.
LABELS = (
    Label("Leche larga vida entera", "常温全脂奶", "larga-vida-entera", "ml", 200, (124,6.8,9.7,6.4), 300),
    Label("Leche fresca entera pasteurizada", "巴氏全脂鲜奶", "fresca-entera-pasteurizada", "ml", 200, (115,6.8,9.9,5.4), 200),
    Label("Leche larga vida descremada", "常温脱脂奶", "larga-vida-descremada", "ml", 200, (68,7,10,0), 250),
    Label("Leche en polvo descremada", "脱脂奶粉（干粉）", "polvo-descremada-200g", "g", 18, (64,6.1,9.5,0), 27),
)


# Keep the original four-product benchmark stable across catalog releases.
# Sources checked 2026-12-27. CN menu energy is published in kJ per standard serving.
def cn_menu(name, zh, path, kj, protein, carbs, fat):
    return Label(name, zh, "https://www.mcdonalds.com.cn/product/"+path, "serving", 1,
                 (Decimal(kj)/Decimal("4.184"), protein, carbs, fat), 1, "麦当劳中国", "CN")


CATALOG = LABELS + (
    Label("Dulce de Leche Clásico 970g", "经典牛奶焦糖酱970克",
          "https://www.conaprole.uy/producto/dulce-leche-clasico-970g/", "g", 20, (65,1.6,11,1.6), 30),
    cn_menu("Big Mac", "巨无霸", "Big-Mac%26eqid%3D9b7e633500010c3b0000000264619d12", 2146,27,42,26),
    cn_menu("Spicy Chicken Filet", "麦辣鸡腿汉堡", "Spicy-Chicken-Filet%26", 2029,24,42,24),
)


# Not offered to users. Checked 2026-12-27: the maker's pages show an error where the nutrition table was, so the
# values cannot be verified any more. They only feed the admin's reading test, which draws its own table.
RETIRED = (
    Label("Jamón Cocido", "熟火腿普通版", "https://www.schneck.com.uy/productos/detalle/jamonCocido14",
          "g", 40, (72,4.4,2,5.2), 80, "Schneck"),
    Label("Jamón Cocido Extra", "熟火腿Extra版", "https://www.schneck.com.uy/productos/detalle/jamonCocidoExtra15",
          "g", 40, (92,8.4,0,6.5), 80, "Schneck"),
    Label("Morcilla Dulce", "甜血肠", "https://www.schneck.com.uy/productos/detalle/morcillaDulce90",
          "g", 50, (139,5.1,8.1,9.6), 75, "Schneck"),
)
READING = (CATALOG[4],) + RETIRED


def card(label):
    """Synthetic, high-contrast numerical table. Not a package or a real meal."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB",(920,480),"white")
    pen = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=32)
    pen.text((32,25),label.title,fill="black",font=font)
    pen.text((32,90),f"Porcion: {label.base} {label.unit}",fill="black",font=font)
    for i,(k,v) in enumerate(zip(("Energia","Proteinas","Carbohidratos","Grasas totales"),label.values)):
        y=160+72*i
        pen.line((30,y-9,880,y-9),fill="black",width=2)
        pen.text((32,y),k,fill="black",font=font)
        pen.text((610,y),str(v).replace(".",",")+(" g" if i else " kcal"),fill="black",font=font)
    buf=io.BytesIO()
    img.save(buf,"JPEG",quality=95)
    return buf.getvalue()


def request(label, image):
    # No reference values or expected result in the text request.
    prompt = ("请按图片营养表读取每份数值。" if image else "请独立估计这款乌拉圭产品的每份营养，未知可填 null。")
    prompt += ("只返回 JSON，字段 base 为标签每份数量，unit 为 ml 或 g，"
               "calories 为每份千卡，protein、carbs、fat 为每份克数，total 为实际摄入千卡。"
               "实际使用量为 "+label.description()+"。奶粉按冲调前干粉计算。")
    return prompt, [card(label)] if image else []


def score(label, answer):
    target=label.portion(label.sample)["calories"]
    out={"product":label.name,"target":target,"base_ok":False,"fields_ok":False,
         "math_ok":False,"reported":None,"error_pct":None}
    if not isinstance(answer,dict):
        return out
    def valid(x):
        return type(x) in (int,float) and math.isfinite(x) and 0 <= x <= 50000
    base=answer.get("base")
    total=answer.get("total")
    if valid(total):
        out.update(reported=total,error_pct=round(abs(total-target)*100/target,2))
    if not valid(base) or not base or str(answer.get("unit")).strip().lower()!=label.unit:
        return out
    out["base_ok"]=base==label.base
    out["fields_ok"]=out["base_ok"] and all(valid(answer.get(k)) and abs(answer[k]-v)<0.05
                                              for k,v in zip(FIELDS,label.values))
    if valid(answer.get("calories")) and valid(total):
        out["math_ok"]=abs(answer["calories"]*label.sample/base-total)<=0.51
    return out


def costs(events, ledger, *, accepted=None):
    """Batch costs in USD, including every failed/retried request. None means unknown."""
    def amount(v):
        if type(v) not in (int, float) or not 0 <= v < math.inf:
            raise ValueError("Invalid USD amount")
        return v
    categories=("cloud","storage","network","human_review","other")
    if set(ledger)-set(categories):
        raise ValueError("Unknown batch cost category")
    missing=[k for k in categories if ledger.get(k) is None]
    overhead=sum(amount(ledger[k]) for k in categories if k not in missing)
    model=[0.,0.]
    unpriced=0
    for event in events:
        low,high=event.get("low_usd"),event.get("high_usd")
        if low is None or high is None:
            unpriced+=1
            continue
        if amount(low)>amount(high):
            raise ValueError("Reversed estimate")
        model[0]+=low
        model[1]+=high
    if accepted is not None and (type(accepted) is not int or not 0<=accepted<=len(events)):
        raise ValueError("Invalid completed count")
    total=None if missing or unpriced else [x+overhead for x in model]
    return dict(attempts=len(events),unpriced=unpriced,model_usd=model,missing=missing,
                overhead_usd=overhead,total_usd=total,accepted=accepted,
                per_complete_usd=[x/accepted for x in total] if total and accepted else None)
