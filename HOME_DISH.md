# 家常菜估算 · 2026-12-29

在 nutrition-phase1-test 的干净 89dd29d 副本中执行 git apply --check nutrition-six-89dd29d.patch 和 git apply nutrition-six-89dd29d.patch。累计补丁已含前几轮，勿重复应用。仅在隔离测试环境验收。

记录页选择「家常菜」，选菜名、查看做法，按整盘修改克数，再填自己的食用百分比。每个鸡蛋按去壳 50 g 估算，已知净重则优先按克数录入。炒蛋时可改成两次分别填油，只填新加用量。留空为参考值，0 为未放可选配料。食材标明熟重的项目不能直接填生重。蛋炒饭包含米饭，其他菜品配饭另记。输入改动会改变确认控件的标识。只有主动勾选并点保存才调用原有写入流程。保留估算标记、配方克数、来源标记和食用比例。

扩展库见 CN_LIBRARY.md。原六道菜参考量取自项目 data/dishes.json 和 data/recipes.json。营养来自项目 USDA SR28 食材表。不是人群用油均值，不假设统一吸油率。5、10、15 克用油示例不是统计置信区间。默认配方假设全部油随菜吃掉，少量盐和另加酱料未计，不能据此评估钠。过油茄子等明显不同做法请另行核实。对照资料为下厨房 https://www.xiachufang.com/recipe/103727207/ 与舒城县卫健委 https://www.shucheng.gov.cn/public/6626287/38163120.html 。

Agent 预览只读。工具 preview_home_dish 或 POST /v1/home-dishes/preview 使用 preview 权限。先传 {"dish":"西红柿炒鸡蛋"}，先问吃了几成，再按需问用油、鸡蛋、番茄、糖等。只问未知项，用户不知道的保留参考值并说明。传 {"dish":"番茄炒蛋","eggs":3,"oil_steps":[6,4],"grams":{"tomato":200,"sugar":0},"fraction":0.5} 时得到本份 169.45 kcal。不能同时传鸡蛋个数和净重、总油量和分步用油。工具不自动保存，不推断自由文本里的数量。未覆盖菜型可沿用整锅配方预览。

    python -m unittest test_home_dish test_recipe_preview test_portion_query test_alias_batch test_cut_lookup test_agent test_catalog_sources test_catalog_import test_market_reference test_label_guard test_personal_foods test_flash_eval test_quality test_label_photos test_label_eval test_markets

本轮为离线、模拟控件和接口测试，不包含线上部署、真实用户写入和浏览器端验收。
