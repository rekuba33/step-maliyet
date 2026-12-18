"""İşlem ağacı: ham parça → proses → ara ürün → … → bitmiş parça.

Ara ürün geometrileri temsilidir: dönel parçada torna sonrası hali, eş eksenli
yüzeylerin zarfının döndürülmesiyle (eksenel delikler dahil) üretilir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt

from .process import MACHINE_NAMES


@dataclass
class Stage:
    kind: str                 # "ham", "proses", "ara", "son"
    title: str
    shape: object = None      # ham/ara/son için geometri
    machine: str | None = None
    minutes: float = 0.0      # proses: dk/parça (bağlama + takım değişimi dahil)
    setup_min: float = 0.0
    cost: float = 0.0         # proses: TL/parça (hazırlık payı dahil)
    setups: int = 0
    alternatives: list = field(default_factory=list)   # [Alt]
    note: str = ""
    op_index: int = -1        # "op": rotadaki işlem sırası
    parent: int = -1          # "op": bağlı olduğu proses kutusu
    n_ops: int = 0            # "proses": altındaki işlem sayısı


@dataclass
class Alt:
    """İşlem ağacında bir proses kutusunun alternatifi (başka bir rota)."""
    name: str
    cost: float            # rota birim maliyeti (TL)
    current: bool
    machines: list = field(default_factory=list)
    minutes: float = 0.0
    setup_min: float = 0.0


def stock_shape(R):
    c = R.stock_center
    if R.stock.kind == "cubuk":
        dia, length = R.stock.dims
        base = c - R.axis * length / 2
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, base)), gp_Dir(*map(float, R.axis))),
                                        dia / 2, length).Shape()
    sx, sy, sz = R.stock.dims
    F = R.frame
    corner = c - F[0] * sx / 2 - F[1] * sy / 2 - F[2] * sz / 2
    ax2 = gp_Ax2(gp_Pnt(*map(float, corner)), gp_Dir(*map(float, F[2])), gp_Dir(*map(float, F[0])))
    return BRepPrimAPI_MakeBox(ax2, sx, sy, sz).Shape()


def squared_block(R):
    """Blok hazırlama sonrası: parça boyutlarında gönyeli blok."""
    ex, ey, ez = (float(v) for v in R.extents)
    F, c = R.frame, R.stock_center
    corner = c - F[0] * ex / 2 - F[1] * ey / 2 - F[2] * ez / 2
    ax2 = gp_Ax2(gp_Pnt(*map(float, corner)), gp_Dir(*map(float, F[2])), gp_Dir(*map(float, F[0])))
    return BRepPrimAPI_MakeBox(ax2, ex, ey, ez).Shape()


def _rdp(pts: np.ndarray, eps: float) -> np.ndarray:
    """Douglas-Peucker sadeleştirme."""
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    ab = b - a
    n = np.linalg.norm(ab)
    if n < 1e-12:
        d = np.linalg.norm(pts - a, axis=1)
    else:
        r = pts - a
        d = np.abs(ab[0] * r[:, 1] - ab[1] * r[:, 0]) / n
    i = int(np.argmax(d))
    if d[i] > eps:
        left = _rdp(pts[: i + 1], eps)
        right = _rdp(pts[i:], eps)
        return np.vstack([left[:-1], right])
    return np.array([a, b])


def turned_shape(G, R, holes=None):
    """Torna sonrası temsili hal: dönel zarf − eksenel delikler (holes: delinmiş delik no'ları; None = hepsi)."""
    from .recognition import _coaxial
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    axis, origin = R.axis, R.axis_origin
    scale = float(np.linalg.norm(G.aabb_max - G.aabb_min)) or 1.0
    rel = G.points - origin
    z = rel @ axis
    zmin, zmax = float(z.min()), float(z.max())
    L = zmax - zmin
    nb = int(min(1500, max(60, L / 0.2)))
    dz = L / nb
    rmax = np.full(nb, -1.0)

    def put(zz, rr):
        idx = np.clip(((zz - zmin) / dz).astype(int), 0, nb - 1)
        np.maximum.at(rmax, idx, rr)

    put(z, np.linalg.norm(rel - np.outer(z, axis), axis=1))
    for f in G.faces:
        if not _coaxial(f, axis, origin, scale) or f.internal:
            continue
        ad = BRepAdaptor_Surface(G.face_shape(f.index), True)
        u = (ad.FirstUParameter() + ad.LastUParameter()) / 2
        pts = []
        for v in np.linspace(ad.FirstVParameter(), ad.LastVParameter(), 80):
            p = ad.Value(float(u), float(v))
            pts.append((p.X(), p.Y(), p.Z()))
        pts = np.array(pts) - origin
        zz = pts @ axis
        put(zz, np.linalg.norm(pts - np.outer(zz, axis), axis=1))
    valid = rmax >= 0
    if not valid.any():
        return None
    idx = np.arange(nb)
    rmax = np.interp(idx, idx[valid], rmax[valid])
    zs = zmin + (idx + 0.5) * dz
    prof = np.column_stack([zs, rmax])
    prof = np.vstack([[zmin, rmax[0]], prof, [zmax, rmax[-1]]])
    prof = _rdp(prof, max(0.02, 0.002 * scale))
    # profil düzlemi: eksen + dik bir yön
    ref = np.array([1.0, 0, 0]) if abs(axis[0]) < 0.9 else np.array([0, 1.0, 0])
    xd = np.cross(axis, ref)
    xd /= np.linalg.norm(xd)
    poly = BRepBuilderAPI_MakePolygon()

    def P(zv, rv):
        q = origin + axis * zv + xd * rv
        return gp_Pnt(*map(float, q))

    poly.Add(P(prof[0, 0], 0.0))
    for zv, rv in prof:
        poly.Add(P(zv, max(rv, 1e-3)))
    poly.Add(P(prof[-1, 0], 0.0))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()
    solid = BRepPrimAPI_MakeRevol(face, gp_Ax1(gp_Pnt(*map(float, origin)), gp_Dir(*map(float, axis))),
                                  2 * math.pi).Shape()
    for h in R.holes:
        if not h.coaxial or (holes is not None and h.id not in holes):
            continue
        cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, h.origin - h.axis * 0.01)),
                                              gp_Dir(*map(float, h.axis))), h.diameter / 2, h.depth + 0.02).Shape()
        cut = BRepAlgoAPI_Cut(solid, cyl)
        if cut.IsDone():
            solid = cut.Shape()
    return solid


def _hole_cyl(h):
    # tam delik ölçüsü: yüzeyler çakışır, birleştirme sonrası dikiş kalmaz
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, h.origin)), gp_Dir(*map(float, h.axis))),
                                    h.diameter / 2, h.depth).Shape()


def _compound(shapes):
    """Katıları tek bileşikte topla (tek boolean işlemiyle kesmek/birleştirmek için)."""
    shapes = [x for x in shapes if x is not None]
    if not shapes:
        return None
    if len(shapes) == 1:
        return shapes[0]
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    b, comp = BRep_Builder(), TopoDS_Compound()
    b.MakeCompound(comp)
    for x in shapes:
        b.Add(comp, x)
    return comp


def _bop(kind, a, tools):
    """a ile araç listesini tek seferde birleştir/kes (her delik için ayrı boolean yerine)."""
    tools = [x for x in tools if x is not None]
    if a is None or not tools:
        return a
    from OCP.TopTools import TopTools_ListOfShape
    la, lt = TopTools_ListOfShape(), TopTools_ListOfShape()
    la.Append(a)
    for x in tools:
        lt.Append(x)
    op = BRepAlgoAPI_Fuse() if kind == "fuse" else BRepAlgoAPI_Cut()
    op.SetArguments(la)
    op.SetTools(lt)
    op.Build()
    return op.Shape() if op.IsDone() else a


def filled_part(G, R, done_holes: set, cache: dict | None = None):
    """Bitmiş parça, henüz delinmemiş delikler dolu (CAD birleştirme; tüm delikler tek işlemde)."""
    todo = [h for h in R.holes if h.id not in done_holes]
    if not todo:
        return G.shape
    key = "filled:" + ",".join(str(h.id) for h in todo)
    if cache is not None and key in cache:
        return cache[key]
    shape = _unify(_bop("fuse", G.shape, [_hole_cyl(h) for h in todo]))
    if cache is not None:
        cache[key] = shape
    return shape


def faced_block(R):
    """Prizmatik: alın frezeleme sonrası (ham XY, parça yüksekliği)."""
    sx, sy, _ = R.stock.dims
    ez = float(R.extents[2])
    F, c = R.frame, R.stock_center
    corner = c - F[0] * sx / 2 - F[1] * sy / 2 - F[2] * ez / 2
    ax2 = gp_Ax2(gp_Pnt(*map(float, corner)), gp_Dir(*map(float, F[2])), gp_Dir(*map(float, F[0])))
    return BRepPrimAPI_MakeBox(ax2, sx, sy, ez).Shape()


_TURN_TOOLS = ("Cnmg", "Vnmg", "CNMG", "VNMG", "Kesme Bıçağı", "Kesme bıçağı")
COMPLEX_FACES = 150   # bu kadar yüzeyden fazlası olan parçada pahalı görsel adımlar atlanır
ALLOW = 0.5          # kaba işleme sonrası bırakılan finiş payı (mm), görselde turuncu kabuk olarak görünür


def _op_class(o) -> str:
    """İşlem sınıfı: hole, face_turn, rough_turn, turn (ince), part_off, square, face, rough, finish, rest, mill."""
    n = o.name.lower()
    if o.holes:
        return "hole"
    if any(t in o.tool for t in _TURN_TOOLS):
        if "alın" in n:
            return "face_turn"
        if "kesme" in n or "ayırma" in n:
            return "part_off"
        if "kaba" in n:
            return "rough_turn"
        return "turn"
    if "blok hazırlama" in n or "ölçüye getirme" in n:
        return "square"
    if n.startswith("alın"):
        return "face"
    if "kaba" in n:
        return "rough"
    if "kalan malzeme" in n or "köşe" in n:
        return "rest"
    if "ince" in n or "finiş" in n or "kontur" in n:
        return "finish"
    return "mill"


def _tool_radii(o) -> list[float]:
    """'12'lik Parmak Freze + 6'lık ...' → [6.0, 3.0]"""
    import re
    return [float(x.replace(",", ".")) / 2 for x in re.findall(r"(\d+(?:[.,]\d+)?)'", o.tool or "")]


def _fuse(a, b):
    if a is None:
        return b
    if b is None:
        return a
    fu = BRepAlgoAPI_Fuse(a, b)
    return fu.Shape() if fu.IsDone() else a


def _cut(a, b):
    if a is None or b is None:
        return a
    c = BRepAlgoAPI_Cut(a, b)
    return c.Shape() if c.IsDone() else a


def _common(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    if a is None or b is None:
        return a
    c = BRepAlgoAPI_Common(a, b)
    return c.Shape() if c.IsDone() else a


def _unify(shape):
    try:
        from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
        u = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
        u.Build()
        return u.Shape()
    except Exception:  # noqa: BLE001
        return shape


def _volume(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return abs(g.Mass())


def corner_fillers(G, R, radius: float):
    """Keskin iç köşelerde r yarıçaplı takımın bırakacağı malzeme (kare − silindir) katıları."""
    out = None
    if radius <= 0.05:
        return None
    for c in R.corners:
        if c.keep_sharp:
            continue
        ns = []
        for fi in c.faces[:2]:
            f = next((x for x in G.faces if x.index == fi), None)
            if f is None or f.normal is None:
                break
            ns.append(np.asarray(f.normal, float))
        if len(ns) < 2:
            continue
        d = np.asarray(c.direction, float)
        d /= np.linalg.norm(d) or 1.0
        n1, n2 = ns
        if abs(float(n1 @ n2)) > 0.2:
            continue                       # yalnız ~dik köşeler
        L = float(c.length)
        p0 = np.asarray(c.mid, float) - d * L / 2
        if float(np.cross(d, n1) @ n2) < 0:      # Y = Z × X, n2 yönünde olmalı
            d = -d
            p0 = np.asarray(c.mid, float) - d * L / 2
        try:
            ax = gp_Ax2(gp_Pnt(*map(float, p0)), gp_Dir(*map(float, d)), gp_Dir(*map(float, n1)))
            box = BRepPrimAPI_MakeBox(ax, radius, radius, L).Shape()
            cc = p0 + n1 * radius + n2 * radius
            cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, cc - d * 0.01)), gp_Dir(*map(float, d))),
                                           radius, L + 0.02).Shape()
            out = _fuse(out, _cut(box, cyl))
        except Exception:  # noqa: BLE001
            continue
    return out


def _offset(shape, a: float):
    """Katıyı a mm büyüt (finiş payı). Başarısızsa None."""
    try:
        from OCP.BRepOffset import BRepOffset_Mode
        from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
        from OCP.GeomAbs import GeomAbs_JoinType
        mk = BRepOffsetAPI_MakeOffsetShape()
        mk.PerformByJoin(shape, a, 1e-4, BRepOffset_Mode.BRepOffset_Skin, False, False,
                         GeomAbs_JoinType.GeomAbs_Intersection)
        if not mk.IsDone():
            return None
        res = mk.Shape()
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.TopAbs import TopAbs_SOLID
        from OCP.TopExp import TopExp_Explorer
        if not BRepCheck_Analyzer(res).IsValid():
            return None
        if res.ShapeType() != TopAbs_SOLID:
            ex = TopExp_Explorer(res, TopAbs_SOLID)
            if not ex.More():
                from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
                from OCP.TopoDS import TopoDS
                try:
                    res = BRepBuilderAPI_MakeSolid(TopoDS.Shell_s(res)).Solid()
                except Exception:  # noqa: BLE001
                    return None
        return res
    except Exception:  # noqa: BLE001
        return None


def _axial_range(G, R):
    rel = G.points - R.axis_origin
    z = rel @ R.axis
    return float(z.min()), float(z.max())


def _bar(R, z0: float, z1: float, radius: float | None = None):
    """Çubuk ham parçanın eksen boyunca [z0, z1] aralığı (eksen başlangıcına göre)."""
    if z1 <= z0:
        return None
    r = radius if radius is not None else R.stock.dims[0] / 2
    base = R.axis_origin + R.axis * z0
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, base)), gp_Dir(*map(float, R.axis))),
                                    r, z1 - z0).Shape()


def _bar_ends(R):
    """Ham çubuğun eksen boyunca başı ve sonu (eksen başlangıcına göre)."""
    c = float((R.stock_center - R.axis_origin) @ R.axis)
    L = R.stock.dims[1]
    return c - L / 2, c + L / 2


def _turned_grown(G, R, holes, a: float):
    """Kaba tornalama sonrası: dönel zarf + a mm pay (ham çap ile sınırlı)."""
    shp = turned_shape(G, R, holes)
    big = _offset(shp, a) if shp is not None else None
    if big is None:
        return shp
    z0, z1 = _axial_range(G, R)
    lim = _bar(R, z0 - a, z1 + a)
    return _common(big, lim) if lim is not None else big


def op_state(pa, route, k: int):
    """Rotadaki k. işlemden sonraki ara ürün (k = -1: ham parça). Her işlem kendi talaşını kaldırır:
    alın → kaba (finiş payı ve büyük köşe radyusları kalır) → ince (pay alınır) → kalan malzeme (köşeler)
    → delikler (delindikleri işlemde). Hesap önbelleğe alınır."""
    G, R = pa.geom, pa.rec
    cache = pa.__dict__.setdefault("_stage_shapes", {})
    key = f"op:{route.name}:{k}"
    if key in cache:
        return cache[key]
    if "ham" not in cache:
        cache["ham"] = stock_shape(R)
    if k < 0:
        return cache["ham"]
    ops = route.ops
    done = ops[: k + 1]
    cls = [_op_class(o) for o in done]
    all_cls = [_op_class(o) for o in ops]
    holes_done = {hid for o in done for hid in o.holes}
    shape = None
    # delik işlemi: önceki ara üründen yalnız bu işlemin delikleri kesilir (tüm hali yeniden kurmaktan çok hızlı)
    if k > 0 and cls[-1] == "hole" and ops[k].holes:
        prev = op_state(pa, route, k - 1)
        new = [h for h in R.holes if h.id in set(ops[k].holes)]
        if prev is not None and new:
            cyls = [_hole_cyl(h) for h in new]
            shape = _bop("cut", prev, cyls)
            cache[key] = shape
            cache[f"rm:{route.name}:{k}"] = _compound(cyls)
            return shape
    try:
        if R.part_class == "donel" and any(c in ("face_turn", "rough_turn", "turn", "part_off") for c in all_cls):
            shape = _turn_state(G, R, cls, all_cls, holes_done, cache)
        else:
            shape = _mill_state(pa, G, R, done, cls, all_cls, holes_done, cache)
    except Exception:  # noqa: BLE001
        shape = None
    cache[key] = shape
    return shape


def _holes_cut(shape, R, holes_done, only_noncoax: bool = False):
    cyls = [_hole_cyl(h) for h in R.holes
            if h.id in holes_done and not (only_noncoax and h.coaxial)]
    return _bop("cut", shape, cyls)


def _mill_state(pa, G, R, done, cls, all_cls, holes_done, cache):
    if "rest" in cls or "mill" in cls or ("finish" in cls and "rest" not in all_cls):
        return filled_part(G, R, holes_done, cache)
    if "finish" in cls:
        # ince işleme: pay alındı, köşelerde ince takımın büyük çapının radyusu kalır; kalan malzeme sonra
        fin = next(o for o in done if _op_class(o) == "finish")
        rs = _tool_radii(fin)
        r = max(rs) if rs else 0.0
        part = filled_part(G, R, holes_done, cache)
        return _unify(_fuse(part, corner_fillers(G, R, r)))
    # blok halleri
    if "square" in cls:
        block = squared_block(R)
    elif "face" in cls:
        block = faced_block(R)
    else:
        block = cache.get("ham") or stock_shape(R)
    if "rough" in cls:
        ro = next(o for o in done if _op_class(o) == "rough")
        rs = _tool_radii(ro)
        r = max(rs) if rs else 0.0
        key = f"rough_body:{r}"
        if key not in cache:
            part = filled_part(G, R, set(), cache)
            # karmaşık parçada ofset çok uzun sürer (saniyeler): pay görseli atlanır
            grown = _offset(part, ALLOW) if len(G.faces) <= COMPLEX_FACES else None
            body = _common(grown, block) if grown is not None else part
            cache[key] = _unify(_fuse(body, corner_fillers(G, R, r + ALLOW)))
        return _holes_cut(cache[key], R, holes_done)
    return _holes_cut(block, R, holes_done)


def _turn_state(G, R, cls, all_cls, holes_done, cache):
    z0, z1 = _axial_range(G, R)
    b0, b1 = _bar_ends(R)
    rbar = R.stock.dims[0] / 2
    parted = "part_off" in cls
    # ön uç: eksenel deliğin açıldığı uç (yoksa eksenin + ucu); ayna tarafı (kuyruk) karşı uçta
    front_hi = True
    for h in R.holes:
        if h.coaxial:
            hz = float((np.asarray(h.origin) - R.axis_origin) @ R.axis)
            front_hi = abs(hz - z1) <= abs(hz - z0)
            break
    # kesme/ayırma yoksa parça çubuktan kesilmiş kabul edilir: kuyruk hiç yok
    if parted or "part_off" not in all_cls:
        tail = None
    else:
        tail = _bar(R, b0, z0 - 1e-3, rbar) if front_hi else _bar(R, z1 + 1e-3, b1, rbar)
    if "turn" in cls or "mill" in cls or "finish" in cls:
        if "mill" in cls or "finish" in cls:
            body = filled_part(G, R, holes_done, cache)
        else:
            key = "turned:" + ",".join(str(h) for h in sorted(holes_done))
            if key not in cache:
                cache[key] = turned_shape(G, R, holes_done)
            body = cache[key]
            body = _holes_cut(body, R, holes_done, only_noncoax=True)
        return _fuse(body, tail) if tail is not None else body
    if "rough_turn" in cls:
        key = "turned_grown"
        if key not in cache:
            cache[key] = _turned_grown(G, R, set(), ALLOW)
        body = _holes_cut(cache[key], R, holes_done)
        return _fuse(body, tail) if tail is not None else body
    if "face_turn" in cls:
        body = _bar(R, b0, z1, rbar) if front_hi else _bar(R, z0, b1, rbar)
        if parted:
            body = _bar(R, z0, z1, rbar)
        return _holes_cut(body, R, holes_done)
    return _holes_cut(cache.get("ham") or stock_shape(R), R, holes_done)


def op_shape(pa, route, k: int):
    """Geriye uyumluluk: k. işlemden sonraki ara ürün."""
    return op_state(pa, route, k)


def op_removed(pa, route, k: int):
    """k. işlemin kaldırdığı talaş (önceki hal − sonraki hal). Boşsa None."""
    cache = pa.__dict__.setdefault("_stage_shapes", {})
    key = f"rm:{route.name}:{k}"
    if key in cache:
        return cache[key]
    before = op_state(pa, route, k - 1)
    after = op_state(pa, route, k)
    rm = None
    if before is not None and after is not None and not before.IsSame(after):
        try:
            c = BRepAlgoAPI_Cut(before, after)
            if c.IsDone():
                rm = c.Shape()
                if _volume(rm) < 1e-3:
                    rm = None
        except Exception:  # noqa: BLE001
            rm = None
    cache[key] = rm
    return rm


def build_stages(pa, result, evaluation) -> list[Stage]:
    """Seçili maliyet sonucunun (rota) işlem ağacı."""
    G, R = pa.geom, pa.rec
    route = result.route
    cache = pa.__dict__.setdefault("_stage_shapes", {})
    if "ham" not in cache:
        cache["ham"] = stock_shape(R)
    kg = f"{result.material_kg:.2f}".replace(".", ",")
    stages = [Stage("ham", "Ham Parça", cache["ham"],
                    note=f"{R.stock.label().replace(' mm', '').replace(' (ölçüye kesilmiş)', '')} · {kg} kg")]
    alts = [Alt(r.route.name, r.unit_cost, r.route.name == route.name, list(r.route.machines), r.total_minutes,
                sum(m.setup_min for m in r.machines)) for r in evaluation.results]
    lines = {m.machine: m for m in result.machines}
    for i, m in enumerate(route.machines):
        ml = lines[m]
        ops = [(k, o) for k, o in enumerate(route.ops) if o.machine == m]
        stages.append(Stage("proses", MACHINE_NAMES.get(m, m), machine=m, minutes=ml.run_min,
                            setup_min=ml.setup_min, cost=ml.run_cost + ml.setup_cost / result.qty,
                            setups=route.setups.get(m, 1), alternatives=alts, n_ops=len(ops)))
        pi = len(stages) - 1
        for k, o in ops:
            mins = f"{o.minutes:.2f}".replace(".", ",")
            stages.append(Stage("op", o.name, None, machine=m, minutes=o.minutes, op_index=k, parent=pi,
                                note=f"{mins} dk · {o.tool}" if o.tool else f"{mins} dk"))
        last = i == len(route.machines) - 1
        if last:
            stages.append(Stage("son", "Bitmiş Parça", G.shape,
                                note=f"{len(R.holes)} Delik · {sum(1 for h in R.holes if h.thread)} Dişli"))
        else:
            # tezgah sonrası ara ürün = o tezgahın son işleminden sonraki hal (delinmemiş delikler dolu)
            shp = op_shape(pa, route, ops[-1][0]) if ops else None
            stages.append(Stage("ara", f"{MACHINE_NAMES.get(m, m)} Sonrası", shp if shp is not None else
                                stock_shape(R), note="Ara Ürün"))
    return stages
