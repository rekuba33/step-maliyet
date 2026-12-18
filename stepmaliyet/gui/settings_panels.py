"""Tüm parçaları ilgilendiren ayar pencereleri: Maliyetler ve Kalibrasyon."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from .. import calibration, prices as pricemod, settings as setmod
from ..analysis import analyse_file
from ..prices import Extra, Machine, Material
from ..process import MACHINE_NAMES
from ..settings import MODE_MANUAL
from . import theme
from .common import _item, _table, num, tl
from .dialogs import FieldDialog, SampleDialog



CURS = ["USD", "EUR", "TL"]
PLATE_MODES = {"otomatik": "Otomatik (Ucuz Olanı Seç)", "standart": "Standart Lama Kalınlığı",
               "olcuye": "Ölçüye Kesilmiş Plaka"}


def _cur(unit: str) -> str:
    u = (unit or "TL").split("/")[0].upper()
    return u if u in CURS else "TL"


def _basis(unit: str) -> str:
    b = (unit or "/adet").split("/")[-1].lower()
    return b if b in ("adet", "kg", "dm2") else "adet"

class _Panel(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win

    @property
    def settings(self):
        return self.win.settings


class PricesPanel(_Panel):
    def __init__(self, win):
        super().__init__(win)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._build_prices_tab())
        self.refresh_prices()

    def _build_prices_tab(self):
        outer = QWidget()
        ov = QVBoxLayout(outer)
        self.lbl_source = QLabel("")
        self.lbl_source.setWordWrap(True)
        ov.addWidget(self.lbl_source)
        self.price_tabs = QTabWidget()
        self.tbl_general = _table(["Ayar", "Değer", ""], stretch_col=0)
        self.tbl_mat = _table(["Kod", "Malzeme", "Fiyat (Girilen)", "TL/kg", "Yoğunluk", "İşlenebilirlik", ""],
                              stretch_col=1)
        self.tbl_mach = _table(["Kod", "Tezgah", "Saat Ücreti (Girilen)", "TL/saat", "Hazırlık dk", "Bağlama dk",
                                "Atölye Kats.", ""], stretch_col=1)
        self.tbl_extra = _table(["Kod", "Ek Gider", "Tutar", ""], stretch_col=1)
        self.tbl_params = _table(["Parametre", "Değer", ""], stretch_col=0)
        for title, t, add in (("Genel", self.tbl_general, None),
                              ("Malzemeler", self.tbl_mat, self.add_material),
                              ("Tezgahlar", self.tbl_mach, self.add_machine),
                              ("Ek Giderler", self.tbl_extra, self.add_extra),
                              ("Hesap Parametreleri", self.tbl_params, None)):
            page = QWidget()
            gv = QVBoxLayout(page)
            gv.addWidget(t, 1)
            if add:
                b = QPushButton("+ Yeni Ekle")
                b.clicked.connect(add)
                hb = QHBoxLayout()
                hb.addWidget(b)
                hb.addStretch(1)
                gv.addLayout(hb)
            self.price_tabs.addTab(page, title)
        ov.addWidget(self.price_tabs, 1)

        bar = QHBoxLayout()
        self.b_save = QPushButton("Kaydet")
        self.b_save.setToolTip("Güncel değerleri kaydeder; program bir sonraki açılışta bu değerlerle başlar.")
        self.b_save.clicked.connect(self.save_settings)
        b_revert = QPushButton("Kayıtlıya Dön")
        b_revert.clicked.connect(self.revert_settings)
        b_default = QPushButton("Varsayılan Değerler")
        b_default.clicked.connect(self.default_settings)
        b_txt = QPushButton("Maliyet Girdisi Yap (TXT)")
        b_txt.setToolTip("Bir fiyat dosyasını okuyup tüm maliyetleri toplu günceller.")
        b_txt.clicked.connect(self.import_txt)
        b_sample = QPushButton("Örnek TXT İndir")
        b_sample.clicked.connect(self.download_sample)
        b_export = QPushButton("Güncel Değerleri TXT'ye Aktar")
        b_export.clicked.connect(self.export_txt)
        for b in (self.b_save, b_revert, b_default):
            bar.addWidget(b)
        bar.addStretch(1)
        for b in (b_txt, b_sample, b_export):
            bar.addWidget(b)
        ov.addLayout(bar)
        return outer

    def _edit_button(self, cb):
        b = QPushButton("Değiştir")
        b.clicked.connect(cb)
        return b

    def refresh_prices(self):
        pb = self.settings.prices
        p = self.settings.params
        self.lbl_source.setText(
            f"Kaynak: <b>{pb.source}</b>" + ("  ·  <span style='color:" + theme.css("{up}") + "'><b>Kaydedilmemiş değişiklik "
                                              "var</b></span>" if self.win.dirty else "  ·  kayıtlı")
            + f"<br>Ayar dosyası: {setmod.settings_path()}")
        gen = [("Gösterim Para Birimi", {"TL": "TL", "EUR": "Euro (€)", "USD": "Dolar ($)"}[self.settings.currency],
                "display_currency", ("choice", ["TL", "EUR", "USD"])),
               ("USD Kuru (TL)", num(pb.usd, 4), "usd", "float"),
               ("EUR Kuru (TL)", num(pb.eur, 4), "eur", "float"),
               ("Kâr Oranı", f"%{num(pb.profit * 100, 1)}", "profit", "float"),
               ("Fire Oranı (Malzeme)", f"%{num(pb.scrap * 100, 1)}", "scrap", "float")]
        t = self.tbl_general
        t.setRowCount(len(gen))
        for i, (lab, val, key, kind) in enumerate(gen):
            t.setItem(i, 0, _item(lab))
            t.setItem(i, 1, _item(val, True))
            t.setCellWidget(i, 2, self._edit_button(lambda _=False, k=key, l=lab, kd=kind: self.edit_general(k, l, kd)))

        cur = self.settings.currency
        self.tbl_mat.setHorizontalHeaderItem(3, QTableWidgetItem(f"{cur}/kg"))
        self.tbl_mach.setHorizontalHeaderItem(3, QTableWidgetItem(f"{cur}/saat"))
        t = self.tbl_mat
        t.setRowCount(len(pb.materials))
        for i, m in enumerate(pb.materials.values()):
            vals = [m.code, m.name, f"{num(m.price, 2)} {m.unit}", num(pb.from_tl(pb.material_tl_per_kg(m.code), cur), 2),
                    num(m.density, 2), num(m.machinability, 2)]
            for j, val in enumerate(vals):
                t.setItem(i, j, _item(val, j >= 2))
            t.setCellWidget(i, 6, self._edit_button(lambda _=False, c=m.code: self.edit_material(c)))

        t = self.tbl_mach
        t.setRowCount(len(pb.machines))
        for i, m in enumerate(pb.machines.values()):
            vals = [m.code, m.name, f"{num(m.rate, 2)} {m.unit}", num(pb.from_tl(pb.machine_tl_per_hour(m.code), cur), 2),
                    num(m.setup_min, 0), num(m.clamp_min, 1), num(m.factor, 2)]
            for j, val in enumerate(vals):
                t.setItem(i, j, _item(val, j >= 2))
            t.setCellWidget(i, 7, self._edit_button(lambda _=False, c=m.code: self.edit_machine(c)))

        t = self.tbl_extra
        t.setRowCount(len(pb.extras))
        for i, e in enumerate(pb.extras.values()):
            for j, val in enumerate([e.code, e.name, f"{num(e.amount, 2)} {e.unit}"]):
                t.setItem(i, j, _item(val, j == 2))
            t.setCellWidget(i, 3, self._edit_button(lambda _=False, c=e.code: self.edit_extra(c)))

        prm = [("Minimum İç Köşe Radyusu (mm)", "min_corner_radius"),
               ("Prizmatik İşleme Payı, Her Yüz (mm)", "mill_allowance"),
               ("Dönel Çap Payı, Yarıçapta (mm)", "turn_allowance"),
               ("Alın Payı, Her Uç (mm)", "face_allowance"),
               ("Aynaya Bağlama Payı (mm)", "chuck_allowance"),
               ("Testere Payı (mm)", "saw_allowance"),
               ("Boşta Hareket Oranı", "rapid_ratio"),
               ("Ölçüye Kesilmiş Plaka Kesim Farkı (0,10 = %10)", "plate_premium"),
               ("Takım Fiyatı: Taban (USD)", "tool_base_usd"),
               ("Takım Fiyatı: Çap Başına (USD/mm)", "tool_usd_per_mm"),
               ("Takım Ömrü, L/D ≤ 3 (dk kesme)", "tool_life_min"),
               ("Takım Kırılma Oranı (L/D 3'te, dk başına)", "break_rate"),
               ("Parti Büyüklüğü: Hazırlık Tekrarı (adet, 0 = yok)", "batch_size"),
               ("Kalite Kontrol Saat Ücreti (USD/saat)", "qc_usd_h"),
               ("CMM Saat Ücreti (EUR/saat)", "cmm_eur_h"),
               ("El Aletiyle Ölçüm Oranı (1 = Her Parça)", "hand_rate"),
               ("CMM Numune Oranı (İlk Parça Hariç)", "cmm_rate")]
        t = self.tbl_params
        t.setRowCount(len(prm) + 1)
        for i, (lab, key) in enumerate(prm):
            t.setItem(i, 0, _item(lab))
            v = getattr(p, key)
            t.setItem(i, 1, _item(str(v) if isinstance(v, int) else num(v, 4 if key == "break_rate" else 2), True))
            t.setCellWidget(i, 2, self._edit_button(lambda _=False, k=key, l=lab: self.edit_param(k, l)))
        i = len(prm)
        t.setItem(i, 0, _item("Adet Tablosu"))
        t.setItem(i, 1, _item(", ".join(str(q) for q in p.quantities), True))
        t.setCellWidget(i, 2, self._edit_button(self.edit_quantities))
        i += 1
        t.setRowCount(i + 1)
        t.setItem(i, 0, _item("Prizmatik Ham Kalınlığı"))
        t.setItem(i, 1, _item(PLATE_MODES.get(p.plate_mode, p.plate_mode), True))
        t.setCellWidget(i, 2, self._edit_button(self.edit_plate_mode))

    def edit_plate_mode(self):
        names = list(PLATE_MODES.values())
        d = FieldDialog("Prizmatik Ham Kalınlığı",
                        [("mode", "Kalınlık Seçimi", PLATE_MODES.get(self.settings.params.plate_mode, names[0]),
                          ("choice", names))], self)
        if d.exec():
            inv = {v: k for k, v in PLATE_MODES.items()}
            self.settings.params.plate_mode = inv.get(d.values()["mode"], "otomatik")
            self.win.prices_changed()

    def edit_general(self, key, label, kind):
        pb = self.settings.prices
        if key == "display_currency":
            d = FieldDialog(label, [(key, label, self.settings.currency, kind)], self)
            if d.exec():
                self.win.set_currency(d.values()[key])
            return
        val = getattr(pb, key)
        if key in ("profit", "scrap"):
            d = FieldDialog(label, [(key, f"{label} (%)", val * 100, "float")], self)
        else:
            d = FieldDialog(label, [(key, label, val, kind)], self)
        if d.exec():
            v = d.values()[key]
            setattr(pb, key, v / 100 if key in ("profit", "scrap") else v)
            self.win.prices_changed()

    def edit_material(self, code=None):
        pb = self.settings.prices
        m = pb.materials.get(code) or Material("", "", 7.85, 0, "TL/kg", 1.0)
        d = FieldDialog("Malzeme", [("code", "Kod", m.code, "text"), ("name", "Ad", m.name, "text"),
                                    ("price", "Fiyat (1 kg)", m.price, "float"),
                                    ("cur", "Fiyatın Para Birimi", _cur(m.unit), ("choice", CURS)),
                                    ("density", "Yoğunluk (g/cm³)", m.density, "float"),
                                    ("machinability", "İşlenebilirlik (1,0 = otomat çeliği)", m.machinability,
                                     "float")], self, convert=("price", "cur", pb.convert))
        if d.exec():
            v = d.values()
            new = v["code"].upper() or code
            if not new:
                return
            if code and new != code:
                pb.materials.pop(code, None)
            pb.materials[new] = Material(new, v["name"] or new, v["density"], v["price"], f"{v['cur']}/kg",
                                         v["machinability"])
            self.win.prices_changed()

    def add_material(self):
        self.edit_material(None)

    def edit_machine(self, code=None):
        pb = self.settings.prices
        m = pb.machines.get(code) or Machine("", "", 0, "TL/saat", 45, 3, 1.0)
        d = FieldDialog("Tezgah", [("code", "Kod", m.code, "text"), ("name", "Ad", m.name, "text"),
                                   ("rate", "Saat Ücreti", m.rate, "float"),
                                   ("cur", "Ücretin Para Birimi", _cur(m.unit), ("choice", CURS)),
                                   ("setup_min", "Hazırlık (dk, bağlama başına, iş başı)", m.setup_min, "float"),
                                   ("clamp_min", "Bağlama/sökme (dk, parça başı)", m.clamp_min, "float"),
                                   ("factor", "Atölye katsayısı (süre çarpanı)", m.factor, "float")], self,
                        convert=("rate", "cur", pb.convert))
        if d.exec():
            v = d.values()
            new = v["code"].upper() or code
            if not new:
                return
            if code and new != code:
                pb.machines.pop(code, None)
            if new not in MACHINE_NAMES:
                QMessageBox.information(self, "Bilgi", "Yeni tezgah kodu kaydedildi. Rota hesabında yalnız "
                                        "TORNA, CYTORNA, DIK, FREZE ve BESEKSEN kodları kullanılır.")
            pb.machines[new] = Machine(new, v["name"] or new, v["rate"], f"{v['cur']}/saat", v["setup_min"], v["clamp_min"],
                                       v["factor"] or 1.0)
            self.win.prices_changed()

    def add_machine(self):
        self.edit_machine(None)

    def edit_extra(self, code=None):
        pb = self.settings.prices
        e = pb.extras.get(code) or Extra("", "", 0, "TL/adet")
        d = FieldDialog("Ek gider", [("code", "Kod", e.code, "text"), ("name", "Ad", e.name, "text"),
                                     ("amount", "Tutar", e.amount, "float"),
                                     ("cur", "Para Birimi", _cur(e.unit), ("choice", CURS)),
                                     ("basis", "Hesap Esası", _basis(e.unit), ("choice", ["adet", "kg", "dm2"]))],
                        self, convert=("amount", "cur", pb.convert))
        if d.exec():
            v = d.values()
            new = v["code"].upper() or code
            if not new:
                return
            if code and new != code:
                pb.extras.pop(code, None)
            pb.extras[new] = Extra(new, v["name"] or new, v["amount"], f"{v['cur']}/{v['basis']}")
            self.win.prices_changed()

    def add_extra(self):
        self.edit_extra(None)

    def edit_param(self, key, label):
        d = FieldDialog("Parametre", [(key, label, getattr(self.settings.params, key), "float")], self)
        if d.exec():
            v = d.values()[key]
            if isinstance(getattr(self.settings.params, key), int):
                v = max(0, int(round(v)))
            setattr(self.settings.params, key, v)
            self.win.prices_changed()

    def edit_quantities(self):
        d = FieldDialog("Adet tablosu", [("q", "Adetler (virgülle)",
                                          ", ".join(str(q) for q in self.settings.params.quantities), "text")], self)
        if d.exec():
            try:
                qs = sorted({int(x) for x in d.values()["q"].replace(";", ",").split(",") if x.strip()})
                self.settings.params.quantities = [q for q in qs if q > 0] or [1]
                self.win.prices_changed()
            except ValueError:
                QMessageBox.warning(self, "Hata", "Adetler tam sayı olmalı, örn. 1, 10, 50, 100")

    def save_settings(self):
        p = self.win.save_settings()
        self.refresh_prices()
        self.win.statusBar().showMessage(f"Kaydedildi: {p}", 6000)

    def revert_settings(self):
        self.win.settings = setmod.load()
        self.win.prices_changed()
        self.win.dirty = False
        self.refresh_prices()

    def default_settings(self):
        from .tr import yes_no
        if not yes_no(self, "Varsayılan Değerler",
                      "Tüm maliyetler yerleşik değerlere dönsün mü? (Kalibrasyon örnekleri "
                      "korunur. Kalıcı olması için sonra Kaydet'e basın.)"):
            return
        samples = self.settings.samples
        cur, fmt = self.settings.currency, self.settings.report_format
        self.win.settings = setmod.Settings()
        self.settings.samples = samples
        self.settings.currency, self.settings.report_format = cur, fmt
        self.win.prices_changed()

    def import_txt(self):
        p, _ = QFileDialog.getOpenFileName(self, "Fiyat dosyası (TXT) seç", "", "Metin (*.txt);;Tümü (*)")
        if not p:
            return
        try:
            pb, warnings = pricemod.parse_file(p, base=self.settings.prices)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Okunamadı", str(exc))
            return
        self.settings.prices = pb
        self.win.prices_changed()
        msg = f"{Path(p).name} okundu: {len(pb.materials)} malzeme, {len(pb.machines)} tezgah, " \
              f"{len(pb.extras)} ek gider. Kalıcı olması için Kaydet'e basın."
        if warnings:
            msg += "\n\nAtlanan satırlar:\n" + "\n".join(warnings[:20])
            QMessageBox.warning(self, "TXT okundu (uyarılarla)", msg)
        else:
            QMessageBox.information(self, "TXT okundu", msg)

    def download_sample(self):
        p, _ = QFileDialog.getSaveFileName(self, "Örnek TXT'yi kaydet", "fiyatlar_ornek.txt", "Metin (*.txt)")
        if p:
            Path(p).write_text(pricemod.sample_text(), encoding="utf-8-sig")
            self.win.statusBar().showMessage(f"Örnek dosya kaydedildi: {p}", 6000)

    def export_txt(self):
        p, _ = QFileDialog.getSaveFileName(self, "Güncel değerleri kaydet", "fiyatlar.txt", "Metin (*.txt)")
        if p:
            Path(p).write_text(pricemod.to_text(self.settings.prices), encoding="utf-8-sig")
            self.win.statusBar().showMessage(f"Aktarıldı: {p}", 6000)


class CalibPanel(_Panel):
    def __init__(self, win):
        super().__init__(win)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._build_calib_tab())
        self.refresh_calib()

    def _build_calib_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        t = QLabel("Maliyetini bildiğin parçaları gir; program kendi tahminini gerçek maliyetle karşılaştırıp tezgah "
                   "süre katsayılarını öğrenir. 1-2 parçada tüm tezgahlar için tek katsayı, 3 ve üzeri parçada "
                   "tezgah başına katsayı hesaplanır. Örnekler otomatik kaydedilir. Öğrenilen katsayıları "
                   "kullanmak için 'Hesap Modu' alanında <b>Optimize</b> seçin.")
        t.setWordWrap(True)
        v.addWidget(t)
        h = QHBoxLayout()
        b = QPushButton("Maliyet Girdisi Yap (Bilinen Parça)")
        b.clicked.connect(self.add_sample)
        self.b_del_sample = QPushButton("Seçili Örneği Sil")
        self.b_del_sample.clicked.connect(self.delete_sample)
        h.addWidget(b)
        h.addWidget(self.b_del_sample)
        h.addStretch(1)
        v.addLayout(h)
        self.tbl_samples = _table(["Parça", "Malzeme", "Adet", "Rota", "Gerçek", "Tahmin (Manuel)",
                                   "Tahmin (Optimize)"], stretch_col=0)
        v.addWidget(self.tbl_samples, 2)
        self.tbl_factors = _table(["Tezgah", "Öğrenilen Katsayı"], stretch_col=0)
        v.addWidget(self.tbl_factors, 1)
        self.lbl_calib = QLabel("")
        self.lbl_calib.setWordWrap(True)
        v.addWidget(self.lbl_calib)
        return w

    def refresh_calib(self):
        res = calibration.fit(self.settings.samples, self.settings.prices)
        t = self.tbl_samples
        t.setRowCount(len(self.settings.samples))
        per = {p["name"]: p for p in res.per_sample}
        for i, s in enumerate(self.settings.samples):
            p = per.get(s["name"], {})
            vals = [s["name"], s["material"], s["qty"], s["route"], tl(s["known_unit"]),
                    tl(p["before"]) if p else "—", tl(p["after"]) if p else "—"]
            for j, val in enumerate(vals):
                t.setItem(i, j, _item(val, j >= 4))
        t2 = self.tbl_factors
        t2.setRowCount(len(res.factors))
        for i, (m, k) in enumerate(res.factors.items()):
            t2.setItem(i, 0, _item("Hazırlık (Adet Eğrisi)" if m == "_SETUP" else MACHINE_NAMES.get(m, m)))
            t2.setItem(i, 1, _item(num(k, 3), True))
        if res.n == 0:
            self.lbl_calib.setText("Henüz örnek yok. Optimize modu manuel değerlerle aynı sonucu verir.")
        else:
            self.lbl_calib.setText(
                f"{res.n} örnek. Ortalama sapma: manuel %{num((res.err_before or 0) * 100, 1)} → "
                f"optimize %{num((res.err_after or 0) * 100, 1)}.")

    def add_sample(self):
        d = SampleDialog(self.settings.prices.materials, self.settings.last_material, self)
        d.cur.setCurrentIndex(max(0, d.cur.findData(self.settings.currency)))
        if not d.exec():
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pa = analyse_file(d.path.text(), self.settings)
            mat = d.material.currentData()
            ev = pa.evaluate(self.settings, mat, d.qty.value(), mode=MODE_MANUAL)
            known = d.known_unit_tl(self.settings.prices)
            if d.with_profit.isChecked():
                known = known / (1 + self.settings.prices.profit)
            s = calibration.sample_from_cost(d.name.text() or pa.name, d.path.text(), mat, d.qty.value(), known,
                                             ev.best, pa.rec.stock.volume, pa.geom.volume, pa.geom.area, 0, [])
            names = {x["name"] for x in self.settings.samples}
            base, k = s["name"], 2
            while s["name"] in names:
                s["name"] = f"{base} ({k})"
                k += 1
            self.settings.samples.append(s)
            setmod.save_samples(self.settings.samples)
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Hata", f"Parça analiz edilemedi:\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        self.refresh_calib()
        self.win.recalc_all()
        self.win.statusBar().showMessage(f"Örnek eklendi ve kaydedildi: {s['name']}", 6000)

    def delete_sample(self):
        rows = sorted({i.row() for i in self.tbl_samples.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for r in rows:
            del self.settings.samples[r]
        setmod.save_samples(self.settings.samples)
        self.refresh_calib()
        self.win.recalc_all()


class PanelDialog(QDialog):
    """Ayarlar menüsünden açılan, kapanmayan (modeless) pencere."""

    def __init__(self, title: str, panel: QWidget, parent=None, size=(1000, 720)):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.panel = panel
        lay = QVBoxLayout(self)
        lay.addWidget(panel)
        hb = QHBoxLayout()
        hb.addStretch(1)
        b = QPushButton("Kapat")
        b.clicked.connect(self.close)
        hb.addWidget(b)
        lay.addLayout(hb)
        self.resize(*size)
