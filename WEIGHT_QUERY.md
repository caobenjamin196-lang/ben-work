# 三语食材与实测重量 · 2026-12-29

基于 nutrition-phase1-test 的 89dd29d 干净副本。先运行 git apply --check nutrition-weight-89dd29d.patch，再运行 git apply nutrition-weight-89dd29d.patch。包含前几轮改动，请勿重复叠加。

基础食材页支持单品克重，例如 200克水煮鸡胸、0,25 kg de pechuga de pollo sin piel al horno、150 g de peito de frango grelhado。仅在用户选择候选后预填重量。Agent 仍需传 amount 和 unit，文字重量与结构化字段不一致时返回 clarify。已收录的完整商品名优先匹配。尚不支持任意口语、多品餐解析、杯勺和体积换算。未标明含骨的其他食材仍需手工核实。

350克烤牛肋排先确认可食部分。当前没有核实的烤牛肋排对应条目，不能用炖牛排替代。独立计算器使用同状态总重减废弃部分，若需转换再乘目标整批可食重与起始整批可食重之比。假设食物均匀，整批和单份输入上限3000克。不推算营养素流失，不自动填入日记。不应用跨食材通用出成率。

三语待审核候选增至1137条，包含176条新增非畜禽肉类及1条加工牛肉。覆盖仅计检索入口，不等于语言准确率。USDA FoodData Central SR Legacy CC0。alias_review.csv 中 candidate 均待审核。运行以下命令可重新生成。

    python catalog_sources.py fresh.sqlite > report.json
    python alias_batch.py fresh.sqlite draft.json review.csv
    python -m unittest test_portion_query test_alias_batch test_cut_lookup test_agent test_catalog_sources test_catalog_import test_market_reference test_label_guard test_personal_foods test_flash_eval test_quality test_label_photos test_label_eval test_markets
    python market_benchmark.py

Streamlit 页面只做编译和模拟控件测试，尚未做真实网页验收。
