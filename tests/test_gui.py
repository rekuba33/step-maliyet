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
