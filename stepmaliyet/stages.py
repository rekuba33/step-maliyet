"""İşlem ağacı: ham parça → proses → ara ürün → … → bitmiş parça.

Ara ürün geometrileri temsilidir: dönel parçada torna sonrası hali, eş eksenli
yüzeylerin zarfının döndürülmesiyle (eksenel delikler dahil) üretilir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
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


def turned_shape(G, R):
    """Torna sonrası temsili hal: dönel zarf − eksenel delikler."""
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
        if not h.coaxial:
            continue
        cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, h.origin - h.axis * 0.01)),
                                              gp_Dir(*map(float, h.axis))), h.diameter / 2, h.depth + 0.02).Shape()
        cut = BRepAlgoAPI_Cut(solid, cyl)
        if cut.IsDone():
            solid = cut.Shape()
    return solid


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
        stages.append(Stage("proses", MACHINE_NAMES.get(m, m), machine=m, minutes=ml.run_min,
                            setup_min=ml.setup_min, cost=ml.run_cost + ml.setup_cost / result.qty,
                            setups=route.setups.get(m, 1), alternatives=alts))
        last = i == len(route.machines) - 1
        if last:
            stages.append(Stage("son", "Bitmiş Parça", G.shape,
                                note=f"{len(R.holes)} Delik · {sum(1 for h in R.holes if h.thread)} Dişli"))
        else:
            key = f"after:{m}"
            if key not in cache:
                try:
                    if m in ("TORNA", "CYTORNA"):
                        cache[key] = turned_shape(G, R)
                    elif m == "FREZE" and R.part_class == "prizmatik":
                        cache[key] = squared_block(R)
                    else:
                        cache[key] = None
                except Exception:  # noqa: BLE001
                    cache[key] = None
            stages.append(Stage("ara", f"{MACHINE_NAMES.get(m, m)} Sonrası", cache[key] or G.shape,
                                note="Ara Ürün (Temsili)"))
    return stages
