# Listening Lab 本机 HTTP 接口

在项目根目录运行 `python3 run.py`。默认地址为 `http://127.0.0.1:8791`，更换端口后以终端打印的地址为准。首次启动会向新工作区加载模拟教材。`--empty` 可跳过初始样例，已有数据会保留。要在独立目录试用，可运行 `python3 run.py --data .listening-demo`。同一工作区只允许一个服务进程。

## 用 Python 生成并下载一课

保持服务运行。在另一个终端用 Python 3.10 或更新版本执行下方脚本。它会选取一条已加载、校验通过且有可用声线的示例课时，提交一个生成任务，读取字幕时间轴，把 ZIP 存到当前目录的新文件。脚本只用标准库，不会修改文稿或导入其他教材。

```python
import json
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

base = "http://127.0.0.1:8791"
client = build_opener(ProxyHandler({}))


def api(path, payload=None):
    body = None
    headers = {}
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json", "X-Listening": "1"}
    request = Request(base + "/api/" + path, data=body, headers=headers)
    try:
        with client.open(request, timeout=90) as response:
            if response.headers.get_content_type() == "application/json":
                return json.load(response)
            return response.read()
    except HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code} {exc.read().decode('utf-8', 'replace')}") from exc


view = api("view")
available = {v["id"] for v in view["audio"]["voices"]}
if not available:
    raise SystemExit(view["audio"]["message"])
for item in view["lessons"]:
    if item["demo"] and item["lines"] and not item["issues"]:
        if all(route["voice"] in available for route in item["routes"].values()):
            break
else:
    raise SystemExit("未找到可录制的示例，请用新目录启动并检查角色声线。")

selected = {"id": item["id"], "rev": item["rev"]}
job_id = api("render", {"items": [selected]})["ids"][0]
print("已提交", job_id, item["edition"], item["title"])
deadline = monotonic() + 300
while monotonic() < deadline:
    job = next((j for j in api("jobs") if j["id"] == job_id), None)
    if job is None:
        raise SystemExit("当前任务列表中找不到该编号。")
    if job["status"] == "ready":
        break
    if job["status"] in {"cancelled", "failed"}:
        raise SystemExit(job["error"] or job["status"])
    sleep(0.5)
else:
    raise SystemExit(f"等待超时，任务 {job_id} 可能仍在运行。")


def asset(name):
    return api("file?" + urlencode({"id": job_id, "file": name}))


manifest = asset("manifest.json")
for cue in manifest["cues"]:
    print(cue["start"], cue["end"], cue["speaker"], cue["text"])
target = Path(f"listening-{job_id}.zip")
archive = asset("lesson.zip")
with target.open("xb") as out:
    out.write(archive)
print(target.resolve(), manifest["duration"], "ms")
```

脚本遇到同名文件会停止写入。服务端仍保留本次成品，可以用任务编号重新下载。若没有可用的英语声线，先按[声线说明](voices.md)检查本机环境，重启服务后再为课时分配声线。

## 请求约定

- 仅监听 IPv4 回环地址，无登录、密钥或用户隔离。工作区包含教材原文、修订内容和录音，请只在可信的本机运行，避免将服务转发到公网。
- 所有 API 请求只能携带一个 `Host`，值为 `127.0.0.1:端口` 或 `localhost:端口`。如发送 `Origin`，其值必须与当前 HTTP 地址完全一致。带 `Sec-Fetch-Site: cross-site` 的 API 请求会被拒绝。命令行客户端可以省略 `Origin`。
- 所有 POST 都需要 `Content-Type: application/json`、单个 `X-Listening: 1` 和有效的 `Content-Length`。自定义头只用于校验本机请求，不能用作身份凭据。请求体须为非空 UTF-8 JSON 对象，至多 5 MiB，不支持分块传输、重复字段或非有限数值。查询参数最多 20 个，不允许重名。
- GET 也支持 HEAD。除批量生成返回 202 外，普通成功请求返回 200。响应默认是 JSON，试听及文件下载按文件类型返回。所有时间长度和字幕起止点均以毫秒计，记录时间使用带时区的 ISO 8601 字符串。

## 查看工作区

`GET /api/view` 返回工作区对象。

| 字段 | 内容 |
| --- | --- |
| `lessons` | 课时数组，单库至多 500 条。每项有 `id`、`rev`、`edition`、`unit`、`title`、`source`、`lines`、`kind`、`issues`、`ignored`、`routes`、`gap`、`demo` 和 `at` |
| `audio` | `engine` 为 `say`、`windows`、`espeak` 或 `none`，`voices` 为本机可选的 `{id, name, lang}` 数组，`message` 为检测说明 |
| `examples` | 内置模拟教材的 `{edition, raw}` 数组，可直接用于提取预览。在空工作区也能读取 |
| `batches` | 最近 60 次导入结果，最新在前 |
| `jobs` | 最近 500 个生成任务，与 `GET /api/jobs` 相同 |
| `pdf` | 当前环境是否能找到可选的 `pypdf` 包 |

识别三种编号能避免大部分调用错误。课时 `id` 是类似 `L009` 的字符串，`rev` 是从 1 开始的整数修订号。下载和取消使用单独的整数任务编号。下文的编号、时间和声线为示例，调用时请使用实际响应值。

## 解码、提取与导入

### POST /api/decode

将文件内容编码为标准 Base64，发送文件名和纯 Base64 字符串，无需传本地路径或添加 data URL 前缀。

```json
{"name":"walk.txt","data":"VW5pdCAxIHwgQSB3YWxrCltMaXN0ZW5pbmddCk1pYTogQ29tZSB3aXRoIG1lIQ=="}
```

返回可编辑的正文，尚未入库。

```json
{"raw":"Unit 1 | A walk\n[Listening]\nMia: Come with me!"}
```

文件名至多 200 字，原始文件至多 3 MiB。TXT 需使用 UTF-8，可含 BOM。DOCX 提取正文段落，`word/document.xml` 解压后至多 6 MiB，拒绝 DTD 和实体声明。文字版 PDF 需安装 `pypdf`，限 60 页以内且未加密的文件。扫描件需先做文字识别。

### POST /api/parse 与 POST /api/import

两个接口都接收版本名和教材原文。版本名应为单行，最多 64 字。正文最多 120,000 字，每次提取 1 至 100 个听力片段。更多版式见[教材提取说明](extraction.md)。

```json
{"edition":"Bay 7","raw":"Unit 1 | A walk\n[Listening]\nMia: Come with me!"}
```

`/api/parse` 只预览并与当前库比对。首次预览上例可得到以下结果。

```json
{
  "parts": [{
    "index": 0, "edition": "Bay 7", "unit": "Unit 1", "title": "A walk",
    "source": "Unit 1 | A walk\n[Listening]\nMia: Come with me!",
    "lines": [{"speaker": "Mia", "text": "Come with me!"}],
    "kind": "monologue", "issues": [], "ignored": [], "label": "new"
  }]
}
```

`kind` 可能为独白 `monologue`、对话 `dialogue`、含旁白的多人稿 `mixed` 或待补全的 `unknown`。服务端按版本、单元和标题确定位置，比较时统一字符宽度、空白和大小写。跨版本同名内容独立入库，同批次内也会查重。

| `label` | 入库结果 |
| --- | --- |
| `new` | 创建课时，按角色首次出场顺序轮流分配可用声线 |
| `duplicate` | 与同位置的初始稿或当前稿重复，跳过。未核对的材料按原文比较 |
| `check` | 保留待核对片段，例如只有标题的空稿。修复后才能生成 |
| `conflict` | 同位置出现不同内容，保留新课时并要求复核，已有课时保持原样 |

将相同的 `{edition, raw}` 提交到 `/api/import`。服务会依据最新库状态重新提取和查重。返回导入批次记录，`added` 仅含新增课时编号，重复项的 `records[].id` 为 `null`。`ignored` 是所有片段中跳过的非录音行数。

```json
{
  "edition": "Bay 7", "at": "2026-01-10T09:30:00+00:00", "demo": false,
  "added": ["L009"], "duplicates": 0, "ignored": 0,
  "records": [{"id": "L009", "unit": "Unit 1", "title": "A walk", "label": "new"}]
}
```

## 修订与试听

### POST /api/save

提交完整的台词、分配表和停顿时长。请从当前课时读取 `id` 和 `rev`，从 `audio.voices` 读取声线编号。

```json
{
  "id": "L009", "rev": 1, "gap": 450,
  "lines": [{"speaker": "Mia", "text": "Come with me!"}],
  "routes": {"Mia": {"voice": "say-Samantha", "wpm": 140}}
}
```

- 每课 1 至 60 行，最多 10 位角色。每行台词至多 450 字，合计至多 6,000 字。角色名以英文字母开头，至多 40 字。台词须为单行英语，移除题目、答案和语音控制符。
- `routes` 的键必须与修订后的角色名集合一致。每个角色都要指定 `voice` 和整数 `wpm`，范围 100 至 210。未检测到声线时可用空字符串保存，生成前需重新配置。`gap` 为 0 至 5,000 的整数，默认 600。
- 若课时的 `issues` 非空，需人工核对后修复并加上 `"confirmed": true`。已有冲突稿不能改成同位置另一课的重复稿。

成功时直接返回更新后的课时对象，结构同 `lessons[]`。声线的 `name` 和 `lang` 由服务端补齐。有变动时 `rev` 加一，未修改的已核对稿保留原修订号。若旧版本提交收到 409，应先读取最新课时再合并修改。

### POST /api/preview

```json
{"text":"Come with me!","voice":"say-Samantha","wpm":140}
```

同步返回一条 `audio/wav`，使用与录制相同的英语台词规则。试听不写入任务队列，同一时间只接受一个试听请求。

## 生成、取消与下载

### POST /api/render

```json
{"items":[{"id":"L009","rev":2}]}
```

HTTP 202 和 `{"ids":[17]}` 表示入队成功。任务编号按请求顺序返回，一课一个任务。每批 1 至 25 课，不能重复选择课时。任一项校验失败时整批不会入队。等待、生成和取消中的任务合计最多 50 个。同一修订号已有在途任务时会返回 409。每个任务使用提交时的课时快照，后续编辑不会改变已有录音。

### GET /api/jobs 与 POST /api/cancel

`GET /api/jobs` 直接返回按任务编号倒序排列的数组。可按任务编号轮询。成功任务的响应示例如下。

```json
[{
  "id": 17, "lesson": "L009", "rev": 2, "edition": "Bay 7",
  "unit": "Unit 1", "title": "A walk", "status": "ready",
  "done": 1, "total": 1, "duration": 1370, "error": null,
  "at": "2026-01-10T09:31:00+00:00", "finished": "2026-01-10T09:31:01+00:00"
}]
```

后台逐课生成。状态从 `queued` 到 `working`，完成后为 `ready`。`done` 和 `total` 按台词行计数。最后还需拼接、校验和压缩，即使计数相等也请等待 `ready`。

向 `POST /api/cancel` 发送 `{"id":17}`，成功时返回 `{"id":17}`。排队任务直接变为 `cancelled`，运行中的任务先变为 `stopping`，一般在当前句完成后取消。已经结束或正在取消的任务再次取消会返回 409。

生成失败时任务状态为 `failed`，查看该项的 `error`。单课含停顿最长 20 分钟，音频过短、近乎静音、格式异常或引擎失败都会中止生成。服务重启时，上次遗留的未结束任务会标记失败。确认原因并修复后可以重新提交。

### GET /api/file

只接受就绪任务。省略 `file` 默认返回整课 WAV，加 `download=1` 可要求附件下载。ZIP 总是以附件返回。

```text
GET /api/file?id=17
GET /api/file?id=17&file=manifest.json
GET /api/file?id=17&file=clips%2F001.wav&download=1
GET /api/file?id=17&file=lesson.zip
```

| `file` | 文件内容 |
| --- | --- |
| `lesson.wav` | 依照录制顺序拼接的整课音轨，仅在相邻句之间插入停顿 |
| `clips/001.wav` | 从 001 开始的逐句音频，每句单独保存 |
| `roles/01.wav` | 按角色首次出场顺序编号，只拼接该角色的台词，句间使用相同停顿 |
| `captions.srt` | UTF-8 字幕，时间点与整课音频对应，含角色名 |
| `manifest.json` | 课时编号与修订号、录制参数、总帧数、时长、波形峰值、逐句时间轴和角色分轨清单 |
| `lesson.zip` | 包含上述全部文件，保留 `clips/` 和 `roles/` 子目录 |

所有 WAV 均为 22,050 Hz、单声道、16 位 PCM。清单的 `cues[]` 含 `n`、`speaker`、`text`、`voice`、`name`、`lang`、`wpm`、`file`、`start`、`end`、`roleStart`、`roleEnd` 与 `peak`。前两项时间对应整课，后两项时间对应单独角色轨，单位均为毫秒。`roles[]` 保存各角色、声线设置、文件名、时长和台词数量。下载片段时可直接读取对应的 `file` 值。清单的 `id` 是课时编号，下载仍需使用任务编号。

支持单段字节范围，例如 `Range: bytes=0-43`。成功返回 206 和 `Content-Range`。不支持多段请求。对同一 URL 使用 HEAD 可只读取响应头。

## 错误处理

常规接口错误的响应体形式为 `{"error":"文稿已更新，请刷新后再试。"}`。

| HTTP 状态 | 常见原因 |
| --- | --- |
| 400 | 参数错误、格式不支持、材料超限、课时未修复、声线不可用或 JSON 无效 |
| 403 | Host、Origin、跨站来源、POST 自定义头或内容类型校验失败 |
| 404 | 入口、课时、任务或文件不存在，或请求了尚未就绪的成品 |
| 409 | 修订号过期、重复入队、队列已满、无法取消或已有试听在运行 |
| 413 | POST 请求体为空或超过 5 MiB |
| 416 | 字节范围无效。此响应无正文，`Content-Range` 指示文件大小 |
| 500 | 本机服务或数据目录异常 |
