# 更新记录 · Changelog

[简体中文](README.md) · [English](README.en.md)

## [v4.0.3](https://github.com/Eason-Dai25/cw-master/releases/tag/v4.0.3) · 2026-12-08

让英文改稿紧扣评分要求和证据。逐条核对文献能支持哪项主张，提示改稿后失效的引文和只能看到摘要的来源。文字自检能复算部分中英文成功率、变化幅度和门槛判断。多个条件须同时成立时，可用配对记录核算共同达标次数，只有各项汇总时保留范围。

Revise academic prose against the rubric and the available evidence. Check citation records for stale claims and limited access to sources. Recalculate common statements about rates, percentage changes and thresholds in English and Chinese. For joint conditions, use paired counts when available and report bounds when only marginal totals are known.

## [v4.0.2](https://github.com/Eason-Dai25/cw-master/releases/tag/v4.0.2) · 2026-12-08

按指定标题提示可能漏答的章节。复查计划可以指定需要的证据，分开记录复算、实跑、历史材料和音视频核验。可逐字节核对 ZIP 内的源码与实测副本，并标出画面摘录中只与旧版一致的行。新增无效导出、极端输入、长列表和分组填补测试，强化重启与提交后故障检查。

Check specified headings for missing text. Tie a review to the evidence it needs, distinguishing recalculation, execution, older records and media checks. Compare an archived source file with a tested copy and locate lines matching only a previous version. New probes cover invalid exports, extreme values, long lists and grouped imputation, with additional restart and recovery checks.

## [v4.0.1](https://github.com/Eason-Dai25/cw-master/releases/tag/v4.0.1) · 2026-12-08

正式检查按题面独立核对必交项，分开报告作答内容、文件结构和未核事项。文字自检可提示同一表号下部分指标的数值矛盾。影响结论的数字仍需回到原始数据或实际输出核实。

Formal checks require a sourced list of deliverables and separate evidence for content and delivery. The text scan flags some contradictory values tied to the same table and metric. Key figures still need verification against the data or actual output.

## [v4.0](https://github.com/Eason-Dai25/cw-master/releases/tag/v4.0) · 2026-12-08

- 混合附件先核角色和版本，再逐项对照评分要求与证据。复评会标出原先已达标、改稿后却失去支撑的内容。
- 只改指定范围。经允许可参考本人样稿的文风。交付前检查占位符、断引用、Word 批注和修订痕迹。
- 修复强制复查误用旧证据、篇幅不足时润色挤掉必要删减，以及不可行任务抬高前置项优先级的问题。正式汇总改用 `readiness.py --fresh`，分数对照仍用 `--bound`。

The workflow now sorts mixed inputs, tracks evidence by criterion and flags lost support after edits. It keeps small edits local, uses writing samples with permission and checks final documents for unresolved fields, comments and references. Mandatory rechecks require current evidence. Revision planning protects required changes and considers the cost of prerequisites.

## [v3.9.1](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.9.1) · 2026-12-08

新稿和整稿修订默认不沿用旧 AI 使用声明与个人贡献声明。明确指定后才保留相应原文。局部修改、只读检查和纯转换不清空其他内容。终审仍核对适用的必填项。

New drafts and full revisions omit prior AI-use and individual contribution statements unless you ask to retain them. Reviews, targeted edits and format conversions leave unrelated content alone. Required entries are still checked.

## [v3.9](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.9) · 2026-12-08

用“使用 $cw-master 完成这份 CW。”即可从现有材料开始。按每项任务的进度选择拆题、课件匹配、起草、反馈修订、复评和交付检查。缺少材料时先完成不受影响的部分。只读、局部修改和执行限制继续生效。首页保留八条进阶指令，新增十个行为评测场景和两个触发样例。

Start with “Use $cw-master to complete this assignment.” The skill works from the available brief, course materials, drafts and feedback through review and delivery. Narrow requests and execution limits still apply. The eight targeted prompts remain available. Added ten behavioral scenarios and two trigger examples.

## [v3.8](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.8) · 2026-12-08

- 时间或字数有限时，先排必改项和前置步骤，再按评分收益、退步风险和耗时安排其余修改。
- 提交演练逐件比对最终 ZIP 与已测目录，检查包内常用文档，标出同名旧版。食堂示例演示如何发现装错的源码，并从更正后的包里重跑测试。
- 正式验收按依赖核对证据版本。评分口径或范围变化时停止计算分差。限定检查时可保留暂时排除的问题编号，恢复后重新核验。
- Word 改稿会标出复选框和表单属性变化。新增 35 项工具测试和 C86–C95 十个行为场景。

Plan revisions against time and word limits. Compare a final ZIP with tested files and check common documents inside it. The canteen example catches stale code and reruns the corrected package. Formal checks now compare evidence versions and scoring context. Excluded issues keep their IDs for later review. Word checks flag changes to form controls. Added 35 tool tests and ten behavioral scenarios.

## [v3.7.2](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.7.2) · 2026-12-08

日常改稿保留声明原文和空栏，不重复提醒。提交前核对必填项。用户明确要求时才依据事实起草 AI 使用或贡献说明，签字与确认由本人完成。新增 C79–C85 七个行为场景。

Routine edits preserve declarations and blank fields without repeated reminders. Submission reviews flag missing required entries. Drafts use the facts supplied and require an explicit request. The user signs and confirms personally. Added scenarios C79–C85.

## [v3.7.1](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.7.1) · 2026-12-08

默认按文档处理 AI 使用条款。用户可以限定一次请求或本对话的同一作业，也可随时恢复。写作、评分、复评和提交核对使用相同范围。排除项不计零分或通过。新增 C73–C78 六个行为场景。

Users can now exclude document AI-use rules for one request or one assignment in the current chat and restore them at any time. By default, the rules apply. Writing, scoring, reassessment and submission checks use the same scope. Excluded items remain unassessed. Added six behavioral scenarios.

## [v3.7](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.7) · 2026-12-08

- 读题时定点检查图表、公式和 OCR 疑点。按题匹配本学期讲义或课堂代码，分清指定方法与课堂示范。获准后可参考本人往期作业的格式。
- 提交前分别判断完成情况和核实程度，优先列出必改与待核。跨轮复查区分问题移位、新增、回归和无法对应。
- 按风险分配核验投入，按依赖选择并行分工，保留正式终审与轻量改稿边界。
- 增加三个只读辅助工具和 C61–C72 十二个行为评测场景。工具回归与实际任务表现分别评估。

Match each question to course materials, inspect uncertain source details and reuse approved formatting conventions. Submission reviews separate confirmed issues from missing evidence. Track findings across revisions, focus verification on consequential questions and parallelize independent checks where permitted. Three read-only tools and twelve new behavioral scenarios support these workflows.

## [v3.6.2](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.6.2) · 2026-12-07

首页横幅、技能图标和安装包统一使用折页 W 标识。安装包内含适合小尺寸的 PNG 和可缩放的 SVG。技能流程、工具逻辑与默认偏好未变。

The README banner and the installed skill now share the folded W mark. The ZIP includes a compact PNG and a scalable SVG. Workflows, tools and default preferences are unchanged.

## [v3.6.1](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.6.1) · 2026-12-07

本次更新集中在安装与使用体验。技能目录中仅更新版本标识，保留 v3.6 的操作流程和工具逻辑。

This patch updates packaging and documentation. Only the version labels changed inside the skill. The v3.6 workflow and executable tools are unchanged.

- 增加独立安装包和 SHA-256 校验值。Added a standalone skill ZIP and a SHA-256 checksum.
- 提供双语安装指南及任务提示。Added setup instructions and example prompts in Chinese and English.
- 增加[边界测试示例](examples/boundary/README.md)，使用同一套用例复现修复前后的结果。Added a reproducible before-and-after example using seven shared cases.
- 在 Windows 和 Python 3.14.6 上运行 134 项工具回归，全部通过。All 134 tool tests passed on Windows with Python 3.14.6.

## [v3.6](https://github.com/Eason-Dai25/cw-master/tree/v3.6)

新增项目测试生成、代码截图逐行比对和基于依赖关系的增量验收。

Added test generation for Python command-line scripts, line-by-line screenshot checks and dependency-based rechecks.

## 更早版本 · Earlier versions

以下为开发历程摘要。此前版本未全部发布为 GitHub 标签。

These development milestones predate the first GitHub release. Some versions have no public tag.

| 版本 | 主要变化 | Highlights |
| --- | --- | --- |
| 3.5 | 故障用例、跨文件追踪和改后验收 | Fault cases, cross-file evidence tracking and post-edit checks |
| 3.4 | 轻量改稿、评分校准与动态复评 | Lightweight edits, score calibration and risk-based review |
| 3.3 | 分项对照、独立复评与局部回滚 | Criterion-level comparison, independent review and selective rollback |
| 3.2 | 演示证据、程序恢复与学术声明核查 | Demo evidence, recovery tests and disclosure review |
| 3.1 | 按需摘要与跨轮复查 | On-demand summaries and follow-up checks |
| 3.0 | 核对结果及修订内容，增加评测集 | Result verification, revision checks and evaluation cases |
| 2.0 | 分项评分、版本与提交检查 | Rubric scoring, version comparison and submission checks |
