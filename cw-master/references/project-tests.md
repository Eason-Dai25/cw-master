# 生成项目专用测试

先按[故障测试](fault-testing.md)从题面、样例和实际入口确定正常对照、单项变体与可观察预期。不要拿待测程序的当前输出定义正确答案。只读审查只探测，不生成文件。允许生成时把驱动和合成数据留在作业与提交包外。获准运行且审过副作用才用最后一行。

```text
python -I -B scripts/project_tests.py project
python -I -B scripts/project_tests.py project --spec cases.json --out check.py
python -I -B check.py project
python -I -B check.py project --run --timeout 30
```

[生成器](../scripts/project_tests.py)支持平铺目录中单个 UTF-8 Python 脚本。静查报告入口、主程序判断行号、字面量 argparse 参数和待查调用。先核对实际分支、依赖和默认路径。生成与预览不导入、不执行作业。输出脚本独立运行，拒绝覆盖或写进项目。入口名、源码或内嵌用例哈希不符时停止。修订后沿用相同预期另生成一份，核对两边 `spec_sha256`。

## 最小 cases.json

假设程序从 CSV 读取记录并报告行数。第二例只改首行的值，检验拒绝后没有写出结果。

```json
{"cases":[
  {"id":"ok","args":["--src","in.csv"],
   "csv":{"name":"in.csv","row":{"id":"r{i}","value":"3"},"repeat":2},
   "expect":{"exit":0,"stdout":"rows 2","unchanged":["in.csv"],"contains":{"out.txt":"total=6"}}},
  {"id":"bad","args":["--src","in.csv"],
   "csv":{"name":"in.csv","row":{"id":"r{i}","value":"3"},"repeat":2,"first":{"value":"x"}},
   "expect":{"exit":1,"stderr":"invalid value","unchanged":["in.csv"],"absent":["out.txt"]}}
]}
```

- 配置使用 UTF-8 JSON，最多 128 KiB、32 例。可给原文 `stdin`、文本文件 `files` 如 `{"out.txt":"old"}`、空目录名列表 `dirs`、硬链接 `links` 如 `{"alias.csv":"in.csv"}`。仅用合成文件名，参数按项写，禁止绝对路径和上跳。CSV 用字符串或整数，`{i}` 从 0 递增，重复上限一万行。
- 逐例断言退出码与输出子串或结果文件。非零退出必须给出预期提示。检查工作目录前后文件名和内容哈希，仅允许 `contains` 或 `prefix_hex` 指定的结果新增或改变。后者可用 `{"image.png":"89504e470d0a1a0a"}` 查文件头。核查结果中的 `executed`、`checks`、`changed`、输出尾段或错误。退出 0 表示当前步骤成功，1 表示实测阶段有失败，2 表示调用或校验错误。
- 接入[边界计划](../scripts/fault_cases.py)时保存纯 boundary 的 UTF-8 JSON 输出，生成时加 `--plan plan.json`。配置可仅写 `{"boundary":{"accept":{"exit":0,"stdout":"OK"},"reject":{"exit":0,"stdout":"BAD"}}}`。六例按计划原样送入标准输入，行式入口在模板里补换行。重启、竞态与故障注入需另按[恢复测试](recovery.md)适配。

每例只复制已校验源码，使用独立临时目录、精简环境和限时子进程，不经 shell。静查只拦截部分风险，临时目录不能阻止联网、外部写入或派生进程，也看不到写后还原。来源不明或有外部副作用时先做系统级隔离，不具备条件就标未实测。

## 多文件及其他语言

按实际项目另生成最小驱动，复用上述输入和判据。Java 先查 package、完整主类名、源码根、JDK 和构建依赖，审查插件及注解处理器。获准后在临时副本编译到独立 classes 目录，以固定参数列表运行主类，送入合成标准输入或文件，核对退出码、回执、持久记录与无关文件。需要方法级测试时按真实签名生成同包调用，注明绕过的界面。其他语言同理，固定依赖和源码版本，逐例限时，保留失败对照。生成器不支持某种结构时继续按项目适配。
