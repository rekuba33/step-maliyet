"""Uçtan uca analiz: STEP -> geometri -> tanıma -> rotalar -> maliyet."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import calibration, geometry, process, recognition
from .cost import CostResult, cost_route
from .settings import MODE_OPTIMIZED, Settings


@dataclass
class Evaluation:
    results: list[CostResult]          # ucuzdan pahalıya
    qty_table: list[tuple[int, float, float]]   # (adet, birim maliyet, birim fiyat) en ucuz rota
    mode: str
    calib: calibration.CalibResult | None = None

    @property
    def best(self) -> CostResult:
        return self.results[0]

    @property
    def average(self) -> float:
        return sum(r.unit_cost for r in self.results) / len(self.results)

    @property
    def low_high(self) -> tuple[float, float]:
        v = [r.unit_cost for r in self.results]
        return min(v), max(v)


@dataclass
class PartAnalysis:
    path: str
    geom: geometry.Geometry
    rec: recognition.Recognition
    body_index: int = 0
    body_count: int = 1
    routes: dict[str, list[process.Route]] = field(default_factory=dict)  # malzeme -> rotalar

    @property
    def name(self) -> str:
        return Path(self.path).stem

    def sharp_count(self) -> int:
        return sum(1 for c in self.rec.corners if c.keep_sharp)

    def routes_for(self, settings: Settings, material_code: str) -> list[process.Route]:
        mat = settings.prices.materials[material_code]
        key = f"{material_code}:{mat.machinability}:{settings.params.rapid_ratio}"
        if key not in self.routes:
            self.routes[key] = process.plan_routes(self.geom, self.rec, mat.machinability, settings.params)
        return self.routes[key]

    def evaluate(self, settings: Settings, material_code: str, qty: int,
                 extras: list[str] | None = None, mode: str | None = None) -> Evaluation:
        mode = mode or settings.mode
        mat = settings.prices.materials[material_code]
        cal = calibration.fit(settings.samples, settings.prices) if mode == MODE_OPTIMIZED else None
        factors = cal.factors if cal else {}
        routes = [r for r in self.routes_for(settings, material_code)
                  if all(m in settings.prices.machines for m in r.machines)]
        if not routes:
            raise ValueError("Fiyat listesinde bu parçaya uygun tezgah yok")

        def run(q):
            return sorted((cost_route(r, stock_volume=self.rec.stock.volume, part_volume=self.geom.volume,
                                      part_area=self.geom.area, material=mat, prices=settings.prices,
                                      params=settings.params, qty=q, calib=factors, mode=mode,
                                      corners_sharp=self.sharp_count(), extras_selected=extras)
                           for r in routes), key=lambda c: c.unit_cost)

        results = run(qty)
        table = []
        for q in sorted(set(settings.params.quantities + [qty])):
            b = run(q)[0]
            table.append((q, b.unit_cost, b.unit_price))
        return Evaluation(results, table, mode, cal)


def load_part(path: str, body: int | None = None) -> list[PartAnalysis] | PartAnalysis:
    """STEP dosyasını okur. Birden çok gövde varsa en büyük hacimli gövdeyi
    seçer (body verilirse o gövdeyi)."""
    from .settings import load as load_settings  # noqa: F401  (yalnız tip için)
    shape = geometry.read_step(path)
    solids = geometry.solids_of(shape) or [shape]
    vols = [geometry.volume(s) for s in solids]
    if body is None:
        body = max(range(len(solids)), key=lambda i: vols[i])
    return body, solids, vols


def analyse_file(path: str, settings: Settings, body: int | None = None) -> PartAnalysis:
    body, solids, _ = load_part(path, body)
    G = geometry.analyse(solids[body])
    R = recognition.recognise(G, settings.prices, settings.params)
    return PartAnalysis(path=str(path), geom=G, rec=R, body_index=body, body_count=len(solids))
