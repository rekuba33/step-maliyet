"""0.7: teknik resim toleransları, ölçüm maliyeti, üretilebilirlik, işlem başına talaş, adaptif boşaltma."""
import os
from importlib import resources

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

DATA = resources.files("stepmaliyet.data.ornekler")


@pytest.fixture(autouse=True)
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("STEPMALIYET_CONFIG_DIR", str(tmp_path))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _pa(name="ornek_cepli_blok.step"):
    from stepmaliyet.analysis import analyse_file
    from stepmaliyet.settings import load
    s = load()
    return analyse_file(str(DATA.joinpath(name)), s), s


def test_iso286_and_general():
    from stepmaliyet import drawing as D
    lo, hi = D.iso286(10, "H", 7)
    assert lo == pytest.approx(0) and hi == pytest.approx(0.015)
    lo, hi = D.iso286(20, "h", 6)
    assert lo == pytest.approx(-0.013) and hi == pytest.approx(0)
    lo, hi = D.iso286(10, "g", 6)
    assert lo == pytest.approx(-0.014) and hi == pytest.approx(-0.005)
    assert D.general_tol(50, "m") == pytest.approx(0.3)
    assert D.general_tol(5, "f") == pytest.approx(0.05)


@pytest.mark.parametrize("text,kind,band,count", [
    ("Ø10 H7", "fit", 0.015, 1),
    ("4x Ø6,5 ±0,1", "dia", 0.2, 4),
    ("25 +0,1 -0,05", "lin", 0.15, 1),
    ("40 +0,05/0", "lin", 0.05, 1),
    ("⌖ Ø0,05 A B", "gdt", 0.05, 1),
    ("// 0,02 A", "gdt", 0.02, 1),
    ("M10x1,5-6H", "thread", 0.1, 1),
    ("Ra 0,8", "ra", None, 1),
])
def test_parse_one(text, kind, band, count):
    from stepmaliyet import drawing as D
    t = D.parse_one(text, 1)
    assert t is not None and t.kind == kind and t.count == count
    if band is None:
        assert t.band is None
    else:
        assert t.band == pytest.approx(band, abs=1e-6)


def test_methods():
    from stepmaliyet import drawing as D
    m = lambda s: D.auto_method(D.parse_one(s, 1))  # noqa: E731
    assert m("100 ±0,1") == "kumpas"
    assert m("25 ±0,02") == "mikrometre"
    assert m("25 ±0,005") == "cmm"
    assert m("⌓ 0,05 A") == "cmm"
    assert m("⏥ 0,05") == "komparator"
    assert m("M8-6H") == "dis_mastar"
    assert m("Ra 0,8") == "puruz" and m("Ra 6,3") == "gorsel"
    t = D.parse_one("Ø10 H7", 1)
    t.hole = True
    assert D.auto_method(t) == "tampon"
    ex, why = D.extra_minutes(t)
    assert ex > 0 and "rayba" in why


def test_read_sample_pdf_and_match():
    _app()
    from stepmaliyet import drawing as D
    dr = D.read_pdf(str(DATA.joinpath("ornek_cepli_blok.pdf")))
    assert dr.readable and dr.general == "m" and dr.general_found
    kinds = sorted(t.kind for t in dr.tols)
    assert kinds.count("gdt") == 3 and kinds.count("ra") == 2 and "thread" in kinds
    assert all(t.rect for t in dr.tols)
    assert [t.id for t in dr.tols] == list(range(1, len(dr.tols) + 1))
    pa, _ = _pa()
    D.match(dr, pa)
    feats = {t.text: t.feature for t in dr.tols}
    assert feats["100 ±0,1"].startswith("Dış Ölçü")
    th = next(t for t in dr.tols if t.kind == "thread")
    assert th.hole_ids == [1]
    # kaydet / aç
    d2 = D.Drawing.from_dict(dr.to_dict())
    assert len(d2.tols) == len(dr.tols) and d2.tols[0].rect == dr.tols[0].rect


def test_drawing_adds_quality_cost_and_cmm_amortises():
    _app()
    from stepmaliyet import drawing as D
    pa, s = _pa()
    base = pa.evaluate(s, "AL6061", 10).results[0].unit_cost
    pa.drawing = D.read_pdf(str(DATA.joinpath("ornek_cepli_blok.pdf")))
    D.match(pa.drawing, pa)

    def cmm(q):
        r = pa.evaluate(s, "AL6061", q).results[0]
        return dict(r.extras).get("CMM Ölçümü (Programlama Dahil)", 0), r.unit_cost
    c1, u1 = cmm(1)
    c10, u10 = cmm(10)
    c100, _ = cmm(100)
    assert u10 > base
    assert c1 > c10 > c100 > 0


def test_step_pmi():
    from stepmaliyet import drawing as D
    tols = D.read_pmi(str(DATA.joinpath("nist_ftc_10_asme1_ap242-e2.stp")))
    assert len(tols) > 20
    assert any(t.kind == "gdt" and t.gdt == "position" for t in tols)
    assert any(t.kind in ("lin", "dia") and t.band and t.band > 0 for t in tols)
    assert D.read_pmi(str(DATA.joinpath("ornek_mil.step"))) == []


def test_manufacturability_internal_void():
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt
    from stepmaliyet import geometry, recognition, manufacturability as M
    from stepmaliyet.analysis import PartAnalysis
    from stepmaliyet.settings import load
    s = load()
    box = BRepPrimAPI_MakeBox(40, 40, 40).Shape()
    void = BRepAlgoAPI_Cut(box, BRepPrimAPI_MakeSphere(gp_Pnt(20, 20, 20), 8).Shape()).Shape()
    for shape, expect in ((box, M.CNC), (void, M.NOT_CNC)):
        G = geometry.analyse(shape)
        R = recognition.recognise(G, s.prices, s.params)
        c = M.check(PartAnalysis(path="x.step", geom=G, rec=R))
        assert c.status == expect, c.items
    pa, _ = _pa()
    assert M.check(pa).is_cnc


@pytest.mark.parametrize("name", ["ornek_cepli_blok.step", "ornek_mil.step"])
def test_each_op_removes_chips(name):
    from stepmaliyet import stages
    pa, s = _pa(name)
    route = pa.routes_for(s, "AL6061")[0]
    vols = []
    for k in range(len(route.ops)):
        shp = stages.op_state(pa, route, k)
        assert shp is not None
        vols.append(stages._volume(shp))
        rm = stages.op_removed(pa, route, k)
        assert rm is not None and stages._volume(rm) > 1.0, route.ops[k].name
    assert all(a > b for a, b in zip(vols, vols[1:]))           # her işlemde hacim azalır
    assert vols[-1] == pytest.approx(pa.geom.volume, rel=0.01)  # son hal = bitmiş parça


def test_adaptive_and_peck():
    from stepmaliyet import process as P
    assert P.adaptive_factor(5, 12) == 1.0          # sığ cep: fark yok
    assert P.adaptive_factor(18, 12) == pytest.approx(1 / 1.26, rel=1e-3)
    assert P.adaptive_factor(100, 6) == pytest.approx(0.6)
    t2 = P._drill_minutes(6, 12, 80, 8000, 1.0)
    t4 = P._drill_minutes(6, 24, 80, 8000, 1.0)
    assert t4 > 2 * (t2 - 0.15) * 1.2


def test_gui_drop_zone_drawing_tab_and_theme():
    app = _app()
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()            # OCC ekran dışı: show() çağrılmaz
    p = w.page
    assert not p.viewer.drop.isHidden()
    p.on_file_chosen("step", str(DATA.joinpath("ornek_cepli_blok.step")))
    assert p.viewer.drop.isHidden()
    p.run_analysis()
    assert p.mfg is not None and p.mfg.is_cnc and not p.lbl_mfg.isHidden()
    base = p.evaluation.results[0].unit_cost
    p.on_file_chosen("pdf", str(DATA.joinpath("ornek_cepli_blok.pdf")))
    assert p.drawing_panel.dr is not None and p.drawing_panel.tbl.rowCount() == len(p.drawing_panel.dr.tols)
    assert p.evaluation.results[0].unit_cost > base
    assert "(10)" in p.subtabs.tabText(1)
    st = p.state()
    assert st["drawing"]["tols"]
    p.drawing_panel.remove()
    assert p.evaluation.results[0].unit_cost == pytest.approx(base)
    # tema: koyuda açılan ölçü penceresi açık temada açık renk olur
    w.set_theme("koyu")
    p.viewer.pop.show_text("Test", "x")
    w.set_theme("acik")
    app.processEvents()
    img = p.viewer.pop.grab().toImage()
    assert img.pixelColor(img.width() // 2, 3).lightness() > 200
    w.dirty = False
    w.close()


def test_parse_messy_pdf_text():
    """Gerçek resimlerdeki satır sonları ve tireler okumayı bozmamalı (\"-\\r\\n3\" hatası)."""
    from stepmaliyet import drawing as D
    txt = ("SHEET 1 OF 2 -\r\n3\r\nREV -\r\n12 - \r\n4\r\nDATE 18-12-2026\r\nØ12 H7\r\n"
           "45 ±0,1\r\n30 +0,2\r\n-0,1\r\nSCALE 1:2\r\n- \r\n+\r\n")
    tols, _ = D.parse_text(txt)
    texts = [t.text for t in tols]
    assert "Ø12 H7" in texts and "45 ±0,1" in texts
    assert all(t.band is None or t.band < 1 for t in tols)


def test_drop_cards_wait_then_open_both():
    """Giriş kartı: dosya hemen açılmaz; ikisi de yüklenince birlikte açılır, tikle tek başına açılır."""
    import time
    app = _app()
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    p = w.page
    dz = p.viewer.drop

    def wait(cond, t=5):
        end = time.time() + t
        while time.time() < end and not cond():
            app.processEvents()
            time.sleep(0.01)

    assert p.stage_file("step", str(DATA.joinpath("ornek_cepli_blok.step")))
    wait(lambda: dz.cards["step"].ready)
    assert getattr(p, "shape", None) is None and not dz.cards["step"].btn.isHidden()   # bekliyor, tik çıktı
    assert p.stage_file("pdf", str(DATA.joinpath("ornek_cepli_blok.pdf")))
    wait(lambda: getattr(p, "shape", None) is not None)
    assert p.shape is not None and p.drawing_panel.dr is not None and dz.isHidden()
    # ikinci sekme: yalnız STEP, tikle aç
    p2 = w.new_analysis()
    assert p2.stage_file("step", str(DATA.joinpath("ornek_cepli_blok.step")))
    wait(lambda: p2.viewer.drop.cards["step"].ready)
    p2.viewer.drop.cards["step"].btn.click()
    assert p2.shape is not None and p2.drawing_panel.dr is None
    w.dirty = False
    w.close()
