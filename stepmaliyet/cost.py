"""Maliyet hesabı: hammadde + tezgah süreleri + hazırlık + ek giderler."""
from __future__ import annotations

from dataclasses import dataclass, field

from .process import Route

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


def cost_route(route: Route, *, stock_volume: float, part_volume: float, part_area: float, material, prices,
               params, qty: int, calib: dict[str, float] | None = None, mode: str = "manuel",
               corners_sharp: int = 0, extras_selected: list[str] | None = None,
               stock_factor: float = 1.0) -> CostResult:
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
        run_min = (run.get(mcode, 0.0) + clamp) * k
        setup_min = setups * mc.setup_min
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
