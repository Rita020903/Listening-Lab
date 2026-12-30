"""Read editable textbook-like source text, preserving original sections for review."""

from __future__ import annotations

import re
import unicodedata

# These original miniature lessons use three layouts. The exact repeat models a
# second copy of a page in the source. Deduplication belongs to the import stage.
_PLATFORM = """Unit 4 | The wrong platform
[Listening]
Track 04
Listen and choose the correct platform.
Sam: Our ticket says platform twelve.
Kay: The board says the train now leaves from platform six.
Sam: Is it still leaving at ten past ten?
Kay: Yes. We have seven minutes to get there.
[Questions]
1. Where will the train leave from?
Answer: Platform six."""

_HARBOR = (
    """Harbor 7   ·   Student book

Unit 2 | At the library
[Warm-up]
Where do you usually meet your friends?
[Listening]
Page 14
Listen and write the time.
Mia: Where shall we meet after class?
Leo：Let’s meet at the library.  The art room is closed today.
Mia: Does four o’clock work for you?
Leo: I have a science club meeting at four. How about half past four?
Mia: Great. I’ll bring the map for our project.
[Questions]
1. Why is the art room not a good place to meet today?
Answer: It is closed.

Unit 3 | My neighbourhood
[Reading]
A new bakery will open across the road from our school.
[Grammar]
Find the verb.

"""
    + _PLATFORM
    + "\n\n"
    + _PLATFORM
)

_MEADOW = """MEADOW 7   ·   Activity sheets

Lesson 3 — At the library
Vocabulary
guide / map / borrow
Audio script
Track 3.1
Speaker | Text
Jo | Can I borrow this guide to garden birds?
Pat | Of course. Please bring it back by next Friday.
Jo | May I take the field map too?
Pat | You can use the map here, but it needs to stay in the library.
Comprehension
1. Which item can Jo take home?
Answer key: The bird guide.

Lesson 5 — A day by the river
Audio script
Page 32
Guide | Welcome to the river trail. Please keep your notebook dry.
Guide | At the first bridge, stop and listen for birds.
Guide | We will have lunch near the old mill and return by bus.
Questions
Where will the group have lunch?

Lesson 6 — The class garden
Audio script
Directions: Listen for each job.
Lina | The new plants are here. Will you help me after lunch?
Ben | Sure. I can carry the pots.
Kim | I will get the water. Where are the small cans?
Lina | Look under the bench beside the gate.
Kim | I found them. Let's start with the tomatoes.
Answer key
Ben will carry the pots. Kim will get the water."""

_ORBIT = """ORBIT 8   ·   Teacher edition

## Module 1: A change of plans
【听力原文】
提示：记录参观日期和比赛时间。
Rae — The museum tour has moved to Thursday.
Eli — I thought we had a match that afternoon.
Rae — We do. The tour ends at noon, and the match starts at three.
Eli — That leaves time for lunch. Let’s take the bus together.
【练习】
1. When does the tour end?

## Module 2: The missing notebook
【听力原文】
Track 02
【问题】
1. Where was the notebook found?

## Module 3: The last ferry
【听力原文】
Narrator — At the harbour, a bell rings just as two friends reach the ticket office.
Nora — Is that the last boat back to the island?
Finn — No. That's a tour boat. Our ferry is still here.
Nora — Good. We have time to buy the tickets.
Narrator — Ten minutes later, they are waving from the deck.
【答案】
The tour boat left first."""


def examples() -> list[dict]:
    return [
        {"edition": "Harbor 7", "raw": _HARBOR},
        {"edition": "Meadow 7", "raw": _MEADOW},
        {"edition": "Orbit 8", "raw": _ORBIT},
    ]


_HEADER = re.compile(
    r"^#{0,4}\s*(Unit|Lesson|Module)\s*(\d{1,3}[A-Za-z]?)"
    r"(?:\s*[|:.·–—-]\s*|\s+)(.+)$",
    re.I,
)
_START = re.compile(
    r"(?:listening(?: (?:script|text|practice|transcript))?|audio(?: script)?|"
    r"tape ?script|transcript|dialogue|conversation|听力(?:材料|原文|文本)?|对话)",
    re.I,
)
_SOLO = re.compile(r"monologue|narration|独白|旁白", re.I)
_END = re.compile(
    r"^(?:questions?|answers?(?: key)?|exercises?|comprehension|grammar|reading|"
    r"writing|speaking|vocabulary|warm[ -]?up|after listening|end(?: listening)?|"
    r"练习|问题|题目|答案(?:解析)?|阅读|词汇|语法|听力结束|(?:questions?|q|a)\s*\d+)(?:\s*[:|.\-)]|$)",
    re.I,
)
_NOISE = re.compile(
    r"^(?:(?:page|track|cd|audio track|p\.)\s*\d|第\s*\d+\s*页|"
    r"speaker\s*\|\s*(?:text|line|script)\b|"
    r"(?:directions?|instructions?|teacher(?:'s)? notes?|tips?|note|提示|说明|教师用书|注)\s*:|"
    r"listen (?:and|to|for|again)\b|\d+[.)、]\s*|[A-D][.)、]\s*)",
    re.I,
)
_IMPERATIVE = re.compile(r"^listen (?:and|to|for|again)\b", re.I)
# In scripted dialogue a named turn can begin like answer choice "A.".
_INITIAL_TURN = re.compile(r"^[A-D]\.\s+[A-Z][a-zA-Z'’-]{1,32}\s*(?:[:|]|[-–—]\s)")
_SPOKEN = re.compile(r"^(.{1,80}?)(?:\s*[:|]\s*|\s+[-–—]\s+)(.*)$")
_SPEAKER = re.compile(r"[A-Za-z][A-Za-z0-9 '.’-]{0,39}")
_BAD = set("[]{}<>\\")
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})


def _clean(value, field, limit):
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError(f"{field}应为文本。")
    if any(not c.isprintable() and c not in "\t\u00a0\u3000" for c in value):
        raise ValueError(f"{field}不得含换行或控制符。")
    normal = " ".join(unicodedata.normalize("NFKC", value).split())
    if not normal or len(normal) > limit:
        raise ValueError(f"{field}应为 1 至 {limit} 字。")
    return normal


def _line(row, n):
    if not isinstance(row, dict):
        raise ValueError(f"第 {n} 行需包含角色和台词。")
    name = _clean(row.get("speaker"), f"第 {n} 行角色", 40)
    text = _clean(row.get("text"), f"第 {n} 行台词", 450)
    if not _SPEAKER.fullmatch(name):
        raise ValueError(f"第 {n} 行请用英文角色名，如 Mia 或 Narrator。")
    if _BAD.intersection(text):
        raise ValueError(f"第 {n} 行台词含括号标记或语音控制符，请先移除。")
    latin = re.search("[A-Za-z]", text)
    non_latin = any(c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in text)
    if not latin or non_latin:
        raise ValueError(f"第 {n} 行应为英文台词，请检查是否混入提示或页码。")
    if re.match(r"^(?:question|answer|directions?|teacher notes?|答案|提示)\s*:", text, re.I):
        raise ValueError(f"第 {n} 行可能是题目或答案，请移出录音正文。")
    return {"speaker": name, "text": text}


def clean_lines(lines: list[dict]) -> list[dict]:
    """Validate all lines before accepting a correction or routing any speech."""
    if not isinstance(lines, list) or not 1 <= len(lines) <= 60:
        raise ValueError("请填写 1 至 60 行台词。")
    result = []
    speakers = {}
    for n, row in enumerate(lines, 1):
        item = _line(row, n)
        label = item["speaker"]
        key = label.translate(_QUOTES).casefold()
        item["speaker"] = speakers.setdefault(key, label)
        result.append(item)
    if len(speakers) > 10:
        raise ValueError("每条材料最多 10 位角色，请拆分后录入。")
    if sum(len(r["text"]) for r in result) > 6000:
        raise ValueError("每条材料的台词合计最多 6000 字，请拆分后录入。")
    return result


def classify(lines: list[dict]) -> str:
    names = {row["speaker"].casefold() for row in lines}
    if not names:
        return "unknown"
    if len(names) == 1:
        return "monologue"
    if names & {"narrator", "voice-over", "voiceover"}:
        return "mixed"
    return "dialogue"


def _key(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


_NARRATORS = {"narrator", "voiceover", "voice-over"}
# Common introductions to spoken clauses. A bare name-like prefix (e.g.
# "Mia:" or "Food:") is ambiguous in an explicitly single-speaker section.
_INTRO = {"remember", "first", "next", "then", "finally", "example", "warning", "today"}


def _solo_turn(text, spoken, offset, issues):
    if not spoken:
        return "Narrator", text
    label, phrase = spoken.groups()
    if label.casefold() in _NARRATORS:
        return label, phrase
    if label[-1].isdigit() and re.match(r":\d", text[spoken.end(1):]):
        return "Narrator", text
    # Preserve all words and punctuation of prose. Leave a potential explicit
    # label intact in the editor until a human confirms how to read the line.
    if label.casefold() not in _INTRO and (
        len(label.split()) == 1 or label.istitle() or "|" in text
    ):
        issues.append(f"第 {offset} 行独白中疑似有角色名，请核对原句或改成角色台词。")
    return "Narrator", text


def _section(unit, title, section, start):
    lines, issues, ignored, review_lines = [], [], [], []
    mode = None
    seen = False
    for offset, original in enumerate(section[1:], start + 1):
        text = _key(original)
        if not text:
            continue
        marker = text.strip("#[]【】 :")
        if _START.fullmatch(marker) or _SOLO.fullmatch(marker):
            if seen and lines:
                issues.append(f"第 {offset} 行出现第二个听力标记，请核对是否需拆成两节。")
            seen = True
            mode = "solo" if _SOLO.fullmatch(marker) else "script"
            continue
        if _END.match(marker):
            mode = None
        if mode == "solo" and _IMPERATIVE.match(text):
            # Keep ambiguous speech recoverable at its original position. A
            # teacher direction should never be inserted into the audio by default.
            try:
                candidate = _line({"speaker": "Narrator", "text": text}, offset)
            except ValueError as exc:
                issues.append(str(exc))
            else:
                review_lines.append(dict(number=offset, position=len(lines), **candidate))
                issues.append(f"第 {offset} 行可能是独白或课堂指令，请在校对时决定是否朗读。")
            continue
        if not mode or (_NOISE.match(marker) and not _INITIAL_TURN.match(text)):
            ignored.append(original.strip())
            continue
        spoken = _SPOKEN.fullmatch(text)
        if mode == "solo":
            name, phrase = _solo_turn(text, spoken, offset, issues)
        elif spoken:
            name, phrase = spoken.groups()
        else:
            issues.append(f"第 {offset} 行缺少角色或分隔符，请核对原文并补录。")
            continue
        try:
            lines.append(_line({"speaker": name, "text": phrase}, offset))
        except ValueError as exc:
            issues.append(str(exc))
    if not seen:
        return None
    if not lines:
        issues.append("听力正文为空，请补录台词。")
    else:
        try:
            lines = clean_lines(lines)
        except ValueError as exc:
            issues.append(str(exc))
    return dict(
        unit=unit,
        title=title,
        source="".join(section).rstrip("\r\n"),
        lines=lines,
        kind=classify(lines),
        issues=issues,
        ignored=ignored,
        review_lines=review_lines,
    )


def parse(edition: str, raw: str) -> list[dict]:
    """Parse only marked listening sections, in source order (including repeats)."""
    _clean(edition, "教材版本", 80)
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 300000:
        raise ValueError("请提供 1 至 300000 字的教材原文。")
    raw = raw.removeprefix("\ufeff")
    if any(unicodedata.category(c) in ("Cc", "Cs", "Cf") and c not in "\r\n\t" for c in raw):
        raise ValueError("教材中含不支持的控制符，请检查文本编码。")
    content = raw.splitlines(keepends=True)
    headers = []
    for idx, line in enumerate(content):
        if len(line) > 16000:
            raise ValueError(f"第 {idx + 1} 行过长，请拆成多行。")
        match = _HEADER.fullmatch(_key(line))
        if match:
            headers.append((idx, match))
    if len(headers) > 300:
        raise ValueError("单份教材最多 300 个小节，请拆分导入。")
    records = []
    for i, (index, header) in enumerate(headers):
        end = headers[i + 1][0] if i + 1 < len(headers) else len(content)
        unit = f"{header[1].title()} {header[2].upper()}"
        title = _clean(header[3], "小节标题", 160)
        item = _section(unit, title, content[index:end], index + 1)
        if item is not None:
            records.append(item)
    if not records:
        raise ValueError(
            "未找到听力片段。请使用 Unit 2 | 标题、Lesson 3 — 标题或 Module 1: 标题，并另起一行写 [Listening]。"
        )
    return records
