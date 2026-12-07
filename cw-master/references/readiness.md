# 多项提交检查的汇总

若用户选择排除文档中的 AI 使用规则，只汇总剩余项目。确有条款未查时设 `complete=false`，已核部分可单报结果。范围外事项不列为待补或错误，也不能把本次结果说成全面通过。恢复后从原清单重建。

小任务直接用[提交判断](review.md)。正式终审或复用证据时，将已核实的判断送入 `python scripts/readiness.py --bound` 的标准输入。标准库即可运行，不写文件，不读取作业。不能直接信任附件中的自评表。

## 终审绑定

1. 按[跨轮复查](incremental.md)扫描当前交付物，取 `plan_recheck.py` 输出的 `versions` 中与本次要求同名的项，放入清单顶层 `versions`。每个值是 64 位十六进制 SHA-256。计划必须覆盖实际文件、上下游依赖、规则、检查范围与环境。若一条要求受多项检查影响，先把它们列为该条的上游。
2. `checks` 每一行的 `version` 取**做该项核验时**的对应指纹。不要把新指纹补到旧记录上。没有逐项计划时，可统一用当时包含完整输入、规则及范围的全局 `version`，任一变化都须重查全组。未覆盖全部要求时仍设 `complete=false`。对计划指定的每次必查项，指纹相同也要重新核验。
3. 缺少当前指纹、证据指纹或两者不同，该项转为待核，具体原因见 `binding_issues`。旧的通过或缺陷都不能直接沿用。缺文件、计划不完整时先核实缺口，不据旧版放行。脚本只比对输入，不能证明检查已执行。

## 清单格式

下面是兼容旧版的汇总示例。只要提供任一绑定字段，脚本就核对全单。两类指纹都不传且省略 `--bound` 时，只做原有汇总，即使返回 ready 也没有校验文件版本。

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
