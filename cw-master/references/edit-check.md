# 改动验收

用真实原稿、授权指令和反馈编号预先建立提交区外的私有临时清单。不能根据成品倒推。对已授权的两个同格式文件运行 [verify_edits.py](../scripts/verify_edits.py)。示例按需替换路径。

```text
python scripts/verify_edits.py before.docx after.docx plan.json
```

```json
{"edits":[{"id":"F1","paragraph":2,"old":"68%","new":"69%"},{"id":"F2","context":"Limitations","old":"Remove me.","new":""},{"id":"F3","manual":true}],"protected":["Keep this sentence."]}
```

- id 唯一，无个人信息。old 必须在基线范围内唯一匹配。paragraph 从 1 起，TXT 按物理行，DOCX 按正文 XML 顺序，含空段、表格段落。PDF 改用从 1 起的 page，需 pypdf。context 限同段或同页。匹配不唯一时扩展原文，避免重叠。new 为空删除，段内新增连同原有锚点替换。
- 退出 0 仅表示规范化文字与预期相符。1 查看 flags 和失败编号。2 输入或读取失败。text_matched 指预期文字相符，local_text_matched 仅局部相符，其余待核。protected 核出现次数，整体另验位置。manual 代表人工项，示例必然待核。
- 统一 Unicode 与空白，非 PDF 忽略空段。扫描件、跨段重排、字段、公式、图片、样式、页眉和分页必须看渲染，组件变化只提示。保留文件级检查与评分复核。正文通过不证明数据正确或反馈解决。
- DOCX 正文的内容控件和旧式表单另比对复选框内部状态、下拉选项、绑定属性等。即使显示文字未变，出现 `docx_form_controls_changed` 也要逐项核对授权和真实状态。未提示仍须查看渲染、页眉页脚及实际填写结果。脚本不读取外部绑定值，不验证签名，不代为确认。

跨文件及实质修改另核[效果、回归和证据](release-check.md)。
