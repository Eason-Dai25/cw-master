# CW Master v3.6

CW Master 是一款课程作业助手，能帮你拆解题目、对照评分表审阅和修改报告、测试程序，并核对截图、运行结果和提交文件。

## 安装

下载 [v3.6 源码包](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v3.6.zip) 并解压。将里面含有 `SKILL.md` 的 `cw-master` 文件夹复制到 `~/.codex/skills/`。如果已经安装旧版，先备份原目录。新开对话后使用 `$cw-master`。

## 使用示例

**只读审阅**

> 用 $cw-master 对照题面和评分表审阅这份作业，列出高风险缺项及对应证据。不要修改文件或运行程序。

**修改和复评**

> 用 $cw-master 在副本里修改报告，保留原稿。对比修改前后的评分项，独立复核受影响的结论，检查引用和版面。

**代码和证据核验**

> 用 $cw-master 在隔离副本里生成并运行边界测试，逐行核对报告中的代码截图。将本次实测与沿用的旧结果分开列出，不要上传作业。

## v3.6 新增功能

| 功能 | 使用范围 |
| --- | --- |
| [生成项目测试](cw-master/references/project-tests.md) | 按接口与预期生成单文件 Python 命令行测试脚本。其他工程按项目适配。 |
| [逐行核对截图](cw-master/references/code-shot.md) | 比较独立转录与源码，检查缩进、行号、缺行和字符差异。图像一致不能证明程序已运行。 |
| [增量验收](cw-master/references/incremental.md) | 按文件内容和依赖关系安排复测。核实旧证据后再决定哪些结论可以保留。 |

## 回归测试

完整工具回归需要 Python 3.10 或更高版本，以及 python-docx、pypdf、openpyxl 和 Pillow。可在仓库根目录执行以下命令。

```sh
python -B cw-master/evals/run_tests.py
```

生成测试脚本和运行作业是两个步骤。执行前应检查副作用，使用隔离副本。临时目录无法阻止程序访问网络或外部文件。

[技能入口](cw-master/SKILL.md) · [评测方法](cw-master/references/benchmark.md) · [提交检查](cw-master/references/submission-check.md)
