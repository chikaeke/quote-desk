import io

from PIL import Image, ImageChops


def trim(data, pad=6, keep_width=False):
    """Crop blank margins; for a full-page letterhead scan this keeps just the printed header."""
    im = Image.open(io.BytesIO(data)).convert("RGB")
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > 24 else 0)
    box = diff.getbbox()
    if not box:
        return data
    l, t, r, b = box
    if keep_width:
        l, r = 0, im.width
    box = (max(l - pad, 0), max(t - pad, 0), min(r + pad, im.width), min(b + pad, im.height))
    out = io.BytesIO()
    im.crop(box).save(out, "PNG")
    return out.getvalue()
