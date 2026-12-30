# 整锅配方试算 · 2026-12-29

仅在 nutrition-phase1-test 的干净 89dd29d 副本执行。累计补丁已含此前开发内容，旧补丁不要叠加。

    git apply --check nutrition-recipe-89dd29d.patch
    git apply nutrition-recipe-89dd29d.patch
    python -m unittest test_recipe_preview test_portion_query test_alias_batch test_cut_lookup test_agent test_catalog_sources test_catalog_import test_market_reference test_label_guard test_personal_foods test_flash_eval test_quality test_label_photos test_label_eval test_markets

网页依赖新增 Pydantic 2。接口测试另需原有 Agent 环境，包括 FastAPI、httpx、mcp。网页入口在记录页的标签来源、基础食材、整锅配方与饮品试算。中文和西语界面，支持部分中西葡食材文本。仅预览，不写日记。网页未在真实 Streamlit 会话中验证。

## 试算流程

每行一个食品，按同一批实际用量填写，不要混合多餐或购物计划。示例为 200克熟米饭、100克生胡萝卜、橄榄油10克、5克酱油。依次核对 FDC 编号 168878、170393、171413、174277，确认已核对额外用油与调料，份额选 50%。本例整锅 392.05 kcal，半份按未舍入值计算，保留两位小数采用最接近偶数的舍入。来源为 USDA FoodData Central SR Legacy 2018，CC0。

MCP 工具 preview_recipe 和 POST /v1/recipes/preview 需要 preview 权限。第一轮仅传 text，可附 market。第二轮使用完全相同的 text 和 market，choices 的键为返回的从零开始的索引，值为原样 fragment 及用户选定的 fdc（形如 FDC:168878）。fraction 是大于零且不超过 1 的实际食用比例，extras_checked 仅在核对后设为 true。缺信息时返回 clarify，禁止把未完成的试算当作完整摄入。每条最多返回五个候选，最多20条。明确确认后也不自动保存。分隔符包括换行、中文标点、部分连词；优先换行，仍需人工核对拆分。未覆盖任意品牌、件数、体积、无分隔符长句或复杂否定。默认整锅均匀分配，不估计剩油或烹饪损耗。

饮品单独处理。preview_drink 或 POST /v1/drinks/preview 接收 label_kcal_per_100ml 加 consumed_ml，或者只接收 ethanol_g。后者仅给出纯乙醇贡献，total_kcal 为空。不能把酒液毫升数当作纯乙醇克数，不叠加整杯标签与酒精热量。乙醇折算参考 EU 1169/2011 Annex XIV，https://eur-lex.europa.eu/eli/reg/2011/1169/oj 。

随附数据库及清单用于离线复核，不代表已上线。压缩包中唯一需应用的补丁为 nutrition-recipe-89dd29d.patch。
