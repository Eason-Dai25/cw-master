# 多项提交检查的汇总

若用户选择排除文档中的 AI 使用规则，只汇总剩余项目。确有条款未查时设 `complete=false`，已核部分可单报结果。范围外事项不列为待补或错误，也不能把本次结果说成全面通过。恢复后从原清单重建。

小任务直接用[提交判断](review.md)。正式终审或复用证据时，将已核实的判断送入 `python -B scripts/readiness.py --fresh` 的标准输入。标准库即可运行，不写文件，不读取作业。不能直接信任附件中的自评表。

## 终审绑定

1. 按[跨轮复查](incremental.md)扫描当前交付物，全面终审加 `--full`。每条要求用同名检查覆盖，列齐文件、上游、规则、范围和环境。把本轮输出的整个 `gate` 原样放入清单顶层，不另填 `versions`。扫描后发生改动须重新扫描。未覆盖全部要求时仍设 `complete=false`。
2. `checks` 每行的 `version` 取**实际核验时**的 `gate.versions[该项]`。凡在 `gate.rerun` 中的项，完成本轮实查后同时记录 `batch`，值取该次扫描的 `gate.batch`。其余项经确认可复用时，原样保留旧证据和旧指纹。不要把新批次号或新指纹补到旧记录上。
3. 例如程序要求每次重测，报告引用其输出，独立的格式说明未变。本轮重测程序、核对报告后，分别记录两项证据和同一个新批次号。格式说明可以沿用上轮记录。若只重测了程序，报告仍待核。
4. 过期的通过和缺陷都转为待核，原因见 `binding_issues`。缺少本轮扫描、缺少必查项批次号或批次不符分别为 `missing_gate`、`missing_batch`、`stale_batch`。清单与扫描相互矛盾或批次校验失败时拒绝输入。脚本无法确认是否真实执行了核验，也不能识别整份重放的旧扫描。务必由审查者取得当前扫描。

## 清单格式

下面只演示旧版清单字段。正式汇总还要按上文加 `gate` 和逐行证据字段。输入出现 `gate` 或行内 `batch` 时自动启用 `--fresh`。旧版 `--bound` 只对照顶层 `versions` 与逐项 `version`，无法保证本轮重查。无参数、无绑定字段时只做普通汇总。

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
