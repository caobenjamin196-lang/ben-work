# 营养预览的依据分级

等级说明这次计算依赖什么资料，不能换算成准确率或统计置信度。营养值、录入授权、用户确认和去重逻辑继续由原流程决定。仅在预览结果附加 quality，不改历史数据或日记结构。

| grade | basis | 核对重点 |
| --- | --- | --- |
| A | manufacturer | 厂商或当地连锁公布的具体规格。核对市场和实际吃下的量 |
| B | database | 标准库条目。核对部位、品种、生熟和净重 |
| C | recipe、personal | 按填入的配料和比例计算，或按自报标签计算。未独立查证标签 |
| D | template、estimated_amount | 配方使用参考量、按个数折重或由 AI 估份量。优先补充消耗量与用油 |
| E | mixed、estimate | 仍有估算项目。核对原包装或明细 |
| null | incomplete | 个人份量、品种或计量依据不完整。不可把整盘、局部能量或候选当成已摄入总量 |

## 接口

读取 quality.text.zh 或 quality.text.es 作为说明。保留原有 status、questions、review、notes 和提示，不可用等级绕过核对。portion_basis 说明数量是 supplied、check_amount、ai_estimate、includes_defaults 或 unresolved。supplied 仅表示收到输入，不证明经过称量。defaults 列出参考配料，reasons 给出核对原因。

例子采用西红柿炒鸡蛋参考配方，食用比例 50%。未提供油量时，oil_comparison 展示整盘用油 5、10、15 克对应本份 117.4、139.5、161.6 千卡。仅调整用油，其余配料和均匀分配假设不变。不能把两端当成实际上下限。无比例时不输出个人对比。

## 验证

运行 python -m unittest test_evidence_grade 进行模拟接口检查。覆盖中餐资料库 780 个配方变体、拉美八国 400 个仅报菜名的案例，以及品牌、单位不符、自填标签、缺失份量、已填零油、杯量和部分能量的区别。测试验证分级逻辑，真实营养误差需用独立数据评测。
