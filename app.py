import copy
import hashlib
import json
import os
from datetime import date, datetime, timedelta

import pandas as pd
import pymupdf
import streamlit as st

from desk.calc import compute
from desk.demo import demo_profile
from desk.docxgen import build_docx
from desk.images import trim
from desk.model import BASE_COLUMNS, FONTS, KINDS, fmt_date, new_document, new_profile
from desk.pdfgen import build_pdf
from desk.reader import read_file
from desk.store import LocalStore, MemoryStore

st.set_page_config(page_title="Quote Desk", page_icon="🧾", layout="wide", initial_sidebar_state="collapsed")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;800&family=Plus+Jakarta+Sans:wght@400;500;700&display=swap');
html, body, .stApp, .stMarkdown, p, label, input, textarea, button, [data-baseweb="select"] { font-family: 'Plus Jakarta Sans', sans-serif; }
h1, h2, h3, .brand, .big { font-family: 'Bricolage Grotesque', sans-serif !important; letter-spacing: -0.02em; }
#MainMenu, footer, header[data-testid="stHeader"] { display: none; }
.block-container { padding: 0 2.2rem 2rem 2.2rem; max-width: 1500px; }
.topbar { background: linear-gradient(100deg, #3340FF 0%, #6A35FF 60%, #FF5B4A 130%); margin: 0 -2.2rem 1.1rem -2.2rem;
  padding: 1.1rem 2.2rem; color: #fff; display: flex; align-items: center; gap: 1rem; }
.brand { font-size: 1.7rem; font-weight: 800; }
.brand span { color: #FFD23F; }
.tag { opacity: .85; font-size: .9rem; }
[class*="st-key-card"] { background: #fff; border-radius: 18px; padding: 1.1rem 1.3rem; box-shadow: 0 6px 24px rgba(51,64,255,.08); margin-bottom: .9rem; }
.sec { font-family: 'Bricolage Grotesque'; font-weight: 800; font-size: 1.15rem; display: flex; align-items: center; gap: .5rem; margin: .2rem 0 .6rem; }
.dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
.total { background: #14163B; color: #fff; border-radius: 18px; padding: 1rem 1.3rem; }
.total .lbl { opacity: .65; font-size: .8rem; text-transform: uppercase; letter-spacing: .08em; }
.total .big { font-size: 2.1rem; font-weight: 800; color: #FFD23F; }
.total .row { display: flex; justify-content: space-between; font-size: .95rem; padding: 2px 0; }
.stButton > button, .stDownloadButton > button { border-radius: 999px; font-weight: 700; padding: .45rem 1.3rem; border: 0; }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] { background: #3340FF; color: #fff; }
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover { background: #FF5B4A; color: #fff; }
div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="select"] > div { border-radius: 12px !important; }
.st-key-paperwrap { background: #DDE2FF; border-radius: 18px; padding: 1.2rem; }
.st-key-paperwrap img { box-shadow: 0 10px 30px rgba(20,22,59,.25); border-radius: 3px; }
.hero { text-align: center; padding: 3rem 1rem 1rem; }
.hero h1 { font-size: 3rem; font-weight: 800; margin-bottom: .3rem; }
.hero p { font-size: 1.1rem; opacity: .75; }
[data-testid="stFileUploaderDropzone"] { border: 2px dashed #3340FF; border-radius: 18px; background: #fff; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

S = st.session_state
# on the hosted app each visitor gets a private in-session store; on your own computer it saves to data/local
if os.path.exists("/mount/src"):
    S.setdefault("bag", {})
    store = MemoryStore(S.bag)
else:
    store = LocalStore(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "local"))
S.setdefault("ver", 0)
S.setdefault("started", store.has_profile())
if "profile" not in S:
    S.profile = store.load_profile()
    S.doc = new_document(S.profile)


def bump():
    S.ver += 1


def section(title, color):
    st.markdown(f'<div class="sec"><span class="dot" style="background:{color}"></span>{title}</div>', unsafe_allow_html=True)


def load_upload(f):
    try:
        prof, doc, notes = read_file(f.name, f.getvalue())
    except Exception as e:
        st.error(f"I couldn't read that file ({e}). Try the original PDF or Word file, not a scan or photo.")
        return
    S.profile, S.doc, S.notes = prof, doc, notes
    store.save_profile(prof)
    S.started = True
    bump()
    st.rerun()


# ---------- first visit ----------
LANDING_CSS = """
<style>
.land { display:grid; grid-template-columns: 1.1fr .9fr; gap:3rem; align-items:center; padding: 2.2rem 1rem 1rem; }
.land h1 { font-size: 3.6rem; line-height: 1.02; font-weight: 800; margin: 0 0 1rem; }
.land h1 em { font-style: normal; background: linear-gradient(100deg,#3340FF,#FF5B4A); -webkit-background-clip: text; color: transparent; }
.land p.lead { font-size: 1.15rem; opacity: .75; max-width: 34rem; }
.steps { display:flex; gap:.8rem; margin-top:1.6rem; flex-wrap:wrap; }
.step { background:#fff; border-radius:16px; padding:.8rem 1rem; box-shadow:0 6px 20px rgba(51,64,255,.10); min-width:150px; }
.step b { display:inline-block; width:26px; height:26px; line-height:26px; text-align:center; border-radius:50%; color:#fff; margin-right:.5rem; }
.mock { position:relative; height:430px; }
.sheet { position:absolute; background:#fff; border-radius:10px; box-shadow:0 18px 50px rgba(20,22,59,.22); padding:18px; }
.sheet .bar { height:12px; border-radius:6px; background:#E5E8FF; margin:7px 0; }
.sheet .head { height:34px; border-radius:6px; background:linear-gradient(100deg,#3340FF,#6A35FF); margin-bottom:14px; }
.sheet .tbl { border:2px solid #14163B; margin-top:14px; }
.sheet .tbl div { height:20px; border-bottom:1px solid #C9CEF5; }
.s1 { width:270px; height:360px; left:10px; top:40px; transform:rotate(-6deg); }
.s2 { width:270px; height:360px; left:150px; top:10px; transform:rotate(5deg); z-index:2; }
.chip { position:absolute; z-index:3; background:#FFD23F; color:#14163B; font-weight:800; padding:.45rem .9rem; border-radius:999px; box-shadow:0 8px 20px rgba(0,0,0,.18); }
@media (max-width: 900px) { .land { grid-template-columns: 1fr; } .land h1 { font-size: 2.4rem; } .mock { display:none; } }
</style>
"""
if not S.started:
    st.markdown(LANDING_CSS, unsafe_allow_html=True)
    st.markdown('<div class="topbar"><div class="brand">Quote<span>Desk</span></div>'
                '<div class="tag">Quotations and proforma invoices, without the retyping</div></div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="land"><div>
      <h1>Your next quotation is <em>one edit</em> away.</h1>
      <p class="lead">Upload an old quotation or proforma invoice. Quote Desk learns your letterhead, signature and bank details,
      then lets you change the items, prices and dates and download a clean PDF or Word file.</p>
      <div class="steps">
        <div class="step"><b style="background:#3340FF">1</b>Upload an old one</div>
        <div class="step"><b style="background:#FF5B4A">2</b>Edit the details</div>
        <div class="step"><b style="background:#17B26A">3</b>Download</div>
      </div></div>
      <div class="mock">
        <div class="sheet s1"><div class="head"></div><div class="bar" style="width:60%"></div><div class="bar" style="width:40%"></div>
          <div class="tbl"><div></div><div></div><div></div><div></div></div></div>
        <div class="sheet s2"><div class="head"></div><div class="bar" style="width:70%"></div><div class="bar" style="width:50%"></div>
          <div class="tbl"><div></div><div></div><div></div><div></div></div><div class="bar" style="width:80%;margin-top:18px"></div></div>
        <div class="chip" style="right:10px; top:30px">VAT 7.5%</div>
        <div class="chip" style="left:0; bottom:40px; background:#FF5B4A; color:#fff">Total ₦ 634,250</div>
      </div></div>""", unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        up = st.file_uploader("Drop an old quotation or proforma here (PDF or Word)", type=["pdf", "docx"], key="first_up")
        if up:
            load_upload(up)
        c1, c2 = st.columns(2)
        if c1.button("Look around with a sample company", use_container_width=True):
            S.profile = demo_profile()
            S.doc = new_document(S.profile)
            S.doc.update(billing_name="Sample Customer Ltd", billing_addr="5 Example Street, Ikeja, Lagos",
                         rows=[{"desc": "Digital weighing scale 30kg", "qty": "4", "price": "85000"},
                               {"desc": "Laboratory glassware set", "qty": "2 sets", "price": "42500"}])
            S.started = True
            bump()
            st.rerun()
        if c2.button("Start from a blank page", use_container_width=True):
            S.started = True
            st.rerun()
    st.stop()

P, D, V = S.profile, S.doc, S.ver

# ---------- top bar ----------
st.markdown('<div class="topbar"><div class="brand">Quote<span>Desk</span></div>'
            f'<div class="tag">{P["company"] or "Your company"} &nbsp;·&nbsp; edit on the left, the page updates on the right</div></div>',
            unsafe_allow_html=True)

h1, h2, h3, h4 = st.columns([1.5, 1, 1, 1])
with h1:
    labels = {"quotation": "Quotation", "proforma": "Proforma invoice"}
    pick = st.segmented_control("Document type", list(labels), format_func=labels.get, default=D["kind"],
                                key=f"kind{V}", label_visibility="collapsed")
    if pick and pick != D["kind"]:
        D["kind"] = pick
        D["number"] = P["counters"].get(pick, 1)
        D["show_number"] = pick == "proforma"
        st.rerun()
with h2:
    with st.popover("Open an old file", use_container_width=True):
        up = st.file_uploader("PDF or Word", type=["pdf", "docx"], key=f"re{V}")
        st.caption("This replaces what's on screen and refreshes the saved letterhead and details.")
        if up:
            load_upload(up)
    docs = store.list_docs()
with h3:
    with st.popover("Recent", use_container_width=True):
        if not docs:
            st.caption("Nothing saved yet. Use Save below.")
        for name, d in docs[:12]:
            title = f"{KINDS[d['kind']].title()} · {d['billing_name'] or 'no name'} · {d['date']}"
            if st.button(title, key="rec" + name):
                S.doc = d
                bump()
                st.rerun()
with h4:
    if st.button("Save document", type="primary", use_container_width=True):
        store.save_doc(D)
        if str(D["number"]).isdigit() and int(D["number"]) >= P["counters"].get(D["kind"], 1):
            P["counters"][D["kind"]] = int(D["number"]) + 1
            store.save_profile(P)
        st.toast("Saved. The next number is ready.")

for n in S.pop("notes", []):
    st.info(n)
if D["sign_on"] and not P.get("signature"):
    st.warning("No signature is saved yet, so this document will go out unsigned. "
               "Add it under Your company profile, in Replace signature.")

# ---------- cached preview ----------
@st.cache_data(show_spinner=False, max_entries=24)
def render(pj, dj):
    from desk.model import profile_from_json
    prof, doc = profile_from_json(json.loads(pj)), json.loads(dj)
    pdf = build_pdf(prof, doc)
    pages = [p.get_pixmap(dpi=120).tobytes("png") for p in pymupdf.open(stream=pdf, filetype="pdf")]
    return pdf, pages


left, right = st.columns([1.02, 1], gap="large")

# ---------- editor ----------
with left:
    box = st.container(height=800, border=False)
    with box:
        card = st.container(key="card1")
        card.__enter__()
        section("Who it's for", "#3340FF")
        c1, c2 = st.columns(2)
        D["billing_name"] = c1.text_input("Company name", D["billing_name"], key=f"bn{V}")
        D["billing_addr"] = c2.text_area("Billing address", D["billing_addr"], height=68, key=f"ba{V}")
        D["same_shipping"] = st.toggle("Shipping address is the same", D["same_shipping"], key=f"ss{V}")
        if not D["same_shipping"]:
            s1, s2 = st.columns(2)
            D["shipping_name"] = s1.text_input("Ship to (name)", D["shipping_name"], key=f"sn{V}")
            D["shipping_addr"] = s2.text_area("Shipping address", D["shipping_addr"], height=68, key=f"sa{V}")
        d1, d2, d3 = st.columns([1, 1, 1])
        D["date"] = d1.text_input("Date", D["date"], key=f"dt{V}")
        D["valid"] = d2.text_input("Valid until", D["valid"], key=f"vd{V}")
        D["number"] = d3.text_input("Number", str(D["number"]), key=f"no{V}")
        D["show_number"] = st.toggle("Show the number in the heading", D["show_number"], key=f"sh{V}")
        card.__exit__(None, None, None)

        card = st.container(key="card2")
        card.__enter__()
        section("Items", "#FF5B4A")
        cols = [c for c in D["columns"] if c["role"] not in ("sn", "amount")]
        names = []
        for c in cols:
            n, k = c["label"], 2
            while n in names:
                n, k = f"{c['label']} ({k})", k + 1
            names.append(n)
        df = pd.DataFrame([{n: str(r.get(c["key"], "") or "") for n, c in zip(names, cols)} for r in D["rows"]], columns=names)
        edited = st.data_editor(df, num_rows="dynamic", use_container_width=True, hide_index=True, key=f"ed{V}")
        D["rows"] = [{c["key"]: str(row[n]) if pd.notna(row[n]) else "" for n, c in zip(names, cols)}
                     for _, row in edited.iterrows() if any(pd.notna(row[n]) and str(row[n]).strip() for n in names)]
        st.caption("Amounts and the S/N column fill themselves. Qty can include a unit, like 2 bottles.")
        with st.expander("Add a row, one field per column"):
            with st.form(f"addrow{V}", clear_on_submit=True):
                vals = {c["key"]: st.text_input(c["label"], key=f"ar{V}{c['key']}") for c in cols}
                if st.form_submit_button("Add this row", type="primary"):
                    D["rows"].append(vals)
                    bump()
                    st.rerun()
        with st.expander("Add or remove columns"):
            a, b = st.columns([2, 1])
            new_name = a.text_input("New column name", key=f"nc{V}", placeholder="e.g. Brand, Unit, Warranty")
            after = b.selectbox("Place after", [c["label"] for c in D["columns"] if c["role"] != "amount"],
                                index=len([c for c in D["columns"] if c["role"] != "amount"]) - 1, key=f"na{V}")
            if st.button("Add column") and new_name.strip():
                idx = next(i for i, c in enumerate(D["columns"]) if c["label"] == after) + 1
                key = "x" + hashlib.md5((new_name + str(len(D["columns"]))).encode()).hexdigest()[:6]
                D["columns"].insert(idx, {"key": key, "label": new_name.strip(), "role": "text"})
                bump()
                st.rerun()
            removable = [c["label"] for c in D["columns"] if c["role"] == "text"]
            if removable:
                gone = st.multiselect("Remove columns", removable, key=f"rc{V}")
                if gone and st.button("Remove selected"):
                    D["columns"] = [c for c in D["columns"] if c["label"] not in gone]
                    bump()
                    st.rerun()
            ren = st.columns(2)
            for i, c in enumerate([c for c in D["columns"] if c["role"] not in ("sn",)]):
                c["label"] = ren[i % 2].text_input(f"Heading of {c['role']} column" if c["role"] != "text" else "Extra column heading",
                                                   c["label"], key=f"lb{V}{c['key']}")
        card.__exit__(None, None, None)

        card = st.container(key="card3")
        card.__enter__()
        section("Tax, discount and advance", "#FFB400")
        t1, t2, t3 = st.columns(3)
        with t1:
            D["vat_on"] = st.toggle("VAT", D["vat_on"], key=f"vo{V}")
            D["vat_rate"] = st.text_input("VAT %", D["vat_rate"], key=f"vr{V}", disabled=not D["vat_on"])
        with t2:
            D["discount_on"] = st.toggle("Discount", D["discount_on"], key=f"do{V}")
            D["discount_pct"] = st.text_input("Discount %", D["discount_pct"], key=f"dp{V}", disabled=not D["discount_on"])
        with t3:
            D["show_advance"] = st.toggle("Show advance due", D["show_advance"], key=f"ao{V}")
            D["advance_pct"] = st.text_input("Advance %", D["advance_pct"], key=f"ap{V}", disabled=not D["show_advance"])
        card.__exit__(None, None, None)

        card = st.container(key="card4")
        card.__enter__()
        section("Terms and wording", "#17B26A")
        D["terms_on"] = st.toggle("Terms block (payment and bank details)", D["terms_on"], key=f"to{V}")
        if D["terms_on"]:
            D["payment_text"] = st.text_input("Payment line", D["payment_text"], key=f"pt{V}")
            D["bank_on"] = st.toggle("Show bank details", D["bank_on"], key=f"bo{V}")
        D["thanks_on"] = st.toggle("Closing paragraph", D["thanks_on"], key=f"tho{V}")
        if D["thanks_on"]:
            D["thanks"] = st.text_area("Closing paragraph text", D["thanks"], height=90, key=f"th{V}")
        D["nb_on"] = st.toggle("N:B note", D["nb_on"], key=f"nbo{V}")
        if D["nb_on"]:
            D["nb"] = st.text_input("N:B text", D["nb"], key=f"nb{V}")
        D["sign_on"] = st.toggle("Sign-off and signature", D["sign_on"], key=f"so{V}")
        card.__exit__(None, None, None)

        card = st.container(key="card5")
        card.__enter__()
        section("Your company profile (saved)", "#8A3FFC")
        f1, f2, f3 = st.columns(3)
        P["font"] = f1.selectbox("Font", FONTS, index=FONTS.index(P["font"]) if P["font"] in FONTS else 0, key=f"fo{V}")
        P["paper"] = f2.selectbox("Paper", ["A4", "Letter"], index=["A4", "Letter"].index(P["paper"]), key=f"pa{V}")
        P["label_color"] = f3.color_picker("Label colour", P["label_color"], key=f"lc{V}")
        p1, p2 = st.columns(2)
        P["company"] = p1.text_input("Company name (profile)", P["company"], key=f"pc{V}")
        P["sign_company"] = p2.text_input("Sign-off company", P["sign_company"], key=f"psc{V}")
        p1, p2 = st.columns(2)
        P["signer_name"] = p1.text_input("Signer name", P["signer_name"], key=f"psn{V}")
        P["signer_title"] = p2.text_input("Signer title", P["signer_title"], key=f"pst{V}")
        p1, p2, p3 = st.columns(3)
        P["bank_name"] = p1.text_input("Bank", P["bank_name"], key=f"pb{V}")
        P["account_name"] = p2.text_input("Account name", P["account_name"], key=f"pan{V}")
        P["account_number"] = p3.text_input("Account number", P["account_number"], key=f"pnu{V}")
        P["vat_rate"] = st.text_input("Default VAT %", P["vat_rate"], key=f"pv{V}")
        u1, u2 = st.columns(2)
        lh = u1.file_uploader("Replace letterhead", type=["png", "jpg", "jpeg"], key=f"lh{V}")
        sg = u2.file_uploader("Replace signature", type=["png", "jpg", "jpeg"], key=f"sg{V}")
        if lh:
            P["letterhead"] = trim(lh.getvalue(), keep_width=True)
        if sg:
            P["signature"] = trim(sg.getvalue())
        if st.button("Save profile", type="primary"):
            store.save_profile(P)
            st.toast("Profile saved.")
        card.__exit__(None, None, None)

# ---------- preview ----------
res = compute(D)
from desk.model import profile_to_json
pdf, pages = render(json.dumps(profile_to_json(P)), json.dumps(D))
with right:
    rows_html = "".join(f'<div class="row"><span>{k}</span><span>{v}</span></div>' for k, v in res["total_rows"][:-1])
    st.markdown(f'<div class="total"><div class="lbl">Grand total</div><div class="big">{P["currency"]} {res["total"]:,.2f}</div>{rows_html}</div>',
                unsafe_allow_html=True)
    d1, d2 = st.columns(2)
    base = f"{KINDS[D['kind']].title().replace(' ', '-')}-{D['billing_name'] or 'draft'}".replace("/", "-")
    d1.download_button("Download PDF", pdf, file_name=base + ".pdf", mime="application/pdf", type="primary", use_container_width=True)
    d2.download_button("Download Word", build_docx(P, D), file_name=base + ".docx", use_container_width=True,
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    view = st.container(height=640, border=False)
    with view:
        st.markdown('<div class="paper-wrap">', unsafe_allow_html=True)
        for img in pages:
            st.image(img, use_container_width=True)
        card.__exit__(None, None, None)
