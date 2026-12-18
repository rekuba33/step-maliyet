from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from stepmaliyet import measure as M


def _part():
    box = BRepPrimAPI_MakeBox(100, 60, 20).Shape()
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(30, 30, -1), gp_Dir(0, 0, 1)), 5, 30).Shape()
    s = BRepAlgoAPI_Cut(box, cyl).Shape()
    faces, edges = [], []
    ex = TopExp_Explorer(s, TopAbs_FACE)
    while ex.More():
        faces.append(TopoDS.Face_s(ex.Current()))
        ex.Next()
    ex = TopExp_Explorer(s, TopAbs_EDGE)
    while ex.More():
        edges.append(ex.Current())
        ex.Next()
    return s, faces, edges


def _plane_at_z(faces, z):
    for f in faces:
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Plane and abs(a.Plane().Axis().Direction().Z()) > 0.9 \
                and abs(a.Plane().Location().Z() - z) < 1e-6:
            return f


def test_item_thickness_distance():
    s, faces, edges = _part()
    cyl = next(f for f in faces if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder)
    m = M.measure_item(cyl)
    assert dict(m.rows)["Çap"] == "10,000 mm" and "Delik" in m.title
    circ = [M.measure_item(e) for e in edges]
    assert any(c and c.title == "Daire Kenarı" and dict(c.rows)["Yarıçap"] == "5,000 mm" for c in circ)
    top, bot = _plane_at_z(faces, 20), _plane_at_z(faces, 0)
    t = M.thickness_at(s, top, gp_Pnt(70, 30, 20))
    assert t.rows[0][1] == "20,00 mm"
    # delik duvarından yan yüze et kalınlığı: x=30-5=25 noktasından -x yönünde 25 mm
    t2 = M.thickness_at(s, cyl, gp_Pnt(25, 30, 10))
    assert t2.rows[0][1] == "25,00 mm"
    d = M.min_distance(top, bot)
    rows = dict(d.rows)
    assert rows["En Kısa Mesafe"] == "20,000 mm" and rows["dz"] == "20,000 mm" and rows["dx"] == "0,000 mm"
