# 在 Mac 上导出听力音频

这是为公开版独立设计的可选步骤。原先的音频处理方式未确认。本目录不附带教材或录音。

先从网页导出一条练习，把文件命名为 `lesson.json`，放到脚本所在目录。在该目录运行以下命令。需要 Python 3.9 或更新版本，以及 macOS 自带的 `say`、`afconvert` 和已安装的英语声线。

```sh
python3 export_wav.py lesson.json practice.wav
```

脚本按台词顺序生成一份 22,050 Hz、16 位、单声道 PCM WAV，默认每两行之间额外留出 600 毫秒。导出过程不自动播放，也不覆盖同名文件。请选择本机支持硬链接的目录，例如 Mac 本地的 APFS 卷。

## 让两位角色使用不同声线

先用第一条命令查看本机声线，选择标有 `en_` 的名称。第二条命令演示如何指定两种声线，并把停顿改为 800 毫秒。

```sh
say -v '?'
python3 export_wav.py lesson.json dialogue.wav --voice Samantha --voice2 Daniel --gap-ms 800
```

按角色首次出现的顺序分配声音。第二位角色使用 `--voice2`，其他角色均使用主声线。省略第二声线时，所有台词用同一声音。停顿可设为 0 到 10000 毫秒。

## 文件格式

脚本只读取 `lines`，不朗读角色名或标题。以下短句是原创示例。

```json
{
  "edition": "Demo",
  "unit": "1",
  "title": "A meeting point",
  "lines": [
    {"speaker": "Jo", "text": "Shall we meet on the bridge at noon?"},
    {"speaker": "Zoe", "text": "The station clock is easier to find."}
  ]
}
```

使用 UTF-8 JSON，文件上限 1 MiB。每条练习包含 1 至 100 行，角色名最多 80 个字符，每行台词最多 1500 个字符，合计最多 15000 个字符。请使用非空单行文本，台词中不要包含方括号或语音控制指令。

如果没有生成有效音频，请确认在 macOS 本机运行，检查声线是否可用，再尝试其他已安装的英语声线。浏览器预览和本机导出的音色可能不同。

运行 `python3 -m unittest -v test_export_wav` 可检查角色映射、停顿长度、输入限制和文件保护。测试使用模拟片段，不调用本机语音引擎。
