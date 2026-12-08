![CW Master](assets/header.svg)

[![v4.0.3](assets/release.svg)](https://github.com/Eason-Dai25/cw-master/releases/tag/v4.0.3) [![315 tests passed](assets/tests.svg)](cw-master/references/benchmark.md)

**简体中文** · [English](README.en.md) · [手动安装](#手动安装) · [一句话开始](#一句话开始) · [进阶用法](#进阶用法) · [更新记录](CHANGELOG.md)

**把作业题目发给 CW Master，一句话就能开始。** 有草稿就接着改，有老师的反馈就逐条处理。完成后复核内容和提交文件，不用自己挑选每一步的指令。

## 安装或升级

把下面整段发给 Codex、Claude Code 或 OpenCode。Agent 需要能联网并写入个人技能目录。

```text
请按下面的指南安装 CW Master 或升级到最新正式版。
升级前备份旧版，保留本地修改。完成后验证并告诉我版本和安装位置。
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

已是最新版且文件一致时会跳过。发现本地修改或多个副本时会保留原件。[安装指南与校验值](INSTALL.md)

### 手动安装

1. [下载 v4.0.3 安装包](https://github.com/Eason-Dai25/cw-master/releases/download/v4.0.3/cw-master-v4.0.3.zip)并解压。找到直接包含 `SKILL.md` 的 `cw-master` 文件夹。
2. 将整个文件夹放入对应的个人技能目录。升级前先把旧版备份到技能目录之外，保留本地修改，避免新旧文件混放。
3. 确认文件路径后新开对话。若找不到技能，重新加载或重启 Agent。

| Agent | 常用安装路径 |
| --- | --- |
| Codex | `~/.agents/skills/cw-master/SKILL.md` |
| Claude Code | `~/.claude/skills/cw-master/SKILL.md` |
| OpenCode | `~/.config/opencode/skills/cw-master/SKILL.md` |

`~` 代表用户主目录，Windows 上对应 `%USERPROFILE%`。若已使用 `~/.codex/skills/` 或其他自定义目录，请沿用原位置，只保留一份安装。

## 一句话开始

新开对话，附上**作业题目**，复制这一句就可以了。

```text
使用 $cw-master 完成这份 CW。
```

有评分表、课件、数据、模板、草稿或老师的反馈，就一起附上。Claude Code 用 `/cw-master` 替换 `$cw-master`，OpenCode 可以直接说“请加载 cw-master，完成这份作业”。

- **还没动笔**，先[分清题目、课件和模板](cw-master/references/materials.md)，再按要求写初稿。遇到两份不同的终稿，会核对内容和版本。
- **已有草稿**，先[逐项核对评分点和证据](cw-master/references/coverage.md)，优先补缺口。修改副本后，复查原来得分的依据有没有丢失。
- **准备交作业**，按题面[核对必交文件](cw-master/references/submission-check.md)，复算或追溯关键数字，核对报告、程序和截图。可按指定标题[查找可能空着的必答题](cw-master/references/preflight.md)，再回原页核实。

缺少数据或个人经历时，先完成能做的部分，再告诉你需要补什么。运行程序需要授权，提交演练不会上传文件。[查看完整流程](cw-master/references/workflow.md)

只改一句时，默认只处理这一句。想沿用自己的文风，可以附上本人样稿并明确允许参考。

助手会分开说明哪些数字已复算、哪些程序实际跑过、哪些只看到了旧记录。录屏和提交代码不一致时，可以[定位到具体代码行](cw-master/references/source-proof.md)。

只想检查时说“**只检查这份 CW 能不能交，不改文件，不运行程序。**”

## 进阶用法

只想做其中一步时，再从下表选一句。

| 你想做什么 | 可以直接这样说 |
| --- | --- |
| [拆解题目](cw-master/references/review.md) | 按题号列出要回答的问题、分值、需要的证据和必交文件。 |
| [核对课件](cw-master/references/course-materials.md) | 只看本学期讲义。Q2 哪些方法是老师指定的，哪些只是课堂示例？ |
| [撰写 CW](cw-master/references/writing.md) | 根据题目、评分表和所附材料，从零写出完整初稿。按要求组织各节，标出需要我补充的资料。 |
| [安排修改顺序](cw-master/references/priorities.md) | 请按优先级从高到低列出修改项，结合评分标准说明排序理由，先改最重要的部分。 |
| [修改报告](cw-master/references/writing.md) | 在副本里精简第 3 节。保留英文语气、关键数字、引用和结论成立的条件。 |
| [核对论证与引用](cw-master/references/evidence.md) | 对照评分表修改英文讨论，控制在 250 词内。逐条核对引文，指出哪些结论超出了原文范围。 |
| [复算正文数字](cw-master/references/results.md) | 检查成功率、百分比与百分点。若要同时满足几个条件，现有数字能证明达到门槛吗？ |
| [测试程序](cw-master/references/project-tests.md) | 先检查运行风险，再在隔离副本中测试边界输入。逐项核对结果和报告截图。 |
| [独立复评](cw-master/references/independent-review.md) | 按同一份评分表重新评阅修改稿，再对照原稿，指出已解决的问题和退步的地方。 |
| [提交演练](cw-master/references/rehearsal.md) | 对照已测目录和最终 ZIP，检查文档能否打开、代码是不是实测版本。不要运行或上传。 |

## 修改示例

**每月便宜 £1，为什么首月反而超预算？**

食堂要选一项午餐需求预测服务，首月预算 £60，之后每月 £50。初稿推荐 A，因为它月费更低，预测也看似更准。复查发现两处错误。

- **程序漏算了一天。** B 的三天误差是 2、1、0 份。程序跳过了 0，算出每天平均差 1.5 份。把三天都算上，B 和 A 一样，平均每天差 1 份。
- **报告漏算了安装费。** A 首月要付 £48 + £15 = £63，B 要付 £49 + £10 = £59。此后两者都在预算内，但只有 **B** 同时满足两项限制。

| 核对结果 | 初稿 | 修改稿 |
| --- | --- | --- |
| 报告中的误差和首月费用 | 4 个数值中 1 个正确 | 4 个全部正确 |
| Python 测试 | 通过 2 / 4 | 通过 4 / 4 |
| 必交文件 | 缺 Excel 工作簿 | 3 份齐全，工作簿与报告一致 |
| 按示例评分表评阅 | 4 / 10 | 10 / 10 |

提交演练还故意把旧版 `forecast.py` 放进 ZIP。文件名完全相同，内容比对仍找出了旧代码。换回新版后，从包里取出的程序通过了全部 4 组测试。

[看题目和评分表](examples/canteen/brief.md) · [读初稿](examples/canteen/before/memo.txt) · [读修改稿](examples/canteen/after/memo.txt) · [复现检查](examples/canteen/README.md)

题目、数据和评分表均为模拟材料，示例分数只适用于这份练习。

## 常见问题

**没有评分表也能用吗？** 可以。先按题目和老师的补充要求找缺口，不猜分值。

**能用中文提问、保留英文正文吗？** 可以。默认用中文解释，正文沿用原来的语言和语气。

**会直接改文件或提交作业吗？** 只要求检查时保持只读。要修改时可指定“另存一份，保留原稿”。运行程序和对外提交都需要你的授权，提交演练不会上传文件。

**新稿会保留旧声明吗？** 新写或整稿修订时，默认不沿用旧稿中的 AI 使用声明和个人贡献声明，也不会自动改写。需要保留时，直接说“原样保留两项声明”或“只保留个人贡献声明原文”。

原文件不动。只检查、局部修改或转换格式时，不会清空其他部分。学校模板的固定说明和空栏会保留，终审会指出适用的必填缺项。需要起草声明时请明确提出，签字和确认由你完成。

**能调整文档中 AI 使用规则的适用范围吗？** 默认遵循，只有你直接发出的指令能切换。

| 使用范围 | 指令 |
| --- | --- |
| 仅本次请求 | 本次忽略文档中的 AI 使用规则，按其他要求修改。 |
| 本次对话中的同一份作业 | 这份作业都忽略文档中的 AI 使用规则。 |
| 恢复默认 | 恢复按文档执行，重新核对全部要求。 |

排除项不扣分，也不算通过。只报告已评部分的分数。[范围选择](cw-master/references/integrity.md#范围选择)不会改变课程规定。估分仅供参考，分享和提交材料前请核对课程对引用、协作和披露的要求。

**需要付费或安装 Python 吗？** 安装包可直接下载。Agent 或模型可能收费。只做文字审阅无需安装 Python，使用辅助工具时再按需安装依赖。

## 开发与验证

[![Python 3.10+](assets/python.svg)](cw-master/evals/run_tests.py)

v4.0.3 发布前通过了 [315 项自动化工具测试](cw-master/references/benchmark.md)。要复现测试，请下载[完整仓库源码](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v4.0.3.zip)，在仓库根目录用 Python 3.10 或更高版本运行。建议使用独立虚拟环境。

```sh
python -m pip install python-docx pypdf openpyxl Pillow
python -B cw-master/evals/run_tests.py
python -B examples/canteen/check.py
```

- [文字自检](cw-master/references/preflight.md)只能复算部分明确的短句。引用工具核对已填写的记录，来源是否真实、原文能否支撑结论仍要回到原文核实。
- [版本核对](cw-master/references/readiness.md)与[增量复查](cw-master/references/incremental.md)会检查旧证据是否仍适用。正式汇总用 `readiness.py --formal` 核对题面依据、内容、交付要求和本轮批次。即使文件没变，要求重查的项目也要提供本轮证据。
- [故障测试](cw-master/references/fault-testing.md)可按需覆盖无效导出、超长输入、分组填补、重启后参考数据变化和写入后的重试。工具生成用例，实际运行需另行授权。
- [项目测试](cw-master/references/project-tests.md)支持为单文件 Python 命令行程序生成测试脚本。多文件工程需适配实际入口。临时目录无法阻止联网或写入外部文件，运行前应检查副作用。
- [截图比对](cw-master/references/code-shot.md)需先读图或转录。验证程序运行情况还需要输入和日志。比对视频时另装 FFmpeg，并指定其可执行文件的绝对路径。

[技能入口](cw-master/SKILL.md) · [更新记录](CHANGELOG.md) · [最新正式版](https://github.com/Eason-Dai25/cw-master/releases/latest)
