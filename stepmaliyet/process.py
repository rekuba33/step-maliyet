"""İşlem planı ve süre tahmini.

Tüm temel değerler işlenebilirlik 1,0 (otomat çeliği) içindir ve malzemenin
işlenebilirlik katsayısıyla ölçeklenir. G-kod üretilmez; süreler talaş hacmi,
işlenen alan ve delik ölçülerinden hesaplanır.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .text import title

from .geometry import Geometry
from .recognition import Recognition, parallel

# Tezgah tipi başına kesme kabiliyeti (işlenebilirlik = 1,0)
#  rough_q  : kaba talaş kaldırma (cm3/dk)
#  finish_a : ince işleme yüzey hızı (cm2/dk)
#  face_a   : alın frezeleme / alın tornalama (cm2/dk)
#  free_a   : 3B serbest yüzey bitirme (cm2/dk)
#  drill_vc : matkap kesme hızı (m/dk), max_rpm, tool_s: takım değişimi (sn)
CAPS = {
    "TORNA":    dict(turn_q=110, turn_a=140, face_a=200, drill_vc=60, max_rpm=4000, tool_s=4),
    "CYTORNA":  dict(turn_q=110, turn_a=140, face_a=200, drill_vc=60, max_rpm=4000, tool_s=4,
                     rough_q=22, finish_a=30, live_vc=45, live_rpm=4000),
    "DIK":      dict(rough_q=65, finish_a=55, face_a=260, free_a=12, drill_vc=75, max_rpm=10000, tool_s=6),
    "FREZE":    dict(rough_q=28, finish_a=28, face_a=120, free_a=6, drill_vc=35, max_rpm=3000, tool_s=60),
    "BESEKSEN": dict(rough_q=75, finish_a=65, face_a=280, free_a=26, drill_vc=80, max_rpm=12000, tool_s=6),
}
MACHINE_NAMES = {"TORNA": "CNC Torna", "CYTORNA": "C-Y Eksen Torna", "DIK": "Dik İşleme",
                 "FREZE": "Freze", "BESEKSEN": "5 Eksen İşleme Merkezi"}


@dataclass
class Operation:
    machine: str
    setup_no: int
    name: str
    detail: str
    minutes: float           # kesme süresi (dk/parça), boşta hareket dahil
    holes: list = field(default_factory=list)   # ilgili delik numaraları
    tool: str = ""                               # kullanılan takım(lar)
    wear: list = field(default_factory=list)     # [(takım çapı mm, L/D, kesme payı 0-1)] aşınma/kırılma için

    def __post_init__(self):
        self.name = title(self.name)
        self.tool = title(self.tool)


def ld_factor(ld: float) -> float:
    """Uzun (ince) takımda kesme değerleri düşer: L/D <= 3 tam değer, üstünde (3/L/D)^1,5.
    Örn. L/D 4 → %65, 5 → %46, 6 → %35, 8 → %23 (sehim L³ ile artar; üretici tablolarına yakın)."""
    return 1.0 if ld <= 3 else (3.0 / ld) ** 1.5


ADAPTIVE = ("DIK", "BESEKSEN")      # CAM ile adaptif boşaltma yapılan CNC tezgahlar


def _rest_minutes(d: float, r_from: float, L: float, mach: float) -> float:
    """Köşede kalan malzemeyi d çaplı takımla, r_from yarıçaplı kavisten L derinliğe kadar alma süresi."""
    f = ld_factor(L / max(d, 0.5))
    ap = max(0.15, 0.5 * d * f)                       # her paso dalma derinliği
    passes = math.ceil(L / ap)
    path = max(1.0, (r_from - d / 2)) * math.pi + 4  # köşe kavisi + giriş/çıkış
    feed = max(60.0, 250 * d * math.sqrt(mach) * f)  # mm/dk
    return passes * path / feed + 0.05


@dataclass
class Route:
    name: str
    machines: list[str]
    setups: dict[str, int]                 # tezgah -> bağlama sayısı
    ops: list[Operation] = field(default_factory=list)
    tool_changes: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    special_clamps: int = 0               # açılı özellik için özel bağlama

    def __post_init__(self):
        self.name = title(self.name)

    def tool_list(self) -> list[str]:
        """Rotada kullanılan takımlar (tekrarsız, ilk geçiş sırasıyla)."""
        out = []
        for o in self.ops:
            for t in o.tool.split(" + "):
                if t and t not in out:
                    out.append(t)
        return out

    def run_minutes(self) -> dict[str, float]:
        """Tezgah başına kesme + takım değişimi süresi (dk/parça), bağlama hariç."""
        out = {m: 0.0 for m in self.machines}
        for op in self.ops:
            out[op.machine] = out.get(op.machine, 0.0) + op.minutes
        for m, n in self.tool_changes.items():
            out[m] = out.get(m, 0.0) + n * CAPS[m]["tool_s"] / 60.0
        return out


# ---------------------------------------------------------------------------
STD_MILLS = [25, 20, 16, 12, 10, 8, 6, 5, 4, 3, 2, 1]
_SUF = {1: "lik", 2: "lik", 3: "lük", 4: "lük", 5: "lik", 6: "lık", 7: "lik", 8: "lik", 9: "luk"}
_SUF10 = {10: "luk", 20: "lik", 30: "luk", 40: "lık", 50: "lik", 60: "lık", 70: "lik", 80: "lik", 90: "lık"}


def size_name(d: float) -> str:
    """10 -> 10'luk, 6 -> 6'lık, 3 -> 3'lük (atölye dili)."""
    n = int(round(d))
    if abs(d - n) > 1e-6:
        return f"Ø{d:g}".replace(".", ",")
    last = n % 10
    suf = _SUF[last] if last else _SUF10.get(n % 100 or 100, "lük") if n % 100 else "lük"
    return f"{n}'{suf}"


def mill_sizes(G, R, params) -> tuple[float, float]:
    """(kaba, ince) parmak freze çapı: kaba parça boyutuna, ince en küçük iç radyusa göre."""
    ext = sorted(float(v) for v in R.extents)
    rough_max = min(20.0, max(3.0, ext[1] / 4))
    rough = next(d for d in STD_MILLS if d <= rough_max)
    r_min = params.min_corner_radius if R.corners else 1e9
    if R.min_fillet:
        r_min = min(r_min, R.min_fillet)
    fin = next((d for d in STD_MILLS if d <= 2 * r_min), 1) if r_min < 1e8 else rough
    return float(rough), float(min(fin, rough))


def mill(d: float) -> str:
    return f"{size_name(d)} parmak freze"


def face_mill(R) -> str:
    return "63'lük tarama frezesi" if max(float(v) for v in R.extents) > 150 else "50'lik tarama frezesi"


# ---------------------------------------------------------------------------
def _drill_minutes(d: float, depth: float, vc: float, max_rpm: float, mach: float) -> float:
    n = min(max_rpm, 1000 * vc * mach / (math.pi * max(d, 0.5)))
    f = 0.015 * d + 0.03                      # mm/dev
    L = depth + 0.3 * d + 2.0
    t = L / (f * n)
    ld = depth / max(d, 0.1)
    # Fusion 360 Drill çevrimleri: L/D > 3 talaş kırma (G73), > 5 gagalama (G83), > 10 derin delik
    if ld > 10:
        t *= 2.2
    elif ld > 5:
        t *= 1.6
    elif ld > 3:
        t *= 1.25
    return t + 0.15                           # punta + pah


def adaptive_factor(depth: float, d: float) -> float:
    """Adaptif boşaltma (Fusion 360 2D/3D Adaptive Clearing) süre çarpanı, klasik cebe göre.

    Klasik cep: ae = %50 D, ap = %50 D. Adaptif: ae = optimum yük %15 D, ap = cep derinliği (en çok 2 D),
    talaş incelmesi ile ilerleme ×1,40 (fz / (2·√(ae/D·(1 − ae/D)))). Talaş hacmi oranı ≈ 0,84 · min(ap/D, 2).
    Sığ ceplerde fark yok (1,0); derin ceplerde en çok %40 kısalır.
    """
    if d <= 0 or depth <= 0:
        return 1.0
    ratio = 0.84 * min(depth / d, 2.0)
    return max(0.6, 1.0 / ratio) if ratio > 1.0 else 1.0


def _thread_mill_minutes(d_nom: float, pitch: float, thread_len: float, mach: float) -> float:
    """Diş frezeleme (Fusion 360 Thread): helisel yol, büyük dişlerde kılavuz yerine."""
    turns = thread_len / max(pitch, 0.25)
    path = math.pi * d_nom * turns
    vf = 450 * math.sqrt(mach)                # mm/dk
    return 2 * path / vf + 0.3                # kaba + finiş geçişi


def _tap_minutes(d_nom: float, pitch: float, thread_len: float, mach: float) -> float:
    n = min(1200, 1000 * 12 * math.sqrt(mach) / (math.pi * d_nom))
    L = thread_len + 2 * pitch
    return 2 * L / (pitch * n) + 0.1


def _nominal(thread: str) -> float:
    return float(thread.lstrip("Mm"))


def _hole_ops(holes, machine: str, setup_no: int, mach: float, rapid: float,
              rough_d: float = 10.0) -> tuple[list[Operation], set]:
    caps = CAPS[machine]
    vc = caps.get("live_vc", caps["drill_vc"])
    rpm = caps.get("live_rpm", caps["max_rpm"])
    ops, tools = [], set()
    # aynı çaplı delikleri tek satırda topla
    groups: dict[tuple, list] = {}
    for h in holes:
        key = (round(h.drill_d, 2), h.thread or "", h.pitch or 0, round(h.thread_len or 0, 1), round(h.depth, 1))
        groups.setdefault(key, []).append(h)
    for (d, thread, _p, _l, _dp), hs in sorted(groups.items()):
        t = 0.0
        for h in hs:
            if d > 25:
                # büyük delik: Ø20 matkap + helisel frezeleme
                t += _drill_minutes(20, h.depth, vc, rpm, mach)
                ring = math.pi * ((d / 2) ** 2 - 10 ** 2) * h.depth / 1000
                t += ring / max(caps.get("rough_q", 30) * mach, 1)
                tools |= {("matkap", 20), ("parmak", 0)}
            else:
                t += _drill_minutes(d, h.depth, vc, rpm, mach)
                tools.add(("matkap", d))
            if thread and _nominal(thread) >= 20:
                t += _thread_mill_minutes(_nominal(thread), h.pitch, h.thread_len or h.depth, mach)
                tools.add(("diş frezesi", thread))
            elif thread:
                t += _tap_minutes(_nominal(thread), h.pitch, h.thread_len or h.depth, mach)
                tools.add(("kılavuz", thread))
        t *= 1 + rapid
        tm = bool(thread) and _nominal(thread) >= 20
        name = f"{thread}×{hs[0].pitch:g} delme + {'diş frezeleme' if tm else 'kılavuz'}" if thread else ("Delik (frezeyle büyütme)" if d > 25 else "Delme")
        if d > 25:
            tool = f"Ø20 matkap + {mill(rough_d)}"
        else:
            tool = f"Ø{round(d, 1):g} matkap".replace(".", ",")
        dd = min(d, 20.0)
        dep = max(h.depth for h in hs)
        wear = [(dd, dep / max(dd, 0.5), 0.75 if thread else 1.0)]
        if thread:
            tool += f" + {thread} diş frezesi" if tm else f" + {thread} kılavuz"
            nom = _nominal(thread)
            wear.append((nom, (hs[0].thread_len or dep) / max(nom, 0.5), 0.25))
        ops.append(Operation(machine, setup_no, name, f"{len(hs)} × {hs[0].label()}", t,
                             holes=[h.id for h in hs], tool=tool, wear=wear))
        tools.add(("punta", 0))
    return ops, tools


# ---------------------------------------------------------------------------
def plan_routes(G: Geometry, R: Recognition, material_mach: float, params) -> list[Route]:
    if R.part_class == "donel":
        return _routes_rotational(G, R, material_mach, params)
    return _routes_prismatic(G, R, material_mach, params)


def _routes_rotational(G, R, m, params) -> list[Route]:
    rapid = params.rapid_ratio
    stock = R.stock
    dia, length = stock.dims
    coax = [h for h in R.holes if h.coaxial]
    offaxis = [h for h in R.holes if not h.coaxial]
    v_holes_ax = sum(h.volume for h in coax)
    v_holes_off = sum(h.volume for h in offaxis)
    v_turn = max(0.0, stock.volume - R.envelope_volume
                 - math.pi * (dia / 2) ** 2 * (params.chuck_allowance + params.saw_allowance))
    v_mill = max(0.0, R.envelope_volume - G.volume - v_holes_ax - v_holes_off)
    if v_mill < 0.005 * G.volume:
        v_mill = 0.0
    needs_mill = bool(offaxis) or v_mill > 0 or R.offaxis_area > 0.02 * G.area

    rough_d, fin_d = mill_sizes(G, R, params)

    def turning_ops(machine: str) -> tuple[list[Operation], int]:
        c = CAPS[machine]
        ops = []
        face_area = 2 * math.pi * (dia / 2) ** 2 / 100
        ops.append(Operation(machine, 1, "Alın tornalama", "her iki uç",
                             face_area / (c["face_a"] * math.sqrt(m)) * (1 + rapid) + 0.2, tool="Kaba torna kateri (CNMG)", wear=[(4, 1, 1.0)]))
        ops.append(Operation(machine, 1, "Kaba tornalama", f"{v_turn / 1000:.1f} cm³ talaş",
                             v_turn / 1000 / (c["turn_q"] * m) * (1 + rapid), tool="Kaba torna kateri (CNMG)", wear=[(4, 1, 1.0)]))
        ops.append(Operation(machine, 2, "İnce tornalama", f"{R.turn_area / 100:.1f} cm² yüzey",
                             R.turn_area / 100 / (c["turn_a"] * math.sqrt(m)) * (1 + rapid), tool="Finiş kateri (VNMG)", wear=[(4, 1, 1.0)]))
        hops, tools = _hole_ops(coax, machine, 1, m, rapid, rough_d)
        ops += [Operation(o.machine, o.setup_no, "Eksenel " + o.name, o.detail, o.minutes, o.holes, o.tool, o.wear)
                for o in hops]
        ops.append(Operation(machine, 2, "Kesme / ayırma", f"Ø{dia:.0f}", (dia / 2) / (0.08 * min(
            c["max_rpm"], 1000 * 120 * m / (math.pi * dia))) * 1.3, tool="Kesme bıçağı", wear=[(4, 1, 1.0)]))
        n_tools = 4 + len(tools)
        return ops, n_tools

    routes = []
    if not needs_mill:
        ops, nt = turning_ops("TORNA")
        routes.append(Route("CNC torna", ["TORNA"], {"TORNA": 2}, ops, {"TORNA": nt}))
        ops, nt = turning_ops("CYTORNA")
        routes.append(Route("C-Y torna (tek tezgah)", ["CYTORNA"], {"CYTORNA": 2}, ops, {"CYTORNA": nt}))
        return routes

    # 1) C-Y torna tek tezgahta
    ops, nt = turning_ops("CYTORNA")
    c = CAPS["CYTORNA"]
    hops, tools = _hole_ops(offaxis, "CYTORNA", 2, m, rapid, rough_d)
    ops += [Operation(o.machine, o.setup_no, "Canlı Takım: " + o.name, o.detail, o.minutes, o.holes, o.tool,
                      o.wear)
            for o in hops]
    if v_mill > 0:
        ops.append(Operation("CYTORNA", 2, "Canlı takım frezeleme", f"{v_mill / 1000:.1f} cm³ (düz yüzey/kanal)",
                             v_mill / 1000 / (c["rough_q"] * m) * (1 + rapid), tool=mill(rough_d),
                             wear=[(rough_d, 2, 1.0)]))
    if R.offaxis_area > 0:
        ops.append(Operation("CYTORNA", 2, "Canlı takım ince frezeleme", f"{R.offaxis_area / 100:.1f} cm²",
                             R.offaxis_area / 100 / (c["finish_a"] * math.sqrt(m)) * (1 + rapid), tool=mill(fin_d),
                             wear=[(fin_d, 2, 1.0)]))
    cy = Route("C-Y torna (tek tezgah)", ["CYTORNA"], {"CYTORNA": 2}, ops,
               {"CYTORNA": nt + len(tools) + (2 if v_mill > 0 else 0)})
    if R.angled_dirs:
        cy.notes.append("Açılı özellik var: C-Y tornada B ekseni veya aparat gerekebilir")
    routes.append(cy)

    # 2) Torna + dik işleme
    ops, nt = turning_ops("TORNA")
    d = CAPS["DIK"]
    mill_setups = 1 + len(R.angled_dirs)
    hops, tools = _hole_ops(offaxis, "DIK", 1, m, rapid, rough_d)
    ops += hops
    if v_mill > 0:
        ops.append(Operation("DIK", 1, "Frezeleme (düz yüzey/kanal)", f"{v_mill / 1000:.1f} cm³",
                             v_mill / 1000 / (d["rough_q"] * m) * (1 + rapid), tool=mill(rough_d),
                             wear=[(rough_d, 2, 1.0)]))
    if R.offaxis_area > 0:
        ops.append(Operation("DIK", 1, "İnce frezeleme", f"{R.offaxis_area / 100:.1f} cm²",
                             R.offaxis_area / 100 / (d["finish_a"] * math.sqrt(m)) * (1 + rapid), tool=mill(fin_d),
                             wear=[(fin_d, 2, 1.0)]))
    tm = Route("CNC torna + dik işleme", ["TORNA", "DIK"], {"TORNA": 2, "DIK": mill_setups}, ops,
               {"TORNA": nt, "DIK": len(tools) + (2 if v_mill > 0 else 0)})
    tm.special_clamps = len(R.angled_dirs)
    routes.append(tm)
    return routes


def _routes_prismatic(G, R, m, params) -> list[Route]:
    rapid = params.rapid_ratio
    sx, sy, sz = R.stock.dims
    drilled = [h for h in R.holes if h.diameter <= 25]
    v_rough = max(0.0, R.stock.volume - G.volume - sum(h.volume for h in drilled))
    hole_area = sum(math.pi * h.diameter * h.depth for h in R.holes)
    face_area = 2 * sx * sy                     # üst + alt alın
    Z = R.frame[2]
    flat_extreme = 0.0
    for f in G.faces:
        if f.stype == "plane" and f.normal is not None and parallel(f.normal, Z):
            flat_extreme += f.area
    finish_area = max(0.0, G.area - hole_area - R.freeform_area - flat_extreme)
    n_angled = len(R.angled_dirs)
    n_side = len(R.side_dirs)
    rough_d, fin_d = mill_sizes(G, R, params)
    ez = float(sorted(float(v) for v in R.extents)[0])
    # küçük takımın inmesi gereken derinlik: Z'ye paralel iç köşelerin boyu (cep/duvar derinliği)
    zc = [c for c in R.corners if parallel(c.direction, Z)]
    reach = max((c.length for c in zc), default=0.0)
    if reach == 0.0 and fin_d < rough_d:
        reach = ez / 2                      # radyus kaynaklı küçük takım: yarım parça yüksekliği varsay
    reach = min(reach, ez) if reach else 0.0
    ld_rough = reach / rough_d if reach else ez / max(rough_d, 1) / 2
    rough_depth = reach if reach else ez / 2
    k_ad = adaptive_factor(rough_depth, rough_d)
    ld_fin = reach / fin_d if reach else ld_rough
    f_fin = ld_factor(ld_fin)
    # büyük takım / küçük takım oranı yüksek ve derinse: ara takımla kalan malzeme (rest) işleme
    d_mid = None
    if fin_d < rough_d and rough_d / fin_d >= 2.5 and ld_fin > 3:
        target = math.sqrt(rough_d * fin_d)
        d_mid = float(next((d for d in STD_MILLS if d <= target and d > fin_d), fin_d))
        if d_mid <= fin_d:
            d_mid = None

    def rest_op(machine: str) -> Operation | None:
        if fin_d >= rough_d or not zc:
            return None
        t = 0.0
        r_from = rough_d / 2
        tools = []
        wear = []
        if d_mid:
            tm = sum(_rest_minutes(d_mid, r_from, c.length, m) for c in zc)
            t += tm
            r_from = d_mid / 2
            tools.append(mill(d_mid))
            wear.append((d_mid, reach / d_mid, 0.0))
        tf = sum(_rest_minutes(fin_d, r_from, c.length, m) for c in zc)
        t += tf
        tools.append(mill(fin_d))
        wear.append((fin_d, ld_fin, 0.0))
        tot = max(t, 1e-9)
        if d_mid:
            wear[0] = (d_mid, reach / d_mid, tm / tot)
        wear[-1] = (fin_d, ld_fin, tf / tot)
        det = f"{len(zc)} köşe, {reach:.0f} mm derinlik, küçük takım L/D {ld_fin:.1f}".replace(".", ",")
        return Operation(machine, 1, "Kalan malzeme (köşe) işleme", det, t * (1 + rapid),
                         tool=" + ".join(tools), wear=wear)

    # delikleri erişim yönüne göre bağlamalara dağıt (1: üst, 2: alt, 3+: yan)
    def holes_by_setup(dirs_for_setup):
        out = {}
        for h in R.holes:
            best = None
            for k, d in dirs_for_setup:
                if any(np.dot(a, d) > 0.999 for a in h.access):
                    best = k
                    break
            out.setdefault(best if best is not None else 1, []).append(h)
        return out

    def build(machine: str, five_axis: bool) -> Route:
        c = CAPS[machine]
        setups = 2 if five_axis else 2 + n_side + n_angled
        dirs = [(1, Z), (2, -Z)]
        if not five_axis:
            k = 3
            for d in list(R.side_dirs) + list(R.angled_dirs):
                dirs.append((k, d))
                k += 1
        ops = [
            Operation(machine, 1, "Alın frezeleme", "üst + alt yüz",
                      face_area / 100 / (c["face_a"] * math.sqrt(m)) * (1 + rapid), tool=face_mill(R)),
            Operation(machine, 1, "Kaba boşaltma",
                      f"{v_rough / 1000:.1f} cm³ talaş" + (f" · adaptif, kademe {min(rough_depth, 2 * rough_d):.0f} mm"
                                                          if machine in ADAPTIVE else ""),
                      v_rough / 1000 / (c["rough_q"] * m) * (1 + rapid) * (k_ad if machine in ADAPTIVE else 1.0),
                      tool=mill(rough_d),
                      wear=[(rough_d, ld_rough, 1.0)]),
            Operation(machine, 1, "İnce kontur / yüzey", f"{finish_area / 100:.1f} cm²",
                      # yüzeyin ~%30'u küçük takımla; uzun takımda bu kısım yavaşlar
                      finish_area / 100 / (c["finish_a"] * math.sqrt(m)) * (1 + rapid)
                      * ((0.7 + 0.3 / f_fin) if fin_d < rough_d else 1.0 / ld_factor(ld_rough)),
                      tool=mill(fin_d) if fin_d == rough_d else f"{mill(rough_d)} + {mill(fin_d)}",
                      wear=[(rough_d, ld_rough, 1.0)] if fin_d == rough_d else
                      [(rough_d, ld_rough, 0.7), (fin_d, ld_fin, 0.3)]),
        ]
        ro = rest_op(machine)
        if ro is not None:
            ops.append(ro)
        if R.chamfer_length > 0:
            ops.append(Operation(machine, 1, "Pah kırma", f"{R.chamfer_length:.0f} mm kenar",
                                 R.chamfer_length / (600 * math.sqrt(m)) * (1 + rapid), tool="90° pah frezesi"))
        if R.freeform_area > 0:
            ops.append(Operation(machine, 1, "3B yüzey bitirme", f"{R.freeform_area / 100:.1f} cm² serbest form",
                                 R.freeform_area / 100 / (c["free_a"] * math.sqrt(m)) * (1 + rapid),
                                 tool=f"{size_name(min(fin_d, 6))} küresel uçlu freze"))
        tools = set()
        for k, hs in sorted(holes_by_setup(dirs).items()):
            hops, t = _hole_ops(hs, machine, k, m, rapid, rough_d)
            ops += hops
            tools |= t
        r = Route(MACHINE_NAMES[machine], [machine], {machine: setups}, ops,
                  {machine: 4 + len(tools) + (1 if R.freeform_area > 0 else 0)
                   + ((2 if d_mid else 1) if ro is not None else 0)})
        if not five_axis and n_angled:
            r.special_clamps = n_angled
            r.notes.append(f"{n_angled} açılı yön için özel bağlama/aparat")
        return r

    def squared_then(machine: str, five_axis: bool) -> Route:
        """Blok hazırlama (konvansiyonel freze: 6 yüz gönye/ölçü) + CNC işleme."""
        base = build(machine, five_axis)
        c = CAPS["FREZE"]
        ex, ey, ez = (float(v) for v in R.extents)
        area6 = 2 * (sx * sy + sx * sz + sy * sz)
        v_sq = max(0.0, R.stock.volume - ex * ey * ez)
        prep = [
            Operation("FREZE", 1, "Blok hazırlama: 6 yüz alın", f"{ex:.0f} × {ey:.0f} × {ez:.0f} mm gönyeye",
                      area6 / 100 / (c["face_a"] * math.sqrt(m)) * (1 + rapid), tool=face_mill(R)),
        ]
        if v_sq > 0:
            prep.append(Operation("FREZE", 1, "Ölçüye getirme talaşı", f"{v_sq / 1000:.1f} cm³",
                                  v_sq / 1000 / (c["rough_q"] * m) * (1 + rapid), tool=face_mill(R)))
        rest = [o for o in base.ops if o.name != "Alın Frezeleme"]
        for o in rest:
            if o.name == "Kaba Boşaltma":
                v = max(0.0, ex * ey * ez - G.volume - sum(h.volume for h in drilled))
                o.detail = f"{v / 1000:.1f} cm³ talaş"
                o.minutes = v / 1000 / (CAPS[machine]["rough_q"] * m) * (1 + rapid) * (k_ad if machine in ADAPTIVE
                                                                                      else 1.0)
        r = Route(f"Freze (blok hazırlama) + {MACHINE_NAMES[machine]}", ["FREZE", machine],
                  {"FREZE": 3, machine: base.setups[machine]}, prep + rest,
                  {"FREZE": 1, machine: base.tool_changes[machine]})
        r.special_clamps = base.special_clamps
        r.notes = list(base.notes)
        return r

    routes = [build("DIK", False), build("BESEKSEN", True), squared_then("DIK", False)]
    simple = R.freeform_area < 0.02 * G.area and n_angled == 0 and len(R.holes) <= 12
    if simple:
        routes.append(build("FREZE", False))
    return routes
