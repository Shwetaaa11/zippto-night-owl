import re

from pypdf import PdfReader

from src.metrics import csv


def normalize(s):
    return re.sub(r"\s+", "", s)


def test_rendered_artifacts():
    report = PdfReader("reports/Night_Owl.pdf")
    memo = PdfReader("reports/CFO_memo.pdf")
    assert len(memo.pages) == 1 and len(report.pages) == 13
    assert report.pages[0].extract_text() == memo.pages[0].extract_text()
    assert all(abs(float(p.mediabox.height) - 841.89) < 1 for p in report.pages)
    text = normalize("".join(p.extract_text() for p in report.pages[-3:]))
    for row in csv("answers").itertuples():
        assert normalize(row.answer) in text
        assert normalize(row.sql) in text
