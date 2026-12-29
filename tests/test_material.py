"""Offline contract checks for uploaded files and the extraction boundary."""

from base64 import b64encode
from importlib.machinery import ModuleSpec
from io import BytesIO
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zipfile import ZIP_DEFLATED, ZipFile

from listening import material

HEADER = "Module 4: Rain or shine"
RAW = f"{HEADER}\n【听力原文】\nMay: Is it raining?\nLee: Not yet."


def upload(name, blob):
    return material.decode({"name": name, "data": b64encode(blob).decode("ascii")})


def docx(xml=None):
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as z:
        z.writestr("word/header1.xml", "<header>Not part of the script</header>")
        if xml is not None:
            z.writestr("word/document.xml", xml)
    return buf.getvalue()


class MaterialTests(unittest.TestCase):
    def test_text_to_lesson(self):
        text = " \r" + RAW.replace("\n", "\r") + "\r\n"
        book = upload("测试.TXt", text.encode("utf-8-sig"))
        self.assertEqual(book, {"raw": RAW})
        (lesson,) = material.parse({"edition": "  雨天练习  ", **book})
        self.assertEqual(lesson["edition"], "雨天练习")
        self.assertEqual(lesson["source"], RAW)
        self.assertEqual(lesson["kind"], "dialogue")
        self.assertEqual(lesson["lines"][-1], {"speaker": "Lee", "text": "Not yet."})

    def test_invalid_name_or_data(self):
        for value in [None, [], "", "A" * 197 + ".txt", "unit\x00.txt", "unit.txt.zip"]:
            with self.subTest(name=value), self.assertRaises(ValueError):
                upload(value, b"Hello")
        for value in [None, 123, {}, "非 ASCII", "QQ==\n", ""]:
            with self.subTest(data=value), self.assertRaises(ValueError):
                material.decode({"name": "book.txt", "data": value})

    def test_text_length_counts_characters_after_decoding(self):
        text = "学" * 120_000
        self.assertEqual(upload("book.txt", text.encode())["raw"], text)
        with self.assertRaisesRegex(ValueError, "教材正文"):
            upload("book.txt", (text + "A").encode())

    def test_docx_joins_runs_and_normalizes_breaks(self):
        xml = f"""<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
          <w:body>
            <w:p><w:r><w:t>{HEADER}</w:t><w:cr/><w:t>【听力原文】</w:t></w:r></w:p>
            <w:p><w:r><w:t>M</w:t></w:r><w:r><w:t>ay:</w:t><w:tab/><w:t>Is it raining?</w:t>
                  <w:br/><w:t>Lee: Not yet.</w:t></w:r></w:p>
          </w:body></w:document>"""
        self.assertEqual(upload("听力.DocX", docx(xml)), {"raw": RAW})

    def test_docx_rejects_missing_body_bad_xml_and_unknown_encoding(self):
        for xml in [
            None,
            "<document>",
            "<document/>",
            b'<?xml version="1.0" encoding="unknown-encoding"?><document/>',
        ]:
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                upload("teacher.docx", docx(xml))

    def test_docx_blocks_declarations_even_in_utf16(self):
        xml = "<!DOCTYPE book><book/>".encode("utf-16")
        with self.assertRaisesRegex(ValueError, "实体定义"):
            upload("teacher.docx", docx(xml))

    def test_docx_checks_uncompressed_body_before_parsing(self):
        archive = docx(b" " * (6 * 1024 * 1024 + 1))
        self.assertLess(len(archive), material.MAX_BYTES)
        with self.assertRaisesRegex(ValueError, "过大"):
            upload("teacher.docx", archive)

    def test_edition_and_raw_require_text(self):
        for key, invalid in [
            ("edition", [None, 4, " ", "A\rB", "A\tB", "x" * 65, "a\u200bb"]),
            ("raw", [None, [], " ", "A" * 120_001, RAW + "\x00", "Unit 1 | Reading\nA walk."]),
        ]:
            for value in invalid:
                payload = {"edition": "Test", "raw": RAW, key: value}
                with self.subTest(key=key, value=str(value)[:20]), self.assertRaises(ValueError):
                    material.parse(payload)

    def test_section_limit_counts_listening_only(self):
        sections = [f"Unit {n} | Hello\n[Monologue]\nGood afternoon." for n in range(1, 102)]
        sections.insert(0, "Unit 0 | Intro\n[Reading]\nRead the passage.")

        def parse(items):
            return material.parse({"edition": "x" * 64, "raw": "\n".join(items)})

        parts = parse(sections[:-1])
        self.assertEqual(len(parts), 100)
        self.assertEqual((parts[0]["unit"], parts[-1]["unit"]), ("Unit 1", "Unit 100"))
        with self.assertRaisesRegex(ValueError, "100"):
            parse(sections)


class OptionalPdfTests(unittest.TestCase):
    def setUp(self):
        # Exercise the optional import regardless of the packages on the host.
        module = ModuleType("pypdf")
        module.__spec__ = ModuleSpec("pypdf", loader=None)
        module.PdfReader = self.reader = Mock()
        modules = patch.dict(sys.modules, pypdf=module)
        modules.start()
        self.addCleanup(modules.stop)

    def test_missing_dependency_offers_text_input(self):
        with patch.dict(sys.modules, pypdf=None):
            self.assertFalse(material.has_pdf())
            with self.assertRaisesRegex(ValueError, "pypdf"):
                upload("book.pdf", b"%PDF")
            self.assertEqual(upload("book.txt", RAW.encode()), {"raw": RAW})

    def test_pdf_page_order_and_file_size_boundary(self):
        pages = [Mock(extract_text=Mock(return_value=text)) for text in RAW.splitlines()]
        pages += [Mock(extract_text=Mock(return_value=None)) for _ in range(60 - len(pages))]
        self.reader.return_value = SimpleNamespace(is_encrypted=False, pages=pages)
        blob = b"%PDF".ljust(3 * 1024 * 1024, b" ")
        self.assertTrue(material.has_pdf())
        self.assertEqual(upload("book.PDF", blob), {"raw": RAW})
        self.assertEqual(self.reader.call_args.args[0].read(), blob)
        with self.assertRaisesRegex(ValueError, "3 MiB"):
            upload("book.pdf", blob + b"x")
        self.reader.assert_called_once()

    def test_encrypted_and_long_pdfs_rejected_before_text_extraction(self):
        page = Mock()
        for locked, count in [(True, 1), (False, 61)]:
            self.reader.return_value = SimpleNamespace(is_encrypted=locked, pages=[page] * count)
            with self.subTest(locked=locked, count=count), self.assertRaisesRegex(ValueError, "60"):
                upload("book.pdf", b"%PDF")
        page.extract_text.assert_not_called()

    def test_image_only_pdf_and_bad_reader(self):
        page = Mock(extract_text=Mock(return_value=None))
        self.reader.return_value = SimpleNamespace(is_encrypted=False, pages=[page])
        with self.assertRaisesRegex(ValueError, "文字识别"):
            upload("scan.pdf", b"%PDF")
        self.reader.side_effect = RuntimeError("reader failed")
        with self.assertRaisesRegex(ValueError, "无法读取"):
            upload("broken.pdf", b"%PDF")
