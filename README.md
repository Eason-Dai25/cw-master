![CW Master](assets/header.svg)

[![v3.7](assets/release.svg)](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.7) [![158 tests passed](assets/tests.svg)](cw-master/references/benchmark.md) [![Python 3.10+](assets/python.svg)](cw-master/evals/run_tests.py)

**简体中文** · [English](README.en.md) · [更新记录](CHANGELOG.md)

CW Master 是一款课程作业助手。把题目、评分表和草稿放在一起，让它找出缺少证据的结论、复查修改后的程序，并核对报告、截图和提交文件是否一致。

[**下载 v3.7 安装包**](https://github.com/Eason-Dai25/cw-master/releases/download/v3.7/cw-master-v3.7.zip)　·　[查看修复示例](examples/boundary/README.md)　·　[阅读技能入口](cw-master/SKILL.md)

## 让 Agent 自动安装

复制下面整段，发给 Codex、Claude Code、OpenCode 或其他支持技能的 Agent。

```text
请按这个链接里的说明为当前 Agent 安装 CW Master，安装后验证并告诉我结果。
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

Agent 需要能联网并写入个人技能目录。已安装相同版本时会跳过，遇到本地改动会保留原文件。[查看安装说明](INSTALL.md)

## 手动安装与首次使用

1. 下载上方安装包并解压。找到直接包含 `SKILL.md` 的 `cw-master` 文件夹。
2. 把整个文件夹复制到当前 Agent 的技能目录。若已有旧版，先把旧文件夹移到技能目录之外备份，避免两版文件混在一起。
3. 新开对话，附上题目和草稿。下方示例使用 Codex，Claude Code 可用 `/cw-master`，OpenCode 可直接要求加载 `cw-master`。

| Agent | 默认安装位置 |
| --- | --- |
| Codex | `~/.agents/skills/cw-master/SKILL.md`，已使用 `~/.codex/skills/` 或自定义目录时沿用原位置 |
| Claude Code | `~/.claude/skills/cw-master/SKILL.md` |
| OpenCode | `~/.config/opencode/skills/cw-master/SKILL.md` |

表中的 `~` 表示用户主目录，Windows 上对应 `%USERPROFILE%`。

> 用 $cw-master 对照评分表只读检查这份作业。先列出最可能影响得分的三处问题，给出页码或代码行号，指出缺少的证据。不要修改文件或运行程序。

没有评分表时，可以先提供题面和教师的最新要求。没有依据的分项应标为待核。

## v3.7 · 今晚能交吗？

如果报告和截图都写着 MAE 为 1.5，三行绝对误差却是 2、1、0，CW Master 会先指出两处都应改成 1.0。只有截图时，它会另列一项待核内容，提醒你提供原工作簿检查公式。已确认的错误和还缺的证据可以同时出现。

| 你可以这样问 | 这次检查会做什么 |
| --- | --- |
| 只看所附的本学期讲义，核对 Q2 用的方法 | [定位课件](cw-master/references/course-materials.md)，回查原页及公式，区分指定方法和课堂示范。 |
| 参考我指定的往期报告格式整理这份草稿 | [沿用格式习惯](cw-master/references/writing.md)，不带入旧稿的身份、数据或结论。 |
| 今晚要交，先说最该改什么 | [先报提交判断](cw-master/references/review.md)，详列最重要的 1–3 项，同时保留其他阻断项。 |
| 改完了，旧问题解决了吗？ | [追踪同一问题](cw-master/references/revision.md)，区分移位、解决、回归和新增。 |

简单任务只读必要材料。复杂任务可以并行核查互不依赖的部分，再统一复核。是否能并行取决于当前工具与授权。

## 按任务选择用法

| 我想做什么 | 可以直接发送的提示 |
| --- | --- |
| 理清要求 | 用 $cw-master 把题目拆成应交文件、评分项和每项所需的证据。 |
| 修改报告 | 用 $cw-master 在副本里精简第 3 节，保留所有数字、引用和限制条件，改完逐项复查。 |
| 验证程序 | 用 $cw-master 先检查副作用，再在隔离副本中运行正常输入和边界测试。列出预期值、实际值和失败位置。 |
| 核对截图 | 用 $cw-master 逐行核对报告截图和最终源码。标出看不清的行，不要用源码补齐截图。 |
| 检查提交包 | 用 $cw-master 按题面核对文件名、格式、压缩包内容和报告版本。区分本轮实测与沿用结果，不要上传。 |

## 修复示例 · 为什么 8 个座位订不了？

规则允许一次预订 1 到 8 个座位，包含两端。原程序接受 1 和 4，却把 8 判为越界。

```diff
- if 1 <= seats < 8:
+ if 1 <= seats <= 8:
```

| 同一组 7 个用例 | 输入 8 | 通过数 |
| --- | --- | --- |
| 修改前 | `OUT_OF_RANGE` | 6 / 7 |
| 修改后 | `BOOKED` | 7 / 7 |

[复现这个例子](examples/boundary/README.md)可以看到两版源码、共用测试输入和运行命令。示例使用合成数据，无需真实作业。

## 验证范围

- [项目测试](cw-master/references/project-tests.md)可以为单文件 Python 命令行程序生成测试脚本。多文件 Java 等工程需要按实际入口适配。生成脚本、预览和执行是三个步骤。
- [截图比对](cw-master/references/code-shot.md)需要先独立读图或转录。截图相符只能说明可见内容一致，运行结果还需要输入和日志支持。
- [增量验收](cw-master/references/incremental.md)会追踪受影响的检查项。只有旧证据可查、要求和依赖未变时，才可沿用先前结果。

运行代码前检查副作用。临时目录无法阻止程序访问网络或写入外部文件。作业内容、个人贡献和披露请按课程要求如实核实。

## 运行工具回归测试

只做文字审阅时无需先跑测试。要验证全部辅助工具，请下载[仓库源码](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v3.7.zip)，在解压后的仓库根目录使用 Python 3.10 或更高版本。建议使用独立虚拟环境。

```sh
python -m pip install python-docx pypdf openpyxl Pillow
python -B cw-master/evals/run_tests.py
```

如需实际比对视频，请另行安装 FFmpeg 并指定本机可执行文件的绝对路径。

“158 项通过”指 v3.7 发布前的[自动化工具测试](cw-master/references/benchmark.md)，不代表作业分数。
