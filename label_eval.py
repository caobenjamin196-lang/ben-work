"""Uruguay manufacturer references, separate from USDA and the model's context."""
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

    @property
    def url(self):
        return "https://www.conaprole.uy/producto/producto-leche-leche-" + self.slug + "/"

    def portion(self, amount):
        if not 0 < amount <= 3000:
            raise ValueError("invalid amount")
        return {k: float((Decimal(str(x))*Decimal(str(amount))/self.base).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP)) for k,x in zip(FIELDS,self.values)}

    def description(self):
        return f"Conaprole {self.name} {self.sample} {self.unit}"


# Checked 2026-12-27. Prefer explicit kcal over inconsistent kJ on the UHT page.
LABELS = (
    Label("Leche larga vida entera", "常温全脂奶", "larga-vida-entera", "ml", 200, (124,6.8,9.7,6.4), 300),
    Label("Leche fresca entera pasteurizada", "巴氏全脂鲜奶", "fresca-entera-pasteurizada", "ml", 200, (115,6.8,9.9,5.4), 200),
    Label("Leche larga vida descremada", "常温脱脂奶", "larga-vida-descremada", "ml", 200, (68,7,10,0), 250),
    Label("Leche en polvo descremada", "脱脂奶粉（干粉）", "polvo-descremada-200g", "g", 18, (64,6.1,9.5,0), 27),
)


def card(label):
    """Synthetic, high-contrast numerical table. Not a package or a real meal."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB",(920,480),"white")
    pen = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=32)
    pen.text((32,25),"Conaprole "+label.name,fill="black",font=font)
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


def costs(events, ledger):
    """Missing costs remain unknown. All ledger amounts cover the same period in USD."""
    categories=("cloud","storage","network","human_review","other")
    priced=[e for e in events if e.get("low_usd") is not None and e.get("high_usd") is not None]
    missing=[k for k in categories if ledger.get(k) is None]
    overhead=sum(float(ledger[k]) for k in categories if k not in missing)
    if any(not math.isfinite(float(ledger[k])) or float(ledger[k])<0 for k in categories if k not in missing):
        raise ValueError("invalid cost")
    model=[sum(e[k] for e in priced) for k in ("low_usd","high_usd")]
    unpriced=len(events)-len(priced)
    return dict(attempts=len(events),unpriced=unpriced,model_usd=model,missing=missing,
                total_usd=None if missing or unpriced else [x+overhead for x in model])
