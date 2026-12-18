"""Madde 7-8-9: derin cepte küçük takım, takım aşınma/kırılma payı, adetli kalibrasyon."""
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

from stepmaliyet import calibration
from stepmaliyet.analysis import analyse_file
from stepmaliyet.process import ld_factor
from stepmaliyet.settings import Settings


def _pocket_part(tmp_path, depth):
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    box = BRepPrimAPI_MakeBox(80, 80, 60).Shape()
    cut = BRepPrimAPI_MakeBox(gp_Pnt(25, 25, 60 - depth), gp_Pnt(55, 55, 61)).Shape()
    s = BRepAlgoAPI_Cut(box, cut).Shape()
    p = tmp_path / f"cep_{depth}.step"
    w = STEPControl_Writer()
    w.Transfer(s, STEPControl_AsIs)
    assert w.Write(str(p)) == IFSelect_RetDone
    return str(p)


def _tool_line(res):
    return sum(v for k, v in res.extras if k.startswith("Takım Aşınması"))


def test_ld_factor():
    assert ld_factor(2) == 1.0 and ld_factor(3) == 1.0
    assert 0.6 < ld_factor(4) < 0.7 and ld_factor(8) < 0.25


def test_deep_pocket_costs_more(tmp_path):
    st = Settings()
    out = {}
    for d in (10, 45):
        pa = analyse_file(_pocket_part(tmp_path, d), st)
        ev = pa.evaluate(st, "AL6061", 10)
        r = next(x for x in ev.results if x.route.machines == ["DIK"])
        rest = [o for o in r.route.ops if o.name.startswith("Kalan Malzeme")]
        assert rest, [o.name for o in r.route.ops]
        out[d] = (r, rest[0])
    shallow, deep = out[10], out[45]
    assert deep[1].minutes > 3 * shallow[1].minutes        # küçük takımla derin köşe çok daha yavaş
    assert "L/D" in deep[1].detail
    assert _tool_line(deep[0]) > 1.5 * _tool_line(shallow[0])   # kırılma payı derinlikle artar
    # takım gideri adetle doğru orantılı: parça başı sabit, toplamda artar
    assert _tool_line(deep[0]) > 0


def test_calibration_learns_setup_factor_from_quantities():
    from stepmaliyet.prices import default_pricebook
    pb = default_pricebook()
    base = {"material": "AL6061", "route": "Dik İşleme", "stock_volume": 1e5, "part_volume": 5e4,
            "part_area": 1e4, "corners_sharp": 0, "extras": [], "tool_tl": 0.0,
            "raw_run_min": {"DIK": 20.0}, "setup_min": {"DIK": 60.0}}
    rate = pb.machine_tl_per_hour("DIK")
    from stepmaliyet.cost import material_cost
    mat = material_cost(1e5, pb.materials["AL6061"], pb)[1]
    capak = pb.to_tl(pb.extras["CAPAK"].amount, pb.extras["CAPAK"].unit) if "CAPAK" in pb.extras else 0
    def known(q, ks=0.4, kr=1.0):    # gerçek: hazırlık programın sandığının %40'ı
        return mat + capak + ks * 60 / 60 * rate / q + kr * 20 * pb.machines["DIK"].factor / 60 * rate
    samples = [dict(base, name="A", qty=100, known_unit=known(100)), dict(base, name="B", qty=2, known_unit=known(2))]
    res = calibration.fit(samples, pb)
    assert abs(res.factors["_SETUP"] - 0.4) < 0.08, res.factors
    assert res.err_after < res.err_before and res.err_after < 0.03
