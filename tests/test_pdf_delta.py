import importlib
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FAKE_PDFS = {
    "orig.pdf": [
        "Id: 1\nApply Email Campaign Reporting\nEmail line 1",
        "Id: 2\nUNDERGRADUATE AUDIENCE YOY APPLY EMAIL RESULTS\nApply whose stories are still unfolding\nAnother line",
    ],
    "rev.pdf": [
        "Id: 1\nApply Email Campaign Reporting\nEmail line 1 changed",
        "Id: 2\nUNDERGRADUATE AUDIENCE YOY APPLY EMAIL RESULTS\nApply whose stories are still unfolding\nUpdated text",
        "Id: 3\nThank you",
    ],
}


class FakePage:
    def __init__(self, number, text):
        self.number = number
        self._text = text

    def get_text(self, mode: str):
        if mode == "text":
            return self._text
        if mode == "blocks":
            return [(0, 0, 0, 0, self._text)]
        if mode == "raw":
            return self._text
        raise ValueError(mode)


class FakeDoc:
    def __init__(self, texts):
        self._pages = [FakePage(i, t) for i, t in enumerate(texts)]

    def __iter__(self):
        return iter(self._pages)

    def close(self):
        pass


def build_fake_fitz():
    fake_fitz = types.SimpleNamespace()

    def fake_open(path):
        return FakeDoc(FAKE_PDFS[path])

    fake_fitz.open = fake_open
    return fake_fitz


class PdfDeltaMarkdownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.modules["fitz"] = build_fake_fitz()
        cls.pdf_delta = importlib.reload(importlib.import_module("pdf_delta"))

    def test_format_snippet_flattens_whitespace(self):
        snippet = self.pdf_delta.format_snippet("Line1\nLine2\tLine3", limit=100)
        self.assertNotIn("\n", snippet)
        self.assertEqual(snippet, "Line1 Line2 Line3")

    def test_markdown_table_rows_are_single_line(self):
        result = self.pdf_delta.run_pdf_delta_auto("orig.pdf", "rev.pdf", snippet_chars=60)
        in_table = False
        rows_checked = 0
        for line in result.splitlines():
            if line.startswith("|-----------"):
                in_table = True
                continue
            if not in_table:
                continue
            if not line.strip():
                break
            rows_checked += 1
            self.assertTrue(line.startswith("|"), msg=f"Table row split detected: {line}")
        self.assertGreater(rows_checked, 0, "Expected at least one detailed change row")


if __name__ == "__main__":
    unittest.main()
