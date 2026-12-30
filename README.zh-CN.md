# Listening Lab · 多版本教材听力工作台

**[在线体验](https://rita020903.github.io/Listening-Lab/?lang=zh)** · [一分钟导览](https://rita020903.github.io/Listening-Lab/?lang=zh&tour=1) · [English](README.md) · [个人作品集](https://rita020903.github.io/Rita020903/?lang=zh) · [下载源码](https://github.com/Rita020903/Listening-Lab/archive/refs/heads/main.zip)

把教材里的对话做成听力练习。提取台词后，给每个角色选声线、调语速，连播整段或单独试听某一句，再导出整课录音、角色分轨和字幕。

**为什么 Leo 会自问自答？** 我在本机用 Qwen2.5-1.5B 测试了 24 页模拟教材。Mia 的台词被分给了 Leo，四句话都在，三条角色轨却少了一条，两版录音只差 11 毫秒。模型共选中 73 句应读台词中的 61 句。把模型稿交给工作台的语音引擎后，生成的 22 份录音都通过了文件检查，只有 4 份的台词和角色与参考稿完全一致。

[对照两份录音计划](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh#H05) · [找回整段漏读的对话](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=zh&result=missed#O06) · [双语报告与复跑](docs/model-evaluation.md#中文)

[**校正 L04 并合成前后两版**](https://rita020903.github.io/Listening-Lab/?lang=zh&case=H05) · [工作台对照评测](docs/product-evaluation.md#中文) · [离线复跑](evaluate_product.py)

**哪些脚本应该先让人看一眼？** 36 页模拟教材中，调整导入规则后，错误放行从 5 页降到 0 页。4 页自动修正，待校对增加 2 页，其中 1 页原本正确。运行 `python3 -B evaluate_product.py` 可单独复查工作台规则的取舍，和 Qwen 实测分开计量。

[![At the library 的五句台词依次排在 Mia 和 Leo 的轨道上，下方可以核对台词、调整声线和语速。](docs/screenshots/demo-zh-CN.jpg)](https://rita020903.github.io/Listening-Lab/?lang=zh)

**两版教材都有一课叫 *At the library*，怎样确认录音对应哪一版？** 点「连播台词」听 Harbor 7 里的 Mia 和 Leo 对话，点轨道上的编号单听一句。再切到 Meadow 7，听听换了谁、说了什么。

> 在线版通过 Pyodide 在浏览器里运行 Python 和 SQLite。刷新页面会重置示例工作区。在线版可以试听、导出 WAV、字幕和 ZIP。首次合成会从 jsDelivr 加载 [meSpeak 2.0.2](https://www.npmjs.com/package/mespeak/v/2.0.2)（GPL）和英语声线，台词留在浏览器中。使用系统声线或长期保存教材库请运行本机版。

应用默认显示英文。点击 **中文** 或 **EN** 可原地切换，保留当前工作进度。

[原稿格式](docs/extraction.md) · [配置英语声线](docs/voices.md) · [HTTP 接口与脚本](docs/api.md)

## 学生会听见鸟叫那一句吗？

在「教材提取」中载入「独白复核示例」，点「预览提取结果」。旧版把 “Listen to the birds.” 当成课堂指令跳过，现在它会进入待复核状态，暂停生成。依次点「确认入库」「校对与补录」「恢复为台词」。核对三句台词，勾选确认并保存文稿。生成音频后，第二条字幕应包含恢复的句子。还可以改动一句再生成，对照两次录音。

[8 项专项检查](tests/test_boundaries.py)覆盖独白、重复句、课堂指令和问题区。运行 `python3 -m unittest tests.test_boundaries -v` 即可复测。[生成流程测试](tests/test_pipeline.py)会检查改稿后旧版字幕是否保持原文。规则适用于带标记的英语材料，歧义句仍需编辑核对。

## 我的实践和重建范围

我曾使用 Coze 搭建工作流，把不同版本的教材作为输入。原工作流配置没有留存，音频处理方式也无法确认。这次独立重建时，我从内容编辑在播放前要核对的一件事出发，重新设计了听力稿提取、角色分流和语音合成。**这一页里，学生究竟应该听到哪几句？**

## 从原型到编辑工作台

**同名课文要能共存。** 我先用[早期原型](examples/prototype/README.zh-CN.md)试了同名异稿。在角色轨道上方切换 *At the library* 的教材版本并查看原文，Harbor 7 里的 Mia 和 Leo 在约放学后见面，Meadow 7 里的 Jo 和 Pat 在讨论借阅鸟类图鉴。工作台用版本、单元、标题和文稿一起判断重复，两课都保留。重复收录的 *The wrong platform* 则只入库一次。详见[提取测试](tests/test_extract.py)。

**稿件不完整时停下来。** 页面里可以有音轨编号、指令和练习题，却连一句可朗读的正文都没有。在「质量检查」打开 *The missing notebook*，编辑要先补齐并确认听力稿，避免把练习题当作台词读出来。

**录音能回到对应的稿件。** 我把播放原型扩展成带有生成队列的编辑工作台。每次生成都保存当时的稿件版本和声线设置。编辑可以单独试听一个角色，改稿后对比前后两次录音。[流程测试](tests/test_pipeline.py)会检查后续编辑是否影响已提交的任务。

三册教材及台词均为原创模拟样例。

## 本机启动

在包含 `run.py` 的目录执行以下命令。需要 Python 3.10 或更新版本，含标准库中的 SQLite。使用 Windows 时可将 `python3` 换成 `py -3`。

```sh
python3 run.py
```

打开[本机工作台](http://127.0.0.1:8791/)，保持终端运行。按 Ctrl+C 停止。前后端由同一进程提供，无需 API 密钥、账户、Node 构建或外部数据库。默认仅绑定本机回环地址。

**试听和导出需要至少一种已安装的英语声线。** 应用启动时自动检测。没有声音时仍能提取、校对和保存文稿。

| 系统 | 语音环境 |
| --- | --- |
| macOS | 安装英语系统声音，确保 `say` 和 `afconvert` 可用 |
| Windows | Windows PowerShell、System.Speech 和可识别的英语语音包 |
| Linux | 安装支持英语的 `espeak-ng` 或 `espeak`，例如 Debian / Ubuntu 可用 `sudo apt install espeak-ng` |

安装后重启服务。缺失的声线会重新分配，发生变化的文稿会产生新版本。请检查音色和语速后再批量合成。详见[语音配置与排错](docs/voices.md)。

## 用三篇课文走一遍

| 打开位置 | 试一试 | 应该看到什么 |
| --- | --- | --- |
| 配音工作台 → `At the library` | 切换 Harbor 7 和 Meadow 7，对照原文 | 前者是 Mia 与 Leo，后者是 Jo 与 Pat。两个版本各自保留 |
| 听力材料 → Orbit 8 → The last ferry | 试听旁白、Nora 和 Finn，调整停顿，然后生成 | 三个角色按原顺序交替。打开「试听成品」，切换角色或点击台词定位 |
| 质量检查 → The missing notebook | 核对 Track 02 下缺失的正文，填入模拟稿，勾选确认并保存 | 原始片段依然可查，补录版本可以生成。再次编辑后，旧录音仍可在队列打开 |

用「搜索与筛选」按教材、类型或状态查找课文。角色轨道上的编号代表发言顺序，生成后可在「试听成品」查看根据真实音频计算的时长和字幕时间。

**第一次运行**可见 3 册教材、9 个听力片段，重复 1 条，入库 8 课。其中 7 课共 30 句可合成，另有 1 课待补录。批量生成默认勾选当前筛选范围内尚未生成的有效稿，每批最多 25 课。这些数字来自随附样例。

## 导入自己的练习

进入「教材提取」，先用预填的新课模板试一次。也可粘贴正文、读取 UTF-8 TXT 或 DOCX 正文段落。单份文件最多 3 MiB，每次最多 12 万字、100 个听力片段。读取含文字层的 PDF 需在运行服务的同一 Python 环境执行 `python3 -m pip install pypdf` 并重启。只处理未加密、60 页以内的文字版 PDF，扫描件请先做文字识别。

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

预览应提取 2 句、跳过 4 行。确认入库后再预览同一份，系统会标为重复。把 `noon` 改成 `two` 再导入，会保留两份文稿并提示复核。每课限 60 行、10 位角色、每句 450 字符、台词总计 6,000 字符。更复杂的排版可先编辑为[支持的标记格式](docs/extraction.md)。

## 从原稿到音频

| 环节 | 实现与检查 |
| --- | --- |
| 文本处理 | 按单元、小节和标记提取听力区，统一空白与标点格式，过滤常见页码、课堂指令和练习区，保留原稿供核对 |
| 分类与去重 | 根据发言人识别独白、对话和带旁白的对话。用版本、单元、标题及规范化文稿判定重复。同位置异稿、空稿或格式异常需人工确认 |
| 语音分流 | 每位角色对应本机声线和每分钟 100–210 词的目标语速。可共用声音。单句试听和最终合成调用同一引擎 |
| 批量生成 | SQLite 保存提交时的版本、角色设置和任务状态。后台逐句合成，在句间插入 0–5,000 毫秒停顿。可在句间取消，失败后可重试 |
| 验收 | 检查空音频、近乎静音的句子及整课时长。由采样位置计算整课和角色分轨的时间轴。读音、语调与教学适用性由人试听确认 |

点击「下载全部 ZIP」可获取 `lesson.wav`、`clips/` 逐句音频、`roles/` 角色独听音频、`captions.srt` 整课字幕和 `manifest.json` 时间轴与声线清单。音频统一为单声道、22,050 Hz、16 位 PCM。单课最长 20 分钟。角色独听会跳过其他人的台词。

## 重现与开发

```sh
# 在其他端口创建不带样例的新库
python3 run.py --port 8792 --data .listening-empty --empty

# 在项目目录运行自动化测试
python3 -m unittest discover -v
```

- [静态前端](listening/static/index.html)通过[本机 HTTP 服务](listening/server.py)访问[工作区与队列](listening/store.py)。[提取规则](listening/extract.py)、[文件与去重处理](listening/material.py)、[声线适配](listening/tts.py)和[混音与导出](listening/mix.py)可单独测试。请从服务地址打开页面。
- 默认工作区 `.listening/` 保存数据库、原始听力片段、文稿及生成文件，重启后保留。`--empty` 只对新库生效。请将自定义数据目录设在仓库外，或确保加入忽略列表。每库上限 500 课，界面展示最近 60 批导入和 500 个任务。
- 自动化测试用模拟语音样本验证文件、时间轴、HTTP 和并发行为。[接口示例](docs/api.md)可在真实设备上生成并下载一课。音色、速度和可用声线数量取决于本机系统。
- 此项目面向单机试用。处理材料前请确认使用权限。发布仓库时仅包含源码和虚构样例。分享录音前请自行核对教材与所用声音的使用条件。

## 语音分流的范围

公开版按角色分流带标记的英文台词，再合成声音。输入是文本，不支持从已有混音中分离说话人，也不自动推断任意版式中的缺失台词。

[MIT License](LICENSE)

## 早期案例

- [早期浏览器听力练习原型](examples/prototype/README.zh-CN.md)

[浏览器演示的构建与部署](demo/README.md)
