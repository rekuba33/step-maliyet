"""Türkçe başlık biçimi: her kelime büyük harfle başlar (bağlaçlar hariç)."""
from __future__ import annotations

import re

SMALL = {"ve", "ile", "veya", "ya", "da", "de", "ki", "mi", "için", "x", "×", "÷"}


def _cap(w: str) -> str:
    if not w or not w[0].isalpha():
        return w
    if w.isupper() and len(w) > 1:          # CNC, C-Y, TXT gibi kısaltmalar
        return w
    first = "İ" if w[0] == "i" else "I" if w[0] == "ı" else w[0].upper()
    return first + w[1:]


def title(s: str) -> str:
    out = []
    for i, tok in enumerate(re.split(r"(\s+|[()/+:,-])", s)):
        if not tok or tok.isspace() or len(tok) == 1 and not tok.isalpha():
            out.append(tok)
            continue
        low = tok.lower()
        out.append(tok if (low in SMALL and i > 0) else _cap(tok))
    return "".join(out)
