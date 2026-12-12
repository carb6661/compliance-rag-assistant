"""Small explicit fixed-duration grammar, not dates, inequalities or semantic extraction."""
from fractions import Fraction
import re

# No Unicode digit folding, exponents, signs, ranges, calendar/business units or whitespace.
GRAMMAR = re.compile(r"([0-9]{1,9}(?:\.[0-9]{1,6})?)(秒|分钟|小时|天|周)", re.ASCII)
SECONDS = {"秒": 1, "分钟": 60, "小时": 3600, "天": 86400, "周": 604800}


def fixed_seconds(value):
    if not isinstance(value, str) or len(value) > 20:
        raise ValueError("value is not a supported fixed duration")
    match = GRAMMAR.fullmatch(value)
    if match is None:
        raise ValueError("value is not a supported fixed duration")
    whole, _, fraction = match[1].partition(".")
    return Fraction(int(whole+fraction) * SECONDS[match[2]], 10**len(fraction))


def normalized(value):
    # Decimal strings avoid loss in JSON clients whose numbers are IEEE-754 doubles.
    return {"schema": "fixed-duration-v1", "unit": "second",
            "numerator": str(value.numerator), "denominator": str(value.denominator)}
