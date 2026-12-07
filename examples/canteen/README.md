# 食堂备餐预测 · 从初稿到提交

[English](#english) · [题面与评分表](brief.md) · [另一个例子：订座程序的边界测试](../boundary/README.md)

食堂要选一项服务来预测每天准备多少份午餐。首月最多付 £60，之后每月最多付 £50。**初稿选 A，复查后选 B。** 两者预测同样准，只有 B 在两项预算内。

| 提交物 | 初稿 | 修改稿 |
| --- | --- | --- |
| 英文报告 | [推荐 A 的理由](before/memo.txt) | [推荐 B 的理由](after/memo.txt) |
| Python | [过滤掉误差为零的天数](before/forecast.py) | [保留全部观测](after/forecast.py) |
| Excel | 未附 | [下载带公式的工作簿](after/analysis.xlsx) |

## 哪些证据改变了结论？

1. **重算预测误差。** A 三天分别差 1、1、1 份，B 分别差 2、1、0 份。初稿的程序把 B 预测准确的那一天排除了，误算为 3 ÷ 2 = 1.5。按题面应除以 3，结果两者都是每天平均差 1 份。工作簿的 `Results!F6:G9` 可逐日核对。
2. **把安装费算进首月。** A 的 £48 月费加 £15 安装费，超预算 £3。B 的 £49 月费加 £10 安装费，还余 £1。之后两个方案都符合每月 £50 的限制。对应单元格为 `Results!E14:E15`。
3. **保留有用的原文。** 初稿已经指出三天工作日数据不足以推断周末需求。修改稿保留了这条局限，并建议先验证周末表现。

## 按同一张评分表独立复评

两版分别在独立上下文中审阅，各自只看题面、评分规则和对应版本的文件。每行两个得分点，各值 1 分。题目、数据与规则均为虚构。这里的分数仅用于解释本例的得失分。

| 评分项 | 初稿 | 修改稿 | 得分依据 |
| --- | ---: | ---: | --- |
| 预测误差 | 1 | 2 | 初稿只算对 A，修改稿两项均正确。 |
| 费用 | 1 | 2 | 原来的月费正确，修改稿补齐首月费用。 |
| 推荐理由与局限 | 1 | 2 | 初稿已说明样本局限，修改稿的推荐同时满足两项预算。 |
| Python | 1 | 2 | 初稿只通过两组正数输入，修改稿也通过含零的两组。 |
| Excel | 0 | 2 | 补交逐日误差、均值和首月费用的计算公式。 |
| **合计** | **4 / 10** | **10 / 10** | 附件缺失不重复扣分。 |

## 本地复现

脚本还会打两个同名 ZIP。第一个故意装入旧版 forecast.py，核对时会指出这个文件。第二个装入新版，再从包里取出文件，重跑四组输入并对照报告与工作簿。

下载[包含本例的仓库源码](https://github.com/Eason-Dai25/cw-master/archive/refs/heads/main.zip)，解压后在仓库根目录运行以下命令。技能安装包只包含技能本身。需要 Python 3.10 或更新版本。

```sh
python -m pip install openpyxl
python -B examples/canteen/check.py
```

[复现脚本](check.py)会在临时目录运行本例两份短程序，调用 CW Master 的[数字核对](../../cw-master/scripts/verify_results.py)与[提交检查](../../cw-master/scripts/check_submission.py)。它从题面给出的数值独立复算，对比报告、核对 Excel 输入和已保存的计算结果，并检查指定位置是否含公式。不要用未经检查的程序替换示例。脚本不刷新 Excel，也不自动给论证打分。

| 检查 | 初稿 | 修改稿 |
| --- | --- | --- |
| 报告的 4 个关键数字 | 1 个正确 | 4 个正确 |
| 输入 1、1、1 | 1 | 1 |
| 输入 2、1、0 | 1.5，错误 | 1 |
| 输入 0、0、0 | 除零错误 | 0 |
| 输入 1、3、5 | 3 | 3 |
| 文件数量 | 2 / 3 | 3 / 3 |

脚本会核对两版的预期差异。初稿出现上述错误是演示的一部分。想自己试审，可以只给 Agent [题面](brief.md)和 [before 文件夹](before)，暂时不要给它修改稿或本页答案。

## English

The canteen can spend £60 in month one and £50 per month after that. The [draft](before/memo.txt) recommends A. The [revision](after/memo.txt) chooses B, the only service that meets both limits. All data and marking rules are fictional.

The [original program](before/forecast.py) skipped a day when B predicted demand exactly. Its errors of 2, 1 and 0 therefore produced an average of 1.5. The [corrected program](after/forecast.py) includes every day. Both services average one lunch of absolute error per day. Setup changes the decision. A costs £48 + £15 = £63 in month one, while B costs £49 + £10 = £59. See [the workbook](after/analysis.xlsx), cells F6:G9 and E14:E15 on Results.

Each reviewer received the [same brief and rubric](brief.md) and only one submission. The draft earned one point each for A's error, the recurring fees, a limitation about weekends and the two positive-only Python tests. The revision earned the other six points for B's error, first-month costs, a feasible recommendation, zero-error tests and two sets of workbook formulas. The practice score changed from **4/10 to 10/10**.

Download the [repository source](https://github.com/Eason-Dai25/cw-master/archive/refs/heads/main.zip) and run the two commands above from the extracted repository root using Python 3.10+. The rehearsal detects stale code in a deliberately outdated ZIP, then replays the corrected package and checks its workbook against the memo. The [checker](check.py) executes copies of the two bundled programs in a temporary folder. It checks the expected differences in file counts (2/3 to 3/3), memo figures (1/4 to 4/4) and Python cases (2/4 to 4/4). It also checks workbook inputs, formula presence and saved values. It does not recalculate Excel formulas or grade the written reasoning.
