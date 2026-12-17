"""OpenCascade ile STEP okuma ve düşük seviyeli geometri sorguları."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp, BRepGProp_Face
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepOffset import BRepOffset_Analyse
from OCP.Bnd import Bnd_Box, Bnd_OBB
from OCP.ChFiDS import ChFiDS_TypeOfConcavity
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.GeomAbs import GeomAbs_CurveType, GeomAbs_SurfaceType
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_ReturnStatus
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_SOLID, TopAbs_VERTEX, TopAbs_ON
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Shape
from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape, TopTools_IndexedMapOfShape
from OCP.gp import gp_Pnt, gp_Vec

ST = GeomAbs_SurfaceType
REVOLUTION_TYPES = {ST.GeomAbs_Cylinder: "silindir", ST.GeomAbs_Cone: "koni",
                    ST.GeomAbs_Sphere: "küre", ST.GeomAbs_Torus: "torus"}


class StepReadError(Exception):
    pass


def read_step(path: str) -> TopoDS_Shape:
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(path))
    if status != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise StepReadError(f"STEP dosyası okunamadı: {path}")
    reader.TransferRoots()
    shape = reader.OneShape()
    if shape.IsNull():
        raise StepReadError("STEP dosyasında geometri bulunamadı")
    return shape


def solids_of(shape: TopoDS_Shape) -> list[TopoDS_Shape]:
    out = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        out.append(TopoDS.Solid_s(exp.Current()))
        exp.Next()
    return out


def volume(shape) -> float:
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, p)
    return abs(p.Mass())


def area(shape) -> float:
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, p)
    return p.Mass()


def _v(p) -> np.ndarray:
    return np.array([p.X(), p.Y(), p.Z()], dtype=float)


@dataclass
class FaceInfo:
    index: int
    stype: str                      # plane, cylinder, cone, sphere, torus, freeform, other
    area: float
    normal: np.ndarray | None = None        # düzlem için dış normal
    origin: np.ndarray | None = None        # düzlem noktası veya eksen noktası
    axis: np.ndarray | None = None          # dönel yüzey ekseni
    radius: float | None = None
    internal: bool | None = None            # silindir: içbükey (delik) mi
    span: float | None = None               # silindir açısal genişlik (rad)
    vrange: tuple[float, float] | None = None   # eksen boyunca kapsam (eksen noktasına göre)
    center: np.ndarray | None = None        # yüz ağırlık merkezi
    perimeter: float = 0.0

    @property
    def width(self) -> float:
        """Şerit genişliği tahmini (pah tespiti için)."""
        return 2 * self.area / self.perimeter if self.perimeter > 0 else 1e9


@dataclass
class EdgeInfo:
    index: int
    is_line: bool
    length: float
    concavity: str                  # convex, concave, tangent, other
    faces: tuple[int, ...]
    p1: np.ndarray
    p2: np.ndarray
    mid: np.ndarray
    direction: np.ndarray | None = None
    vertices: tuple[int, int] = (0, 0)


@dataclass
class Geometry:
    shape: TopoDS_Shape
    volume: float
    area: float
    faces: list[FaceInfo]
    edges: list[EdgeInfo]
    points: np.ndarray                      # tesselasyon düğümleri
    aabb_min: np.ndarray
    aabb_max: np.ndarray
    obb_center: np.ndarray
    obb_axes: np.ndarray                    # 3x3, satırlar eksen
    obb_half: np.ndarray
    face_map: TopTools_IndexedMapOfShape = field(repr=False)
    edge_map: TopTools_IndexedMapOfShape = field(repr=False)
    vertex_edges: dict[int, list[int]] = field(default_factory=dict, repr=False)
    vertex_pos: dict[int, np.ndarray] = field(default_factory=dict, repr=False)

    def face_shape(self, idx: int):
        return TopoDS.Face_s(self.face_map.FindKey(idx))

    def edge_shape(self, idx: int):
        return TopoDS.Edge_s(self.edge_map.FindKey(idx))

    def is_inside(self, p: np.ndarray, tol: float = 1e-4) -> bool:
        c = BRepClass3d_SolidClassifier(self.shape, gp_Pnt(*map(float, p)), tol)
        return c.State() in (TopAbs_IN, TopAbs_ON)


def _face_info(idx: int, face) -> FaceInfo:
    ad = BRepAdaptor_Surface(face, True)
    t = ad.GetType()
    a = area(face)
    u0, u1, v0, v1 = ad.FirstUParameter(), ad.LastUParameter(), ad.FirstVParameter(), ad.LastVParameter()
    um, vm = (u0 + u1) / 2, (v0 + v1) / 2
    pnt, vec = gp_Pnt(), gp_Vec()
    try:
        BRepGProp_Face(face).Normal(um, vm, pnt, vec)
        n = _v(vec)
        nn = np.linalg.norm(n)
        n = n / nn if nn > 0 else None
    except Exception:  # noqa: BLE001
        n = None
    gp = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, gp)
    center = _v(gp.CentreOfMass())
    per = 0.0
    ex = TopExp_Explorer(face, TopAbs_EDGE)
    while ex.More():
        try:
            per += GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(TopoDS.Edge_s(ex.Current())))
        except Exception:  # noqa: BLE001
            pass
        ex.Next()
    fi = FaceInfo(index=idx, stype="other", area=a, center=center, perimeter=per)
    if t == ST.GeomAbs_Plane:
        fi.stype = "plane"
        fi.normal = n
        fi.origin = _v(ad.Plane().Location())
    elif t in REVOLUTION_TYPES:
        fi.stype = {ST.GeomAbs_Cylinder: "cylinder", ST.GeomAbs_Cone: "cone",
                    ST.GeomAbs_Sphere: "sphere", ST.GeomAbs_Torus: "torus"}[t]
        if t == ST.GeomAbs_Cylinder:
            g = ad.Cylinder()
            fi.radius = g.Radius()
        elif t == ST.GeomAbs_Cone:
            g = ad.Cone()
            fi.radius = g.RefRadius()
        elif t == ST.GeomAbs_Sphere:
            g = ad.Sphere()
            fi.radius = g.Radius()
        else:
            g = ad.Torus()
            fi.radius = g.MajorRadius()
        ax = g.Axis() if t != ST.GeomAbs_Sphere else g.Position().Axis()
        fi.axis = _v(ax.Direction())
        fi.origin = _v(ax.Location())
        if t in (ST.GeomAbs_Cylinder, ST.GeomAbs_Cone):
            fi.span = abs(u1 - u0)
            if n is not None:
                p = _v(pnt)
                rel = p - fi.origin
                foot = fi.origin + np.dot(rel, fi.axis) * fi.axis
                w = foot - p
                fi.internal = bool(np.dot(n, w) > 0)
        # eksen boyunca kapsam: yüzeyi örnekle
        zs = []
        for uu in np.linspace(u0, u1, 5):
            for vv in np.linspace(v0, v1, 5):
                q = _v(ad.Value(float(uu), float(vv)))
                zs.append(float(np.dot(q - fi.origin, fi.axis)))
        fi.vrange = (min(zs), max(zs))
    elif t in (ST.GeomAbs_BSplineSurface, ST.GeomAbs_BezierSurface, ST.GeomAbs_OffsetSurface,
               ST.GeomAbs_SurfaceOfRevolution, ST.GeomAbs_SurfaceOfExtrusion):
        fi.stype = "freeform"
        fi.normal = n
    return fi


def analyse(shape: TopoDS_Shape, mesh_deflection: float | None = None) -> Geometry:
    vol = volume(shape)
    ar = area(shape)
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    diag = math.dist((xmin, ymin, zmin), (xmax, ymax, zmax))

    obb = Bnd_OBB()
    BRepBndLib.AddOBB_s(shape, obb, True, True, False)
    obb_axes = np.array([_v(obb.XDirection()), _v(obb.YDirection()), _v(obb.ZDirection())])
    obb_half = np.array([obb.XHSize(), obb.YHSize(), obb.ZHSize()])
    obb_center = _v(obb.Center())

    fmap = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, fmap)
    faces = [_face_info(i, TopoDS.Face_s(fmap.FindKey(i))) for i in range(1, fmap.Extent() + 1)]

    # tesselasyon noktaları
    defl = mesh_deflection or max(diag / 400.0, 0.01)
    BRepMesh_IncrementalMesh(shape, defl, False, 0.3, True)
    pts = []
    for i in range(1, fmap.Extent() + 1):
        f = TopoDS.Face_s(fmap.FindKey(i))
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            continue
        tr = loc.Transformation()
        for k in range(1, tri.NbNodes() + 1):
            p = tri.Node(k).Transformed(tr)
            pts.append((p.X(), p.Y(), p.Z()))
    points = np.array(pts) if pts else np.zeros((0, 3))

    # kenarlar ve içbükeylik
    emap = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, emap)
    vmap = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(shape, TopAbs_VERTEX, vmap)
    ef = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ef)
    try:
        an = BRepOffset_Analyse(shape, 0.01)
    except Exception:  # noqa: BLE001
        an = None
    edges: list[EdgeInfo] = []
    vertex_edges: dict[int, list[int]] = {}
    vertex_pos: dict[int, np.ndarray] = {}
    for i in range(1, emap.Extent() + 1):
        e = TopoDS.Edge_s(emap.FindKey(i))
        if BRep_Tool.Degenerated_s(e):
            continue
        c = BRepAdaptor_Curve(e)
        f0, f1 = c.FirstParameter(), c.LastParameter()
        try:
            length = GCPnts_AbscissaPoint.Length_s(c)
        except Exception:  # noqa: BLE001
            length = 0.0
        p1, p2, pm = _v(c.Value(f0)), _v(c.Value(f1)), _v(c.Value((f0 + f1) / 2))
        is_line = c.GetType() == GeomAbs_CurveType.GeomAbs_Line
        d = _v(c.Line().Direction()) if is_line else None
        conc = "other"
        if an is not None:
            try:
                lst = an.Type(e)
                if lst.Size() > 0:
                    tt = lst.First().Type()
                    conc = {ChFiDS_TypeOfConcavity.ChFiDS_Concave: "concave",
                            ChFiDS_TypeOfConcavity.ChFiDS_Convex: "convex",
                            ChFiDS_TypeOfConcavity.ChFiDS_Tangential: "tangent"}.get(tt, "other")
            except Exception:  # noqa: BLE001
                pass
        fidx = []
        if ef.Contains(e):
            for fs in ef.FindFromKey(e):
                j = fmap.FindIndex(fs)
                if j and j not in fidx:
                    fidx.append(j)
        v1 = TopExp.FirstVertex_s(e)
        v2 = TopExp.LastVertex_s(e)
        i1, i2 = vmap.FindIndex(v1), vmap.FindIndex(v2)
        for vi, pp in ((i1, p1), (i2, p2)):
            vertex_edges.setdefault(vi, []).append(i)
            vertex_pos.setdefault(vi, pp)
        edges.append(EdgeInfo(index=i, is_line=is_line, length=length, concavity=conc, faces=tuple(fidx),
                              p1=p1, p2=p2, mid=pm, direction=d, vertices=(i1, i2)))

    return Geometry(shape=shape, volume=vol, area=ar, faces=faces, edges=edges, points=points,
                    aabb_min=np.array([xmin, ymin, zmin]), aabb_max=np.array([xmax, ymax, zmax]),
                    obb_center=obb_center, obb_axes=obb_axes, obb_half=obb_half,
                    face_map=fmap, edge_map=emap, vertex_edges=vertex_edges, vertex_pos=vertex_pos)
