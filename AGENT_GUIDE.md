# 饮食日记 · Agent 接入第一版

适用 ben-work 的 nutrition-phase1-test 分支。在仓库根目录运行。不要把本地测试服务公开，也不要在测试对话里提供真实用户数据。

## OpenClaw 本地演示

先在独立虚拟环境中完成下方验证。openclaw-demo.example.json 是配置片段，只合并 mcp.servers.nutrition_demo，保留其他服务。将两个绝对路径替换为实际虚拟环境解释器和仓库脚本路径。官方文档见 https://docs.openclaw.ai/tools/mcp 。默认只展示厂商标签查询、预览和汇总工具。演示进程启动临时 SQLite 和本机随机端口，不访问日记云库，重启清空。仅在模拟测试时扩展工具白名单。配置示例未在用户机器上实测。

## 验证
使用 Python 3.11 或 3.12 和独立虚拟环境。

```sh
python -m pip install -r requirements-agent.txt
python -m unittest test_nutrition test_agent test_agent_ledger test_agent_inbox
python smoke_agent.py
```

最后一项启动临时 SQLite、回环地址 API 和 stdio MCP 客户端，结束后关闭并删除样例数据。请保持 8765 端口空闲。不要用 python -O。

测试不连接真实用户。

## 本地试点

只在可信的单用户环境运行。独立进程启动命令为 uvicorn agent_api:configured --factory --host 127.0.0.1 --port 8765 --no-access-log。不要把端口公开。服务端 AGENT_STORE 设为 demo，AGENT_DEMO_DB 指向私有 SQLite 文件。AGENT_GRANTS 是 JSON 对象，键为每个 Agent 独有的高熵随机令牌的 SHA-256 小写十六进制摘要，值为如下格式。用 secrets.token_urlsafe(32) 生成随机令牌。只在私有配置中保存，禁止提交到仓库。删除授权后重启服务使其失效。

```json
{"uid":"demo","agent":"openclaw","expires":"2027-01-01T00:00:00+00:00","scopes":["preview","summary:read"]}
```

支持 stdio 的客户端使用虚拟环境中 Python 的绝对路径作为 command，args 仅放 agent_mcp.py 绝对路径。仅向该子进程提供 DIARY_TOKEN 原始令牌。试点先只读。单独开启 meals:write、exercise:write 后才可分别写入。不同账号、不同 Agent 分配不同令牌。一个请求使用一个 UUID，重试复用原 UUID。描述或分量变化使用新 UUID。日期只接受过去一年到今天，超出返回 422。不同 UUID 不能自动识别为同一顿。

| MCP | HTTP | 约定 |
|---|---|---|
| lookup_food_label | POST /v1/labels/lookup | 包装食品先查标签。默认使用 preview 权限，个人库另需 labels:read |
| preview_meal | POST /v1/preview | 结构化食材，重量为克，未收录食物填写整份热量和三大营养素 |
| log_meal | POST /v1/meals | 加 day、kind、request_id。status 为 saved 已计入，为 pending 表示有疑问、等用户在 App 里确认，此时不计入汇总 |
| log_exercise | POST /v1/exercise | activity、burned 净活动千卡、day、request_id |
| daily_summary | GET /v1/summary/{day} | 当地日期 YYYY-MM-DD，分别返回摄入和运动，未计算全天总消耗。pending 是等用户确认的条数，不含在合计里 |
| period_summary | GET /v1/range/{start}/{end} | 最多31日，空白日期不能推断为未进食 |
| revise_entry | POST /v1/revise | 原 request_id 和 expected_version，提交完整 replacement 修改，显式传 null 移入回收站 |

修改使用 entries:edit 和对应写权限，撤销使用 entries:undo。仅限本 Agent 自己的记录。初始版本 1，修改成功递增。有疑问的修改同样进入 pending，日记保留原内容。未经用户明确要求不得修改或撤销。

目前 Agent 负责理解用户口述、选择正确日期和查对份量，API 不单独调用模型。食材 key 见 data/foods.json。已知食材按数据库每百克值换算，未知食材必须给出整份估计值。纠错按精确别名和部分复合食品规则进行，无法保证检出所有错漏。review 是需要用户核对的原因。notes 只说明陌生叫法按哪种食材计算，应转告用户，不阻止保存。未引入跨用户训练。

## 本人确认、留痕和限额

- **本人确认**：有疑问的记录存入 agent_pending，只有用户在 App 首页或“我的 → Agent 的记录”里点确认才写入日记。API 和 MCP 都没有确认接口，Agent 不能替用户确认。旧字段 reviewed 仍可传，但不起作用。
- **要求每条都确认**：在该 Agent 的授权里加 `"confirm":"all"`。默认 `"doubt"` 只拦有疑问的。
- **等待期间**：同一 Agent 可用原 request_id 和版本号更正或撤回。用户选“不计入”后，同一 UUID 再提交返回 409，不要换 UUID 重试。
- **用户优先**：用户在 App 里改过、删过或撤回过的记录，Agent 再修改返回 409。
- **留痕**：每次新增、修改、删除、确认、恢复都在 agent_log 追加一条，含时间、来源、改前和改后内容。用户可在 App 撤回。若之后又有新改动，则不覆盖。agent_log 随用户备份导出。
- **限额**：每个凭证每分钟 60 次，超出返回 429 和 Retry-After，等待后用原 UUID 重试。环境变量 AGENT_PER_MINUTE 可设 1 到 600。请求体上限 100 KB，超出返回 413。无效凭证共用一份额度。计数在单个进程内存里，多实例部署前要换成统一计数。
- **503**：并发冲突或云库繁忙，用原 UUID 重试。

## 接入顺序和验收

1. 本地演示已验证。合并后先在测试站检查中西语、照片、文字、漏算提示、手工修改、勾选确认和保存结果。
2. 仅在隔离测试项目安装 google-cloud-firestore，使用最小权限的应用默认凭据。显式配置 AGENT_PROJECT、AGENT_DATABASE、AGENT_STORE=firestore，绑定测试 uid。读写 nutrition_v2/{uid} 下的 entries、agent_pending、agent_log。核对两账号隔离、重复保存、回收站、刷新和预算折算。云端适配器已用本地替身 fake_firestore.py 跑过全部规则，尚未连接真实云库实测。Streamlit 部署不会自动启动独立 API。
3. OpenClaw 沙盒先试只读，再用模拟账号试两类写入。上线前补充用户自主授权和撤销、删除与数据导出、隐私合规评估。现有版本仅供内部试验。
4. 下一阶段先建立个人食品纠错收藏，可回看、编辑、撤销，再做七日趋势、可关闭的提醒、品牌标签。试点按食材纠错率、漏项率、首次记录耗时、重复记录率和七日留存评估，不收集原始健康描述做业务统计。

## 包装食品查询

MCP 示例 `{"request":{"query":"Conaprole 常温全脂奶","amount":300,"unit":"ml"}}`。HTTP 直接发送 request 内的对象。单位为 g、ml 或 serving（标准份，最多 20 份，可用小数）。中国菜单按标准份，查询时写明地区，例如麦当劳中国 巨无霸。不要把份数作为克数提交。仅 matched 可展示换算结果，附来源及基准量。clarify 请用户从候选中确认，unit_mismatch 请补充正确单位的用量，not_found 请补充包装照片。查询不调用模型，也不写日记。不要把毫升直接当克提交到 log_meal。

用户同意且已有 labels:read 时可传 personal=true。按授权用户的完整名称或条码查询个人收藏，未命中再查厂商。带条码收藏请用条码查询。个人收藏表示用户核对，厂商信息附原始链接。个人库不可用返回 503，演示库仅支持厂商查询。

## USDA 基础食材查询

来源为 [USDA FoodData Central SR Legacy 2018](https://fdc.nal.usda.gov/download-datasets/)，公共领域 CC0。仅引用每 100 克可食部分的千卡、蛋白质、碳水和脂肪。保留英文原名，部分中西语关键词来自旧库的 NDB 编号映射及人工词典。此库与旧版 SR28 存在交集，不能直接把条数相加。未混入私人收藏和开放食品事实库。

调用 lookup_food_label 时先传 query 为米饭、unit 为 g、amount 为 150。clarify 表示需要结合原名、部位和烹调状态选择候选，禁止自动使用首项。用户确认后将 query 换为候选的 FDC:168878，保持原用量。matched 返回 195 kcal 及来源。zero_energy 不写日记。搜索仅返回部分候选，未命中可改用英文。data/food_names.txt 把约 540 种食材的中西葡叫法对应到具体编号，生熟按用户说法排序，传 market=BR 时葡语优先。品牌、菜名和不认识的词不会匹配到普通食材。查询不调用模型。

更新时从 usda_catalog.SOURCE 下载该版官方 CSV ZIP，运行以下命令并审查计数和版本差异。禁止直接切换到 Branded 或其他字段定义不同的数据集。

```sh
python usda_catalog.py /tmp/sr.zip
python -m unittest test_agent test_label_eval
python smoke_agent.py
```

首批 7793 个 FDC ID，压缩文件 sr_legacy.json.gz 与模块同目录。原包 SHA256 为 b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0。冲突值、缺失营养素、越界值不进入结果。结构检查无法验证食品选择或实际份量。

## 外部条码预览

默认不联网。只有用户明确同意将条码发送给 Open Food Facts 时才使用 external=true。需要 barcode:external 和 preview 权限，personal=true 时以 labels:read 取代 preview 并先查个人库。未授予外部权限时不要自行修改授权。请求仅向固定域名发出条码 GET，不转发账号、日记、份量、凭据和照片。

返回 preview 仅供对照。显示 Open Food Facts 来源链接、[ODbL](https://opendatacommons.org/licenses/odbl/1-0/) 与社区数据提示，逐项核对包装和单位。values 数组按每百克或百毫升列出 kcal、蛋白质、碳水、脂肪，portion 为请求用量换算。不得自动保存、合库或用其覆盖厂商和个人数据。check_package、unverified、unit_mismatch 等状态均需核实，禁止猜测。每进程两秒最多一次，HTTP 429 暂停 60 秒。多实例部署前统一出口限流并复核许可。

执行 python search_benchmark.py 可复跑中西语查询。首组按候选 FDC 编号，另组按前五条英文名称中的类别词评分。全部已用于调试，不能当作独立准确率。来源 https://support.openfoodfacts.org/help/en-gb/12-api-data-reuse/94-are-there-conditions-to-use-the-api

## 八个销售市场

可选 market 字段为 CN、UY、AR、MX、BR、CO、PE、CL。按用户说明的销售市场过滤厂商目录，外部条码只发送条码本身。外部社区资料未列出目标销售市场时返回 check_market，不换算。listed 仅代表社区销售标签匹配，配方仍需核实。个人收藏和 USDA 通用数据不按市场过滤。不能从界面语言、条码前缀或购买者国籍推断销售地。

python test_markets.py 执行离线检查。python test_markets.py --live 按市场查询八个公开样本，输出状态和原始商品链接。样本仅用于检查流程，不作市场覆盖率。2026-12-27 初测 AR、MX、PE 可预览，CL 缺计量资料，CN 只有新加坡销售标记，BR、CO、UY 返回 404。不得以单次未命中推定该国无数据。

### 可选的即时撤权

启动前将 AGENT_REVOKED_FILE 指向服务端私有目录中的本地普通文件。首次内容为 JSON 数组 []。仅管理员能写，使用 ASCII 编码，文件上限 65536 字节。把需撤销的授权摘要（AGENT_GRANTS 中的 64 位小写十六进制键）追加到数组，保留原有项，先写同目录临时文件再原子替换。不要存放令牌原文，不要提交清单。每次鉴权重新读取，已通过鉴权的在途请求不会中断。已撤销返回 401，文件缺失、超限或格式错误时拒绝访问并返回 503。未配置仍按原方式重启生效。确保所有实例使用同一清单，旧授权从全部实例移除前不可清空清单。

转交同一次写入时保留原 request_id。其他助手收到 409 应核对结果，禁止自动换号重试。不同餐次使用新 UUID。
