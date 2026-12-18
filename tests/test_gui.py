import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("STEPMALIYET_CONFIG_DIR", str(tmp_path))


def test_main_window_flow():
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")), analyse=True)
    assert w.cmb_mat.currentData() == "AL6061"              # varsayılan malzeme, ağaç hemen gelir
    assert "Önerilen" in w.lbl_summary.text()
    assert w.evaluation is not None and w.viewer.tree.stages
    before = w.evaluation.best.unit_cost
    w.tbl_corners.item(0, 0).setCheckState(w.tbl_corners.item(0, 0).checkState().__class__.Checked)
    assert w.evaluation.best.unit_cost > before
    w.settings.prices.machines["FREZE"].rate = 2000
    w._changed()
    assert w.dirty
    w.save_settings()
    assert not w.dirty
    w.dirty = False
    w.close()


def test_tree_and_thumbnail():
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui.main_window import MainWindow
    from stepmaliyet.gui import thumbs
    w = MainWindow()
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_mil.step")), analyse=True)
    w.cmb_mat.setCurrentIndex(w.cmb_mat.findData("C45"))
    pm = thumbs.render(w.part.geom.shape, (120, 80))
    assert not pm.isNull() and pm.width() == 120
    assert len(w.viewer.tree.stages) >= 3
    w.dirty = False
    w.close()


def test_add_threaded_hole(monkeypatch):
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui import main_window as mw, part_page
    monkeypatch.setattr(part_page.ThreadDialog, "exec", lambda self: 1)
    w = mw.MainWindow()
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")), analyse=True)
    w.part.rec.holes.append(__import__("copy").deepcopy(w.part.rec.holes[0]))
    w.part.rec.holes[-1].id = 99
    w._holes_changed()
    w.cmb_mat.setCurrentIndex(w.cmb_mat.findData("AL6061"))
    # ölçü araçları: biri açılınca diğer seçim modları kapanır, Esc kapatır
    p = w.page
    assert p.btn_measure.isEnabled() and p.btn_dist.isEnabled()
    p.cb_pick.setChecked(True)
    p.choose_measure_tool("thick")
    assert not p.cb_pick.isChecked() and p.btn_measure.isChecked() and p.viewer.measure_mode == "thick"
    assert p.btn_measure.text() == "Et Kalınlığı Ölç"
    p.btn_dist.click()
    assert p.viewer.measure_mode == "between" and not p.btn_measure.isChecked()
    p.close_measure()
    assert p.viewer.measure_mode is None and not p.btn_dist.isChecked()
    # çoklu seçim ve tek Değiştir düğmesi
    n = len(w.part.rec.holes)
    if n >= 2:
        w.tbl_holes.selectAll()
        assert w.btn_edit_holes.isEnabled() and str(n) in w.btn_edit_holes.text()
        monkeypatch.setattr(part_page.ThreadDialog, "result_values", lambda self: ("M6", 1.0, 5.0))
        w.btn_edit_holes.click()
        assert all(h.thread == "M6" and h.user_edited for h in w.part.rec.holes)
        monkeypatch.undo()
        monkeypatch.setattr(part_page.ThreadDialog, "exec", lambda self: 1)
    assert n >= 2 and w.tbl_holes.columnCount() == 8
    w.part.rec.holes.pop()
    h0 = w.part.rec.holes.pop()
    w._holes_changed()
    assert w.tbl_holes.rowCount() == 0
    w.btn_add_hole.setChecked(True)
    assert w.viewer.add_hole_mode
    w.on_face_for_hole(h0.faces[0])
    assert w.tbl_holes.rowCount() == 1 and w.part.rec.holes[0].thread == "M8"
    w.btn_add_hole.setChecked(False)
    w.dirty = False
    w.close()


def test_tabs_project_batch_currency(tmp_path):
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet import money
    from stepmaliyet.gui.main_window import MainWindow
    smp = resources.files("stepmaliyet.data.ornekler")
    w = MainWindow()
    w.load(str(smp.joinpath("ornek_cepli_blok.step")), analyse=True)
    w.cmb_mat.setCurrentIndex(w.cmb_mat.findData("AL6061"))
    p1 = w.page
    p2 = w.new_analysis()
    assert w.docs.count() == 2 and w.page is p2
    p2.load(str(smp.joinpath("ornek_mil.step")), analyse=True)
    p2.cmb_mat.setCurrentIndex(p2.cmb_mat.findData("C45"))
    assert w.docs.tabText(1) == "ornek_mil" and p1.evaluation and p2.evaluation
    assert "Alodin Kaplama" in [c.text() for c in p2.extra_checks.values()]
    assert any(o.tool for o in p2.current_result().route.ops)
    # tablo seçimi deliği vurgular
    p2.tbl_holes.selectRow(0)
    assert p2.viewer._hl_hole == p2.part.rec.holes[0].id
    # analiz kaydet / aç
    p2.part.rec.holes[0].set_thread("M10", 1.0, 8.0)
    proj = tmp_path / "mil.smaliyet"
    p2.save_project(str(proj))
    p3 = w.new_analysis()
    p3.open_project(str(proj))
    assert p3.part.rec.holes[0].thread == "M10" and p3.part.rec.holes[0].thread_len == 8.0
    assert p3.cmb_mat.currentData() == "C45"
    # toplu rapor
    out = tmp_path / "toplu.pdf"
    w.write_batch([p1, p2], str(out))
    assert out.stat().st_size > 5000
    # para birimi
    tl_text = p1.tbl_routes.item(0, 3).text()
    w.set_currency("EUR")
    assert p1.tbl_routes.item(0, 3).text().endswith("€") and tl_text.endswith("$")   # varsayılan dolar
    w.set_currency("TL")
    w.set_report_format("xlsx")
    assert p1.btn_report.text() == "Rapor Oluştur" and "Excel" in p1.btn_report.toolTip()
    out2 = tmp_path / "toplu.xlsx"
    w.write_batch([p1, p2], str(out2))
    from openpyxl import load_workbook
    assert len(load_workbook(out2).sheetnames) == 3
    w.dirty = False
    w.close()
    money.set_currency("TL")


def test_corner_button_done_and_remove():
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    p = w.page
    p.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")), analyse=True)
    p.cb_pick.click()
    assert p.cb_pick.isChecked() and p.viewer.btn_done.isVisibleTo(p.viewer)
    assert "✓" in p.lbl_task.text()
    p.cb_pick.click()                     # tekrar basmak kapatmaz
    assert p.cb_pick.isChecked()
    p.viewer.btn_done.click()             # ✓ ile biter
    assert not p.cb_pick.isChecked() and not p.viewer.btn_done.isVisibleTo(p.viewer)
    # elle eklenen köşeye tekrar tıklamak onu kaldırır
    from stepmaliyet.recognition import corner_from_edge
    G, R = p.part.geom, p.part.rec
    known = {c.edge for c in R.corners}
    c = next(c for c in (corner_from_edge(G, R, e.index) for e in G.edges if e.index not in known) if c)
    n = len(R.corners)
    p.on_edge_for_corner(c.edge)
    assert len(R.corners) == n + 1
    p.on_corner_clicked(R.corners[-1].id)
    assert len(R.corners) == n
    p.win.dirty = False
    w.close()


def test_turkish_buttons_and_menu_names():
    from PySide6.QtWidgets import QApplication, QDialogButtonBox
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui import tr
    assert tr.install(app)
    bb = QDialogButtonBox(QDialogButtonBox.Yes | QDialogButtonBox.No | QDialogButtonBox.Cancel)
    texts = {b.text().replace("&", "") for b in bb.buttons()}
    assert {"Evet", "Hayır"} <= texts
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    names = [a.text() for m in w.menuBar().actions() for a in m.menu().actions()]
    assert "Maliyet Analizi Aç..." in names and not any("(PDF)" in n for n in names)
    w.dirty = False
    w.close()


def test_alternative_process_popup_changes_route():
    from importlib import resources
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()            # offscreen: 3B pencere gösterilmez (OCC X penceresi ister)
    p = w.page
    p.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")), analyse=True)
    i = next(k for k, s in enumerate(p.stages) if s.kind == "proses")
    p.on_tree_process(i, QPoint(300, 200))
    pop = p._alt_popup
    assert pop.isVisible() and len(pop._rects) == len(p.stages[i].alternatives) >= 2
    other = next(a for a in pop.alts if not a.current)
    pop.chosen.emit(other.name)
    pop.close()
    assert p.current_result().route.name == other.name
    w.dirty = False
    w.close()


def test_breakdown_tab_follows_route_recent_and_price_tabs(tmp_path):
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet import settings as setmod
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    p = w.page
    step = str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step"))
    p.load(step, analyse=True)
    assert setmod.load_recent()[0].endswith("ornek_cepli_blok.step")
    w._fill_recent()
    assert any("ornek_cepli_blok" in a.text() for a in w.menu_recent.actions())
    names = [p.tabs.tabText(i) for i in range(p.tabs.count())]
    assert "Maliyet Kırılımı" in names
    other = p.evaluation.results[1]
    p.route_name = other.route.name
    p.select_route_row()
    assert other.route.name in p.grp_qty.title()
    q = p.sp_qty.value()
    row = next(r for r in range(p.tbl_qty.rowCount()) if p.tbl_qty.item(r, 0).text() == str(q))
    from stepmaliyet.gui.common import tl
    assert p.tbl_qty.item(row, 1).text() == tl(other.unit_cost)
    tabs = [w.prices_panel.price_tabs.tabText(i) for i in range(w.prices_panel.price_tabs.count())]
    assert tabs == ["Genel", "Malzemeler", "Tezgahlar", "Ek Giderler", "Hesap Parametreleri"]
    w.dirty = False
    w.close()


def test_dark_theme_and_splash():
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QPalette
    app = QApplication.instance() or QApplication([])
    from stepmaliyet import settings as setmod
    from stepmaliyet.gui import theme
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    w.set_theme("koyu")
    assert theme.is_dark() and app.palette().color(QPalette.Window).lightness() < 80
    assert setmod.load().theme == "koyu"                 # seçim hemen kaydedildi
    assert w.theme_actions["koyu"].isChecked()
    w.set_theme("acik")
    assert not theme.is_dark() and app.palette().color(QPalette.Window).lightness() > 180
    from stepmaliyet.gui.splash import Splash
    s = Splash("0.5.0")
    p0 = s.rocket_pos(0.0)
    p1 = s.rocket_pos(1.5)
    assert p1.y() < p0.y()                               # füze aşağıdan yukarı çıkar
    s._tick()
    s.close()
    w.dirty = False
    w.close()


def test_open_shows_model_then_analyse_and_assembly_choice(tmp_path):
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet import geometry
    from stepmaliyet.gui.main_window import MainWindow
    # iki katılı montaj dosyası
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCP.gp import gp_Trsf, gp_Vec
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    ex = resources.files("stepmaliyet.data.ornekler")
    a = geometry.read_step(str(ex.joinpath("ornek_cepli_blok.step")))
    b = geometry.read_step(str(ex.joinpath("ornek_mil.step")))
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(300, 0, 0))
    comp = geometry.combine([a, BRepBuilderAPI_Transform(b, t, True).Shape()])
    wr = STEPControl_Writer()
    wr.Transfer(comp, STEPControl_AsIs)
    path = str(tmp_path / "montaj.step")
    wr.Write(path)
    w = MainWindow()
    p = w.page
    asked = {}

    def fake_ask(names, vols, checked=None):
        asked["n"] = len(names)
        return [0]                       # yalnız blok kalsın
    p.ask_bodies = fake_ask
    p.load(path)
    assert asked["n"] == 2 and p.part is None and p.evaluation is None
    assert p.btn_analyse.isEnabled() and not p.btn_report.isEnabled()   # analizden önce rapor pasif
    assert not p.cb_labels.isChecked()                                   # diş etiketleri kapalı
    p.run_analysis()
    assert p.part is not None and p.evaluation is not None and p.btn_report.isEnabled()
    assert p.part.rec.part_class == "prizmatik" and p.part.bodies == [0]
    assert not p.btn_analyse.isEnabled()
    w.dirty = False
    w.close()
