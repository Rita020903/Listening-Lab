"""Decode local teaching materials and normalize identity separately from pronunciation."""

import base64
import binascii
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
import re
import unicodedata
from xml.etree import ElementTree as ET
import zipfile
from . import extract

MAX_BYTES = 3 * 1024 * 1024


def has_pdf():
    return find_spec("pypdf") is not None


def plain(value, name, limit):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or any(unicodedata.category(c) in ("Cc", "Cs", "Cf") and c not in "\t\n\r" for c in value)
    ):
        raise ValueError(f"{name}须为 1 到 {limit} 字的有效文本。")
    return value.strip().replace("\r\n", "\n").replace("\r", "\n")


def read_docx(blob):
    try:
        with zipfile.ZipFile(BytesIO(blob)) as archive:
            node = archive.getinfo("word/document.xml")
            if node.file_size > 6 * 1024 * 1024:
                raise ValueError("文档正文过大，请拆分章节。")
            data = archive.read(node)
        if b"<!DOCTYPE" in data.upper().replace(
            b"\x00", b""
        ) or b"<!ENTITY" in data.upper().replace(b"\x00", b""):
            raise ValueError("请使用不含实体定义的文档。")
        doc = ET.fromstring(data)
    except (
        zipfile.BadZipFile,
        LookupError,
        RuntimeError,
        ET.ParseError,
        OSError,
        NotImplementedError,
    ) as exc:
        raise ValueError("无法读取 DOCX 正文，请改为粘贴文本。") from exc
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    lines = []
    for p in doc.iter(ns + "p"):
        line = []
        for element in p.iter():
            if element.tag == ns + "t":
                line.append(element.text or "")
            elif element.tag in (ns + "br", ns + "cr"):
                line.append("\n")
            elif element.tag == ns + "tab":
                line.append(" ")
        lines.append("".join(line))
    return "\n".join(lines)


def read_pdf(blob):
    if not has_pdf():
        raise ValueError("此环境未安装可选组件 pypdf，可粘贴文本或使用 TXT、DOCX。")
    try:
        from pypdf import PdfReader

        doc = PdfReader(BytesIO(blob))
        if doc.is_encrypted or len(doc.pages) > 60:
            raise ValueError("请使用未加密且不超过 60 页的文字版 PDF。")
        result = "\n".join(page.extract_text() or "" for page in doc.pages)
        if not result.strip():
            raise ValueError("未读到正文，扫描件需先做文字识别。")
        return result
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("无法读取这份 PDF，请改为粘贴文字。") from exc


def decode(payload):
    suffix = Path(plain(payload.get("name"), "文件名", 200)).suffix.lower()
    if suffix not in (".txt", ".docx", ".pdf"):
        raise ValueError("请使用 TXT、DOCX 或文字版 PDF。")
    try:
        blob = base64.b64decode(payload.get("data", ""), validate=True)
    except (binascii.Error, ValueError, TypeError):
        raise ValueError("文件内容无效。") from None
    if len(blob) > MAX_BYTES:
        raise ValueError("单个文件不能超过 3 MiB。")
    if suffix == ".docx":
        text = read_docx(blob)
    elif suffix == ".pdf":
        text = read_pdf(blob)
    else:
        try:
            text = blob.decode("utf-8-sig")
        except UnicodeError:
            raise ValueError("请使用 UTF-8 文本文件。") from None
    return {"raw": plain(text, "教材正文", 120000)}


def parse(data):
    edition = plain(data.get("edition"), "版本", 64)
    if "\n" in edition or "\t" in edition:
        raise ValueError("版本名应为单行。")
    source = plain(data.get("raw"), "教材正文", 120000)
    units = extract.parse(edition, source)
    if not units or len(units) > 100:
        raise ValueError("每次提取须包含 1 至 100 个听力片段。")
    return [dict(**unit, edition=edition) for unit in units]


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip().casefold()


def identity(item):
    return tuple(norm(item[k]) for k in ("edition", "unit", "title"))


def transcript(item):
    if item["issues"]:
        return ("unverified", norm(item["source"]))
    return tuple((norm(line["speaker"]), norm(line["text"])) for line in item["lines"])


def dedup(existing, incoming):
    seen = {}
    for lesson in existing:
        known = seen.setdefault(identity(lesson), set())
        known.add(transcript(lesson))
        known.add(transcript(lesson.get("initial", lesson)))
    output = []
    for n, item in enumerate(incoming):
        known = seen.setdefault(identity(item), set())
        content = transcript(item)
        label = (
            "duplicate"
            if content in known
            else "conflict"
            if known
            else "check"
            if item["issues"]
            else "new"
        )
        known.add(content)
        output.append({**item, "index": n, "label": label})
    return output
