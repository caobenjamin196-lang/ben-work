# 多语言候选筛选 · 2026-12-29

在 nutrition-phase1-test 的干净 89dd29d 副本执行 git apply --check nutrition-weight-89dd29d.patch 和 git apply nutrition-weight-89dd29d.patch。本补丁累计包含前几轮代码。无需叠加旧补丁。

食品来源为 USDA FoodData Central SR Legacy (2018-04, CC0)。不修改原始食品数据或用户记录。普通搜索仍使用旧路径。基础食材页面和 Agent 标签查询可用加号或间隔号组合精确标签，例如 鸡肉+翅+生、pollo+ala+crudo、frango+asa+cru。筛选范围仅限本批新增候选，所有词须在同一语言中匹配。界面最多显示40项，Agent 默认15项。候选不直接记账，需对照英文部位、等级和做法。各地分切方法可能不同。

对 7591 条初筛食品，原有三语字典覆盖 732 条。对余下 6859 条，仅在每个英文片段都能在受控词表找到且完整标签无编号冲突时生成候选。1137 条生成三语标签，5722 条尚无完整候选。两类都需要复核。alias_review.csv 的 candidate 表示待审候选，missing_terms 表示缺少词条。修改 alias_terms.psv 前应查证专业用语；不把机器生成结果直接写入旧别名表。检索回查验证的是编号一致性，不验证翻译准确性。

    python catalog_sources.py fresh.sqlite > report.json
    python alias_batch.py fresh.sqlite draft.json review.csv
    python -m unittest test_alias_batch test_cut_lookup test_agent test_catalog_sources test_catalog_import test_market_reference test_label_guard test_personal_foods test_flash_eval test_quality test_label_photos test_label_eval test_markets
    python market_benchmark.py

新增候选按部位和属性组合生成，未调用在线模型。网页未做实际浏览器验收。
