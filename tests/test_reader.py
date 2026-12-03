import os

import pytest

from desk.calc import compute
from desk.reader import read_file

PRIVATE = "/home/claude/quote-private"
need = pytest.mark.skipif(not os.path.exists(PRIVATE), reason="private sample files not available")


@need
def test_pdf_sample():
    _, d, _ = read_file("a.pdf", open(f"{PRIVATE}/summit.pdf", "rb").read())
    assert d["billing_name"] and len(d["rows"]) == 2
    assert str(compute(d)["total"]) == "634250.00"


@need
def test_docx_sample():
    p, d, _ = read_file("a.docx", open(f"{PRIVATE}/summit.docx", "rb").read())
    assert d["billing_name"] and d["same_shipping"] and len(d["rows"]) == 19
    assert str(compute(d)["total"]) == "1938225.00" and p["letterhead"] and p["signature"]
