# 中餐及拉美八国试算

只用于 nutrition-phase1-test 的干净 89dd29d 副本。使用本轮完整补丁，替代前几版，不要叠加。

    git apply --check nutrition-six-89dd29d.patch
    git apply nutrition-six-89dd29d.patch
    python -m unittest test_regional test_cn_index test_cn_library test_agent test_quality
    python cn_library.py fresh.sqlite

## 入口

记录方式 → 家常菜 → 拉美特色菜。八国各一套示范，按国家、菜品明确选择，界面中文或西语，保留葡语菜名。Agent 调用 regional_menu 和 preview_regional_dish，HTTP 为 POST /v1/latam/preview，需 preview 权限。不会写入饮食记录。委内瑞拉只加入本模块，条码及品牌市场未扩展。

region.csv 及 SQLite 的 regional、regional_food 表列出原料、来源和营养代理。食谱链接支持菜型和制作差异，配料清单为可选的工程模板，未验证家庭平均克数、销量、地域覆盖或实际营养误差。巴西木薯粉使用 TBCA BRC0088B。玉米粉 P.A.N. 和馅饼皮 Doña Petrona 来自西班牙零售版标签，需核对当地包装，不能视为当地商品实测。其他原料用 USDA SR Legacy 近似，生熟状态需符合展示项。不同来源的碳水可能对纤维有不同口径。

## 试算

请求示例为虚构测试量。先传 {"market":"VE","dish":"Arepa reina pepiada"}，核对返回的 required、optional 和 proxies。用户确认后才能传以下参数。

    {"market":"VE","dish":"Arepa reina pepiada","grams":{"maiz":50,"pollo":60,"palta":25,"oil":0,"sugar":0},"fraction":0.5,"checked":true}

各项使用相同批次的可食克数，oil 与 fry 分别为非油炸和油炸的净留油，不重复计。选配项缺失需确认未用。遇到清单外食材或锅内残留无法确认时请保持预览，不能拿本模板直接替代。labels 可以用同名每百克营养数据覆盖代理。字段顺序为 kcal、protein、carbs、fat。

## 评测

regional_inputs.jsonl 为人工编写的 24 条公开诊断题，覆盖三种语言、误配、否定句、未知油量和食用比例。未经过外部人员独立标注，未用来证明实际模型精度。python regional_eval.py 只导出问题，未接入真实记录。--flash 模式仅在已有授权及现有密钥可用时运行。沿用项目已有模型标识，服务端实际返回版本待验。成本沿用 label_eval.costs，缺少账单或模型费用的批次不输出总成本。当前无模型实测。
