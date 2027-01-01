"""Explicit inputs for unresolved products and cooking steps. No retention coefficients."""
from decimal import Decimal
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator

FIELDS=("kcal","protein","carbs","fat")
RULES={
    "过油":"只计留在食物中的油，不能直接填油锅总量。",
    "干煸":"核实是否先过油，后加油不要重复计入。",
    "红烧":"确认额外放糖及实际吃下的酱汁，酱料另算。",
    "勾芡":"另加的干玉米淀粉按干重，水不计，已在配方内的不重复加。",
    "油炸":"核实裹粉及净留油量。油锅投入量不等于摄入量。"}
LABELS=("过油","干煸","红烧","勾芡","油炸")
ES=("Aceite retenido","Salteado en seco","Braseado","Espesado","Fritura")
FRIED={"过油","干煸","油炸"}


class Label100(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False)
    kcal:float=Field(ge=0,le=930)
    protein:float=Field(ge=0,le=100)
    carbs:float=Field(ge=0,le=100)
    fat:float=Field(ge=0,le=100)

    @model_validator(mode="after")
    def check(self):
        if self.protein+self.carbs+self.fat>102 or self.kcal+10<8*self.fat+3*self.protein:
            raise ValueError("check per-100g units")
        return self


def label_panel(st,tr,key):
    vals=[st.number_input(tr(zh,es),0.,930. if i==0 else 100.,value=None,key=key+x)
          for i,(x,zh,es) in enumerate(zip(FIELDS,["千卡","蛋白质 g","碳水 g","脂肪 g"],
                                            ["kcal","Proteína g","Carbohidratos g","Grasa g"]))]
    if None in vals:
        return None
    return Label100(**dict(zip(FIELDS,vals)))


OilGrams = Annotated[float, Field(strict=True, ge=0, le=3000, allow_inf_nan=False)]


class OilBalance(BaseModel):
    """Batch estimate for added cooking oil only. No automatic absorption rate."""
    model_config = ConfigDict(extra="forbid", strict=True)
    additions_g: list[OilGrams] = Field(min_length=1, max_length=6)
    recovered_g: OilGrams

    @property
    def net(self):
        retained = sum(Decimal(str(x)) for x in self.additions_g) - Decimal(str(self.recovered_g))
        if not 0 <= retained <= 300:
            raise ValueError("check recovered oil and batch amount")
        return float(retained)

    @model_validator(mode="after")
    def validate_balance(self):
        _ = self.net
        return self

    def summary(self):
        return dict(**self.model_dump(), retained_g=self.net)


def oil_panel(st, tr, prefix):
    st.caption(tr("只填每次新加的油。锅里沿用的油不重复填。最后只扣能单独量出的未食用油，不扣肉汁、汤水或肉里煸出的脂肪。",
                  "Ingresá solo aceite nuevo en cada paso. Restá solo el aceite añadido que recuperaste aparte, sin caldo, agua ni grasa de la carne."))
    count=st.number_input(tr("加油次数","Veces que agregaste aceite"),1,6,value=2,key=prefix+"times")
    steps=[st.number_input(tr(f"第 {i+1} 次新加油 g",f"Aceite nuevo, paso {i+1} (g)"),
                           0.,3000.,value=None,key=prefix+str(i)) for i in range(count)]
    left=st.number_input(tr("未食用的剩油 g（确实没有填 0）","Aceite recuperado (g), 0 si no quedó"),
                         0.,3000.,value=None,key=prefix+"left"+str(count))
    if None in steps or left is None:
        st.info(tr("请补齐用量。剩油不清楚时可关闭此选项，直接估计整盘净留油。",
                   "Completá los datos. Si no sabés cuánto sobró, desactivá esta opción y estimá el aceite retenido."))
        return None
    try:
        balance=OilBalance(additions_g=steps,recovered_g=left)
    except ValueError:
        st.warning(tr("剩油不能超过新加油量，整盘净留油需在 0 到 300 克之间。",
                      "El sobrante no puede superar lo agregado. El aceite retenido debe estar entre 0 y 300 g."))
        return None
    st.caption(tr("整盘估计净留油 ","Aceite retenido estimado en la receta ")+f"{balance.net:g} g")
    return balance
