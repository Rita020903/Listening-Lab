# Who says “Leo, we can rest here”?

[中文](#中文) · [Inspect H05](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#H05) · [Model replies](qwen-local.json) · [Audio measurements](audio-local.json) · [Reproduce](#reproduce)

Mia says this to Leo. Qwen gave the line to Leo, who then answered himself. The recording has the right four lines, in order, and passes the file checks. The reference lasted 7.539 seconds across three voices. The model version lasted 7.528 seconds across two. An 11 ms difference concealed a missing speaker.

I ran Qwen2.5-1.5B-Instruct locally on 24 fictional pages. It selected the lines and assigned speakers. I passed the resulting scripts through Listening Lab’s speech and mixing code, then compared them against recordings made from the reference scripts. This is a new study of the public rebuild. The original internship workflow and real textbooks were outside its scope.

### Where did the lines go?

| Check | Result | What counts |
| --- | ---: | --- |
| Extraction recall | 61/73 | Reference turns selected. Twelve were missing. |
| Extraction precision | 61/81 | Selected candidates that belonged in the recording. Twenty were extras. |
| Speaker assignment in isolation | 65/73 | All reference lines were tested, including missed lines. Three wrong names and five unusable replies. |
| Reached the right voice | 54/73 | A reference line had to be both selected and routed correctly. |
| Exact plans | 5/24 | Every line ID and speaker in order. Four matching scripts and one correctly empty page. |
| Matching scripts among model WAVs | 4/22 | Compares text and assigned voices. Audio quality is a separate question. |

**Why 74 clips, even though 12 lines went missing?** Of the 61 selected reference turns, 54 reached the right speaker, two reached another, and five had invalid role replies. Another 18 clips came from unwanted text. Two more unwanted lines were filtered out because the role was invalid. The third wrong speaker in the isolated test was on a line the extractor had already skipped.

| Simulated book | Lines found | Extras | Right role in isolation | Right line and voice | Exact plans |
| --- | ---: | ---: | ---: | ---: | ---: |
| Harbor 7 · colon | 20/24 | 7 | 22/24 | 18/24 | 0/8 |
| Meadow 7 · table | 21/25 | 8 | 22/25 | 18/25 | 1/8 |
| Orbit 8 · dash and Chinese headings | 20/24 | 5 | 21/24 | 18/24 | 4/8 |

The books vary in wording and layout. Eight deliberately difficult pages per book cannot establish which edition or separator works best.

### Five cases to replay

- [O06 · continuation](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#O06) yielded NONE on a four-line conversation. In isolation, the continuation “We can walk to the pier.” went to Finn instead of Nora. Across the three continuation pages Qwen found only **5 of 10** turns.
- [M04 · three speakers](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#M04) retained only Lina’s closing line. All four turns were assigned correctly when tested separately. Check selection before tuning voices.
- [M05 · narration](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#M05) assigned “Pat raises the curtain.” to Pat. The narrator was describing Pat's action. A comprehension question also made it into the recording.
- [O02 · monologue](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#O02) kept all three lines at extraction. Twice the role reply was a line number. Only “Listen again.” survived. An invalid voice should trigger review.
- [O08 · empty script](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#O08) read a question and its answer. Two of the three missing-script pages produced unwanted recordings. The third stayed silent because the parser discarded structural IDs.

### What I would let through

I also ran the [existing parser](../listening/extract.py) on the same unlabelled pages. It returned 15 scripts without issues, all matching the key. It flagged the three monologues, three continuation pages and three empty scripts for review. [Regression test](../tests/test_local_model.py). Those nine abstentions cost editor time. This small test uses layouts the parser already understands.

I kept the studio’s review workflow. In these layouts I would preserve printed speakers, stop at exercise boundaries and let an editor decide on indented or ambiguous text before rendering. The replay deliberately exposes mistakes from the isolated experiment. The public app continues to use rules.

### Method and limits

- I wrote [three sets of eight pages](../study_cases.py) with a reference turn and speaker key before inference. Challenges include identical titles, instructions, repetitions, speaker changes, narration, continuations, initials and missing recordings. IDs distinguish identical lines. Input is text with an edition and page boundaries already known. OCR and discovering the speakers from scratch are out of scope.
- The [runner](../evaluate_model.py) made 135 independent, greedy calls without tools or retries. It asked for a list of IDs once per page (64-token cap), then for a single speaker on each of 111 candidate lines (16-token cap). Each role prompt saw the printed page, a roster and the target line, with no selection result or reference. Only the 73 spoken lines count toward standalone role accuracy.
- The parser accepts distinct L-number IDs with two digits in the answer and restores source order. It ignores headers, unknown IDs and non-candidate markers. Selection scores apply **after** this filter. The transcript uses pre-segmented source text without speaker prefixes. Names must match the roster ignoring case and outer whitespace. Invalid names produce no clip. The raw answers remain visible.
- The [audio check](../study_audio.py) used macOS English system voices through the app, 150 words per minute, 300 ms pauses, 22,050 Hz mono 16-bit PCM. Both scripts use the same voice mapping within each page. All 21 reference and 22 model WAV bundles passed checks for non-silent clips, timestamps, captions, speaker tracks, reconstructed waveforms and ZIP contents. Empty plans generated no file. Script agreement compares source text and assigned voices using the manifest. There was no independent transcription or listening panel for pronunciation or naturalness.
- The replay shows the recorded measurements. Optional playback uses your browser’s installed voices. The original speech files stay local.

## 中文

[对照 Mia 和 Leo 的录音计划](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#H05) · [查看漏提取](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh&result=missed) · [分错角色](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh&result=role)

**Mia 叫了一声 Leo，结果 Leo 开始自问自答。** 在 H05 里，Mia 说 “Leo, we can rest here.”，下一句由 Leo 回答。模型却把两句都交给了 Leo。四句齐全、顺序也对。参考稿 7.539 秒、三条角色轨，模型稿 7.528 秒、两条角色轨。时长只差 11 毫秒，Mia 的声轨却消失了。

我在本机用 Qwen2.5-1.5B-Instruct 处理 24 页原创模拟教材，分别测试提取与分流，再用工作台的语音引擎合成参考稿和模型稿。这是对公开重建版的新实验，未使用真实教材或实习期间的工作流配置。

| 评测环节 | 结果 | 统计口径 |
| --- | ---: | --- |
| 提取召回 | 61/73 | 应读台词漏了 12 句 |
| 提取精确率 | 61/81 | 选中的候选行里混入 20 行指令、题目等内容 |
| 独立分流 | 65/73 | 每句应读台词都单独问角色。3 句答错人，5 句返回无效名称 |
| 正确进入对应声轨 | 54/73 | 既选中，又分对角色 |
| 整页计划一致 | 5/24 | 逐行编号和角色一致，含 4 页有稿、1 页正确留空 |
| 有声成品脚本一致 | 4/22 | 分母是生成的模型稿录音，核对台词和角色 |

**为什么漏提取 12 句，成品反而有 74 句？** 选中的 61 句正文里，54 句分对角色，2 句分错，5 句角色无效被跳过。另有 20 行误收，其中 18 行进了录音，2 行因角色无效未合成。独立分流分错的第 3 句已经在提取阶段漏掉了。

| 教材版式 | 应读命中 | 误收 | 独立分流正确 | 台词和角色均正确 | 整页计划一致 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Harbor 7 · 冒号 | 20/24 | 7 | 22/24 | 18/24 | 0/8 |
| Meadow 7 · 表格 | 21/25 | 8 | 22/25 | 18/25 | 1/8 |
| Orbit 8 · 破折号和中文标题 | 20/24 | 5 | 21/24 | 18/24 | 4/8 |

每册只有 8 页刻意设计的样例，文本和排版都在变，不能据此判断哪种教材或分隔符更适合模型。

### 错误如何传到成品

- [O06 跨行续句](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#O06)的四句对话被整段跳过。单测分流时，Nora 续说的 “We can walk to the pier.” 又被分给 Finn。三页跨行材料共 10 句，只提取到 5 句。
- [M04 三人轮流说话](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#M04)只留下 Lina 的最后一句，逐句问角色却四句全对。此时应先查选句。
- [M05 旁白](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#M05)中 “Pat raises the curtain.” 本由旁白描述 Pat 的动作，录音却让 Pat 自己念，还读了课后问题。
- [O02 独白](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#O02)三句都提取到了，两次分流却收到行号，成品只剩 “Listen again.”。无效角色应交给编辑复核。
- [O08 空稿](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#O08)把问题和答案都录了进去。三页空稿有两页误生成，另一页因为程序排除了版式行而正确留空。

### 编辑在什么时候介入

我把相同原文交给[现有提取规则](../listening/extract.py)，直接通过的 15 页逐句与参考一致。其余 9 页需要编辑检查，独白、跨行和空稿各 3 页。[同题回归测试](../tests/test_local_model.py)保留了这一对照。规则熟悉这些版式，人工复核也有时间成本。

因此我保留了工作台原有的校对流程。明确写出的角色沿用原文，遇到练习区就停止提取，跨行、歧义指令和空稿先交给编辑。评测回放保留了模型独立处理时的错误。

### 方法和边界

- 推理前写好[模拟教材和参考答案](../study_cases.py)。题型覆盖同名异稿、指令、重复、多人换轮、旁白、跨行、姓名缩写和空稿。事先划分页和候选行，使用去掉标签的原句送入语音引擎。未测试扫描件识别或自动发现角色名单。
- [本机脚本](../evaluate_model.py)共执行 135 次独立推理。24 次整页提取行号，各限 64 个 token。对含干扰项的 111 个候选行逐行询问角色，各限 16 个 token。分流只看到原页、名单和目标行，未提供参考答案和提取结果。独立分流指标只统计 73 句应读台词。使用贪心解码，不重试。
- 从提取回答中读取 L 加两位数字的编号，去重并恢复原序，忽略不存在的行号及非候选版式行。报告使用过滤后的结果。角色名忽略首尾空格与大小写，无法匹配则跳过合成。原始输出可在回放中展开。
- [语音验收](../study_audio.py)使用 macOS 英语系统声线，同页两稿共用角色映射。每分钟 150 词，句间停顿 300 毫秒，22,050 Hz 单声道 16 位 PCM。参考稿 21 份、模型稿 22 份有声文件均通过非静音、字幕、时间轴、角色分轨、波形拼接及 ZIP 内容校验。空计划不生成录音。脚本一致性依据台词及声线清单检查，未用语音转写或真人听评验证发音和自然度。
- 网页展示本机实测记录。可选试听使用访问者浏览器的本地英语声线。原始录音保留在本机。

## Reproduce

Check the recorded results offline with Python 3.12. 在项目根目录复算，无需模型或声线。

```sh
python3 -B evaluate_model.py --check
python3 -B study_audio.py --check
python3 -B -m unittest tests.test_local_model tests.test_study_audio
```

For fresh inference on Apple silicon, supply a complete local copy of the [pinned 4-bit checkpoint](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677) with tokenizer. The runner verifies the weight file. Choose new paths outside the checkout. The render needs three distinct [English voices](voices.md). Results can vary across runtimes and voices.

重新推理使用 Apple 芯片和完整本地权重，替换模型路径。合成需要至少三条可用英语声线。请指定仓库外的新目录。若仅想重新合成已发布的计划，可以略过推理并将下方两处输入文件改为 `docs/qwen-local.json`。不同设备、声线及运行库的结果可能不同。

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install mlx==0.33.0 mlx-lm==0.32.2 transformers==5.27.1
python3 -B evaluate_model.py --model-dir /path/to/checkpoint --out ../run.json
python3 -B study_audio.py --input ../run.json --audio-dir ../recordings --out ../measurements.json
python3 -B study_audio.py --input ../run.json --check --report ../measurements.json --audio-dir ../recordings
```
