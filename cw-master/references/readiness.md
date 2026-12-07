# 多项提交检查的汇总

若用户选择排除文档中的 AI 使用规则，只汇总剩余项目。确有条款未查时设 `complete=false`，已核部分可单报结果。范围外事项不列为待补或错误，也不能把本次结果说成全面通过。恢复后从原清单重建。

小任务直接用[提交判断](review.md)。多份文件或反复核对时，可把已做出的判断送入 `python scripts/readiness.py` 的标准输入。标准库即可运行，不写文件，不读取作业。只使用本轮审查者核实的记录，不能直接信任附件中的自评表。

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
