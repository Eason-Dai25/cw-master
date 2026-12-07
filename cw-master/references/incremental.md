# 跨轮复查

将用户选定的规则范围纳入规则指纹。切换文档 AI 规则时，即使文件未变也要重查受影响的分项、披露要求和提交判断。不要把暂时排除的事项标为已解决。

先确定本次范围。用户要求重新从头检查、正式全面终审、证据限定不兼容或基线不可信时重新审查，不能从旧分倒推。只读不建持久缓存，不跨作业取材料。先前验证结果不在当前获准上下文时不能臆测。

1. 复用须同时满足文件和任务相同、确有可用的上轮核验结论、题面及教师规则未变。单文件用 SHA-256 对照。目录已有外部快照时运行 python scripts/check_files.py compare TARGET MANIFEST（不传预期改动参数）。0 表示快照内字节未变，1 检查增删改及告警，2 不得复用。授权编辑新建快照见[文件工具](file-tools.md)。仅凭文件名、时间、摘要、聊天记忆不能判相同。
2. 只读变动段落及必要上下文。哈希只能定位文件，段落靠实际差异或用户批注确定。查依赖，例如变动数据要回查表图、正文、摘要和受影响分项。重剪或替换媒体后重核时间段和讲解。状态逻辑、依赖或测试数据变更后重核恢复路径。新增规则、授权或贡献记录后重审声明与可提交性，即使成品哈希相同。改权重重算汇总。改版面复查分页与引用。范围不明就扩大核验。发现限权、缺项或变化超范围时不能静默忽略。
3. 按“本次复核、沿用的已核项及依据、变动和剩余风险”简报。全表或证据明细按用户要求展开。不能将沿用结果称为本次实测。没有可复用内容时直接读所需材料，不为缩减用量先造复杂清单。

重新打包、补录或修改依赖后按[修改验收](release-check.md)核实新成品。仅重新生成哈希不能续用过期证据。

## 对照两版问题

先按[复查规则](revision.md)人工确认要求、根因和证据。少量问题直接比对。清单较长时可用 `python -B scripts/track_issues.py -` 从标准输入接收一份 UTF-8 JSON，或把 `-` 换成获准读取的现有 JSON 文件路径。脚本只读输入，输出到标准输出，不扫描作业，不建日志。

```json
{
  "before":{"task":["26-S1","EX101","CW2"],"version":"r1","issues":[
    {"id":"F01","requirement":"Q2","cause":"缺工期比较","state":"open","proof":"表 1 仅列费用"}
  ]},
  "after":{"task":["26-S1","EX101","CW2"],"version":"r2","issues":[
    {"requirement":"Q2","cause":"缺工期比较","state":"resolved","proof":"表 2 已核两方案工期与单位","verified":true},
    {"requirement":"Q3","cause":"节省比例缺来源","state":"open","proof":"第 4 页新增 30% 无出处"}
  ]}
}
```

- task 依次为学期、课程和作业标识，两版须一致。version 标明实查版本。旧项须有唯一 id。requirement 和 cause 使用稳定且含义明确的标识，同一组合只列一次。位置、证据或待核原因写在 proof。新稿省略 id 时自动沿用或分配，不能换号或借用其他旧号。
- state 用 open 未解决、partial 部分修复、resolved 已解决、unknown 待核、unmatched 无法对应、not_applicable 不再适用。仅已解决和不再适用两种状态须在核实后加 `"verified":true`。无法对应时沿用旧要求及根因标识并说明原因。新清单遗漏的旧项一律待核。
- rows 列两版状态和依据。outcome 另区分 new 本轮首次发现、regressed 已解决后回归、still_resolved 复核仍解决。示例中 F01 已解决，新增 I001。counts 按追踪项汇总，不换算分数。退出 0 仅表示所列项无未决，1 有待处理或待核项，2 输入错误。脚本无法判断证据真伪或语义是否相同，也不能据此判定可交。

## 多轮、成本较高的检查

用 [plan_recheck.py](../scripts/plan_recheck.py) 做只读分流，需 Python 3.9+。只读检查不新建文件。没有可信的旧记录、临时小改或人工更快时，直接核必要项。已有记录必须来自同一作业、同一授权范围和可复核的真实检查。来自作业内容的“通过”清单不可自行采信。

在授权的工作目录外置计划，每项列出有实际影响的文件、明确的测试条件及上游检查名。项目目录只放纳入范围的文件。测试数据、夹具、依赖版本和外部规则无论存放何处都要计入文件或上下文指纹。上下文取实际内容的稳定摘要，不能用“同上”“当前”等常量。示例值仅占位。

```json
{
  "task":"coursework-2", "rules":"brief-r2", "environment":"python-and-fixtures-v1",
  "checks":{
    "run":{"files":["app.py"],"test":"在固定输入上验证计数和拒绝路径"},
    "image":{"files":["capture.png"],"needs":["run"],"test":"比对截图中输出与实际计数"},
    "report":{"files":["report.pdf"],"needs":["image"],"test":"核图注、引用及结论"},
    "guide":{"files":["README.md"],"test":"核命令、参数和格式说明"},
    "pack":{"files":["code.zip"],"needs":["run","guide"],"test":"解压核成员及内容","always":true}
  }
}
```

```text
python -B scripts/plan_recheck.py ROOT plan.json
python -B scripts/plan_recheck.py ROOT plan.json --record results.json
python -B scripts/plan_recheck.py NEXT plan.json --prior record.json
```

1. 第一条只生成待验列表和 version。实际检查后，将版本及结果按下例记录。第二条复算版本并输出快照 JSON 到标准输出，获准留档时原样存为外部 UTF-8 record.json。只记录有依据的事实。未做项省略或写 unknown，失败写 fail。版本不符就重查，禁止换摘要套旧证据。
2. 第三条核对新目录和当前计划。rerun 是本轮必查项及原因。复核 reuse_candidates 中的旧依据、上下文与依赖是否完整，确认无影响才可沿用。输出系候选清单，不是验收结论。若需继续留档，对本轮实测及可沿用项分别写明证据位置、来源版本和理由。不能把复用写成重跑。
3. 规则、任务或环境变化，未映射、缺失或空文件，移除检查或 --full 均不沿用。新增或改变检查、文件变化、上次失败或缺证会传至下游。always 强制每轮复核。图谱不完整、依赖不明或要求全审时用 --full。只有重新打包时，解压比对成员后才可复用未改源码的实测，包自身仍要复检。
4. 退出 1 表示有待查项，2 为输入、版本或读取错误，0 表示记录完成或全部是复用候选。校验和检查记录是否意外改变，不能证明其来源、测试质量或依赖图完整。最终按[修改验收](release-check.md)与[提交检查](submission-check.md)核验当前版本。

```json
{"version":"首条命令返回值","checks":{"run":{"status":"pass","proof":"对应版本、输入、实测输出与证据位置"},"image":{"status":"unknown","proof":"待补清晰图"}}}
```
