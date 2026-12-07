# 分层计算工具

多层权重、部分未评或多轮复算时，使用技能目录中的 `python scripts/check_scores.py rubric.json`，也可传 `-` 从标准输入接收 UTF-8 JSON。只读任务可通过标准输入或隔离临时目录处理。工具仅核算输入，不能判定证据质量或教师政策。

- 每项有唯一的同级 `name`。叶子填正数 `max` 和数值 `score`，未知填 `null`，已知零分填 `0`。使用 JSON 数字，不带百分号。
- 组节点用 `children`。同级全部不写 `weight` 时按原始点数相加，若声明组的 `max`，必须等于子项满分和。全部写正数 `weight` 时按百分比折算，合计须为 100，组的 `max` 默认为 100，也可指定其他量表。按课程规则先选好适用子项，不能把互斥选项一起加入。权重和不闭合、重复键、越界分值和未知字段均报错，退出码为 2。
- 内部精确计算，输出数字为便于显示的字符串，默认最后四舍五入至两位小数，可加 `--digits 4`。未评项保留为 `null`。每层查 `earned`、`assessed_max` 和 `pending_max`，分别对应已获分、已评部分满分和待评部分满分。仅当本层全部已评时 `total` 才有数值。加权项的 `earned_in_parent` 为其已计入上层的分数。若课程要求分阶段舍入，需按规定拆开计算。脚本不自动套用奖惩或封顶规则。

示例中 CW 占课程 40%，报告占 CW 的 75%，现场和考试未评。

```json
{
  "name": "Course",
  "children": [
    {"name": "CW", "weight": 40, "children": [
      {"name": "Report", "weight": 75, "children": [
        {"name": "Method", "max": 40, "score": 32},
        {"name": "Analysis", "max": 60, "score": 48}
      ]},
      {"name": "Demo", "weight": 25, "max": 100, "score": null}
    ]},
    {"name": "Exam", "weight": 60, "max": 100, "score": null}
  ]
}
```

应读为报告 80/100，折算到 CW 已评部分为 60/75，现场 25 分待评。课程总评已计入 24 个百分点，另有 70 个百分点对应的任务未评，CW 和课程最终成绩均待定。

## 改前与改后对照

正式对照用 [compare_scores.py](../scripts/compare_scores.py)，例如 `python scripts/compare_scores.py before.json after.json --bound --all`。只读时可用单个 `-` 代替两个文件，标准输入两行 UTF-8 紧凑 JSON，先旧后新。默认省略未变行，--all 展示全部，--digits 控制显示精度。

每一侧用 `{"context":{"rules":"…","scope":"…","version":"…"},"rubric":{"name":"Report","max":10,"score":8}}`。rubric 放该次的原始输入树，不放核算结果。三个省略号需替换为当时的 SHA-256（64 位十六进制）。对下列内容使用同一序列化和散列方法，例如将键排序的 UTF-8 紧凑 JSON 作 SHA-256。

- rules 包含课程与作业标识、适用评分表、题面和教师澄清，覆盖同名项的档位定义与扣分规则。
- scope 包含审查范围、允许使用的材料类别及排除项，不混入分数或本轮稿件内容。
- version 指当时核验的文件内容和证据版本，可用[跨轮复查](incremental.md)的完整版本指纹。跨稿允许不同，同稿双审必须相同。

使用 --bound 或任一侧带 context 时核对两侧。缺少整份上下文或口径不符返回 incompatible，不计算改动分差或双审差距。字段残缺、摘要格式错误返回 error。不能用新口径给旧分补填指纹，可按新口径重新评阅两版。兼容模式下，两侧均用裸树且省略 --bound 仅比较结构和分数，不验证规则与范围。

按完整名称路径匹配，顺序可变。叶子 delta 为原始分变化，根 delta 为按规则折算的总差，仅双方完整时提供。精确比较后才舍入，极小非零差额增加精度或显示分数。未经确认的局部样本不能推算全卷。

- ok 退出 0，均可评且无降分。improved 为提高，unchanged 为持平。
- review 退出 1。核查 regressed 降分、lost_assessment 变为未评、unassessed 两次未评、newly_assessed 新增可评。后三类没有可比差值。
- incompatible 退出 1。名称、层级、满分、权重或算法不一致，查看 differences，不作跨表相减。题意或政策变化仍需人工核对。
- error 退出 2，检查输入。工具只计算差异，不归因、不改文件。按[改后复评](revision-loop.md)查证后再决定是否恢复。

## 同一版本的两份评分

运行 `python scripts/compare_scores.py left.json right.json --raters --bound` 或使用 `--raters --bound -` 传两行带上下文的 JSON。审阅人核实指纹来源及覆盖范围，脚本不能从分数推断这些条件。稿件已改用上面的跨版模式。

按完整路径对齐，给出两边的独立汇总和原始分绝对差 gap。disputed 为有分差，pending 为任一方未评（含双方未评），agreed 仅表示数字相同。默认省略同分项，--all 列全表。出现分歧或待核为 review，退出 1。全可评且分数相同为 ok，退出 0。结构不兼容及输入错误沿用上述规则。不计算进退、平均分或裁定分。按[校准步骤](grading.md)回到原始证据。
