# 第一轮食品库导入 · 2026-12-29

在 nutrition-phase1-test 离线执行。命令使用独立测试数据库。不要把数据库、原始商品文件或测试答卷提交到公开仓库。

    python catalog_import.py demo.sqlite --load catalog_example.csv
    python catalog_import.py demo.sqlite --undo 1
    python -m unittest test_catalog_import
    python bench_catalog.py

撤销时换成实际返回的 batch 编号。仅撤下该批新增记录，历史、隔离原因和重复行保留。重复行不自动晋升，如撤销原批次需重新导入。整批读入失败时事务取消。current_candidates 只显示每个市场每个商品最新有效版本。entries 中可按 batch、line、reason 查看隔离明细。尚未连接生产查询、用户食品或日记。

## 字段与边界

按样例表头传 UTF-8 CSV、JSON 对象数组、JSONL 或 XLSX 活动工作表（可选依赖 openpyxl，单元格用文字或数值）。授权 API 可将映射好的字典迭代器交给 ingest。当前不请求外部 API。大文件推荐 CSV 或 JSONL，JSON 数组会整体载入。只导入已脱敏且有使用权的数据，原始行会保留在本地。

market 使用八国代码。brand、name、pack 要填清规格。gtin 可空，有值必须为文本，保留前导零。按市场、补齐至14位的有效条码及配方生效日 version 去重。无条码时按规范化品牌、品名、规格匹配，不能跨语言或跨有无码自动合并。相同版本数值冲突后到行隔离，首条仍是待审核候选。日期均为 YYYY-MM-DD。

base 是营养基准量，unit 为 g、ml 或 serving（仅接受一份）。energy_unit 为 kcal 或 kJ。protein、carbs、fat 为同列克数。标准化为每100克、每100毫升或每份。营养素与能量偏差超过 8 kcal 和 22% 两项阈值则隔离。酒精、糖醇等需另行复核。异常隔离不代表产品有误。

source 填公开 HTTPS 网址，license 填授权依据，verified 填核验日，grade 由审核人员填写，A 为官方或厂家，B 为已审核数据库。程序只检查字段，不核实授权真伪。样例为虚构数据。禁止未经复核直接发布。

## 验证

本机两次 CSV 各 50,000 条合成记录，分别 1.873 和 1.673 秒，第三次重复 50,000 条 1.782 秒。含文件读取和提交，不含生成文件。撤销后有效候选由 100,000 恢复至 50,000。未测试并发或真实商品覆盖。
