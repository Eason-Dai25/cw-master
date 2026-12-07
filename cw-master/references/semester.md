# 多课程进度、真实反馈与学期复盘

## 只在用户需要时建立记录

优先使用用户已有的课程目录和记录。查看进度、收集反馈、汇总真实成绩或学期复盘才进入本模块。用户只要审稿、临时查看、限定附件或禁止记录时不建立长期档案。不要读取无关课程、移动用户文件、自动登录平台、改变全局记忆或用模拟分数填充真实档案。

用户要求跟踪、保存或更新时，在获准的私有工作目录维护一个 UTF-8 JSON 索引，提交区和技能目录之外。按“学期、课程、作业编号”定位唯一记录，先保留旧版，再更新目标项，其他不变。版本历史沿用[交付日志](delivery.md)。路径优先用相对路径，教师用本地代号，凭据只写证据位置，不存口令、姓名或原始隐私文本。只读查询可以直接用标准输入传递临时数据。

下面是虚构样例，不能当作用户成绩。只跟踪进度时每项只需 term、course、task、status。status 依次可用 planned、draft、review、ready、submitted、graded。due 写含时区的截止时间，final 写有效文件或目录，next 写最小下一步。submitted 必须核对实际回执或标为用户自述，receipt 字段存在仅表示记了位置。不要从 ready 自动推断已交。

```json
{"assignments":[
  {"term":"Demo-S1","course":"EX101","task":"CW1","status":"graded",
   "kind":"report","marker":"T1","rubric":"R1","final":"CW1/final",
   "receipt":"CW1/private/confirmation","next":"用原始证据解释偏差",
   "feedback":[{"id":"F01","point":"补单位","state":"verified","location":"表 2","proof":"已对照导出稿表头"},
               {"id":"F02","point":"解释阈值","state":"pending"}],
   "grades":[{"item":"analysis","max":20,"estimate":16,"actual":14,
     "estimate_version":"final-A","actual_version":"final-A",
     "source":"教师分项表第 2 行","comparable":true,"notes":"比较基准解释不足"}]},
  {"term":"Demo-S1","course":"EX102","task":"CW2","status":"draft","next":"核对教师补充要求"}
]}
```

用 [course_review.py](../scripts/course_review.py) 只读核对索引。示例命令如下。

```text
python scripts/course_review.py "D:/course-private/index.json" --term Demo-S1
python scripts/course_review.py - --course EX101
```

脚本汇总进度、未解决反馈 ID、可比成绩对和排除原因。0 表示输入成功，2 表示需修正输入。反馈状态 open、pending、verified、already、na、declined 分别是待处理、待核实、已验证、原已满足、不适用、暂不采纳。后四种要求实际位置与核验依据或明确理由。记录是线索，不能替代打开成品复查。

## 校准与复盘

- 先盲评当前版本，再揭示教师分数和理由。只用用户提供或获准查看的真实成绩。保存教师评分来源、实际提交版本及当时的估分版本。复评时看过真实成绩的分数不可冒充提交前预测。历史估分缺失填 null，实际零分填 0。分项未知时只比较可比总分，不倒推各项。
- comparable 仅在分母、计分阶段、扣罚、评分对象均可比时为 true。两处版本号优先填相同交稿哈希或已核实的版本标识。缺教师来源、版本不同、未配对、评分口径不明的项目不得混入校准。
- 按学期、课程、教师、量表版本、作业类型、评分项和满分分组。估分减实分，除以满分再乘 100 得百分点差。正值表示高估。样例中的 16/20 对 14/20 是高估 2 原始分、10 个百分点。报告样本量、每次偏差、平均有向偏差和平均绝对误差。不得把一份作业的多个评分项当作独立作业数。
- 逐项读教师评语，区分证据不足、评分规则变化、格式扣分和审阅判断错误。学期总结只保留有证据的教训、下次可验证动作、适用边界及未决事项。单份只能描述个案，多份也不能自动加减固定分数、套用其他课程、承诺未来准确率或覆盖当前题面。
