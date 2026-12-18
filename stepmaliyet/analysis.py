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
    qty_by_route: dict = field(default_factory=dict)   # rota adı -> [(adet, birim maliyet, birim fiyat)]

    def qty_table_for(self, route_name: str | None) -> list[tuple[int, float, float]]:
        """Seçili rotanın adet tablosu (rota bilinmiyorsa en ucuz rotanınki)."""
        return self.qty_by_route.get(route_name) or self.qty_table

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
    bodies: list = field(default_factory=list)     # montajdan seçilen katıların sırası
    routes: dict[str, list[process.Route]] = field(default_factory=dict)  # malzeme -> rotalar
    drawing: object = None          # drawing.Drawing (teknik resim / PMI toleransları)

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

    def refresh_stock(self, settings: Settings) -> bool:
        """Prizmatik ham parçayı güncel ayarlarla (plaka seçimi, işleme payı) yeniden hesaplar.

        Değiştiyse rota ve 3B ham parça önbelleği temizlenir; True döner.
        """
        R = self.rec
        if R.part_class != "prizmatik":
            return False
        import math
        e, a = R.extents, settings.params.mill_allowance
        sx = math.ceil((e[0] + 2 * a) / 5) * 5
        sy = math.ceil((e[1] + 2 * a) / 5) * 5
        sz, cut, factor = recognition.choose_plate(e[2] + 2 * a, settings.prices.plates, settings.params)
        old = R.stock
        if (sx, sy, sz) == tuple(old.dims) and cut == old.cut_plate and abs(factor - old.price_factor) < 1e-9:
            return False
        R.stock = recognition.Stock("blok", (sx, sy, sz), sx * sy * sz, note=old.note, price_factor=factor,
                                    cut_plate=cut)
        self.routes.clear()
        self.__dict__.pop("_stage_shapes", None)
        return True

    def evaluate(self, settings: Settings, material_code: str, qty: int,
                 extras: list[str] | None = None, mode: str | None = None) -> Evaluation:
        mode = mode or settings.mode
        self.refresh_stock(settings)
        mat = settings.prices.materials[material_code]
        cal = calibration.fit(settings.samples, settings.prices) if mode == MODE_OPTIMIZED else None
        factors = cal.factors if cal else {}
        routes = [r for r in self.routes_for(settings, material_code)
                  if all(m in settings.prices.machines for m in r.machines)]
        if not routes:
            raise ValueError("Fiyat listesinde bu parçaya uygun tezgah yok")

        from .drawing import plan
        qp = plan(self.drawing) if self.drawing is not None and self.drawing.tols else None

        def run(q):
            return sorted((cost_route(r, stock_volume=self.rec.stock.volume, part_volume=self.geom.volume,
                                      part_area=self.geom.area, material=mat, prices=settings.prices,
                                      params=settings.params, qty=q, calib=factors, mode=mode,
                                      corners_sharp=self.sharp_count(), extras_selected=extras,
                                      stock_factor=self.rec.stock.price_factor, quality=qp)
                           for r in routes), key=lambda c: c.unit_cost)

        results = run(qty)
        table = []
        by_route: dict[str, list] = {}
        for q in sorted(set(settings.params.quantities + [qty])):
            rs = run(q)
            table.append((q, rs[0].unit_cost, rs[0].unit_price))
            for r in rs:
                by_route.setdefault(r.route.name, []).append((q, r.unit_cost, r.unit_price))
        return Evaluation(results, table, mode, cal, by_route)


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


def analyse_shape(path: str, shape, settings: Settings, bodies: list[int] | None = None,
                  body_count: int = 1) -> PartAnalysis:
    """Kullanıcının seçtiği katı(lar)dan oluşan şekli analiz eder."""
    G = geometry.analyse(shape)
    R = recognition.recognise(G, settings.prices, settings.params)
    bodies = list(bodies or [0])
    return PartAnalysis(path=str(path), geom=G, rec=R, body_index=bodies[0], body_count=body_count, bodies=bodies)
