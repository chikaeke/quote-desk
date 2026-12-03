import io
import os

import pymupdf

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .calc import compute, display_rows
from .model import KINDS, number_text

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
FAMILIES = {
    "Carlito": ("Carlito-Regular", "Carlito-Bold", "Carlito-Italic", "Carlito-BoldItalic"),
    "Liberation Sans": ("LiberationSans-Regular", "LiberationSans-Bold", "LiberationSans-Italic", "LiberationSans-BoldItalic"),
    "Liberation Serif": ("LiberationSerif-Regular", "LiberationSerif-Bold", "LiberationSerif-Italic", "LiberationSerif-BoldItalic"),
    "DejaVu Sans": ("DejaVuSans", "DejaVuSans-Bold", "DejaVuSans-Oblique", "DejaVuSans-BoldOblique"),
}


def register(family):
    names = FAMILIES.get(family, FAMILIES["Carlito"])
    tags = []
    for n in names:
        tag = "q_" + n
        if tag not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(tag, os.path.join(FONT_DIR, n + ".ttf")))
        tags.append(tag)
    reg, bold, ital, bi = tags
    pdfmetrics.registerFontFamily(reg, normal=reg, bold=bold, italic=ital, boldItalic=bi)
    return reg, bold, ital, bi


def _img(data, width=None, height=None, align="CENTER"):
    w, h = PILImage.open(io.BytesIO(data)).size
    if width:
        height = width * h / w
    else:
        width = height * w / h
    return Image(io.BytesIO(data), width=width, height=height, hAlign=align)


def _build(profile, doc, cell_size, pad):
    reg, bold, ital, bi = register(profile["font"])
    page = letter if profile["paper"] == "Letter" else A4
    lm = rm = 44
    avail = page[0] - lm - rm - 12
    red = colors.HexColor(profile["label_color"])

    def st(name, font=reg, size=10, **kw):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=size * 1.25, **kw)

    body, small = st("b", size=10), st("s", size=9)
    label = st("l", size=10, textColor=red)
    cell = st("c", size=cell_size)
    cellb = st("cb", bold, cell_size)
    right = st("r", size=cell_size, alignment=2)

    flow = []
    if profile.get("letterhead"):
        flow.append(_img(profile["letterhead"], width=page[0] - 20))
    flow.append(Spacer(1, 16))

    def esc(t):
        return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br/>")

    def block(title, name, addr):
        parts = [Paragraph(title, label)]
        if name:
            parts.append(Paragraph("<b>%s</b>" % esc(name), body))
        if addr:
            parts.append(Paragraph(esc(addr), body))
        return parts

    ship_name = doc["billing_name"] if doc["same_shipping"] else doc["shipping_name"]
    ship_addr = doc["billing_addr"] if doc["same_shipping"] else doc["shipping_addr"]
    kind_title = KINDS[doc["kind"]]
    date_label = "QUOTATION DATE:" if doc["kind"] == "quotation" else "DATE:"
    half = avail / 2
    top = Table([[block("BILLING ADDRESS:", doc["billing_name"], doc["billing_addr"]),
                  block("SHIPPING ADDRESS:", ship_name, ship_addr)],
                 [[Spacer(1, 8), Paragraph(date_label, label), Paragraph(esc(doc["date"]), body)],
                  [Spacer(1, 8), Paragraph("VALID DATE:", label), Paragraph(esc(doc["valid"]), body)]]],
                colWidths=[half, half], hAlign="LEFT")
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [top, Spacer(1, 14)]

    heading = kind_title + (("   NO: " + number_text(doc)) if doc["show_number"] else "")
    flow += [Paragraph("<b>%s</b>" % heading, st("h", size=11, alignment=TA_CENTER)), Spacer(1, 6)]

    cols = doc["columns"]
    head = [Paragraph(esc(c["label"]), cellb) for c in cols]
    rows = [[Paragraph(esc(v), right if c["role"] in ("price", "amount") else cell) for v, c in zip(r, cols)]
            for r in display_rows(doc)]
    res = compute(doc)
    n_amount = next(i for i, c in enumerate(cols) if c["role"] == "amount") if any(c["role"] == "amount" for c in cols) else len(cols) - 1
    label_col = max(n_amount - 1, 0)
    totals = []
    for k, v in res["total_rows"]:
        line = [""] * len(cols)
        line[label_col] = Paragraph("<b><i>%s</i></b>" % esc(k), right)
        line[n_amount] = Paragraph(esc(v), right)
        totals.append(line)
    data = [head] + rows + totals

    weights = {"sn": 0.6, "desc": 4, "qty": 1.2, "price": 1.5, "amount": 1.5, "text": 1.6}
    ws = [weights.get(c["role"], 1.6) for c in cols]
    widths = [avail * w / sum(ws) for w in ws]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    nb = len(rows) + 1
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.9, colors.black), ("INNERGRID", (0, 0), (-1, nb - 1), 0.9, colors.black),
        ("LINEAFTER", (0, nb), (-2, -1), 0.9, colors.black), ("LINEBELOW", (0, -1), (-1, -1), 0.9, colors.black),
        ("LINEBEFORE", (label_col, nb), (label_col, -1), 0.9, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    flow += [t, Spacer(1, 8)]

    lower = []
    if doc["terms_on"]:
        lower.append(Paragraph("<u><b>TERMS:</b></u>", small))
        t_rows = []
        if doc["payment_text"]:
            t_rows.append(["PAYMENT:", doc["payment_text"]])
        if doc["show_advance"] and float(doc["advance_pct"] or 0) > 0:
            t_rows.append(["ADVANCE DUE:", "%s%s (%s%%)" % (profile["currency"], f"{res['advance']:,.2f}", doc["advance_pct"])])
        if doc["bank_on"]:
            for k, key in (("BANK:", "bank_name"), ("ACCOUNT NAME:", "account_name"), ("ACCOUNT NUMBER:", "account_number")):
                if profile[key]:
                    t_rows.append([k, profile[key]])
        if t_rows:
            tt = Table([[Paragraph("<b>%s</b>" % esc(a), small), Paragraph(esc(b), small)] for a, b in t_rows],
                       colWidths=[100, avail - 100], hAlign="LEFT")
            tt.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0.5),
                                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5)]))
            lower.append(tt)
    if doc["thanks_on"] and doc["thanks"]:
        lower += [Spacer(1, 3), Paragraph(esc(doc["thanks"]), small)]
    if doc["nb_on"] and doc["nb"]:
        lower += [Spacer(1, 3), Paragraph("<b>N:B:</b> " + esc(doc["nb"]), st("n", size=8))]
    if doc["sign_on"]:
        s8, s8b = st("s8", size=8), st("s8b", bold, 8)
        lower += [Spacer(1, 3), Paragraph(esc(profile["closing"]), s8)]
        if profile["sign_company"]:
            lower.append(Paragraph("For: " + esc(profile["sign_company"]), s8b))
        if profile.get("signature"):
            lower += [Spacer(1, 2), _img(profile["signature"], height=34, align="LEFT"), Spacer(1, 2)]
        else:
            lower.append(Spacer(1, 30))
        if profile["signer_name"]:
            lower.append(Paragraph(esc(profile["signer_name"]), s8b))
        if profile["signer_title"]:
            lower.append(Paragraph(esc(profile["signer_title"]), s8b))
    flow.append(KeepTogether(lower))

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=page, leftMargin=lm, rightMargin=rm, topMargin=0, bottomMargin=40,
                      title=heading, author=profile["company"]).build(flow)
    return buf.getvalue()


def build_pdf(profile, doc):
    """Try normal spacing first, then tighter, so long item lists still land on one page when they can."""
    out = None
    for size, pad in ((10.5, 2), (10, 1.2), (9.5, 0.6), (9, 0.2)):
        out = _build(profile, doc, size, pad)
        if out.count(b"/Type /Page\n") <= 1 and len(pymupdf.open(stream=out, filetype="pdf")) == 1:
            return out
    return out
