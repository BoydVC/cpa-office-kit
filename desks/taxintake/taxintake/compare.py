"""How a read value is compared with the truth (the scorer and the tests use the same rules)."""
import re

from .textnorm import name_key, norm_dashes


def norm(field, kind, v):
    v = "" if v is None else str(v).strip()
    if kind == "money":
        if v == "":
            return "0.00"
        try:
            return f"{float(v.replace(',', '').replace('$', '')):.2f}"
        except ValueError:
            return v
    if kind == "tin":
        v = norm_dashes(v).upper().replace("*", "X")
        return re.sub(r"\s", "", v)
    if kind == "name":
        return name_key(v).replace(" ", "")
    return v.upper().replace(" ", "")


def same(field, kind, got, truth):
    return norm(field, kind, got) == norm(field, kind, truth)
