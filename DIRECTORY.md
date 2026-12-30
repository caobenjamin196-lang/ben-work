# 拉美菜品目录 · 2026-12-30

在 nutrition-phase1-test 的干净 89dd29d 副本执行以下命令。本补丁包含前面各轮，不重复叠加。

    git apply --check nutrition-six-89dd29d.patch
    git apply nutrition-six-89dd29d.patch
    python -m unittest test_directory test_regional test_agent test_quality
    python cn_library.py fresh.sqlite

记录方式 → 家常菜 → 拉美特色菜 → 国家 → 菜品。只读，不接触真实日记。新入口优先于 REGIONAL.md 的旧说明，原八道菜的接口仍保留。

## 范围和证据

每国 50 个条目，含正餐、点心、配菜、调味品和饮品。跨国只按忽略大小写和重音的名称去重后为 348 个名称。未合并全部近义词，不代表销量排名。regional_catalog.psv 存放 392 个新增名称、提问分类及检索线索，旧八道来自 latam_recipes.py。线索由公开菜单、食谱、百科和检索摘要匹配，可能仅出现名称，不能证明当地起源或份量。160 个国家条目有可改的配料模板，含乌拉圭和阿根廷各 50 个，其余六国各 10 个。8 个条目有主料需要额外标签。没有自动设置克数，配料对应项是工程估算。所有条目统一由 SQLite regional_catalog 和 six-directory.csv 列出。未做独立实物称重及图片盲评。

## 数据来源与使用

- 家庭配料模式可手填食材与同状态每百克标签。确认原料、烹调前后状态、额外酱汁和食用比例。未填写的可选项按未用处理。油炸和煎炒净留油分别填写，不重复使用锅内总油量。不能核实净留油时保持待确认。缺少预设模板时不凭菜名补全配料。
- 餐厅模式要求提供确切的当地同款每 100 克营养数据、来源、整份可食重量、实际比例。无法取得数据时不输出份量估算。用户输入的来源不会自动核验。
- 连锁品牌模式另需品牌与规格。两条已核对的厂家包装样本见 regional_brand 和 brands.csv。只有国家、菜名、具体 SKU 匹配且确认后才换算。两者为包装食品，不代表已建立连锁餐厅产品库。新增品牌样本由单独的已核对品牌入口提供，见 RIO.md。三种模式互斥，不能把整份标签与配料加在一起。

## Agent

regional_directory(market) 返回对应国家菜名和是否有模板。preview_directory_entry 对应 POST /v1/latam/catalog/preview，使用 preview 权限。按国家和原名查询，不能直接传包含否定或计划的整句话。先请求 {"market":"UY","dish":"Fainá"} 获取提问和选项。用户明确确认后可提交以下合成样本。

    {"market":"UY","dish":"Fainá","context":"home","grams":{"garbanzo":100,"oil":5,"sugar":0},"fraction":0.5,"checked":true}

    {"market":"AR","dish":"Dulce de leche","context":"chain","sku":"Tregar Clásico 200 g","size_g":40,"fraction":0.5,"checked":true}

自报餐厅标签用 context=restaurant，reference 填信息出处，label 填每 100 克 kcal、protein、carbs、fat。品牌模式可用 brand 和同样的 label、reference 数据，不能与 sku 混填。当前目录测试验证权限、份量算术和缺项处理，未调用在线模型，不能据此报告模型精度或全成本。
