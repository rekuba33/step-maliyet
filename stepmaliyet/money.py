"""Para birimi gösterimi. Hesaplar her zaman TL ile yapılır; gösterimde seçili birime çevrilir."""
from __future__ import annotations

SYMBOLS = {"TL": "TL", "EUR": "€", "USD": "$"}
_state = {"code": "TL", "rate": 1.0}


def set_currency(code: str, prices=None):
    code = code if code in SYMBOLS else "TL"
    rate = 1.0
    if prices is not None and code == "USD":
        rate = prices.usd or 1.0
    elif prices is not None and code == "EUR":
        rate = prices.eur or 1.0
    _state.update(code=code, rate=rate)


def code() -> str:
    return _state["code"]


def symbol() -> str:
    return SYMBOLS[_state["code"]]


def convert(x_tl: float) -> float:
    return x_tl / _state["rate"]


def fmt(x_tl: float) -> str:
    s = f"{convert(x_tl):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} {symbol()}"
