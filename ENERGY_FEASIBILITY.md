# 商用前能量校准可行性核查 · 2027-01-01

**决定** 先测“能否提前发现一次值得确认的偏差”，暂缓自动更改维持热量。保留现有趋势页的“记录摄入参考”表述。仓库仅含公开组均值及模拟数据。没有取得个体研究资料或额外授权。

## 数据源筛选

| 数据源与出处 | 能回答的问题 | 限制和使用决定 |
|---|---|---|
| [CALERIE 2 研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC13218615/) · [申请入口](https://calerienetwork.org/database-and-samples/) | 220 人随机分组，试验两年。访视期六天饮食记录，双标水、体重及身体成分。可研究自报偏差 | 访视不等于连续日记。个体数据向 NIA 申请，先核准研究资质、用途、伦理与协议。无商用许可结论 |
| [IAEA DLW](https://www.dlwdatabase.org/) · [申请说明](https://www.iaea.org/resources/hhc/nutrition/databases/double-labelled-water-dlw/how-to-request) | 期间平均总能量消耗参考。官网介绍超过七千次测量，不等于独立用户数 | 需研究方案。先核对同人重复测量、饮食日记和日期是否可匹配。未获准 |
| [NHANES](https://wwwn.cdc.gov/nchs/NHANES/tutorials/dietaryanalyses.aspx) · [协议](https://www.cdc.gov/nchs/policy/data-user-agreement.html) | 人群饮食分布与记录偏差的背景，一至两次 24 小时回顾 | 仅统计分析与报告，禁止识别个人。不能验证个人连续预测 |
| [PMData 论文](https://cms.simula.no/sites/default/files/publications/files/3339825.3394926.pdf) | 小样本体重、活动及餐次自报。缺少独立能量真值 | 论文标 CC BY-NC 4.0，本商业项目不导入 |
| [Nutrition5k](https://github.com/google-research-datasets/Nutrition5k) | 5006 个餐盘，图像、配料质量和营养。可辅助做视觉对照 | 官方允许商用，使用前落实署名、许可链接与变更说明。加州食堂不能代表中乌家庭菜 |
| [USDA FDC](https://fdc.nal.usda.gov/api-guide/) | 食材成分计算 | CC0，保留出处和版本。不能证明份量和消耗 |
| [Food-101](https://data.vision.ee.ethz.ch/cvl/vision2/datasets_extra/food-101/) | 101 类、101000 张分类图片 | 不提供称重真值。未确认商业图像权利，不引入 |

## 离线复现

仓库根目录运行 `python3 energy_feasibility.py` 和 `python3 -m unittest test_energy_feasibility`。仅用 Python 标准库和现有 nutrition_quality.py。可在 Mac 上由本地 Python 复跑。OpenClaw 仅在执行路径证实后负责调度，返回版本、退出码和汇总，不接触用户日记或研究个体数据。

1. 用已发表组均值核算能量平衡法估计摄入减自报摄入，再除以前者。限制组和对照组基线分别相差 307、370 千卡/天，12 个月时为 333、253。不能拿组均值给个人补热量。双标水测消耗，推算摄入还涉及身体储能变化。没有复算受试者层面的误差或显著性。
2. 两种假设下，30 和 90 天均完整记录每天 2000 千卡且体重稳定。分别假设另有 0 或 300 千卡未记录，现有程序都返回 2000。这验证观测信息不足，不能推出真实消耗，不能估计漏记发生率。
3. [摄入变化研究](https://pubmed.ncbi.nlm.nih.gov/21562087/) 与 [长期体重模型验证](https://pubmed.ncbi.nlm.nih.gov/29635495/) 提示需区分组均值、个人误差和预测周期。不能把某个天数当作自动调参依据。

## 最小验证和停止条件

- 先验证记录纠错。经另行同意后，用独立称重或包装核对保留答案，同一餐随机分配“直接复用最近份量”和“只问一次是否与上次相同”，分人交叉平衡顺序。保存提示前后误差、耗时、追问、放弃和修正次数。缺答保留在分母。小样本只评估流程。
- 长期试验另设两条终点。趋势用未来七日体重中位数对照最近七日中位数和简单趋势。能量消耗需同期独立参考，对照预先冻结的通用公式。没有独立消耗参考就只报告体重预测，不给出代谢准确率。
- 先隔离未见过的用户，再按人按时间划分。固定窗口、版本、缺失策略和基线后揭盲，按人汇总绝对误差、偏差、覆盖率和不确定性。不得将同一批日记反推的消耗同时作答案。若改善无法复现或负担增加，保留简单方案，停止扩大训练。
