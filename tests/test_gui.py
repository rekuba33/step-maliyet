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
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")))
    assert "Malzeme seçin" in w.lbl_summary.text()          # malzeme elle seçilmeli
    w.cmb_mat.setCurrentIndex(w.cmb_mat.findData("AL6061"))
    assert "Önerilen" in w.lbl_summary.text()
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
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_mil.step")))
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
    from stepmaliyet.gui import main_window as mw
    monkeypatch.setattr(mw.ThreadDialog, "exec", lambda self: 1)
    w = mw.MainWindow()
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")))
    w.cmb_mat.setCurrentIndex(w.cmb_mat.findData("AL6061"))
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
