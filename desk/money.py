import re
from decimal import ROUND_HALF_UP, Decimal


def to_dec(x):
    if x is None:
        return Decimal(0)
    if isinstance(x, Decimal):
        return x
    m = re.search(r"-?\d+(?:\.\d+)?", str(x).replace(",", ""))
    return Decimal(m.group()) if m else Decimal(0)


def q2(d):
    return Decimal(d).quantize(Decimal("0.01"), ROUND_HALF_UP)


def fmt(d, decimals=None):
    d = Decimal(d)
    if decimals is None:
        decimals = 0 if d == d.to_integral_value() else 2
    step = Decimal(1) if decimals == 0 else Decimal("0.01")
    return f"{d.quantize(step, ROUND_HALF_UP):,.{decimals}f}"


def pct(x):
    return f"{Decimal(x).normalize():f}"
