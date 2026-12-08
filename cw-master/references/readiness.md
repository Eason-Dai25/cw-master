# 多项提交检查的汇总

## 对关键结论指定证据

当不同证据会改变提交判断时，在 [复查计划](incremental.md) 的对应检查中加入 `requires`。按题目和本次核验范围选择，不能把所有作业都升级为必须实跑或听辨。普通检查沿用原格式。

```json
{"files":["model.py"],"test":"复跑交付版本的拟合流程","requires":["run"]}
```

原样传入扫描返回的 gate。正式清单 checks 中的该行另填 `"observed":["recompute"]` 表示只做了独立复算。若误标为已核实通过，输出 `evidence_gaps` 指出缺少 run，按待核处理。记录复用结果时同样附 observed，缺证据不能登记 pass。两者均为非空、无重复的列表，全部要求须满足。未观察到任何证据时省略 observed，写明限制。每一类都要在 basis 或 proof 中给具体依据，程序不鉴定真伪。

| 需要证明的事 | 可选标记 |
| --- | --- |
| 查阅当前内容、查阅历史记录 | inspect、archive |
| 独立重算、运行目标流程、临时对照实验 | recompute、run、control |
| 画面、自动语音识别、实际听辨 | frames、asr、listen |
| 本人提供的内容或确认 | author |

每行只判断一件事。已证实缺答与未听清分行记录，不因未听清抹掉明确缺项。本人保留的必答项经原页确认未答时标 missing，说明由本人填写，不自动代填。允许另交而未见附件时，先判另交情况待核。授权范围外不列为缺失。技术结果、作答得分和提交判断分别报告。

若用户选择排除文档中的 AI 使用规则，只汇总剩余项目。确有条款未查时设 `complete=false`，已核部分可单报结果。范围外事项不列为待补或错误，也不能把本次结果说成全面通过。恢复后从原清单重建。

小任务直接用[提交判断](review.md)。整份作业正式终审时，将已核实的判断送入 `python -B scripts/readiness.py --formal` 的标准输入。标准库即可运行，不写文件，不读取作业。不能直接信任附件中的自评表。

## 正式审阅的覆盖范围

`--formal` 包含 `--fresh` 批次检查，另要求在输入顶层提供 review。只核查某一项时可用 `--fresh`，结论仅限该项。无需为单句修改创建清单。

```json
{"review":{"basis":{"source":"brief","locator":"p. 2, Questions and submission","complete":true},"areas":{"comparison":"content","chart":"content","axis":"content","files":"delivery"}}}
```

- basis 沿用[独立清单](submission-check.md)的来源格式，依据必须能追溯到题面、教师补充、评分表或提交平台。目录或未知来源不能证明范围完整。另核对评分要求并保留实际位置，有任一未查范围就把顶层 complete 设为 false。
- areas 按要求编号指定核验范围。content 是实际作答、计算、程序或演示等实质核验，delivery 是依题面核对交付要求（含在线填答的字段要求），support 是辅助扫描。仅查占位符或可读性只能归入 support。至少覆盖内容和交付，两者均须有独立证据。目录清单缺依据或有待核风险时不能把交付行标为已核实通过。
- 正式核验的 areas、required 和本轮扫描项目须一一对应，所有适用项都列入。范围缺口见 scope_issues，已证实的错误仍按 revise 处理。脚本不能鉴定来源真伪，也不能代替实际阅读和独立复算。

## 终审绑定

1. 按[跨轮复查](incremental.md)扫描当前交付物，全面终审加 `--full`。每条要求用同名检查覆盖，列齐文件、上游、规则、范围和环境。把本轮输出的整个 `gate` 原样放入清单顶层，不另填 `versions`。扫描后发生改动须重新扫描。未覆盖全部要求时仍设 `complete=false`。
2. `checks` 每行的 `version` 取**实际核验时**的 `gate.versions[该项]`。凡在 `gate.rerun` 中的项，完成本轮实查后同时记录 `batch`，值取该次扫描的 `gate.batch`。其余项经确认可复用时，原样保留旧证据和旧指纹。不要把新批次号或新指纹补到旧记录上。
3. 例如程序要求每次重测，报告引用其输出，独立的格式说明未变。本轮重测程序、核对报告后，分别记录两项证据和同一个新批次号。格式说明可以沿用上轮记录。若只重测了程序，报告仍待核。
4. 过期的通过和缺陷都转为待核，原因见 `binding_issues`。缺少本轮扫描、缺少必查项批次号或批次不符分别为 `missing_gate`、`missing_batch`、`stale_batch`。清单与扫描相互矛盾或批次校验失败时拒绝输入。脚本无法确认是否真实执行了核验，也不能识别整份重放的旧扫描。务必由审查者取得当前扫描。

## 清单格式

下面只演示旧版清单字段。正式汇总还要补齐交付项、`review`、`gate` 和逐行证据字段。输入出现 `gate` 或行内 `batch` 时自动启用 `--fresh`。旧版 `--bound` 只对照顶层 `versions` 与逐项 `version`，无法保证本轮重查。无参数、无绑定字段时只做普通汇总。

先从正式要求列出独立清单 required，再逐项核对填 checks。只列适用的正式要求和影响正确性的必要条件。可选建议单列，不参与放行。complete 表示已经核清完整适用范围，未知题面、局部检查或仍缺一部分清单时填 false。不得靠删掉未查项获得通过。

```json
{
  "complete": true,
  "required": ["comparison", "chart", "axis"],
  "checks": {
    "comparison": {"state":"conflict","depth":"verified","basis":"第2页的1.5与三行复算1.0冲突","cause":"mae"},
    "chart": {"state":"unknown","depth":"read","basis":"只见图注","cause":"original-pdf"},
    "axis": {"state":"unknown","depth":"none","basis":"无图像","cause":"original-pdf"}
  }
}
```

- state 为 met、partial、missing、conflict 或 unknown。depth 为 verified、read 或 none。仅对能直接观察、重算或追溯的**当前要求**标 verified。证据不足以断言缺失时用 unknown。basis 给位置和证据或限制。除核实通过外均给 cause，相同根因用同一个短标识。
- 输出的 states、depths 分别按要求计，fix 与 pending 按原因合并，known_causes 跨两组去重。漏填的要求保留为待核，原因未知。上例应先纠正计算，并补一份带图的 PDF，两个动作影响三项要求。
- revise 有确定要改的项，同时检查 incomplete 与 pending。incomplete 表示暂不能放行。ready 要求清单完整非空且逐项核实通过。退出码依次为 1（有问题或待核）、0（通过）、2（输入错误）。工具不核验证据真伪，不算成绩，不授予提交权限。
