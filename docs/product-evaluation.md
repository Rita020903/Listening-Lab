# Listening Lab · Which scripts can leave the editor?

[中文](#中文) · [Correct H05](https://rita020903.github.io/Listening-Lab/?lang=en&case=H05) · [Qwen study](model-evaluation.md)

**A complete audio file can contain the wrong lesson.** On 36 synthetic pages, the editor used to clear five flawed scripts for recording. The revised rule fixed four of those scripts and held one for review. It also held one previously correct script. I would keep that trade-off for this demo and measure the extra review work on unseen material before expanding the rule.

| Scope | Pages | Exact scripts cleared, before → after | Wrong scripts cleared | Pages held |
|---|---:|---:|---:|---:|
| Three simulated editions | 24 | 15 → 15 | 0 → 0 | 9 → 9 |
| Targeted boundary cases | 12 | 6 → 9 | 5 → 0 | 1 → 3 |
| Combined | 36 | **21 → 24** | **5 → 0** | **10 → 12** |

The three outcomes partition each row. A page clears only when the real import preview accepts it without review. Exact means every spoken word, role and turn in order matches the reference after normalizing layout punctuation. Holds include three empty pages. Each held page counts once, regardless of the number of issues. This measures queue size. No editor time or human acceptance rate was collected.

### What changed

- **C01–C04** used punctuation inside narration. In `Remember: bring your coat.`, the parser invented a speaker called Remember and dropped the first word. In a marked monologue it now keeps the complete sentence for Narrator. Named dialogue and explicit narration labels still work.
- **C10** begins `Food: apples and pears.` The editor preserves the full sentence and asks for confirmation. **C11** begins `Mia: We meet at dawn.` This is a genuine name and used to pass. The editor now holds this ambiguous format too. Use `[Listening]` for named dialogue.
- The remaining holds cover classroom directions that could also be speech, unlabelled continuations and missing scripts. The new rule still depends on English punctuation, capitalization and a small set of introductory words. A lower-case multiword label can still slip through. The 12 new cases were designed around known problems. They are a regression set, with no independent holdout.

### Hear the effect of a wrong role

Open [the recorded H05 case](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#H05), choose **Fix L04 in the studio**, and read the printed speaker. Change **Leo** to **Mia**, then **Generate both takes**. Listen to the two L04 clips or open each full recording to inspect its tracks and captions.

This exercise replays the saved Qwen plan. The editor queues v1, saves your correction and renders v2 in the same temporary library. Its two new WAVs use browser meSpeak. In a separate action test with local macOS speech, v1 was 8.476 s with two role tracks, v2 was 8.265 s with three. All four texts stayed in order and only L04 changed voices. The [original model and audio measurements](model-evaluation.md) used a different configuration and remain unchanged. Neither run scores pronunciation.

### Reproduce

Run from the repository root with Python 3.10+. The first command compares a frozen [before](product-before.json) run of the editor at `55429f4` with a fresh run on identical pages and references. The [after](product-after.json) evidence records every draft and issue. The editor receives raw text and edition only. No network, Git or model is needed.

```sh
python3 -B evaluate_product.py
python3 -B evaluate_product.py --json
python3 -B -m unittest tests.test_product
```

Optional `node tests/repair.test.js` uses Node 20+, Python and at least three installed English voices. It exercises the edit action with a small DOM stub, the demo API, real local synthesis and temporary files. This checks job revisions and clips independently of browser playback.

## 中文

[亲手校正 H05](https://rita020903.github.io/Listening-Lab/?lang=zh&case=H05) · [Qwen 原始评测](model-evaluation.md#中文)

**录音有声，台词和角色仍可能出错。** 36 页模拟教材中，旧版让 5 页有错的脚本进入可录制状态。新版自动修正其中 4 页，另外 1 页转人工校对。代价是原先正确的 1 页也需要人工确认。我会在演示里保留这条规则，再用没参与改规则的新教材检验增加的工作量。

| 样本 | 页数 | 整页正确且放行，旧 → 新 | 错误放行 | 待校对 |
|---|---:|---:|---:|---:|
| 三个模拟教材版本 | 24 | 15 → 15 | 0 → 0 | 9 → 9 |
| 针对已知问题设计的变体 | 12 | 6 → 9 | 5 → 0 | 1 → 3 |
| 合计 | 36 | **21 → 24** | **5 → 0** | **10 → 12** |

三种结果互斥。逐页调用工作台的导入预览，允许直接录制才算放行。按导入规则规范化标点后，台词、角色和顺序必须全部符合参考稿。校对工作量按页计，一页多处问题只算一次，含 3 页空稿。没有测量真人操作时间或采纳率。

- **C01–C04** 的独白含冒号或破折号。旧版把 `Remember: bring your coat.` 的第一个词当成角色，音频丢了这个词。新版在独白段保留整句，明确标出的旁白和普通对话仍按角色分流。
- **C10** 的 `Food: apples and pears.` 保留全文并请求确认。**C11** 的 `Mia: We meet at dawn.` 确实是人名，旧版原本正确，新版也会要求确认。带人名的对话建议写在 `[Listening]` 下。
- 其余待校对页包含可能是台词的课堂指令、无角色续行和空稿。规则依赖标点、英文大小写及少量引导词，小写多词角色名仍可能被当成正文。12 页变体用于回归，未设独立留出集，无法据此推断新教材的错误率。

从 [H05 实测页](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#H05) 进入工作台，将 L04 从 **Leo** 改成 **Mia**，点 **合成前后两版**。可以单听 L04，也可以试听整课并对照角色轨与字幕。工作台读取已有 Qwen 稿，先生成 v1，再保存你的选择并生成 v2。两版由浏览器 meSpeak 重新合成，刷新即重置。

另用本机 macOS 语音跑通了此操作。v1 为 8.476 秒、2 轨，v2 为 8.265 秒、3 轨。4 句台词和顺序一致，仅 L04 声线变化。不同引擎和设置会影响时长，历史 Qwen 与音频数据保留原样。两次都没有评判发音质量。

在仓库根目录执行上面的 Python 命令，即可离线复跑。脚本检查输入页和参考稿一致，再比较 [旧版实跑记录](product-before.json) 与 [新版逐页证据](product-after.json)。导入器只接收原文和教材版本。可选的 Node 命令需要 Node 20+、Python 和至少三种本机英语声线。它用简化的页面对象调用真实纠错逻辑、演示 API 和本机语音，未覆盖浏览器播放。
