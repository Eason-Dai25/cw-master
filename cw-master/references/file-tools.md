# 标准命令与判读

## 文件保护

对“其余不动”、改动多文件或正式交付，范围允许时用 [check_files.py](../scripts/check_files.py) 建立清单并按操作类型核验。下面命令在技能目录运行，实际替换为绝对路径。仅扫描获准目录或单文件，清单路径必须全新、父目录已存在且在目标之外。

```text
python scripts/check_files.py snapshot "D:/CW/submit" "D:/CW/work/pre-02.json"
python scripts/check_files.py compare "D:/CW/submit" "D:/CW/work/pre-02.json" --allow report.pdf --add appendix.pdf
```

- 每个 --allow 只表示必须修改一个已有文件，--add 表示新增，--delete 只在已获删除授权且确需验证时使用。参数只声明预期，不会执行增删改。可重复，用精确相对路径，单文件用文件名。省略代表全部应保持不变。
- 退出 0 仅表示变动集合和类型匹配或基线已保存。1 表示意外变化、应改未改、变空或异常缩小等，2 表示清单、路径或读取失败。核对 JSON，包括原有空文件。哈希不验证正文、排版、权限或全部元数据。
- 版本 2 绑定原始路径。旧版清单须从真实未改基线重建，不能拿修改后的文件冒充。换目录时用两份明确的文件比对。链接、重解析点等受限时改用安全副本或允许范围内的单文件手工核验。

## 版本与修改记录

实质编辑后按每份产物使用 [compare_versions.py](../scripts/compare_versions.py)。无 --record 仅比较。允许持久记录时，在提交区之外预建每门课独立的私有日志目录，每次追加一个唯一 JSON。使用短事实，避免写入个人信息、证据正文或密钥。

```text
python scripts/compare_versions.py "D:/CW/work/v01/report.docx" "D:/CW/submit/report.docx" --record "D:/CW/work/history" --reason "Q3 调整结论" --decision "A 已改，B 保留" --teacher "按新说明列出单位" --check "数据表未变" --pending "封面是否计页待定" --score "分析项估分 15/20，未变"
```

后五类说明可重复，按实填写。记录含时间、前后文件名、大小和哈希，区分用户拒绝、已采纳和待核实事项。工具返回 0 表示完成比较，应另查 changed 是否符合预期。1 提示空文件或体积大幅下降，2 为输入或读取错误。UTF-8 文本给从零起算、左闭右开的行区间，Office 与 ZIP 按 CRC 及大小列出变化部件，最多显示 100 条。PDF 等仅作字节比较。必须另查实际内容。日志不等于备份，不能证明作者身份。下次先核对作业标识和成品哈希再引用旧记录。用户禁用记录时只在本次核对。
