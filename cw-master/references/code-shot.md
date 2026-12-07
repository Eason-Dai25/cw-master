# 代码截图逐行核验

按[修改验收](release-check.md)定位最终文件中的实际截图、交付源码版本与应覆盖的行。先独立逐行读图，再看源码。只读时用标准输入，不保存转录。工具不可用时逐行人工核对，无法辨认处保留待核。程序输出及现场性另查[结果](results.md)和[演示](demo.md)。

[check_code_shot.py](../scripts/check_code_shot.py) 需 Python 3.9+、Pillow 和本技能同目录脚本。只读本地静态 PNG、JPEG、BMP 或 WebP 与 UTF-8 源码。第一条返回 image.sha256 和待核，第二条从标准输入读取 UTF-8 JSON，也可将短横线换成已有转录路径。

    python -B scripts/check_code_shot.py shot.png app.py --lines 15-16,21
    python -B scripts/check_code_shot.py shot.png app.py --lines 15-16,21 --transcript - --reference fresh.png --previous old.png

```json
{"image_sha256":"换为原图的64位十六进制SHA-256","method":"visual","rows":[[15,"    if x <= 3:"],[16,"        return 'A'"],[21,""]]}
```

- --lines 是预期源码行号，从 1 开始，含两端，升序不重叠。仅在确实分段时跳号。rows 按图中顺序录入可见行号和原文，保留空行、重复、缩进、引号、运算符和字面量。明确空行写空串，看不清的行号或原文写 null。折行、裁切、制表符等有疑问先看原件，不能按源码补全。method 可取 visual（模型读图）、manual（人工）、ocr（外部识别，须再看图）。图像哈希不符时停止逐行比较。
- checks 给出源码行、图中行和差异，extras 列多余或无法定位的行。行数相同且行号差固定时按顺序对齐，offset 为图中行号减源码行号，偏移仍待核。其余按行号对照。candidates 最多列出 8 处同文候选，不能凭重复文字自动认定位置。除 BOM 和换行格式外逐字符比较。
- 两个图片参数均可省略。--reference 用最终源码按相同字号、窗口、行号和裁切独立重渲染，另核渲染文本与源码。--previous 传旧图。分别比较完整文件 SHA-256 及尺寸与解码 RGBA 像素 SHA-256。新图与重渲染不符或与旧图像素相同都需查原因，字体变化和代码未改均可能影响判断。
- 退出 0 仅说明指定范围内转录相符且所给图片对照未触发复核，1 看 issues，2 查输入或依赖。脚本不自动识图，不验证转录、参考图来源或范围完整性。即使像素相同也不能证明截图真实、程序运行或现场操作。回报图号、源码位置、相符行数、差异和待核项。
