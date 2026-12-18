"""Bilinen maliyetli parçalardan tezgah süre katsayılarını öğrenme (optimize modu).

Her örnek için program kendi tahminini (ham tezgah dakikaları) saklar. Fiyatlar
değişse bile katsayılar güncel fiyatlarla yeniden hesaplanır.

Model:  bilinen_birim = hammadde + ek_giderler + k_h · hazırlık/adet + Σ_m k_m · işleme_m
  - 1-2 örnek: tüm tezgahlar için tek katsayı (k)
  - 3+ örnek: tezgah başına katsayı, örnek sayısı arttıkça ortak katsayıdan
    serbestçe ayrılabilir (ridge düzenlileştirme 1/n ile azalır)
  - Örneklerde en az iki farklı adet varsa hazırlık katsayısı k_h de öğrenilir: adet eğrisinin
    eğimi (az adette birim fiyatın ne kadar yüksek olduğu) gerçek tekliflere uyar.
    Örn. A: 100 adet toplam 8000 $, B: 2 adet toplam 2000 $.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

K_MIN, K_MAX = 0.2, 5.0


@dataclass
class CalibResult:
    factors: dict[str, float]          # tezgah katsayıları; "_SETUP": hazırlık katsayısı
    n: int
    global_k: float
    err_before: float | None   # ortalama mutlak yüzde hata (k=1)
    err_after: float | None
    per_sample: list[dict]


def sample_from_cost(name: str, file: str, material: str, qty: int, known_unit: float, cost_result,
                     stock_volume: float, part_volume: float, part_area: float, corners_sharp: int,
                     extras_selected: list[str]) -> dict:
    """Bir analiz sonucundan kalibrasyon örneği üretir (katsayısız ham dakikalar)."""
    raw_run, raw_setup = {}, {}
    for ml in cost_result.machines:
        raw_run[ml.machine] = ml.run_min / ml.factor if ml.factor else ml.run_min
        raw_setup[ml.machine] = ml.setup_min
    tool_tl = sum(v for k, v in cost_result.extras if k.startswith("Takım Aşınması"))
    return {"tool_tl": tool_tl, "name": name, "file": file, "material": material, "qty": int(qty), "known_unit": float(known_unit),
            "route": cost_result.route.name, "raw_run_min": raw_run, "setup_min": raw_setup,
            "stock_volume": stock_volume, "part_volume": part_volume, "part_area": part_area,
            "corners_sharp": corners_sharp, "extras": list(extras_selected)}


def _sample_terms(s: dict, prices):
    """(sabit kısım TL, hazırlık TL/parça, {tezgah: TL @ k=1}) döndürür; güncel fiyatlarla."""
    from .cost import material_cost
    mat = prices.materials.get(s["material"])
    if mat is None:
        return None
    _, mcost = material_cost(s["stock_volume"], mat, prices)
    fixed = mcost + float(s.get("tool_tl", 0.0))
    setup = 0.0
    x = {}
    for m, minutes in s["raw_run_min"].items():
        mc = prices.machines.get(m)
        if mc is None:
            return None
        rate = prices.machine_tl_per_hour(m)
        x[m] = minutes * mc.factor / 60 * rate
        setup += s["setup_min"].get(m, 0.0) / 60 * rate / max(1, s["qty"])
    if "CAPAK" in prices.extras:
        e = prices.extras["CAPAK"]
        fixed += prices.to_tl(e.amount, e.unit)
    if s.get("corners_sharp") and "KESKIN_KOSE" in prices.extras:
        e = prices.extras["KESKIN_KOSE"]
        fixed += s["corners_sharp"] * prices.to_tl(e.amount, e.unit)
    for code in s.get("extras", []):
        e = prices.extras.get(code)
        if not e or code in ("CAPAK", "KESKIN_KOSE"):
            continue
        base = prices.to_tl(e.amount, e.unit)
        u = e.unit.upper()
        if u.endswith("/KG"):
            fixed += base * s["part_volume"] / 1e6 * mat.density
        elif u.endswith("/DM2"):
            fixed += base * s["part_area"] / 1e4
        else:
            fixed += base
    return fixed, setup, x


def fit(samples: list[dict], prices) -> CalibResult:
    rows = []
    for s in samples:
        t = _sample_terms(s, prices)
        if t is not None:
            rows.append((s, t[0], t[1], t[2]))
    n = len(rows)
    if n == 0:
        return CalibResult({}, 0, 1.0, None, None, [])
    machines = sorted({m for *_, x in rows for m in x})
    X = np.array([[x.get(m, 0.0) for m in machines] for *_, x in rows])
    S = np.array([st for _, _, st, _ in rows])
    y0 = np.array([s["known_unit"] - fixed for s, fixed, _, _ in rows])
    tot = X.sum(axis=1)
    ks = 1.0
    if n >= 2 and len({int(s["qty"]) for s, *_ in rows}) >= 2:
        # hazırlık ve işleme katsayısını birlikte çöz (zayıf düzenlileştirme: 1'e doğru)
        A = np.column_stack([S, tot])
        lam = 0.05 * np.maximum((A ** 2).mean(axis=0), 1e-9)
        try:
            sol = np.linalg.solve(A.T @ A + np.diag(lam), A.T @ y0 + lam * 1.0)
            ks = float(np.clip(sol[0], K_MIN, K_MAX))
        except np.linalg.LinAlgError:
            ks = 1.0
    y = y0 - ks * S
    kg = float(np.clip(np.dot(tot, y) / max(np.dot(tot, tot), 1e-9), K_MIN, K_MAX))
    k = np.full(len(machines), kg)
    if n >= 3 and len(machines) > 1:
        lam = (3.0 / n) * np.maximum((X ** 2).mean(axis=0), 1e-9)
        A = X.T @ X + np.diag(lam)
        b = X.T @ y + lam * kg
        try:
            k = np.clip(np.linalg.solve(A, b), K_MIN, K_MAX)
        except np.linalg.LinAlgError:
            pass
    factors = {m: float(v) for m, v in zip(machines, k)}
    if ks != 1.0:
        factors["_SETUP"] = ks
    per, eb, ea = [], [], []
    for (s, fixed, st, x), xr in zip(rows, X):
        before = fixed + st + xr.sum()
        after = fixed + ks * st + float(np.dot(xr, k))
        known = s["known_unit"]
        if known > 0:
            eb.append(abs(before - known) / known)
            ea.append(abs(after - known) / known)
        per.append({"name": s["name"], "known": known, "before": before, "after": after})
    return CalibResult(factors, n, kg, float(np.mean(eb)) if eb else None, float(np.mean(ea)) if ea else None, per)
