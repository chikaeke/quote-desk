import io

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .calc import compute, display_rows
from .images import trim
from .model import KINDS, number_text

WORD_FONTS = {"Carlito": "Calibri", "Liberation Sans": "Arial", "Liberation Serif": "Times New Roman", "DejaVu Sans": "Verdana"}


def build_docx(profile, doc):
    d = docx.Document()
    sec = d.sections[0]
    if profile["paper"] == "Letter":
        sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)
    else:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.8)
    sec.top_margin, sec.bottom_margin = Cm(0.6), Cm(1.5)
    width = sec.page_width - sec.left_margin - sec.right_margin

    normal = d.styles["Normal"]
    normal.font.name = WORD_FONTS.get(profile["font"], "Calibri")
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), normal.font.name)
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(0)

    def para(text="", bold=False, size=None, color=None, align=None, italic=False):
        p = d.add_paragraph()
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color.lstrip("#").upper())
        if align:
            p.alignment = align
        return p

    if profile.get("letterhead"):
        d.add_paragraph().add_run().add_picture(io.BytesIO(profile["letterhead"]), width=width + Cm(0.8))
    para()

    ship_name = doc["billing_name"] if doc["same_shipping"] else doc["shipping_name"]
    ship_addr = doc["billing_addr"] if doc["same_shipping"] else doc["shipping_addr"]
    grid = d.add_table(rows=2, cols=2)
    date_label = "QUOTATION DATE:" if doc["kind"] == "quotation" else "DATE:"
    cells = [(("BILLING ADDRESS:", doc["billing_name"], doc["billing_addr"]), ("SHIPPING ADDRESS:", ship_name, ship_addr)),
             ((date_label, doc["date"], ""), ("VALID DATE:", doc["valid"], ""))]
    for ri, pair in enumerate(cells):
        for ci, (lab, a, b) in enumerate(pair):
            c = grid.cell(ri, ci)
            p = c.paragraphs[0]
            r = p.add_run(lab)
            r.font.color.rgb = RGBColor.from_string(profile["label_color"].lstrip("#").upper())
            if ri == 0:
                if a:
                    c.add_paragraph().add_run(a).bold = True
                for line in (b or "").split("\n"):
                    if line:
                        c.add_paragraph(line)
            else:
                c.add_paragraph(a)
    para()
    heading = KINDS[doc["kind"]] + (("   NO: " + number_text(doc)) if doc["show_number"] else "")
    para(heading, bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER)

    res = compute(doc)
    cols = doc["columns"]
    body = display_rows(doc)
    tbl = d.add_table(rows=1 + len(body) + len(res["total_rows"]), cols=len(cols))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    weights = {"sn": 0.6, "desc": 4, "qty": 1.2, "price": 1.5, "amount": 1.5, "text": 1.6}
    ws = [weights.get(c["role"], 1.6) for c in cols]
    for i, c in enumerate(cols):
        tbl.columns[i].width = int(width * ws[i] / sum(ws))
        for cell in tbl.columns[i].cells:
            cell.width = int(width * ws[i] / sum(ws))
        tbl.cell(0, i).paragraphs[0].add_run(c["label"]).bold = True
    for ri, row in enumerate(body, 1):
        for ci, v in enumerate(row):
            p = tbl.cell(ri, ci).paragraphs[0]
            p.add_run(v)
            if cols[ci]["role"] in ("price", "amount"):
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    amt = next((i for i, c in enumerate(cols) if c["role"] == "amount"), len(cols) - 1)
    for k, (lab, val) in enumerate(res["total_rows"], 1 + len(body)):
        r = tbl.cell(k, max(amt - 1, 0)).paragraphs[0]
        r.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = r.add_run(lab)
        run.bold = run.italic = True
        v = tbl.cell(k, amt).paragraphs[0]
        v.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        v.add_run(val)
    para()

    if doc["terms_on"]:
        p = para()
        r = p.add_run("TERMS:")
        r.bold = r.underline = True
        r.font.size = Pt(9)
        rows = []
        if doc["payment_text"]:
            rows.append(("PAYMENT:", doc["payment_text"]))
        if doc["show_advance"] and float(doc["advance_pct"] or 0) > 0:
            rows.append(("ADVANCE DUE:", f"{profile['currency']}{res['advance']:,.2f} ({doc['advance_pct']}%)"))
        if doc["bank_on"]:
            rows += [(k, profile[key]) for k, key in (("BANK:", "bank_name"), ("ACCOUNT NAME:", "account_name"),
                                                      ("ACCOUNT NUMBER:", "account_number")) if profile[key]]
        for a, b in rows:
            p = d.add_paragraph()
            p.paragraph_format.tab_stops.add_tab_stop(Cm(4.2))
            ra = p.add_run(a + "\t")
            ra.bold = True
            ra.font.size = Pt(9)
            p.add_run(b).font.size = Pt(9)
    if doc["thanks_on"] and doc["thanks"]:
        para(doc["thanks"], size=9)
    if doc["nb_on"] and doc["nb"]:
        p = d.add_paragraph()
        p.add_run("N:B: ").bold = True
        p.add_run(doc["nb"])
        for r in p.runs:
            r.font.size = Pt(8)
    if doc["sign_on"]:
        para(profile["closing"], size=8)
        if profile["sign_company"]:
            para("For: " + profile["sign_company"], bold=True, size=8)
        if profile.get("signature"):
            d.add_paragraph().add_run().add_picture(io.BytesIO(profile["signature"]), height=Cm(1.2))
        if profile["signer_name"]:
            para(profile["signer_name"], bold=True, size=8)
        if profile["signer_title"]:
            para(profile["signer_title"], bold=True, size=8)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
