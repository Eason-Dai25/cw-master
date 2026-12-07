# Can I book eight seats? · 订 8 个座位可以吗？

This synthetic booking CLI accepts **1 through 8 seats**, inclusive. Both versions accept 4 and reject 9. Only a request for exactly 8 exposes the bug in [the original](before/seats.py). [The fix](after/seats.py) changes one comparison.

这个虚构的订座程序每次允许预订 **1 到 8 个座位，含两端**。两个版本都接受 4、拒绝 9。要发现上限判断有误，关键是试一次 8。[修复前](before/seats.py)和[修复后](after/seats.py)只差一个等号。

```diff
-    if 1 <= seats < 8:
+    if 1 <= seats <= 8:
```

## Run from the repository root · 在仓库根目录运行

Use Python 3.9+ with the standard library. Read both scripts and the shared [seven cases](cases.json) first. Generate a separate driver for each version in the parent directory. Use fresh filenames if either already exists.

使用 Python 3.9 或更高版本，无需安装依赖。先查看两个脚本和共用的 [7 个用例](cases.json)。下面的命令在仓库上一级目录为两个版本分别生成测试脚本。若文件已存在，请在所有命令中换用新文件名。

```text
python -I -B cw-master/scripts/project_tests.py examples/boundary/before --spec examples/boundary/cases.json --out ../cw-before.py
python -I -B cw-master/scripts/project_tests.py examples/boundary/after --spec examples/boundary/cases.json --out ../cw-after.py
python -I -B ../cw-before.py examples/boundary/before
python -I -B ../cw-after.py examples/boundary/after
```

The previews should show `executed: false` and matching `spec_sha256` values. Only `--run` executes the examples. Run each line separately. The first driver exits with code 1 as expected. Temporary directories provide no security sandbox.

两份预览应显示 `executed: false`，且 `spec_sha256` 一致。加上 `--run` 才会执行示例。请逐行运行，第一条命令预期返回退出码 1。临时目录无法提供安全沙箱保护。

```text
python -I -B ../cw-before.py examples/boundary/before --run
python -I -B ../cw-after.py examples/boundary/after --run
```

## Read the results · 查看结果

| Version 版本 | Passed 通过 | `max` (8 seats / 8 个座位) | Driver exit 测试脚本退出码 |
| --- | --- | --- | --- |
| Before 修复前 | 6/7 | `OUT_OF_RANGE` on stderr | 1 |
| After 修复后 | 7/7 | `BOOKED` on stdout | 0 |

Find `"id": "max"` in each JSON result. Both runs expect `BOOKED` and exit code 0 for that case. The other six cases still pass, including the rejection of 9.

在两份 JSON 结果中查找 `"id": "max"`。这个用例始终要求输出 `BOOKED` 并以 0 退出。其余 6 个用例在两次测试中均通过，确认修复后仍会拒绝 9 个座位的请求。
