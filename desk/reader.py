"""Reads an old quotation / proforma (PDF or Word) back into profile + document data."""
import io
import re

import docx
import pymupdf

from .images import trim
from .model import BASE_COLUMNS, fmt_date, new_document, new_profile

ROLE_WORDS = [("sn", ("s/n", "sn", "s/no", "no", "no.")), ("desc", ("description", "item", "items", "particulars", "details")),
              ("qty", ("qty", "quantity")), ("price", ("unit price", "price", "rate", "unit cost")),
              ("amount", ("amount", "total", "line total"))]
TOTAL_WORDS = re.compile(r"^(total|sub ?total|net|grand total|discount.*|[\d.]+\s*%\s*vat|vat.*)$", re.I)


def role_of(label):
    t = label.strip().lower()
    for role, words in ROLE_WORDS:
        if t in words:
            return role
    return "text"


# ---------- raw extraction: lines of (column, text) plus table rows plus images ----------

def pdf_raw(data):
    pdf = pymupdf.open(stream=data, filetype="pdf")
    page = pdf[0]
    mid = page.rect.width / 2
    spans = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                if s["text"].strip():
                    spans.append((round(ln["bbox"][1]), s["bbox"][0], s["text"].strip(), "Bold" in s["font"]))
    spans.sort(key=lambda s: (s[0], s[1]))
    rows, cur = [], []
    for s in spans:
        if cur and abs(s[0] - cur[0][0]) > 3:
            rows.append(cur)
            cur = []
        cur.append(s)
    if cur:
        rows.append(cur)

    lines, table = [], None
    hdr = next((i for i, r in enumerate(rows) if r[0][2].upper() == "S/N"), None)
    for i, r in enumerate(rows):
        if hdr is not None and i == hdr:
            table = {"xs": [s[1] for s in r], "labels": [s[2] for s in r], "rows": []}
            lines.append("TABLE")
            continue
        if table is not None and not table.get("done"):
            first = r[0][2]
            if first.upper().startswith("TERMS") or first.upper().startswith("WE THANK"):
                table["done"] = True
            else:
                cells = [""] * len(table["xs"])
                for s in r:
                    j = max(k for k, x in enumerate(table["xs"]) if s[1] >= x - 6) if s[1] >= table["xs"][0] - 6 else 0
                    cells[j] = (cells[j] + " " + s[2]).strip()
                table["rows"].append(cells)
                continue
        cells = []
        for s in r:
            col = 1 if s[1] >= mid else 0
            if cells and cells[-1][0] == col and s[1] - cells[-1][2] < 25:
                cells[-1] = (col, cells[-1][1] + " " + s[2], s[1])
            elif cells and cells[-1][0] == col:
                cells[-1] = (col, cells[-1][1] + "\t" + s[2], s[1])
            else:
                cells.append((col, s[2], s[1]))
        lines.append([(c, t) for c, t, _ in cells])

    imgs = []
    for info in page.get_images(full=True):
        for rect in page.get_image_rects(info[0]):
            imgs.append((rect, pdf.extract_image(info[0])["image"]))
    return lines, table, imgs, "Letter" if abs(page.rect.width - 612) < 5 else "A4"


def docx_raw(data):
    d = docx.Document(io.BytesIO(data))
    lines, table = [], None
    body = d.element.body
    paras = {p._p: p for p in d.paragraphs}
    for el in body:
        tag = el.tag.split("}")[1]
        if tag == "p":
            txt = paras[el].text.replace("\xa0", " ")
            if not txt.strip():
                continue
            parts = [p.strip() for p in re.split(r"\t+", txt) if p.strip()]
            clean = [re.sub(r"\s+", " ", p) for p in parts]
            two_col = len(clean) == 2 and (re.search(r"ADDRESS|DATE", clean[0], re.I) or not re.match(r"^(PAYMENT|BANK|ACCOUNT NAME|ACCOUNT NUMBER|TERMS):?$", clean[0], re.I))
            lines.append([(0, clean[0]), (1, clean[1])] if two_col else [(0, " ".join(clean))])
        elif tag == "tbl":
            t = d.tables[[x._tbl for x in d.tables].index(el)]
            grid = [[c.text.strip() for c in r.cells] for r in t.rows]
            table = {"labels": grid[0], "rows": grid[1:]}
            lines.append("TABLE")
    pics = []
    for rel in d.part.rels.values():
        if "image" in rel.reltype:
            pics.append(rel.target_part.blob)
    return lines, table, pics, "Letter" if abs(d.sections[0].page_width.cm - 21.59) < 0.3 else "A4"


# ---------- interpretation ----------

def to_doc(lines, table):
    prof = new_profile()
    doc = new_document(prof)
    doc["billing_name"] = doc["billing_addr"] = ""
    notes = []

    def text(i, col):
        return " ".join(t for c, t in lines[i] if c == col) if lines[i] != "TABLE" else ""

    idx = {"bill": None, "date": None}
    for i, ln in enumerate(lines):
        if ln == "TABLE":
            continue
        t = " ".join(x for _, x in ln)
        up = t.upper()
        if up.startswith("BILLING ADDRESS") and idx["bill"] is None:
            idx["bill"] = i
        elif re.match(r"^(QUOTATION |PROFORMA )?DATE:", up) and idx["date"] is None:
            idx["date"] = i

    if idx["bill"] is not None:
        left, right = [], []
        for j in range(idx["bill"] + 1, idx["date"] if idx["date"] else len(lines)):
            if lines[j] == "TABLE":
                break
            left += [t for c, t in lines[j] if c == 0]
            right += [t for c, t in lines[j] if c == 1]
        left = [x.strip() for x in left if x.strip()]
        right = [x.strip() for x in right if x.strip()]
        if left:
            doc["billing_name"], doc["billing_addr"] = left[0], "\n".join(left[1:])
        doc["same_shipping"] = right == left
        if right and right != left:
            doc["shipping_name"], doc["shipping_addr"] = right[0], "\n".join(right[1:])
    if idx["date"] is not None:
        nxt = lines[idx["date"] + 1]
        dates = re.findall(r"\d{1,2}/\d{1,2}/\d{4}", " ".join(t for _, t in nxt))
        if dates:
            doc["date"] = dates[0]
        if len(dates) > 1:
            doc["valid"] = dates[1]

    head_i = None
    for i, ln in enumerate(lines):
        if ln == "TABLE":
            continue
        t = " ".join(x for _, x in ln)
        if re.search(r"PROFORMA INVOICE|QUOTATION|QUOTE", t, re.I) and not re.search(r"DATE|ADDRESS", t, re.I) and len(t) < 60:
            doc["kind"] = "proforma" if re.search("proforma", t, re.I) else "quotation"
            m = re.search(r"NO\s*[:.]?\s*(\w+)", t, re.I)
            doc["show_number"] = bool(m)
            if m:
                doc["number"] = int(m.group(1)) if m.group(1).isdigit() else m.group(1)
            head_i = i
            break

    if table:
        labels = [l.strip() for l in table["labels"]]
        cols, used = [], {}
        for n, l in enumerate(labels):
            role = role_of(l)
            if role != "text" and role in used:
                role = "text"
            used[role] = True
            key = role if role != "text" else f"c{n}"
            cols.append({"key": key, "label": l or "Column", "role": role})
        if not any(c["role"] == "amount" for c in cols) or not any(c["role"] == "price" for c in cols):
            notes.append("I couldn't find Qty / Unit price / Amount columns, so please check the table.")
        doc["columns"] = cols
        price_i = next((i for i, c in enumerate(cols) if c["role"] == "price"), len(cols) - 2)
        for r in table["rows"]:
            r = (r + [""] * len(cols))[:len(cols)]
            label_cell = next((r[k] for k in range(len(r)) if r[k] and TOTAL_WORDS.match(r[k].strip()) and not r[0].strip().isdigit()), None)
            if label_cell:
                m = re.match(r"^([\d.]+)\s*%\s*VAT", label_cell, re.I)
                if m:
                    doc["vat_rate"], doc["vat_on"] = m.group(1), True
                m = re.match(r"^discount\s*([\d.]+)\s*%", label_cell, re.I)
                if m:
                    doc["discount_on"], doc["discount_pct"] = True, m.group(1)
                continue
            if not any(c.strip() for k, c in enumerate(r) if cols[k]["role"] not in ("sn", "amount")):
                continue
            doc["rows"].append({c["key"]: r[k] for k, c in enumerate(cols) if c["role"] not in ("sn", "amount")})
        if not any(re.search(r"vat", " ".join(x) if isinstance(x, list) else "", re.I) for x in table["rows"]):
            doc["vat_on"] = False
    else:
        notes.append("I couldn't find an items table, so you'll need to add the items yourself.")

    after = [ln for ln in lines[(lines.index("TABLE") + 1 if "TABLE" in lines else 0):] if ln != "TABLE"]
    flat = [" ".join(t for _, t in ln) for ln in after]
    doc["terms_on"] = False
    for k, t in enumerate(flat):
        m = re.match(r"^(PAYMENT|BANK|ACCOUNT NAME|ACCOUNT NUMBER)\s*:?\s*(.*)$", t.strip(), re.I)
        if m:
            key, val = m.group(1).upper(), m.group(2).strip()
            doc["terms_on"] = True
            if key == "PAYMENT":
                prof["payment_text"] = doc["payment_text"] = val
            else:
                prof[{"BANK": "bank_name", "ACCOUNT NAME": "account_name", "ACCOUNT NUMBER": "account_number"}[key]] = val
        elif re.match(r"^We thank", t, re.I):
            doc["thanks"] = prof["thanks"] = t.strip()
            # a wrapped second line belongs to the same paragraph
            if k + 1 < len(flat) and not re.match(r"^(N:?B|Yours)", flat[k + 1], re.I):
                doc["thanks"] = prof["thanks"] = (t + " " + flat[k + 1]).strip()
        elif re.match(r"^N:?\s*B:?", t, re.I):
            prof["nb"] = doc["nb"] = re.sub(r"^N:?\s*B:?\s*", "", t, flags=re.I).strip()
            doc["nb_on"] = True
        elif re.match(r"^Yours", t, re.I):
            prof["closing"] = t.strip()
            tail = [x for x in flat[k + 1:] if x.strip()]
            if tail and tail[0].lower().startswith("for"):
                prof["sign_company"] = re.sub(r"^for:?\s*", "", tail[0], flags=re.I).strip()
                tail = tail[1:]
            if tail:
                prof["signer_name"] = tail[0].strip()
            if len(tail) > 1:
                prof["signer_title"] = tail[1].strip()
    if not any(re.match(r"^We thank", t, re.I) for t in flat):
        doc["thanks_on"] = False
    prof["vat_rate"] = doc["vat_rate"]
    prof["company"] = prof["sign_company"]
    prof["counters"][doc["kind"]] = (int(doc["number"]) + 1) if str(doc["number"]).isdigit() else 1
    return prof, doc, notes


def read_file(name, data):
    ext = name.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        lines, table, imgs, paper = pdf_raw(data)
        blobs = sorted(imgs, key=lambda x: -(x[0].width * x[0].height))
        letter = blobs[0][1] if blobs else None
        sig = next((b for r, b in blobs[1:] if r.width < 220), None)
        if len(blobs) == 1 and blobs[0][0].width < 220:
            letter, sig = None, blobs[0][1]
    elif ext in ("docx",):
        lines, table, pics, paper = docx_raw(data)
        from PIL import Image
        pics = sorted(pics, key=lambda b: -(Image.open(io.BytesIO(b)).width * Image.open(io.BytesIO(b)).height))
        letter = pics[0] if pics else None
        sig = pics[1] if len(pics) > 1 else None
    else:
        raise ValueError("Please upload a PDF or a Word (.docx) file.")
    prof, doc, notes = to_doc(lines, table)
    prof["paper"] = paper
    prof["letterhead"] = trim(letter, keep_width=True) if letter else None
    prof["signature"] = trim(sig) if sig else None
    if not prof["letterhead"]:
        notes.append("No letterhead image found in that file.")
    if not prof["signature"]:
        notes.append("No signature image found in that file.")
    first = doc["billing_name"]
    return prof, doc, notes
