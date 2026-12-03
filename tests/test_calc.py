from decimal import Decimal

from desk.calc import compute
from desk.model import new_document, new_profile
from desk.pdfgen import build_pdf


def make():
    p = new_profile()
    d = new_document(p, "proforma")
    d["rows"] = [{"desc": "A", "qty": "1", "price": "250,000"}, {"desc": "B", "qty": "4 pcs", "price": "85000"}]
    return p, d


def test_summit_totals():
    _, d = make()
    r = compute(d)
    assert r["subtotal"] == Decimal("590000")
    assert r["vat"] == Decimal("44250.00")
    assert r["total"] == Decimal("634250.00")


def test_discount_and_no_vat():
    _, d = make()
    d["discount_on"], d["discount_pct"], d["vat_on"] = True, "10", False
    r = compute(d)
    assert r["discount"] == Decimal("59000.00") and r["total"] == Decimal("531000.00")


def test_advance():
    _, d = make()
    d["advance_pct"] = "80"
    assert compute(d)["advance"] == Decimal("507400.00")


def test_pdf_builds_for_every_font_and_paper():
    p, d = make()
    for f in ("Carlito", "Liberation Sans", "Liberation Serif", "DejaVu Sans"):
        for paper in ("A4", "Letter"):
            p["font"], p["paper"] = f, paper
            assert build_pdf(p, d)[:4] == b"%PDF"
