"""Explicit inputs for unresolved products and cooking steps. No retention coefficients."""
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
