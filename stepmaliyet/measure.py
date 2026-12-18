"""CATIA benzeri ölçü araçlarının geometri kısmı (GUI'den bağımsız, test edilebilir).

  measure_item(shape)            yuvarlak kenar/yüz: çap, yarıçap; düz kenar: boy; düz yüz: alan
  wall_thickness(solid, face, p) yüzeye dik doğrultuda (içeri) et kalınlığı
  min_distance(a, b)             iki şekil arası en kısa mesafe ve dx, dy, dz
"""
from __future__ import annotations

from dataclasses import dataclass, field

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, \
    GeomAbs_Sphere, GeomAbs_Torus
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
from OCP.GProp import GProp_GProps
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt


@dataclass
class Measure:
    title: str
    rows: list[tuple[str, str]] = field(default_factory=list)
    points: list[tuple[float, float, float]] = field(default_factory=list)


def _mm(v: float, nd: int = 3) -> str:
    return f"{v:.{nd}f}".replace(".", ",") + " mm"


def _xyz(p) -> str:
    return f"{p.X():.2f}; {p.Y():.2f}; {p.Z():.2f}".replace(".", ",")


def measure_item(shape) -> Measure | None:
    """Seçilen kenar ya da yüzün ölçüsü. Tanınmayan geometri için None."""
    st = shape.ShapeType()
    if st == TopAbs_EDGE:
        e = TopoDS.Edge_s(shape)
        c = BRepAdaptor_Curve(e)
        t = c.GetType()
        props = GProp_GProps()
        BRepGProp.LinearProperties_s(e, props)
        length = props.Mass()
        if t == GeomAbs_Circle:
            circ = c.Circle()
            r = circ.Radius()
            full = abs(c.LastParameter() - c.FirstParameter()) > 6.28
            m = Measure("Daire Kenarı" if full else "Yay Kenarı")
            m.rows = [("Çap", _mm(2 * r)), ("Yarıçap", _mm(r)), ("Merkez", _xyz(circ.Location()))]
            if not full:
                import math
                m.rows.append(("Açı", f"{math.degrees(abs(c.LastParameter() - c.FirstParameter())):.1f}°"
                               .replace(".", ",")))
            m.rows.append(("Kenar Boyu", _mm(length)))
            return m
        m = Measure("Düz Kenar" if t == GeomAbs_Line else "Kenar")
        m.rows = [("Uzunluk", _mm(length))]
        return m
    if st == TopAbs_FACE:
        f = TopoDS.Face_s(shape)
        s = BRepAdaptor_Surface(f)
        t = s.GetType()
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, props)
        area = f"{props.Mass():.2f}".replace(".", ",") + " mm²"
        if t == GeomAbs_Cylinder:
            cy = s.Cylinder()
            r = cy.Radius()
            ax = cy.Axis()
            hole = f.Orientation() == TopAbs_REVERSED
            m = Measure("Silindirik Yüz" + (" (Delik)" if hole else ""))
            m.rows = [("Çap", _mm(2 * r)), ("Yarıçap", _mm(r)),
                      ("Eksen", _xyz(ax.Direction())), ("Alan", area)]
            return m
        if t == GeomAbs_Sphere:
            r = s.Sphere().Radius()
            return Measure("Küresel Yüz", [("Çap", _mm(2 * r)), ("Yarıçap", _mm(r)), ("Alan", area)])
        if t == GeomAbs_Torus:
            tr = s.Torus()
            return Measure("Radyus (Torus) Yüzü", [("Radyus", _mm(tr.MinorRadius())),
                                                   ("Büyük Yarıçap", _mm(tr.MajorRadius())), ("Alan", area)])
        if t == GeomAbs_Cone:
            import math
            co = s.Cone()
            return Measure("Konik Yüz", [("Referans Çap", _mm(2 * co.RefRadius())),
                                         ("Yarım Açı", f"{math.degrees(co.SemiAngle()):.2f}°".replace(".", ",")),
                                         ("Alan", area)])
        if t == GeomAbs_Plane:
            n = s.Plane().Axis().Direction()
            return Measure("Düz Yüz", [("Alan", area), ("Normal", _xyz(n))])
        return Measure("Yüz", [("Alan", area)])
    return None


def face_normal(face, p: gp_Pnt):
    """Yüzün p noktasındaki dışa bakan normali ve yüz üstündeki iz düşüm noktası."""
    surf = BRep_Tool.Surface_s(face)
    proj = GeomAPI_ProjectPointOnSurf(p, surf)
    if proj.NbPoints() == 0:
        return None, p
    u, v = proj.LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 1, 1e-6)
    if not props.IsNormalDefined():
        return None, p
    n = props.Normal()
    if face.Orientation() == TopAbs_REVERSED:
        n.Reverse()
    return n, proj.NearestPoint()


def wall_thickness(solid, face, p: gp_Pnt) -> tuple[float, gp_Pnt, gp_Pnt] | None:
    """p noktasından yüze dik olarak malzemenin içine doğru giden ışının çıktığı ilk yüze kadar olan mesafe."""
    n, p0 = face_normal(face, p)
    if n is None:
        return None
    inward = gp_Dir(-n.X(), -n.Y(), -n.Z())
    inter = IntCurvesFace_ShapeIntersector()
    inter.Load(solid, 1e-6)
    inter.Perform(gp_Lin(p0, inward), 1e-4, 1e9)
    if not inter.IsDone():
        return None
    best = None
    for i in range(1, inter.NbPnt() + 1):
        w = inter.WParameter(i)
        if w > 1e-3 and (best is None or w < best[0]):
            best = (w, inter.Pnt(i))
    if best is None:
        return None
    return best[0], p0, best[1]


def thickness_at(solid, face, p: gp_Pnt) -> Measure | None:
    r = wall_thickness(solid, face, p)
    if r is None:
        return None
    d, a, b = r
    return Measure("Et Kalınlığı", [("Kalınlık", _mm(d, 2))],
                   [(a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z())])


def min_distance(a, b) -> Measure | None:
    ext = BRepExtrema_DistShapeShape(a, b)
    if not ext.IsDone() or ext.NbSolution() == 0:
        return None
    p1, p2 = ext.PointOnShape1(1), ext.PointOnShape2(1)
    m = Measure("Mesafe", [("En Kısa Mesafe", _mm(ext.Value())),
                           ("dx", _mm(abs(p2.X() - p1.X()))),
                           ("dy", _mm(abs(p2.Y() - p1.Y()))),
                           ("dz", _mm(abs(p2.Z() - p1.Z())))],
                [(p1.X(), p1.Y(), p1.Z()), (p2.X(), p2.Y(), p2.Z())])
    return m
