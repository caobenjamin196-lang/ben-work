# 单月成本核对

在仓库外准备单月匿名 JSON，运行 python monthly_cost.py 文件路径。下面仅为模拟数字，不代表实际成本。金额均为美元，输出金额为十进制字符串。

```json
{"expected":{"text":1,"vision":1},"saved":2,"mau":4,"overhead":{"cloud":1,"storage":1,"network":1,"human_review":1,"fixed":1,"other":1},"attempts":[{"route":"text","failed":true,"retry":false,"low_usd":0.1,"high_usd":0.2},{"route":"vision","failed":false,"retry":true,"low_usd":0.3,"high_usd":0.4}]}
```

expected 来自独立账单或计数器，同月分渠道核对，确无调用填 0，未知填 null。每次调用独占一行，失败和重试均计费一次，混合图文算一次 vision。已知免费填双零，价格未知填 null。各类开支互斥，fixed 仅填当月应分摊且未在其他项列出的固定费用。缺价、缺费用或渠道数量对不上则总额与两个单位成本均为 null。saved 为全月成功保存的去重记录数，含手动，mau 为当月去重活跃人数，分母未知或为零时相应指标为 null。

样例总成本区间 6.4 至 6.6。仅校验输入与算术，不能检测数量相抵的漏报与重复，也不能核实外部账单。不要传入原始日志或账号信息。
