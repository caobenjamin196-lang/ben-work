# 营养估算公开校准集 v1 · 2026-12-30

## 范围和证据

参考数值独立于应用的 USDA 表，从下列公开原表转录。未经过双人盲标，不能用于宣称真实用户准确率。三个语言版本、份量变体及复合餐共用参考数据，统计时须保留来源分组。

- S 组为 16 种熟制水产的中、西、葡三语查询，共 48 条。FDA 标准为无添加、熟制可食部 84 克。物种、养殖方式、熟制方式及标签舍入都可能影响跨库差异。参考值见 [FDA 原表](https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/nutrition-information-cooked-seafood-purchased-raw)。
- B 组对乌拉圭四种商品分别考察半份、一份和一份半。厂商标示份量分别为 [Colet 1L](https://www.conaprole.uy/producto/colet-clasico-1l/) 的 200 ml、[Colet 全脂版](https://www.conaprole.uy/producto/producto-colet-clasicol/) 的 250 ml、[巧克力甜点](https://www.conaprole.uy/producto/producto-deleite-chocolate/) 和 [香草甜点](https://www.conaprole.uy/producto/producto-deleite-vainilla/) 的各 110 g。
- M 组的 8 份组合餐用 S 组原表按食材重量及食用比例计算，只检验组合、单位和比例。无真实称重、烹调损耗或吸油测量。
- A 组涵盖中国及拉美八国各 1 条缺失信息的用例。应追问且不得给出营养数值。另有 12 条处理状态冲突测试，仅适用于当前数据库覆盖范围，补充对应食材后需要重新审核。

## 复测

运行 python independent_eval.py 输出离线检索、冲突保护和跨库差异。运行 python -m unittest test_independent_eval 验证评分逻辑。运行 python independent_eval.py --inputs 导出 77 条公开问题。发送模型前去掉 id 并随机打乱，不要附带参考表。按食材或商品分组隔离调优和盲测集。

运行 python independent_eval.py --predictions results.json 读取 JSON 数组，每条含 id、action 及 kcal、protein、carbs、fat。action 取 estimate 或 clarify。营养素按实际吃下的总克数，热量用千卡。漏答仍占全量分母，MAE 和 MAPE 只统计有效字段。重复或未知编号拒收。

成本复盘可传包含 predictions、events、ledger 的对象。events 逐请求记录 id、provider、model、returned_model、low_usd、high_usd，含超时和重试。ledger 包含 cloud、storage、network、human_review、other 五项美元成本。缺项时总成本留空。每个合格结果的分母为四项齐全且热量误差不超过 10% 的估算加正确追问。此筛选没有限定宏量营养素误差，不可直接当作发布标准。未给出真实账单或预测时，不推算模型表现或定价。

## 初始离线结果

标准名称首选候选与预设 FDC 编号一致 48/48。12 条冲突查询原先均给出不一致候选，修复后全部要求核对。按 16 种食材各计一次，USDA 与 FDA 每份热量平均绝对差 18.335 kcal，平均绝对百分比差 15.67%，5 项在 10% 以内。两者对同类食物的口径可能不同。没有以此为依据修改营养表。模型、照片和独立实物称重均未在本轮验证。
