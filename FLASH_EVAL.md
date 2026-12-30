# 营养评测操作说明 · 2026-12-28

基线为 nutrition-phase1-test 的 89dd29d108793bf272c2e07ab9effb86084047d3。只用于测试分支，无需数据库账号。文件不含用户日记、照片、密钥或模型原始回复。

## 离线复现

```sh
python -m unittest test_flash_eval test_quality test_label_photos test_label_eval
python flash_eval.py
python flash_eval.py --baseline
python flash_eval.py --photo-replay
python flash_eval.py --dishes
python market_benchmark.py
```

- 默认只查本地食材候选。12 个生鲜样本的参考值从 FDA 公布的果蔬份量表独立摘录，3 个品牌样本来自乌拉圭厂商公开资料，来源 URL 和份量保存在 CASES。未经过第二位标注人复审。厂家配方随版本变化，评测快照不进入食品库。
- baseline 比较人工核对的 USDA 编号与 FDA 公布的取整数据。12 例平均绝对偏差 3.07 kcal，平均绝对百分比偏差 8.45%，其中 10 例不超过 10%。低热量项目的百分比易放大。黄瓜相差 4.85 kcal，相对偏差为 48.5%。这些是参考表之间的差值。
- photo-replay 读取现有中乌 20 张照片的人工标注，选首列，分别改动单位、能量、脂肪及蛋白质。silent 表示错误未触发当前营养数值校验。零能量不参与十倍放大，原本缺失脂肪的条目不参与加一。受控错误不能用于估算模型真实错误率。真实照片仍需管理员在原有入口选择同一批有权使用的图片。不要用其他图片冒充这些编号。
- dishes 是每国 60 个手工整理的菜名检索场景。按市场保留重名菜，未提供销量、份量或能量标注。查询首项仅供人工复核，不可把 38 条候选当作命中，或把 442 个空结果当作模型错误。另有 160 个已有调试场景，两组不可合并成独立盲测成绩。

## 可选的 Flash 评测

离线命令不会读取密钥或联系模型。只有具备现有授权、费用预算和 DEEPSEEK_API_KEY 时，才单独运行以下命令。此脚本独立于 Streamlit 每日额度，不自动执行，不重试，不切换服务商。品牌组 3 次，生鲜组 12 次。首次可只跑品牌组。提示中只有品名和用量，不含目标值。

```sh
python flash_eval.py --flash brand
python flash_eval.py --flash ingredient --ledger costs.json
```

costs.json 示例，数值为该批次分摊的美元总额。缺失保留 null，只有确认确实无费用时才填 0。

```json
{"cloud":null,"storage":null,"network":null,"human_review":null,"other":null}
```

模型用量按项目已有的 Flash 费率上下界估算。成功和失败请求均计入，缺少用量时 unpriced 增加，未计价或缺任一分摊项时 total_usd 与 per_complete_usd 均为 null。后者按四字段都有有效数字的条数分摊，不能解读成每个正确样本的成本。单位成本不等于订阅价格。

每项误差为模型值减参考值。kcal_count 为有效热量条数，complete 为四项均完整的条数，attempted 含失败。MAE 按各字段有值的条目计算，MAPE 仅含有热量值的样本。必须同时查看缺失与错误，单独报告品牌组和生鲜组。模型路由按返回名记录，服务未回传模型版本时现有计量层沿用请求名。

## 八市场公开校准 · 2026-12-29

python market_reference.py 离线核对 9 份厂家资料。数据快照和出处见 market_reference.py。中国巨无霸与既有目录重叠。墨西哥只核实能量，智利总糖不代替总碳水，阿根廷与乌拉圭的非显著含量不当作精确零。四项齐全的 5 份才比较完整换算。按单字段有效数统计误差。不可用 9 作为完整四项命中率的分母。未双人复核，不用于盲测或自动记账。

有现成密钥且预算允许时，python flash_eval.py --flash market 可单独请求 9 次。complete 在此组指四项均有参考值且预测有效，per_complete_usd 按上述可完整评估条数分摊全组费用。缺少费用时保留未知。使用 python -m unittest test_market_reference test_label_guard 复查市场与标签防错。
