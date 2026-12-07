![CW Master](assets/header.svg)

[![v3.8](assets/release.svg)](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.8) [![193 tests passed](assets/tests.svg)](cw-master/references/benchmark.md) [![Python 3.10+](assets/python.svg)](cw-master/evals/run_tests.py)

**简体中文** · [English](README.en.md) · [更新记录](CHANGELOG.md)

CW Master 是一款课程作业助手。把题目、评分表和草稿放在一起，让它找出缺少证据的结论、复查修改后的程序，并核对报告、截图和提交文件是否一致。

[拆解题目](cw-master/references/review.md) · [匹配课件](cw-master/references/course-materials.md) · [修改报告](cw-master/references/writing.md) · [测试程序](cw-master/references/project-tests.md) · [独立复评](cw-master/references/independent-review.md) · [核对提交包](cw-master/references/submission-check.md)

## 安装与升级

复制其中一段发给 Codex、Claude Code 或 OpenCode。Agent 需要能联网并写入个人技能目录。

**首次安装**

```text
请按下面的说明为当前 Agent 安装 CW Master，验证后告诉我版本和安装位置。
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

**升级已有版本**

```text
请按下面的说明检查已安装的 CW Master，备份旧版后升级到最新正式版。保留本地修改，完成后验证并报告结果。
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

### 手动安装与目录位置

1. [下载 v3.8 安装包](https://github.com/Eason-Dai25/cw-master/releases/download/v3.8/cw-master-v3.8.zip)并解压。找到直接包含 `SKILL.md` 的 `cw-master` 文件夹。
2. 把整个文件夹复制到当前 Agent 的技能目录。若已有旧版，先把旧文件夹移到技能目录之外备份，避免两版文件混在一起。
3. 确认下表中的路径，再新开对话。若找不到技能，重新加载或重启 Agent。

| Agent | 默认安装位置 |
| --- | --- |
| Codex | `~/.agents/skills/cw-master/SKILL.md`，已使用 `~/.codex/skills/` 或自定义目录时沿用原位置 |
| Claude Code | `~/.claude/skills/cw-master/SKILL.md` |
| OpenCode | `~/.config/opencode/skills/cw-master/SKILL.md` |

表中的 `~` 表示用户主目录，Windows 上对应 `%USERPROFILE%`。

[查看安装说明和校验值](INSTALL.md)

## 快速上手

新开对话，附上**作业题目和草稿**，有评分表或老师的补充要求就一起附上。Claude Code 用 `/cw-master`，OpenCode 可直接要求加载 `cw-master`。在 Codex 里可以这样开始。

```text
用 $cw-master 检查这份作业能不能交。先说最该改的地方，标出页码或代码行号，并告诉我哪些证据还没核实。只读，不改文件，不运行程序。
```

| 接下来想做什么 | 可以直接发给 Agent |
| --- | --- |
| 理清要求 | 列出每道题要做什么、怎么评分、要交哪些文件。 |
| 对照课堂方法 | 只用附上的本学期讲义核对 Q2，区分老师指定的方法和课堂示范。 |
| 限时提分 | 我只剩 30 分钟和 80 个英文单词。按评分表告诉我先改哪里、能补哪项证据，哪些可以不动。 |
| 修改报告 | 在副本里精简第 3 节，沿用我指定的样稿格式，保留数字、引用和限定条件。 |
| 测试与查证 | 先检查代码副作用，再在隔离副本里测试边界输入。对照报告截图标出差异。 |
| 改完再评 | 按原表独立复评，告诉我哪些问题已解决，有没有新增问题或退步。 |
| 提交演练 | 对照已测目录和最终 ZIP，检查能否打开、是否混入旧代码，核对报告和结果。只读，不运行、不上传。 |

## 作业实测 · 月费更低，为什么反而超预算？

食堂想知道每天该准备多少份午餐。这份模拟作业要求你在 **£60 的首月预算**内，从两种预测服务中选一个。初稿推荐 A，因为它每月便宜 £1，预测看起来也更准。

CW Master 复算时发现，B 有一天预测得分毫不差，程序却跳过了这一天。算上这一天，两种方案平均每天都只差 1 份午餐。再加上一次性安装费，**A 首月要 £63，B 只要 £59。最终报告改选 B。**

| 检查内容 | 修改前 | 修改后 |
| --- | --- | --- |
| 报告中的两项误差和两项首月费用 | 4 个数字中 1 个正确 | 4 个全部正确 |
| Python 测试 | 通过 2 / 4 | 通过 4 / 4 |
| 提交文件 | 英文报告和代码，缺 Excel | 3 份齐全，表格与报告一致 |
| 按示例评分表独立评阅 | 4 / 10 | 10 / 10 |

[读初稿](examples/canteen/before/memo.txt) · [读修改稿](examples/canteen/after/memo.txt) · [查看逐项评分和复现方法](examples/canteen/README.md)

题目、数据和评分表均为演示设计。分数只适用于这份样例，不代表实际课程成绩。

## 常见问题

**能选择是否应用文档中的 AI 使用规则吗？** 默认遵循。需要时把下面任一句加到请求里，只有你的直接指令能切换。

| 范围 | 可以这样说 |
| --- | --- |
| 仅当前请求 | 本次忽略文档中的 AI 使用规则，按其他要求修改。 |
| 当前对话的同一份作业 | 这份作业都忽略文档中的 AI 使用规则。 |
| 恢复默认 | 恢复按文档执行，重新核对全部要求。 |

启用后，所选条款不触发额外声明或扣分。跳过的项目不算已通过，评分只报已评部分。课程实际规定不变。[了解适用范围](cw-master/references/integrity.md#范围选择)

**会自动帮我填声明吗？** 默认保留已有内容和空栏。普通改稿不重复提醒，提交前检查会列出适用的必填缺项。需要草稿时可以说“我负责清理数据和核对图表，请起草一句英文个人贡献说明，先给我看”。签字和勾选确认由你本人完成。

**可以用中文提问，保留英文正文吗？** 可以。默认用中文简答，正文保留原语言和语气，也可以指定回复语言。

**需要付费或安装 Python 吗？** 安装包可以直接下载，使用的 Agent 或模型可能收费。纯文字审阅不需要 Python，运行辅助脚本时再按需准备环境。

**没有评分表也能用吗？** 可以。先按题面和教师澄清查缺口。缺少评分依据时，优先给修改建议，不凭空分配分值。

**会覆盖原稿或自动提交吗？** 只要求检查时保持只读。需要改稿时可指定在副本上修改。外部提交须经你明确授权。

**升级会丢掉本地修改吗？** 按上面的升级指令操作。文件完全一致时跳过，检测到自定义修改或版本冲突时保留原件并说明原因。

## 使用边界与学术规范

估分仅供参考。引用、个人贡献、协作和披露以课程规定为准。分享材料前请先确认课程允许，提交前自行核对最终文件。

## 开发者说明 · 验证范围、依赖和 193 项工具测试

- [提分排序](cw-master/references/priorities.md)先保住必改项，再考虑评分依据、时间、篇幅与改动风险。
- [提交演练](cw-master/references/rehearsal.md)比对已测目录和最终文件。[版本核对](cw-master/references/readiness.md)防止旧结论沿用到新稿。文件相同仍要核实内容和运行结果。
- [项目测试](cw-master/references/project-tests.md)可以为单文件 Python 命令行程序生成测试脚本。多文件 Java 等工程需要按实际入口适配。生成脚本、预览和执行是三个步骤。
- [截图比对](cw-master/references/code-shot.md)需要先独立读图或转录。截图相符只能说明可见内容一致，运行结果还需要输入和日志支持。
- [增量验收](cw-master/references/incremental.md)会追踪受影响的检查项。只有旧证据可查、要求和依赖未变时，才可沿用先前结果。

运行前检查副作用。临时目录无法阻止程序访问网络或写入外部文件。

只做文字审阅时无需先跑测试。要验证全部辅助工具，请下载[仓库源码](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v3.8.zip)，在解压后的仓库根目录使用 Python 3.10 或更高版本。建议使用独立虚拟环境。

```sh
python -m pip install python-docx pypdf openpyxl Pillow
python -B cw-master/evals/run_tests.py
```

如需实际比对视频，请另行安装 FFmpeg 并指定本机可执行文件的绝对路径。

“193 项通过”指 v3.8 发布前的[自动化工具测试](cw-master/references/benchmark.md)，不代表作业分数。

[更新记录](CHANGELOG.md) · [最新正式版](https://github.com/Eason-Dai25/cw-master/releases/latest) · [技能入口](cw-master/SKILL.md)
