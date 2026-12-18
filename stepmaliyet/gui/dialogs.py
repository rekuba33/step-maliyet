"""Küçük düzenleme pencereleri."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout,
                               QWidget)
from . import theme


def _dspin(value, lo=0.0, hi=1e9, dec=2, suffix=""):
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(dec)
    w.setValue(float(value))
    w.setSuffix(suffix)
    w.setGroupSeparatorShown(True)
    return w


class FieldDialog(QDialog):
    """Genel amaçlı alan düzenleme penceresi.

    fields: [(anahtar, etiket, değer, tür)] ; tür: 'text', 'float', 'int', ('choice', [..])
    """

    def __init__(self, title: str, fields: list, parent=None, convert=None):
        """convert: (tutar_anahtarı, birim_anahtarı, fn(tutar, eski_birim, yeni_birim)); birim değişince
        girilen tutar kura göre çevrilir (ör. 1500 TL/saat → EUR seçilince 27,21)."""
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(380)
        form = QFormLayout(self)
        self._w = {}
        for key, label, value, kind in fields:
            if kind == "text":
                w = QLineEdit(str(value))
            elif kind == "float":
                w = _dspin(value, dec=4)
            elif kind == "int":
                w = QSpinBox()
                w.setRange(0, 10 ** 9)
                w.setValue(int(value))
            elif isinstance(kind, tuple) and kind[0] == "choice":
                w = QComboBox()
                w.addItems(kind[1])
                w.setEditable(False)   # listeden seçilir
                if str(value) not in kind[1]:
                    w.addItem(str(value))
                w.setCurrentText(str(value))
            else:
                raise ValueError(kind)
            self._w[key] = w
            form.addRow(label, w)
        if convert:
            ak, ck, fn = convert
            amt, cb = self._w[ak], self._w[ck]
            base = {"v": amt.value(), "c": cb.currentText(), "busy": False}   # kullanıcının girdiği asıl tutar

            def _typed(v):
                if not base["busy"]:
                    base["v"], base["c"] = v, cb.currentText()

            def _conv(new):
                if new and base["c"] and new != base["c"]:
                    val = fn(base["v"], base["c"], new)
                else:
                    val = base["v"]
                base["busy"] = True
                amt.setValue(round(val, 4))
                base["busy"] = False
            amt.valueChanged.connect(_typed)
            cb.currentTextChanged.connect(_conv)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Tamam")
        bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def values(self) -> dict:
        out = {}
        for k, w in self._w.items():
            if isinstance(w, QLineEdit):
                out[k] = w.text().strip()
            elif isinstance(w, QComboBox):
                out[k] = w.currentText().strip()
            else:
                out[k] = w.value()
        return out


class SampleDialog(QDialog):
    """Kalibrasyon: maliyeti bilinen bir parçanın girişi."""

    def __init__(self, materials: dict, last_material: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Maliyet Girdisi Yap – Bilinen Parça")
        self.setMinimumWidth(480)
        form = QFormLayout(self)
        info = QLabel("Gerçek maliyetini bildiğin bir parçanın STEP dosyasını, sipariş adedini ve tutarını gir "
                      "(örn. 100 adet toplam 8000 $ ya da 2 adet toplam 2000 $). Program kendi tahminini bununla "
                      "karşılaştırıp tezgah katsayılarını ayarlar. Farklı adetlerde örnekler girersen adet eğrisi "
                      "(hazırlık payı) de öğrenilir.")
        info.setWordWrap(True)
        form.addRow(info)
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        self.path = QLineEdit()
        b = QPushButton("Seç…")
        b.clicked.connect(self._pick)
        h.addWidget(self.path)
        h.addWidget(b)
        form.addRow("STEP Dosyası", row)
        self.name = QLineEdit()
        form.addRow("Parça Adı", self.name)
        self.material = QComboBox()
        for code, m in materials.items():
            self.material.addItem(f"{m.name} ({code})", code)
        if last_material in materials:
            self.material.setCurrentIndex(list(materials).index(last_material))
        form.addRow("Malzeme", self.material)
        self.qty = QSpinBox()
        self.qty.setRange(1, 10 ** 6)
        self.qty.setValue(10)
        form.addRow("Sipariş Adedi", self.qty)
        self.cost = _dspin(0, 0, 1e9, 2, "")
        self.cur = QComboBox()
        for c in ("USD", "EUR", "TL"):
            self.cur.addItem(c, c)
        self.kind = QComboBox()
        self.kind.addItem("Toplam Sipariş Tutarı", "toplam")
        self.kind.addItem("Birim Fiyat", "birim")
        crow = QWidget()
        ch = QHBoxLayout(crow)
        ch.setContentsMargins(0, 0, 0, 0)
        ch.addWidget(self.cost, 1)
        ch.addWidget(self.cur)
        ch.addWidget(self.kind)
        form.addRow("Gerçek Tutar", crow)
        self.lbl_unit = QLabel("")
        self.lbl_unit.setStyleSheet("color: palette(mid)")
        form.addRow("", self.lbl_unit)
        for wdg in (self.cost, self.qty):
            wdg.valueChanged.connect(self._upd)
        for wdg in (self.cur, self.kind):
            wdg.currentIndexChanged.connect(self._upd)
        self.with_profit = QCheckBox("Bu rakam kâr dahil satış fiyatı (kâr oranı düşülsün)")
        form.addRow(self.with_profit)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Ekle")
        bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def unit_amount(self) -> float:
        v = self.cost.value()
        return v / max(1, self.qty.value()) if self.kind.currentData() == "toplam" else v

    def known_unit_tl(self, prices) -> float:
        return prices.to_tl(self.unit_amount(), self.cur.currentData())

    def _upd(self, *_):
        u = self.unit_amount()
        self.lbl_unit.setText(f"Birim: {u:,.2f} {self.cur.currentData()} / parça".replace(",", "X")
                              .replace(".", ",").replace("X", "."))

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(self, "STEP dosyası seç", "", "STEP (*.step *.stp *.STEP *.STP)")
        if p:
            self.path.setText(p)
            if not self.name.text():
                from pathlib import Path
                self.name.setText(Path(p).stem)

    def _ok(self):
        if not self.path.text() or self.cost.value() <= 0:
            self.setWindowTitle("STEP Dosyası ve Maliyet Gerekli")
            return
        self.accept()


class ThreadDialog(QDialog):
    """Bir deliğin diş bilgisini standart dişlerden seçme."""

    def __init__(self, hole, parent=None):
        from .. import threads as thr
        super().__init__(parent)
        self.hole = hole
        self.setWindowTitle(f"Delik {hole.id} – Diş Özellikleri")
        self.setMinimumWidth(400)
        form = QFormLayout(self)
        tip = "boydan" if hole.through else "kör"
        info = QLabel(f"Modeldeki delik: Ø{hole.diameter:.2f} mm, derinlik {hole.depth:.2f} mm ({tip})")
        info.setWordWrap(True)
        self.info = info
        form.addRow(info)
        self.name = QComboBox()
        self.name.addItem("Dişsiz (Düz Delik)", None)
        seen = []
        for n, _, _ in thr.COARSE:
            if n not in seen:
                seen.append(n)
                self.name.addItem(n, n)
        self.pitch = QComboBox()
        self.length = _dspin(0.1, 0.1, 1000, 1, " mm")
        form.addRow("Diş", self.name)
        form.addRow("Hatve (Diş Adımı)", self.pitch)
        form.addRow("Diş Boyu", self.length)
        self.warn = QLabel("")
        self.warn.setWordWrap(True)
        theme.style(self.warn, "color:{warn}")
        form.addRow(self.warn)
        self._thr = thr
        self.name.currentIndexChanged.connect(self._name_changed)
        self.pitch.currentIndexChanged.connect(self._check)
        self.length.valueChanged.connect(self._check)
        if hole.thread:
            self.name.setCurrentIndex(max(0, self.name.findData(hole.thread)))
            self._name_changed()
            i = self.pitch.findData(hole.pitch)
            if i < 0:
                self.pitch.addItem(f"{hole.pitch:g}", hole.pitch)
                i = self.pitch.count() - 1
            self.pitch.setCurrentIndex(i)
            self.length.setValue(hole.thread_len)
        else:
            guess = min(thr.COARSE, key=lambda t: abs((t[1] - t[2]) - hole.diameter))
            if abs(guess[1] - hole.diameter) < 0.05:          # model nominal çapla çizilmiş olabilir
                guess = next(t for t in thr.COARSE if t[0] == guess[0])
            self._guess = guess[0]
            self._name_changed()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Uygula")
        bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)
        if not hole.thread:
            hint = QLabel(f"İpucu: Ø{hole.diameter:.1f} için en yakın standart diş {self._guess}.")
            theme.style(hint, "color:{muted}")
            form.insertRow(1, hint)

    def _name_changed(self):
        name = self.name.currentData()
        self.pitch.blockSignals(True)
        self.pitch.clear()
        if name:
            for n, _, p in self._thr.ALL:
                if n == name and self.pitch.findData(p) < 0:
                    coarse = self._thr.coarse_pitch(n) == p
                    self.pitch.addItem(f"{p:g}" + (" (Kaba)" if coarse else " (İnce)"), p)
        self.pitch.blockSignals(False)
        self.pitch.setEnabled(bool(name))
        self.length.setEnabled(bool(name))
        if name and self.length.value() <= 0.1:
            h = self.hole
            p = self.pitch.currentData() or 1.0
            self.length.setValue(h.depth if h.through else max(h.depth - 3 * p, 0.5 * h.depth))
        self._check()

    def _check(self):
        name, p, L = self.name.currentData(), self.pitch.currentData(), self.length.value()
        msgs = []
        if name and p:
            h = self.hole
            drill = self._thr.nominal(name) - p
            if h.diameter > self._thr.nominal(name) + 0.05:
                msgs.append(f"Delik çapı (Ø{h.diameter:.2f}) diş çapından büyük.")
            elif abs(h.diameter - drill) > 0.15 and abs(h.diameter - self._thr.nominal(name)) > 0.05:
                msgs.append(f"Kılavuz matkabı Ø{drill:.2f} olmalı; modelde Ø{h.diameter:.2f}.")
            if L > h.depth + 1e-6:
                msgs.append("Diş boyu delik derinliğinden uzun olamaz.")
            elif not h.through and L + 2 * p > h.depth + 1e-6:
                msgs.append("Diş dibe çok yakın: dip kılavuz veya diş frezesi gerekebilir.")
        self.warn.setText("\n".join(msgs))

    def result_values(self):
        name = self.name.currentData()
        if not name:
            return None, None, None
        return name, self.pitch.currentData(), min(self.length.value(), self.hole.depth)


class SolidsDialog(QDialog):
    """Montaj STEP'i: ürün ağacındaki katılar; tikli olanlar analize dahil edilir."""

    def __init__(self, names: list[str], volumes: list[float], checked: list[int] | None = None, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem
        self.setWindowTitle("Montaj Modeli: Katı Seçimi")
        self.resize(520, 460)
        v = QVBoxLayout(self)
        lab = QLabel(f"Bu STEP dosyasında {len(names)} katı model var. Analize dahil edilecekleri işaretleyin; "
                     "işaretsizler modelden çıkarılır.")
        lab.setWordWrap(True)
        v.addWidget(lab)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Katı Model", "Hacim cm³"])
        self.tree.setRootIsDecorated(False)
        self.tree.header().setStretchLastSection(False)
        from PySide6.QtWidgets import QHeaderView
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        on = set(range(len(names))) if checked is None else set(checked)
        for i, (n, vol) in enumerate(zip(names, volumes)):
            it = QTreeWidgetItem([n, f"{vol / 1000:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")])
            it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if i in on else Qt.Unchecked)
            self.tree.addTopLevelItem(it)
        self.tree.itemChanged.connect(lambda *_: self._update())
        v.addWidget(self.tree, 1)
        hb = QHBoxLayout()
        b_all = QPushButton("Hepsini Seç")
        b_all.clicked.connect(lambda: self._set_all(True))
        b_none = QPushButton("Hepsini Kaldır")
        b_none.clicked.connect(lambda: self._set_all(False))
        hb.addWidget(b_all)
        hb.addWidget(b_none)
        hb.addStretch(1)
        v.addLayout(hb)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText("Tamam")
        self.bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        self.bb.accepted.connect(self.accept)
        self.bb.rejected.connect(self.reject)
        v.addWidget(self.bb)
        self._update()

    def _set_all(self, on: bool):
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setCheckState(0, Qt.Checked if on else Qt.Unchecked)

    def selected(self) -> list[int]:
        return [i for i in range(self.tree.topLevelItemCount())
                if self.tree.topLevelItem(i).checkState(0) == Qt.Checked]

    def _update(self):
        self.bb.button(QDialogButtonBox.Ok).setEnabled(bool(self.selected()))
