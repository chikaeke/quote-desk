from decimal import Decimal

from .money import fmt, pct, q2, to_dec


def column(doc, role):
    return next((c for c in doc["columns"] if c["role"] == role), None)


def line_amount(doc, row):
    q, p = column(doc, "qty"), column(doc, "price")
    if not q or not p:
        return Decimal(0)
    return q2(to_dec(row.get(q["key"])) * to_dec(row.get(p["key"])))


def compute(doc):
    amounts = [line_amount(doc, r) for r in doc["rows"]]
    sub = sum(amounts, Decimal(0))
    disc = q2(sub * to_dec(doc["discount_pct"]) / 100) if doc["discount_on"] else Decimal(0)
    net = sub - disc
    vat = q2(net * to_dec(doc["vat_rate"]) / 100) if doc["vat_on"] else Decimal(0)
    total = net + vat

    rows = [("Total", fmt(sub, 2))]
    if doc["discount_on"]:
        rows += [(f"Discount {pct(doc['discount_pct'])}%", "-" + fmt(disc, 2)), ("Net", fmt(net, 2))]
    if doc["vat_on"]:
        rows.append((f"{pct(doc['vat_rate'])}% VAT", fmt(vat, 2)))
    rows.append(("Grand Total", fmt(total, 2)))
    if not doc["vat_on"] and not doc["discount_on"]:
        rows = [("Grand Total", fmt(total, 2))]

    advance = q2(total * to_dec(doc["advance_pct"]) / 100)
    return {"amounts": amounts, "subtotal": sub, "discount": disc, "vat": vat, "total": total,
            "total_rows": rows, "advance": advance, "balance": total - advance}


def display_rows(doc):
    """Table body as strings, one list per row, in column order."""
    out = []
    amounts = compute(doc)["amounts"]
    for i, (r, a) in enumerate(zip(doc["rows"], amounts), 1):
        cells = []
        for c in doc["columns"]:
            if c["role"] == "sn":
                cells.append(str(i))
            elif c["role"] == "amount":
                cells.append(fmt(a) if r.get(column(doc, "qty")["key"]) not in (None, "") else "")
            elif c["role"] == "price":
                v = r.get(c["key"])
                cells.append("" if v in (None, "") else fmt(to_dec(v)))
            else:
                cells.append(str(r.get(c["key"], "") or ""))
        out.append(cells)
    return out
