import io

from PIL import Image, ImageDraw, ImageFont

from .model import new_profile
from .pdfgen import FONT_DIR


def _font(size, bold=True):
    return ImageFont.truetype(f"{FONT_DIR}/Carlito-{'Bold' if bold else 'Regular'}.ttf", size)


def demo_profile():
    w, h = 1600, 230
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 30, h], fill=(51, 64, 255))
    d.text((70, 30), "BRIGHTWAVE TRADING CO.", font=_font(92), fill=(51, 64, 255))
    d.text((72, 140), "General supplies, equipment and services  |  12 Marina Road, Lagos", font=_font(38, False), fill=(60, 60, 80))
    d.line([0, h - 8, w, h - 8], fill=(255, 91, 74), width=6)
    lh = io.BytesIO()
    im.save(lh, "PNG")
    sig = Image.new("RGB", (420, 140), "white")
    sd = ImageDraw.Draw(sig)
    pts = [(10, 100), (60, 30), (90, 110), (140, 20), (190, 100), (250, 50), (300, 90), (410, 60)]
    sd.line(pts, fill=(20, 30, 120), width=4, joint="curve")
    sb = io.BytesIO()
    sig.save(sb, "PNG")
    p = new_profile()
    p.update(company="Brightwave Trading Co.", letterhead=lh.getvalue(), signature=sb.getvalue(),
             signer_name="A. Sample", signer_title="Managing Director", sign_company="Brightwave Trading Co.",
             bank_name="Sample Bank", account_name="BRIGHTWAVE TRADING CO.", account_number="0123456789",
             nb="We provide after sales support on all our products")
    return p
