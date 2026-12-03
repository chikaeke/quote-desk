import base64
import copy
from datetime import date, timedelta

KINDS = {"quotation": "QUOTATION", "proforma": "PROFORMA INVOICE"}
FONTS = ["Carlito", "Liberation Sans", "Liberation Serif", "DejaVu Sans"]
BASE_COLUMNS = [
    {"key": "sn", "label": "S/N", "role": "sn"},
    {"key": "desc", "label": "Description", "role": "desc"},
    {"key": "qty", "label": "Qty", "role": "qty"},
    {"key": "price", "label": "Unit price", "role": "price"},
    {"key": "amount", "label": "Amount", "role": "amount"},
]

PROFILE_DEFAULTS = {
    "company": "", "letterhead": None, "signature": None,
    "signer_name": "", "signer_title": "", "sign_company": "", "closing": "Yours faithfully ,",
    "bank_name": "", "account_name": "", "account_number": "",
    "payment_text": "",
    "thanks": "We thank you for your interest in our company and products while we hope to be favored "
              "with your esteemed order which will receive our careful attention.",
    "nb": "", "vat_rate": "7.5", "currency": "₦", "show_currency": False,
    "font": "Carlito", "paper": "A4", "validity_days": 30, "label_color": "#C00000",
    "counters": {"quotation": 1, "proforma": 1},
}


def new_profile():
    return copy.deepcopy(PROFILE_DEFAULTS)


def fmt_date(d):
    return d.strftime("%d/%m/%Y")


def new_document(profile, kind="proforma"):
    today = date.today()
    return {
        "kind": kind, "number": profile["counters"].get(kind, 1), "show_number": kind == "proforma",
        "date": fmt_date(today), "valid": fmt_date(today + timedelta(days=int(profile["validity_days"]))),
        "billing_name": "", "billing_addr": "", "same_shipping": True, "shipping_name": "", "shipping_addr": "",
        "columns": copy.deepcopy(BASE_COLUMNS), "rows": [],
        "discount_on": False, "discount_pct": "0", "vat_on": True, "vat_rate": profile["vat_rate"],
        "terms_on": True, "payment_text": profile["payment_text"], "advance_pct": "0", "show_advance": False,
        "bank_on": True, "thanks_on": True, "thanks": profile["thanks"],
        "nb_on": bool(profile["nb"]), "nb": profile["nb"], "sign_on": True,
    }


def number_text(doc, pad=5):
    return str(doc["number"]).zfill(pad) if str(doc["number"]).isdigit() else str(doc["number"])


def profile_to_json(p):
    out = dict(p)
    for k in ("letterhead", "signature"):
        out[k] = base64.b64encode(p[k]).decode() if p.get(k) else None
    return out


def profile_from_json(d):
    p = new_profile()
    p.update(d)
    for k in ("letterhead", "signature"):
        p[k] = base64.b64decode(d[k]) if d.get(k) else None
    return p
