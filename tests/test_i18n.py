"""Dil seçeneği: Türkçe kaynak metinlerin İngilizceye çevrilmesi."""
import pytest

from stepmaliyet import i18n


@pytest.fixture
def en():
    i18n.set_lang("en")
    yield
    i18n.set_lang("tr")


def test_turkish_is_identity():
    i18n.set_lang("tr")
    assert i18n.t("Analiz Et") == "Analiz Et" and i18n.num(1234.5, 2) == "1.234,50"


def test_exact_templates_and_numbers(en):
    t = i18n.t
    assert t("Analiz Et") == "Analyze" and t("Rapor Oluştur") == "Create Report"
    assert t("KABA BOŞALTMA".title()) == "Roughing"                    # büyük/küçük harf duyarsız
    assert t("22,3 dk/Parça · 2 Bağlama") == "22.3 min/Part · 2 Setups"
    assert t("12'lik Parmak Freze + 6'lık Parmak Freze") == "Ø12 End Mill + Ø6 End Mill"
    assert t("1 delik (1 dişli), 4 keskin iç köşe") == "Holes: 1 (1 threaded), Sharp inner corners: 4"
    assert t("Alüminyum 6061-T6 (AL6061)") == "Aluminum 6061-T6 (AL6061)"
    assert t("Hammadde (0,46 kg ham, %5 fire)") == "Raw Material (0.46 kg raw, 5% scrap)"
    assert t(t("Analiz Et")) == "Analyze"                                  # iki kez çevirmek bozmaz
    assert i18n.num(1234.5, 2) == "1,234.50"


def test_gui_language_switch(tmp_path, monkeypatch):
    from importlib import resources
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from stepmaliyet.gui.main_window import MainWindow
    w = MainWindow()
    w.load(str(resources.files("stepmaliyet.data.ornekler").joinpath("ornek_cepli_blok.step")), analyse=True)
    p = w.page
    w.set_language("en")
    assert p.tabs.tabText(0) == "Part and Cost" and p.btn_report.text() == "Create Report"
    assert w.menuBar().actions()[0].text() == "File"
    assert p.tbl_routes.horizontalHeaderItem(0).text() == "Route"
    w.set_language("tr")
    assert p.tabs.tabText(0) == "Parça ve Maliyet" and w.menuBar().actions()[0].text() == "Dosya"
    assert p.tbl_routes.horizontalHeaderItem(0).text() == "Rota"
    w.dirty = False
    w.close()
