# 报告与实际输出的数值核验

需要确认报告数字能否追溯到已有结果时，用 [verify_results.py](../scripts/verify_results.py)。只读取获准的三个文件，不运行作业、重算公式、修改报告或生成日志。脚本只检查列入计划的值。计划放在提交区外，只读审查时使用临时目录。使用普通本地路径。

```text
python scripts/verify_results.py report.docx metrics.json plan.json
```

## 可复用示例

假设报告正文有两行，分别为 `MAE: 71.59` 和 `Coverage: 88%`。已有输出是 `{"test":{"mae":71.587,"coverage":0.88}}`。先核对同一数据集、环境、样本量、时间窗、模型版本与单位，再建立计划。未确认的上下文不得凭空填写。

```json
{
  "claims": [
    {
      "id": "Q3-MAE",
      "report": {"label":"MAE:", "unit":"points", "dataset":"test"},
      "output": {"path":["test","mae"], "unit":"points", "dataset":"test"},
      "places": 2
    },
    {
      "id": "Q3-coverage",
      "report": {"label":"Coverage:", "unit":"percent"},
      "output": {"path":["test","coverage"], "unit":"fraction"}
    }
  ]
}
```

## 定位与单位

- 每项使用唯一 id。label 区分大小写，原样定位同一行中数字之前的文字（包括冒号等），不能写正则。重复命中时缩小范围。段中数字后仍有文字时用 before 指定紧跟数值和单位之后的截断文字，如 `"before":" of days"`。无法可靠提取的格式留给人工核对，不猜测千分位或小数分隔符。
- TXT 的 paragraph 按物理行计，DOCX 的 paragraph 按正文段落计，PDF 的 page 按物理页计，均从 1 开始。DOCX 正文顶层表格单元格可改用 `{"table":1,"row":2,"column":3,"unit":"percent"}`，不用 label。合并单元格、修订、题注、页眉脚、文本框、OCR 和多栏 PDF 要对照渲染页再确认。表格标签与脚注的含义须另查。
- JSON 用明确键路径，数组下标从 0 开始。CSV 首行为列名，按精确字符串唯一筛选，如 `{"where":{"model":"A","split":"test"},"column":"mae","unit":"points"}`。也可用 `"row":1` 代替 where，1 表示第一条数据。XLSX 用 `{"sheet":"Results","cell":"B2","unit":"fraction"}`，读取已存数值。公式可能保留旧缓存，缓存缺失时不能当成零。
- 两侧 unit 必填。percent 表示 88，fraction 表示 0.88，二者按 100 换算。pp 表示百分点，不与百分数自动互换。其他单位须完全相同，如 ms 和 s 不可直接比较。按实际存储值指定 Excel 单位，不能仅看百分比显示。dataset 与 environment 是可选的人工声明，任一侧提供时两侧必须相同。未声明不代表已确认一致。
- 默认精确相等。按报告展示精度可指定 places（0 至 15，先转换到报告单位，再按四舍五入比较）。若课程规定容差，可改用 abs_tol 或 rel_tol 或二者，允许误差取绝对容差与换算后输出绝对值乘相对容差两者较大值。相对容差 0.01 表示 1%。不得一边指定 places 一边给容差，也不要看到差异后随意放宽标准。

## 判断和后续行动

退出 0 表示计划内数值全部对齐，1 表示至少一项 mismatch 或 unverified，2 表示输入、配置、依赖或读取错误。DOCX、PDF、XLSX 分别按需使用 python-docx、pypdf、openpyxl。单文件上限 64 MiB，Office 解压总量上限 256 MiB。工具受限时按相同口径人工核对。

按“编号、报告位置及值、输出位置及值、单位与容差、结论”汇报重大差异及核实范围。matched 只证明与已有输出一致。mismatch 需回看口径和源数据。unverified 包括歧义、缺值或环境不一致，不能将它擅自判为错误。只有另外安全重跑并核对新输出，才能说本次复现了结果。超出修改授权时只报告。
