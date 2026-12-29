# 英语声线与本机合成

服务端使用本机已经安装的语音引擎。你可以先导入和检查教材，再为角色选择声线。完整音频导出需要至少一个兼容的英语声线。安装语音包后请重启服务，重新读取列表。

| 平台 | 使用条件 | 语速与声线 |
| --- | --- | --- |
| macOS | 系统自带 `say` 和 `afconvert`，已安装可用英语声线 | 优先 Samantha、Daniel、Karen。只列出适合课文朗读的常用英语声音。 |
| Windows | Windows PowerShell 可加载 System.Speech，且能识别至少一个英语语音包 | 读取本机可用的英语语音。System.Speech 采用相对速度档位，每分钟词数为近似目标。 |
| Linux | 系统路径中存在 `espeak-ng` 或 `espeak`，支持英语及 22,050 Hz 音频 | 通过英语语言包的变体区分角色。音色偏合成。 |

macOS 或 Windows 找不到可用的原生英语声线时，也会检查系统路径中的 eSpeak。Windows 只检查可执行的 EXE 程序。浏览器自带的朗读声音和服务端可调用的声线可能不同。只有一个声线时，可以让角色共用声音，或安装更多英语声音再分配。

## 启动前检查

在含有 `run.py` 的项目目录中执行下列命令，Windows 可以使用 `py -3` 代替 `python3`。

```sh
python3 -c "from listening.tts import discover; print(discover())"
```

输出包含引擎、声线列表和检测说明。若引擎显示为 `none`，可先检查系统语音设置。Linux 下可通过系统软件包管理器安装 espeak-ng，例如在 Debian 或 Ubuntu 上安装 `espeak-ng` 软件包，然后运行 `espeak-ng --voices` 确认存在英语条目。应用不会自动安装语音包。

以下例子只检查第一条声线能否写出非空语音。它不播放音频，也不在项目内保存文件。

```python
from listening.tts import RATE, discover, synth

engine = discover()
if not engine["voices"]:
    raise SystemExit(engine["message"])
voice = engine["voices"][0]
pcm = synth("The first bus leaves at nine.", voice["id"], 145)
print(voice["name"], round(len(pcm) / (2 * RATE), 2), "seconds")
```

## 信号与错误处理

- 每次合成一条台词。角色名、标题、教材页码和批注不应进入朗读正文。输出是每秒 22,050 个采样点、单声道、16 位小端有符号 PCM，供上层按顺序拼接。
- 语速允许 100 到 210 的整数。实际朗读速度与声音、标点、数字读法有关。请试听每位角色的第一句再批量生成。
- 输入必须包含英语字母或数字。请去除换行、语音控制指令、方括号、花括号、尖括号与反斜杠。引擎只接收登记过的声线，台词经临时文本文件或标准输入送入程序。
- 零帧、全静音、音频截断、采样格式不符和语音程序超时都会报错。即使系统程序返回成功，也会检查音轨内容。没有声音时请换用另一条已安装的声线，并检查运行程序能否访问本机语音服务。
- 切换设备后请重新核查角色声线。本机声线名称和变体不能保证跨系统一致。发布音频前请确认教材内容和所选语音的使用范围。

## 验证

`python3 -m unittest tests.test_tts -v` 使用模拟程序和短 PCM 片段测试三个接口，覆盖参数校验、超时、空音轨与文件格式。实际设备可运行上面的单句检查。代码包不附带第三方音色或教材录音。
