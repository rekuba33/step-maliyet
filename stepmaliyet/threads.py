"""Metrik ISO diş tablosu (kaba ve yaygın ince hatveler)."""
from __future__ import annotations

# (ad, nominal çap mm, hatve mm)
COARSE = [
    ("M1.6", 1.6, 0.35), ("M2", 2.0, 0.4), ("M2.5", 2.5, 0.45), ("M3", 3.0, 0.5), ("M3.5", 3.5, 0.6),
    ("M4", 4.0, 0.7), ("M5", 5.0, 0.8), ("M6", 6.0, 1.0), ("M8", 8.0, 1.25), ("M10", 10.0, 1.5),
    ("M12", 12.0, 1.75), ("M14", 14.0, 2.0), ("M16", 16.0, 2.0), ("M18", 18.0, 2.5), ("M20", 20.0, 2.5),
    ("M22", 22.0, 2.5), ("M24", 24.0, 3.0), ("M27", 27.0, 3.0), ("M30", 30.0, 3.5), ("M33", 33.0, 3.5),
    ("M36", 36.0, 4.0),
]
FINE = [
    ("M8", 8.0, 1.0), ("M10", 10.0, 1.25), ("M10", 10.0, 1.0), ("M12", 12.0, 1.5), ("M12", 12.0, 1.25),
    ("M14", 14.0, 1.5), ("M16", 16.0, 1.5), ("M18", 18.0, 1.5), ("M20", 20.0, 1.5), ("M22", 22.0, 1.5),
    ("M24", 24.0, 2.0), ("M30", 30.0, 2.0),
]
ALL = COARSE + FINE


def nominal(name: str) -> float:
    return float(name.lstrip("Mm"))


def coarse_pitch(name: str) -> float | None:
    for n, _, p in COARSE:
        if n == name:
            return p
    return None


def label(name: str, pitch: float) -> str:
    coarse = coarse_pitch(name)
    return f"{name}" if coarse is not None and abs(coarse - pitch) < 1e-6 else f"{name}×{pitch:g}"


def from_hole_diameter(d: float, tol: float = 0.06):
    """Kılavuz matkap çapından (d - P) diş tahmini; kaba hatve öncelikli."""
    for name, nom, p in COARSE:
        if abs((nom - p) - d) <= tol:
            return name, p
    return None


def guess(d: float):
    """Delik çapından diş tahmini: önce kılavuz matkabı, sonra diş üst çapı (nominal) olarak."""
    t = from_hole_diameter(d)
    if t:
        return t
    for name, nom, p in COARSE:
        if abs(nom - d) <= 0.1:
            return name, p
    best = min(COARSE, key=lambda c: abs((c[1] - c[2]) - d))
    return best[0], best[2]
