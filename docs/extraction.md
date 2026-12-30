# 从模拟教材到可配音台词

三册示例都是为本项目编写的短篇练习。每份原稿混有标题、课堂指令、页码、问题或答案。提取器识别有听力标记的小节，保留原文及跳过的行，供编辑核对。纯阅读单元不进入听力列表。

## 先看结果

| 版本 | 单元 | 预期结果 |
| --- | --- | --- |
| Harbor 7 | Unit 2 · At the library | Mia 与 Leo 商量碰面的时间。5 行对话，清理全角冒号和重复空格。 |
| Harbor 7 | Unit 4 · The wrong platform | Sam 与 Kay 查看站台。4 行对话。原稿中这一节重复出现一次。 |
| Meadow 7 | Lesson 3 · At the library | Jo 与 Pat 讨论借阅规则。4 行对话。与 Harbor 7 的同名材料分别保留。 |
| Meadow 7 | Lesson 5 · A day by the river | 一位向导介绍路线。3 行独白。 |
| Meadow 7 | Lesson 6 · The class garden | Lina、Ben 和 Kim 分工照看花园。5 行三人对话。 |
| Orbit 8 | Module 1 · A change of plans | Rae 与 Eli 核对日程。4 行对话。 |
| Orbit 8 | Module 2 · The missing notebook | 有音轨编号和问题，正文缺失。须先补录。 |
| Orbit 8 | Module 3 · The last ferry | 旁白、Nora 与 Finn 合计 5 行。按原文顺序分配声音。 |

初始原稿共识别 9 个听力片段。去重后保留 8 条材料，其中 7 条完整，共 30 行台词。若为缺稿补录以下三行，完整材料数应变为 8，台词总数应变为 33。

```text
Eli: Have you seen my blue notebook?
Rae: I found it on the bench outside the art room.
Eli: Thank you. I'll put it in my bag now.
```

## 自行准备原稿

每册教材填一个版本名，每节写一行编号和标题。下面三种写法可以混用。编号使用 1 到 3 位数字，可附一位英文字母。听力标记单独占一行。同一单元有多段独立录音时，可分别使用 Unit 2A 和 Unit 2B。

### 角色与冒号

```text
Unit 7 | The art room
[Listening]
Listen and choose the correct time.
Mia: Can we use the art room at noon?
Leo: The room will open at half past twelve.
[Questions]
1. When will the room open?
Answer: Half past twelve.
```

### 两列文字

```text
Lesson 8 — A picnic
Audio script
Speaker | Text
Jo | Did you pack the cups?
Pat | Yes. They are beside the apples.
Questions
Where are the cups?
```

若从表格复制内容，先把角色和台词放在同一行，中间输入竖线。复杂排版、分栏或扫描件需要先整理为连续文本。

### 旁白加对话

```text
## Module 6: A windy day
【听力原文】
Narrator — A gust of wind lifts the paper kite.
Nora — Hold the string!
Finn — I have it.
【答案】
Finn is holding the string.
```

若整节只有一位讲述者，可把标记换成 `[Monologue]`，再逐行输入英文正文。无角色标签的行将采用 Narrator。普通听力段落缺角色时会提示复核。保留作答问题和答案时，务必使用独立的结束标记，例如 `[Questions]`、`Answer key` 或 `【练习】`。正文中角色自己说出的问句仍属于台词。

## 可能是指令，也可能是台词

`[Monologue]` 里的 `Remember: bring your coat.` 这类句子由 Narrator 读完整句。疑似人名的前缀（例如 `Mia: We meet at dawn.`）会保留整句并要求校对。确认属于角色名时，编辑为 `Mia: We meet at dawn.`，去掉草稿自动添加的 `Narrator:` 前缀。明确的角色对话建议放入 `[Listening]`。

`[Monologue]` 内无角色名、以 Listen to、Listen for、Listen again 或 Listen and 开始的句子会列为待复核。预览保留原文行号和插入位置。入库后在校对页点「恢复为台词」可把句子放回原顺序，点「撤销恢复」可移出。若已经手动改稿，请对照原文自行插入，避免覆盖编辑。明确标注 `Narrator: Listen to the birds.` 的台词会直接保留，题目区和以 `Directions:` 开头的课堂指令仍会跳过。

复核后录音使用确认的文稿版本。新旧音频和字幕保留各自的台词与时间轴。[专项检查](../tests/test_boundaries.py)可重放相关情况。

## 如何复核

1. 对照原文，确认所有应朗读的台词都存在。页码、音轨编号、题干和答案应留在跳过的内容中。无法识别的正文会提示原文行号。缺稿不自动编造内容。
2. 角色名称使用英文字母开头，最多 40 个字符。大小写不同的同名角色沿用首次出现的写法。仅有一位角色归为独白，多位角色归为对话，多位角色中含 Narrator 或 Voice-over 时归为混合材料。
3. 每节允许 1 到 60 行台词、最多 10 位角色，每行最多 450 字，正文合计最多 6000 字。请移除非英语提示、控制符、方括号、尖括号、花括号和反斜杠。含数字的时间可写成完整英文句子。
4. 再次导入时，系统按教材版本、单元、标题核对身份，检查角色和台词序列是否相同。标题相同但版本不同的材料不会合并。同一节出现不同内容时，先人工核对版本差异。

规则适用于以上带标记的文本。自动换行导致角色与正文分离、无标题录音、题目混入独白等情况需要人工整理。请只使用原创或已获授权的材料。

[提取器](../listening/extract.py) 与 [回归样例](../tests/test_extract.py) 可配合阅读。在项目根目录运行 `python3 -m unittest tests.test_extract -v` 重放示例。
