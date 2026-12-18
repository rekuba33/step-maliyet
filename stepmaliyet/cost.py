"""Maliyet hesabı: hammadde + tezgah süreleri + hazırlık + ek giderler."""
from __future__ import annotations

from dataclasses import dataclass, field

import math

from .process import Route, ld_factor

SETUP_EXTRA = 0.5            # 2. ve sonraki bağlamaların hazırlık payı (ilkine göre)
SPECIAL_CLAMP_FACTOR = 2.0   # açılı özellik için özel bağlama süresi çarpanı


@dataclass
class MachineLine:
    machine: str
    name: str
    run_min: float          # dk/parça (kesme + takım değişimi + bağlama), katsayılar dahil
    setup_min: float        # dk/iş (hazırlık)
    rate: float             # TL/saat
    run_cost: float         # TL/parça
    setup_cost: float       # TL/iş
    factor: float           # uygulanan toplam süre çarpanı


@dataclass
class CostResult:
    route: Route
    qty: int
    material_kg: float
    material_cost: float            # TL/parça
    machines: list[MachineLine]
    extras: list[tuple[str, float]] # (ad, TL/parça)
    unit_cost: float                # TL/parça (kâr hariç)
    unit_price: float               # TL/parça (kâr dahil)
    mode: str
    breakdown: dict = field(default_factory=dict)

    @property
    def machining_cost(self) -> float:
        return sum(m.run_cost for m in self.machines)

    @property
    def setup_cost_per_unit(self) -> float:
        return sum(m.setup_cost for m in self.machines) / max(self.qty, 1)

    @property
    def total_minutes(self) -> float:
        return sum(m.run_min for m in self.machines)


def material_cost(stock_volume_mm3: float, material, prices, factor: float = 1.0) -> tuple[float, float]:
    kg = stock_volume_mm3 / 1000.0 * material.density / 1000.0
    tl = kg * (1 + prices.scrap) * prices.material_tl_per_kg(material.code) * factor
    return kg, tl


def tool_cost(route: Route, material, prices, params) -> float:
    """Parça başı takım aşınması + kırılma payı (TL).

    Aşınma: kesme süresi / takım ömrü × takım fiyatı. Uzun takımda (L/D > 3) ömür kısalır.
    Kırılma: olasılık kesme süresi, (L/D / 3)³ ve küçük çapla artar; beklenen değer × takım fiyatı.
    Adet arttıkça toplam takım gideri adetle doğru orantılı artar (yüksek adette daha çok kırık takım).
    """
    mach = max(0.1, getattr(material, "machinability", 1.0) or 1.0)
    total = 0.0
    for op in route.ops:
        for d, ld, share in getattr(op, "wear", None) or []:
            t = op.minutes * share
            if t <= 0:
                continue
            price = prices.to_tl(params.tool_base_usd + params.tool_usd_per_mm * min(d, 25.0), "USD")
            life = params.tool_life_min * ld_factor(ld) * math.sqrt(mach)
            p_break = 0.0
            if ld > 3:
                p_break = params.break_rate * t * (ld / 3) ** 3 * (6.0 / max(d, 1.0) if d < 6 else 1.0) / mach
            total += t / max(life, 1.0) * price + min(0.5, p_break) * price
    return total


def setup_count(qty: int, params) -> int:
    b = int(getattr(params, "batch_size", 0) or 0)
    return max(1, math.ceil(qty / b)) if b > 0 else 1


def cost_route(route: Route, *, stock_volume: float, part_volume: float, part_area: float, material, prices,
               params, qty: int, calib: dict[str, float] | None = None, mode: str = "manuel",
               corners_sharp: int = 0, extras_selected: list[str] | None = None,
               stock_factor: float = 1.0, quality=None) -> CostResult:
    qty = max(1, int(qty))
    kg, mat = material_cost(stock_volume, material, prices, stock_factor)
    lines = []
    run = route.run_minutes()
    for mcode in route.machines:
        mc = prices.machines.get(mcode)
        if mc is None:
            raise KeyError(f"Fiyat listesinde '{mcode}' tezgahı yok")
        setups = route.setups.get(mcode, 1)
        clamp = setups * mc.clamp_min
        if route.special_clamps and mcode in ("DIK", "FREZE"):
            clamp += route.special_clamps * mc.clamp_min * (SPECIAL_CLAMP_FACTOR - 1)
        k = mc.factor * ((calib or {}).get(mcode, 1.0) if mode == "optimize" else 1.0)
        ks = (calib or {}).get("_SETUP", 1.0) if mode == "optimize" else 1.0
        run_min = (run.get(mcode, 0.0) + clamp) * k
        # ilk bağlama tam hazırlık (program, ilk parça ölçümü); sonraki bağlamalar yarım (takımlar hazır)
        setup_min = (1 + SETUP_EXTRA * (setups - 1)) * mc.setup_min * ks * setup_count(qty, params)
        rate = prices.machine_tl_per_hour(mcode)
        lines.append(MachineLine(mcode, mc.name, run_min, setup_min, rate, run_min / 60 * rate,
                                 setup_min / 60 * rate, k))
    extras: list[tuple[str, float]] = []
    if "CAPAK" in prices.extras:
        e = prices.extras["CAPAK"]
        extras.append((e.name, prices.to_tl(e.amount, e.unit)))
    if corners_sharp and "KESKIN_KOSE" in prices.extras:
        e = prices.extras["KESKIN_KOSE"]
        extras.append((f"{e.name} × {corners_sharp}", corners_sharp * prices.to_tl(e.amount, e.unit)))
    tc = tool_cost(route, material, prices, params)
    if tc > 0:
        extras.append(("Takım Aşınması ve Kırılma Payı", tc))
    if quality is not None and not quality.empty:      # teknik resim: ölçüm ve hassas işleme
        from .drawing import quality_cost
        main = max(lines, key=lambda l: l.run_min) if lines else None
        extras += quality_cost(quality, qty, params, prices, main.rate if main else 0.0)
    part_kg = part_volume / 1e6 * material.density
    for code in extras_selected or []:
        e = prices.extras.get(code)
        if not e or code in ("CAPAK", "KESKIN_KOSE"):
            continue
        u = e.unit.upper()
        base = prices.to_tl(e.amount, e.unit)
        if u.endswith("/KG"):
            extras.append((f"{e.name} ({part_kg:.2f} kg)", base * part_kg))
        elif u.endswith("/DM2"):
            dm2 = part_area / 1e4
            extras.append((f"{e.name} ({dm2:.2f} dm²)", base * dm2))
        else:
            extras.append((e.name, base))
    unit = mat + sum(l.run_cost for l in lines) + sum(l.setup_cost for l in lines) / qty + sum(x for _, x in extras)
    return CostResult(route=route, qty=qty, material_kg=kg, material_cost=mat, machines=lines, extras=extras,
                      unit_cost=unit, unit_price=unit * (1 + prices.profit), mode=mode)
