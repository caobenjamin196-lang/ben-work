# 三语食材检索 · 2026-12-29

从 nutrition-phase1-test 的 89dd29d 干净副本开始，使用 git apply --check nutrition-lookup-89dd29d.patch 和 git apply nutrition-lookup-89dd29d.patch。包含此前各轮补丁，请勿重复应用。SQLite 为本地参考快照，未对接生产服务。

- python -m unittest test_cut_lookup test_agent test_catalog_sources test_catalog_import test_market_reference test_label_guard test_personal_foods test_flash_eval test_quality test_label_photos test_label_eval test_markets
- python market_benchmark.py --misses
- python catalog_sources.py new.sqlite
- python alias_audit.py new.sqlite new-review.csv

覆盖鸡胸、猪小里脊、五花肉、牛肉末的部分明确表达。按命中词限定状态。冲突或不支持的组合返回空，Agent 标签查询对这些情况返回 clarify。没有自动记账。烹饪方法只作为近似分类，例如水煮鸡胸对应 stewed，烤制和煎烤不能保证实际含油量。未指定皮时鸡胸仍以肉的可食部分作候选。明确脂肪百分比仅支持生牛肉末表中七档，其余需核对。未命中专用语法时仍可能回退普通检索。未实现整句餐食解析。

24 条三语定向正例首选编号由 6 到 24，12 条反例正确返回空由 7 到 12。另测煎烤、油炸和 Agent 接口。该组是开发回归，不用于估算真实用户准确率。八市场相同的 128 条类别提示中首选匹配 119，前五匹配 123，32 条负例全部返回空，修改前后相同。类别提示只匹配词，不代表身份或营养值正确。

alias_review.csv 由 USDA FoodData Central SR Legacy April 2018 (CC0) 描述与项目别名表生成。统计的是按 FDC 编号的直接链接，未计英文全文、其他查询路径和新增部位规则。每行待人工核对，不自动翻译发布，不默认美国商品适用于当地市场。各语言空白列可记录审核后的名称。
