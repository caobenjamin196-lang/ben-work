# 第二轮食品来源审核 · 2026-12-29

基于 nutrition-phase1-test 的 89dd29d。解压交付包后在该版本干净副本中用 git apply --check nutrition-sources-89dd29d.patch 核对，再用 git apply nutrition-sources-89dd29d.patch 应用。已含前三份评测改动和第一轮导入器，不应叠加旧补丁。在仓库目录执行以下命令。

    python catalog_sources.py new-review.sqlite > report.json
    python -m unittest test_catalog_sources test_catalog_import test_market_reference test_label_guard test_personal_foods test_flash_eval test_quality test_label_photos test_label_eval test_markets

## 参考库

本地已有的 USDA FoodData Central, SR Legacy, April 2018 经仓库预处理后保留 7793 行。来源 https://fdc.nal.usda.gov/ ，CC0 1.0。未重新下载原始档案。锁定压缩快照摘要，变化时先核对版本和预处理规则。旧库是 USDA SR28，字段与描述差异保留原值。数据库独立于销售地 SKU、真实日记和线上搜索，输出文件必须不存在。

reference_food 保存每 100 g 的 kcal、蛋白质、碳水、脂肪和 FDC 链接。eligible_reference 仅展示 7591 条初筛候选，含美国特定食品，不代表八国当地配方。186 条触发能量复核，规则为与 4/4/9 估算相差超过 8 kcal 且超过所列热量的 22%。酒精、膳食纤维及特殊能量系数可能导致正常差异。另有 16 条同编号跨版本差异。可在 SQLite 执行以下查询，核对描述、单位和制备状态后再判断是否迁移。

    SELECT * FROM reference_food WHERE review IS NOT NULL;
    SELECT l.name,l.ndb,l.old_description,f.description,l.old_values,
           f.kcal,f.protein,f.carbs,f.fat,l.differences,f.source
    FROM legacy_review l JOIN reference_food f ON f.fdc=l.fdc
    WHERE l.differences!='';

## 授权与范围

- USDA 官方说明为公有领域，保留来源与数据版本。https://fdc.nal.usda.gov/
- Open Food Facts 的 ODbL 采用署名和相同方式共享条件。本次没有导入或合并。未来须评估使用及再分发方式，图片另审。https://support.openfoodfacts.org/help/en-gb/12-api-data-reuse/94-are-there-conditions-to-use-the-api
- 中乌等八市场的九条厂家校准样本保留作测试，五条四项齐全。未取得批量再分发依据，不写入商品库。report.json 的 released_skus 仅为本批新增发布量。样本不是市场覆盖率，未导入时不计算重复率。
- 中国食物成分表、乌拉圭本地资料、阿根廷 SARA、巴西 TBCA/TACO 等仍待逐份核对版本、用途和许可。秘鲁 CENAN 所查目录未标明许可，不能外推至其他资料。https://catalogo.datosabiertos.gob.pe/dataset/tablas-de-referencia-cenan
