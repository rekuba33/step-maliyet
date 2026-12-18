"""Parça sınıflandırma, ham parça hesabı ve özellik tanıma."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .geometry import Geometry

from . import threads as thr
PAR_TOL = 1e-3  # paralellik toleransı
CHAMFER_WIDTH = 5.0  # bu genişlikten dar eğik düzlemler pah sayılır (mm)


def fmt(x) -> str:
    return f"{x:g}".replace(".", ",") if x is not None else "-"


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def parallel(a, b, tol=PAR_TOL) -> bool:
    return abs(abs(float(np.dot(_unit(a), _unit(b)))) - 1.0) < tol


def perpendicular(a, b, tol=PAR_TOL) -> bool:
    return abs(float(np.dot(_unit(a), _unit(b)))) < tol


@dataclass
class Hole:
    diameter: float
    depth: float
    axis: np.ndarray
    origin: np.ndarray            # eksen üzerinde başlangıç noktası (z min)
    faces: list[int]
    access: list[np.ndarray] = field(default_factory=list)   # erişilebilen yönler (birim vektör)
    through: bool = False
    coaxial: bool = False          # dönel parçada ana eksenle eş eksenli mi
    thread: str | None = None      # "M8" gibi
    pitch: float | None = None
    thread_len: float | None = None  # diş boyu (mm); delik derinliğinden kısa olabilir
    user_edited: bool = False
    id: int = 0

    @property
    def volume(self) -> float:
        return math.pi * (self.diameter / 2) ** 2 * self.depth

    @property
    def drill_d(self) -> float:
        """Delinecek çap: dişliyse kılavuz matkabı (nominal - hatve)."""
        if self.thread and self.pitch:
            return min(self.diameter, thr.nominal(self.thread) - self.pitch)
        return self.diameter

    def set_thread(self, name: str | None, pitch: float | None = None, length: float | None = None):
        if not name:
            self.thread = self.pitch = self.thread_len = None
            return
        self.thread = name
        self.pitch = pitch or thr.coarse_pitch(name) or 1.0
        self.thread_len = length if length else self.default_thread_len()

    def default_thread_len(self) -> float:
        if self.through:
            return round(self.depth, 1)
        # kör delik: kılavuz ucu payı (~3 hatve) bırak, en az derinliğin yarısı
        return round(max(self.depth - 3 * (self.pitch or 1.0), 0.5 * self.depth), 1)

    def thread_text(self) -> str:
        if not self.thread:
            return ""
        return f"{self.thread} × {fmt(self.pitch)} – {fmt(self.thread_len)}"

    def thread_warning(self) -> str | None:
        if self.thread and not self.through and self.thread_len + 2 * self.pitch > self.depth + 1e-6:
            return "diş dibe çok yakın: dip kılavuz veya diş frezesi gerekebilir"
        return None

    def label(self) -> str:
        s = f"Ø{self.diameter:.1f} × {self.depth:.1f}"
        if self.thread:
            s = (f"{self.thread}×{fmt(self.pitch)} diş {fmt(self.thread_len)} mm "
                 f"(Ø{self.drill_d:.1f} matkap × {self.depth:.1f})")
        return s + (" boydan" if self.through else " kör")


@dataclass
class Corner:
    """Keskin (radyussuz) iç köşe."""
    id: int
    edge: int
    length: float
    mid: np.ndarray
    direction: np.ndarray
    faces: tuple[int, ...]
    keep_sharp: bool = False   # kullanıcı keskin kalmasını istedi (özel proses)
    user_added: bool = False   # program tanımadı, kullanıcı 3B'de seçti

    def label(self) -> str:
        x, y, z = self.mid
        return f"Köşe {self.id}: L={self.length:.1f} mm @ ({x:.1f}, {y:.1f}, {z:.1f})"


@dataclass
class Stock:
    kind: str                 # "cubuk" veya "blok"
    dims: tuple[float, ...]   # cubuk: (çap, boy); blok: (x, y, z) - z en ince
    volume: float             # mm3
    note: str = ""
    price_factor: float = 1.0  # kg fiyatı çarpanı (ölçüye kesilmiş plakada kesim ücreti)
    cut_plate: bool = False    # kalınlık standart lamadan değil, ölçüye kesilmiş plakadan

    def label(self) -> str:
        if self.kind == "cubuk":
            return f"Ø{self.dims[0]:.0f} × {self.dims[1]:.0f} mm çubuk"
        name = "plaka (ölçüye kesilmiş)" if self.cut_plate else "blok"
        return f"{self.dims[0]:.0f} × {self.dims[1]:.0f} × {self.dims[2]:.0f} mm {name}"


@dataclass
class Recognition:
    part_class: str                       # "donel" veya "prizmatik"
    axis: np.ndarray | None               # dönel eksen
    axis_origin: np.ndarray | None
    rot_share: float
    frame: np.ndarray                     # 3x3, satırlar: X, Y, Z (Z en ince / dönel eksen)
    extents: np.ndarray                   # parça boyutları frame'e göre
    stock: Stock
    holes: list[Hole]
    corners: list[Corner]
    angled_dirs: list[np.ndarray]         # ana eksenlere paralel olmayan erişim yönleri
    side_dirs: list[np.ndarray]           # yan bağlama gerektiren yönler (prizmatik)
    freeform_area: float
    chamfer_length: float = 0.0           # pah/eğik kenar toplam uzunluğu (mm)
    turn_area: float = 0.0                # dönel parçada torna yüzey alanı
    offaxis_area: float = 0.0             # dönel parçada frezelenecek yüzey alanı
    envelope_volume: float = 0.0          # dönel zarf hacmi
    min_fillet: float | None = None       # modeldeki en küçük iç radyus
    stock_center: np.ndarray | None = None  # ham parça merkezi (dünya koordinatı)
    warnings: list[str] = field(default_factory=list)


def _round_up(value: float, table: list[float], step: float = 5.0) -> float:
    for t in sorted(table):
        if t >= value - 1e-6:
            return t
    return math.ceil(value / step) * step


def choose_plate(t_need: float, plates: list[float], params) -> tuple[float, bool, float]:
    """Prizmatik ham kalınlığı: standart lama ya da ölçüye kesilmiş plaka.

    otomatik: kesilmiş plakanın (kesim ücreti dahil) malzeme miktarı daha az ise onu seçer.
    Örn. 155 mm gereken kalınlık: lama tablosu 200 mm verir, kesilmiş plaka 155 mm × 1,10 = 170,5 < 200.
    """
    mode = getattr(params, "plate_mode", "otomatik")
    premium = max(0.0, getattr(params, "plate_premium", 0.10))
    std = _round_up(t_need, plates)
    cut = math.ceil(t_need / 5 - 1e-9) * 5
    use_cut = mode == "olcuye" or (mode == "otomatik" and cut < std and cut * (1 + premium) < std)
    if use_cut:
        return float(cut), True, 1 + premium
    return float(std), False, 1.0


# ---------------------------------------------------------------------------
def _revolution_axes(G: Geometry):
    """Dönel yüzeyleri eksenlerine göre grupla; alan toplamına göre sırala."""
    scale = float(np.linalg.norm(G.aabb_max - G.aabb_min)) or 1.0
    groups: list[dict] = []
    for f in G.faces:
        if f.axis is None:
            continue
        for g in groups:
            if parallel(g["axis"], f.axis, 1e-4):
                rel = f.origin - g["origin"]
                off = rel - np.dot(rel, g["axis"]) * g["axis"]
                if np.linalg.norm(off) < 1e-4 * scale + 1e-4:
                    g["area"] += f.area
                    g["faces"].append(f.index)
                    break
        else:
            groups.append({"axis": _unit(f.axis), "origin": f.origin.copy(), "area": f.area, "faces": [f.index]})
    groups.sort(key=lambda g: -g["area"])
    return groups


def _coaxial(f, axis, origin, scale) -> bool:
    if f.axis is None or not parallel(f.axis, axis, 1e-4):
        return False
    rel = f.origin - origin
    off = rel - np.dot(rel, axis) * axis
    return np.linalg.norm(off) < 1e-4 * scale + 1e-4


def _frame_from_axis(z: np.ndarray) -> np.ndarray:
    z = _unit(z)
    ref = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = _unit(np.cross(ref, z))
    y = np.cross(z, x)
    return np.array([x, y, z])


def _prismatic_frame(G: Geometry) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ham parça için eksen takımı: AABB ya da (çok daha küçükse) OBB."""
    aabb_ext = G.aabb_max - G.aabb_min
    obb_ext = 2 * G.obb_half
    if np.prod(obb_ext) < 0.85 * np.prod(aabb_ext):
        axes, ext = G.obb_axes.copy(), obb_ext.copy()
    else:
        axes, ext = np.eye(3), aabb_ext.copy()
    # gerçek kapsamı noktalardan hesapla
    P = G.points if len(G.points) else np.array([G.aabb_min, G.aabb_max])
    proj = P @ axes.T
    lo, hi = proj.min(axis=0), proj.max(axis=0)
    ext = hi - lo
    order = np.argsort(-ext)          # büyükten küçüğe: X en uzun, Z en ince
    axes, lo, hi = axes[order], lo[order], hi[order]
    if np.linalg.det(axes) < 0:
        axes[1] = -axes[1]
        lo[1], hi[1] = -hi[1], -lo[1]
    return axes, lo, hi


def recognise(G: Geometry, prices, params) -> Recognition:
    scale = float(np.linalg.norm(G.aabb_max - G.aabb_min)) or 1.0
    total_area = G.area or 1.0
    groups = _revolution_axes(G)
    warnings: list[str] = []

    # ---- dönel mi? --------------------------------------------------------
    part_class = "prizmatik"
    axis = origin = None
    rot_share = 0.0
    if groups:
        g = groups[0]
        axis, origin = g["axis"], g["origin"]
        on_axis = 0.0
        coax_rev = 0.0
        for f in G.faces:
            if _coaxial(f, axis, origin, scale):
                on_axis += f.area
                coax_rev += f.area
            elif f.stype == "plane" and f.normal is not None and parallel(f.normal, axis):
                on_axis += f.area
        rot_share = on_axis / total_area
        if rot_share >= 0.70 and coax_rev >= 0.25 * total_area:
            part_class = "donel"

    freeform_area = sum(f.area for f in G.faces if f.stype in ("freeform", "other"))

    # ---- delikler ---------------------------------------------------------
    holes: list[Hole] = []
    hole_groups: list[dict] = []
    min_fillet = None
    for f in G.faces:
        if f.stype != "cylinder" or not f.internal:
            continue
        for hg in hole_groups:
            if abs(hg["r"] - f.radius) < 1e-3 and _coaxial(f, hg["axis"], hg["origin"], scale):
                hg["faces"].append(f)
                break
        else:
            hole_groups.append({"r": f.radius, "axis": _unit(f.axis), "origin": f.origin, "faces": [f]})
    for hg in hole_groups:
        span = sum(f.span or 0 for f in hg["faces"])
        if span < 1.45 * math.pi:
            # kısmi iç silindir: köşe radyusu
            if span <= 0.6 * math.pi:
                min_fillet = hg["r"] if min_fillet is None else min(min_fillet, hg["r"])
            continue
        ax, o = hg["axis"], hg["origin"]
        zs = []
        for f in hg["faces"]:
            shift = float(np.dot(f.origin - o, ax))
            zs += [f.vrange[0] + shift, f.vrange[1] + shift]
        z0, z1 = min(zs), max(zs)
        depth = z1 - z0
        if depth <= 1e-6:
            continue
        start = o + z0 * ax
        end = o + z1 * ax
        eps = max(0.3, 0.02 * hg["r"])
        access = []
        # uçlardan biraz dışarıdaki nokta boşlukta mı?
        if not G.is_inside(end + eps * ax):
            access.append(ax)
        if not G.is_inside(start - eps * ax):
            access.append(-ax)
        h = Hole(diameter=2 * hg["r"], depth=depth, axis=ax, origin=start,
                 faces=[f.index for f in hg["faces"]], access=access, through=len(access) == 2)
        if not access:
            warnings.append(f"Ø{h.diameter:.1f} delik için erişim yönü bulunamadı (iç boşluk?)")
        t = thr.from_hole_diameter(h.diameter)
        if t:
            h.set_thread(t[0], t[1])
        if part_class == "donel" and _coaxial_line(ax, o, axis, origin, scale):
            h.coaxial = True
        holes.append(h)

    # ---- eksen takımı ve ham parça -----------------------------------------
    if part_class == "donel":
        frame = _frame_from_axis(axis)
        rel = G.points - origin
        z = rel @ axis
        r = np.linalg.norm(rel - np.outer(z, axis), axis=1)
        zmin, zmax, rmax = float(z.min()), float(z.max()), float(r.max())
        extents = np.array([2 * rmax, 2 * rmax, zmax - zmin])
        dia = _round_up(2 * (rmax + params.turn_allowance), prices.bars)
        length = (zmax - zmin) + 2 * params.face_allowance + params.chuck_allowance + params.saw_allowance
        stock = Stock("cubuk", (dia, length), math.pi * (dia / 2) ** 2 * length,
                      note=f"parça Ø{2 * rmax:.1f} × {zmax - zmin:.1f}")
        env = _envelope_volume(G, axis, origin, zmin, zmax, scale)
        stock_center = origin + axis * (zmin + zmax) / 2
    else:
        frame, lo, hi = _prismatic_frame(G)
        extents = hi - lo
        a = params.mill_allowance
        sx = math.ceil((extents[0] + 2 * a) / 5) * 5
        sy = math.ceil((extents[1] + 2 * a) / 5) * 5
        sz, cut, factor = choose_plate(extents[2] + 2 * a, prices.plates, params)
        stock = Stock("blok", (sx, sy, sz), sx * sy * sz,
                      note=f"parça {extents[0]:.1f} × {extents[1]:.1f} × {extents[2]:.1f}",
                      price_factor=factor, cut_plate=cut)
        env = 0.0
        stock_center = frame.T @ ((lo + hi) / 2)

    # ---- erişim yönleri -----------------------------------------------------
    angled: list[np.ndarray] = []
    side: list[np.ndarray] = []

    def add_dir(lst, d):
        for x in lst:
            if np.dot(x, d) > math.cos(math.radians(2)):
                return
        lst.append(_unit(d))

    chamfer_len = 0.0
    chamfer_faces = set()
    for f in G.faces:
        # dar eğik düzlemler pah kabul edilir (pah frezesiyle üstten kırılır)
        if f.stype == "plane" and f.normal is not None and f.width < max(CHAMFER_WIDTH, 0.01 * float(extents.max())) \
                and not any(parallel(f.normal, frame[i], 2e-3) for i in range(3)):
            chamfer_faces.add(f.index)
            chamfer_len += f.perimeter / 2

    def is_principal(d):
        return any(parallel(d, frame[i], 2e-3) for i in range(3))

    turn_area = offaxis_area = 0.0
    if part_class == "donel":
        for f in G.faces:
            if _coaxial(f, axis, origin, scale) or (f.stype == "plane" and f.normal is not None
                                                     and parallel(f.normal, axis)):
                turn_area += f.area
            elif not any(f.index in h.faces for h in holes):
                offaxis_area += f.area
                if f.stype == "plane" and f.normal is not None and not is_principal(f.normal) \
                        and f.index not in chamfer_faces and not perpendicular(f.normal, axis):
                    add_dir(angled, f.normal)
        for h in holes:
            if not h.coaxial and h.access and not parallel(h.axis, axis) and not perpendicular(h.axis, axis):
                add_dir(angled, h.access[0])
    else:
        Z = frame[2]
        for f in G.faces:
            # Z'ye dik duvarlar (açılı da olsa) üstten konturla işlenir
            if f.stype == "plane" and f.normal is not None and not is_principal(f.normal) \
                    and f.index not in chamfer_faces and not perpendicular(f.normal, Z, 2e-3):
                add_dir(angled, f.normal)
        for h in holes:
            if not h.access:
                continue
            if any(parallel(d, Z) for d in h.access):
                continue
            if is_principal(h.access[0]):
                # boydan delikte zaten eklenmiş yan yön varsa onu kullan
                pick = next((d for d in h.access for s in side if np.dot(s, d) > 0.999), h.access[0])
                add_dir(side, pick)
            else:
                add_dir(angled, h.access[0])

    for i, h in enumerate(holes, 1):
        h.id = i
    corners = find_sharp_corners(G, frame, part_class)

    return Recognition(part_class=part_class, axis=axis, axis_origin=origin, rot_share=rot_share,
                       frame=frame, extents=extents, stock=stock, holes=holes, corners=corners,
                       angled_dirs=angled, side_dirs=side, freeform_area=freeform_area,
                       chamfer_length=chamfer_len,
                       turn_area=turn_area, offaxis_area=offaxis_area, envelope_volume=env,
                       min_fillet=min_fillet, stock_center=stock_center, warnings=warnings)


def _coaxial_line(ax, o, axis, origin, scale) -> bool:
    if axis is None or not parallel(ax, axis, 1e-4):
        return False
    rel = o - origin
    off = rel - np.dot(rel, axis) * axis
    return np.linalg.norm(off) < 1e-3 * scale + 1e-3


def _envelope_volume(G: Geometry, axis, origin, zmin, zmax, scale) -> float:
    """Tornalanmış dış zarfın hacmi (her eksenel dilimde en büyük yarıçap)."""
    L = zmax - zmin
    if L <= 0:
        return 0.0
    nb = int(min(2000, max(50, L / 0.25)))
    dz = L / nb
    rmax = np.full(nb, -1.0)

    def put(z, r):
        idx = np.clip(((z - zmin) / dz).astype(int), 0, nb - 1)
        np.maximum.at(rmax, idx, r)

    rel = G.points - origin
    z = rel @ axis
    r = np.linalg.norm(rel - np.outer(z, axis), axis=1)
    put(z, r)
    # eş eksenli dönel yüzeylerin profili (silindir boyunca boşluk kalmasın)
    from .geometry import BRepAdaptor_Surface  # yerel import: döngüsel bağımlılık yok
    for f in G.faces:
        if not _coaxial(f, axis, origin, scale) or f.internal:
            continue
        ad = BRepAdaptor_Surface(G.face_shape(f.index), True)
        u = (ad.FirstUParameter() + ad.LastUParameter()) / 2
        vs = np.linspace(ad.FirstVParameter(), ad.LastVParameter(), 60)
        pts = []
        for v in vs:
            p = ad.Value(float(u), float(v))
            pts.append((p.X(), p.Y(), p.Z()))
        pts = np.array(pts) - origin
        zz = pts @ axis
        rr = np.linalg.norm(pts - np.outer(zz, axis), axis=1)
        put(zz, rr)
    # boş dilimleri komşularla doldur (temkinli: büyük olan)
    valid = rmax >= 0
    if not valid.any():
        return 0.0
    idx = np.arange(nb)
    left = np.maximum.accumulate(np.where(valid, idx, -1))
    right = np.minimum.accumulate(np.where(valid, idx, nb)[::-1])[::-1]
    for i in np.where(~valid)[0]:
        cands = [rmax[j] for j in (left[i], right[i]) if 0 <= j < nb]
        rmax[i] = max(cands) if cands else 0.0
    return float(np.sum(math.pi * rmax ** 2 * dz))


def find_sharp_corners(G: Geometry, frame: np.ndarray, part_class: str) -> list[Corner]:
    """Parmak frezeyle radyussuz yapılamayacak keskin iç köşeleri bulur.

    Kural: iki düzlem arasındaki içbükey düz kenar; kenarın bir ucunda kenar
    yönüne dik bir taban yüzü (içbükey bağlı) varsa ya da kenar plakanın
    kalınlık yönündeyse (boydan cep/kanal köşesi) köşe sayılır.
    """
    faces = {f.index: f for f in G.faces}
    edge_by_idx = {e.index: e for e in G.edges}
    out: list[Corner] = []
    thin = frame[2]
    for e in G.edges:
        if e.concavity != "concave" or not e.is_line or len(e.faces) != 2:
            continue
        f1, f2 = faces.get(e.faces[0]), faces.get(e.faces[1])
        if not f1 or not f2 or f1.stype != "plane" or f2.stype != "plane":
            continue
        d = e.direction
        floor_end = False   # bir uçta kenara dik taban var
        open_end = False    # bir uçta yalnız dışbükey kenarlar var (takımın girdiği taraf)
        for vi in e.vertices:
            others = [edge_by_idx.get(ej) for ej in G.vertex_edges.get(vi, []) if ej != e.index]
            others = [o for o in others if o is not None]
            if others and all(o.concavity in ("convex", "tangent") for o in others):
                open_end = True
            for other in others:
                if other.concavity != "concave":
                    continue
                for fk in other.faces:
                    if fk in e.faces:
                        continue
                    fo = faces.get(fk)
                    if fo and fo.stype == "plane" and fo.normal is not None and parallel(fo.normal, d, 1e-3):
                        floor_end = True
        is_corner = floor_end and open_end
        if not is_corner and open_end and part_class == "prizmatik" and parallel(d, thin, 1e-3):
            is_corner = True  # boydan cep / kenar kanalı köşesi
        if is_corner:
            out.append(Corner(id=len(out) + 1, edge=e.index, length=e.length, mid=e.mid,
                              direction=d, faces=e.faces))
    return out


def hole_from_face(G: Geometry, R: Recognition, fi: int) -> Hole | None:
    """Kullanıcının 3B'de seçtiği iç silindir yüzünden delik oluştur (program tanımadıysa)."""
    f = next((g for g in G.faces if g.index == fi), None)
    if f is None or f.stype != "cylinder" or not f.internal or f.axis is None:
        return None
    for h in R.holes:
        if fi in h.faces:
            return h
    scale = float(np.linalg.norm(G.aabb_max - G.aabb_min)) or 1.0
    ax, o = _unit(f.axis), f.origin
    faces = [g for g in G.faces if g.stype == "cylinder" and g.internal and g.radius is not None
             and abs(g.radius - f.radius) < 1e-3 and _coaxial(g, ax, o, scale)]
    zs = []
    for g in faces:
        shift = float(np.dot(g.origin - o, ax))
        zs += [g.vrange[0] + shift, g.vrange[1] + shift]
    z0, z1 = min(zs), max(zs)
    start, end = o + z0 * ax, o + z1 * ax
    eps = max(0.3, 0.02 * f.radius)
    access = []
    if not G.is_inside(end + eps * ax):
        access.append(ax)
    if not G.is_inside(start - eps * ax):
        access.append(-ax)
    h = Hole(diameter=2 * f.radius, depth=z1 - z0, axis=ax, origin=start, faces=[g.index for g in faces],
             access=access or [ax], through=len(access) == 2, user_edited=True,
             id=max((x.id for x in R.holes), default=0) + 1)
    if R.part_class == "donel" and R.axis is not None and _coaxial_line(ax, o, R.axis, R.stock_center, scale):
        h.coaxial = True
    return h


def corner_from_edge(G: Geometry, R: Recognition, ei: int) -> Corner | None:
    """Kullanıcının 3B'de seçtiği kenardan keskin iç köşe oluştur (yalnız içbükey kenar)."""
    for c in R.corners:
        if c.edge == ei:
            return c
    e = next((x for x in G.edges if x.index == ei), None)
    if e is None or e.concavity != "concave":
        return None
    d = e.direction if e.direction is not None else _unit(e.p2 - e.p1)
    return Corner(id=max((c.id for c in R.corners), default=0) + 1, edge=ei, length=e.length, mid=e.mid,
                  direction=d, faces=e.faces, keep_sharp=True, user_added=True)
