"""Küçük düzenleme pencereleri."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QWidget)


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

    def __init__(self, title: str, fields: list, parent=None):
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
                w.setEditable(True)
                w.setCurrentText(str(value))
            else:
                raise ValueError(kind)
            self._w[key] = w
            form.addRow(label, w)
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
        self.setWindowTitle("Maliyet girdisi yap – bilinen parça")
        self.setMinimumWidth(480)
        form = QFormLayout(self)
        info = QLabel("Gerçek maliyetini bildiğin bir parçanın STEP dosyasını ve birim maliyetini gir. "
                      "Program kendi tahminini bununla karşılaştırıp tezgah katsayılarını ayarlar. "
                      "Ne kadar çok farklı parça girersen tahmin o kadar iyileşir.")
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
        form.addRow("STEP dosyası", row)
        self.name = QLineEdit()
        form.addRow("Parça adı", self.name)
        self.material = QComboBox()
        for code, m in materials.items():
            self.material.addItem(f"{m.name} ({code})", code)
        if last_material in materials:
            self.material.setCurrentIndex(list(materials).index(last_material))
        form.addRow("Malzeme", self.material)
        self.qty = QSpinBox()
        self.qty.setRange(1, 10 ** 6)
        self.qty.setValue(10)
        form.addRow("Sipariş adedi", self.qty)
        self.cost = _dspin(0, 0, 1e9, 2, " TL")
        form.addRow("Gerçek birim maliyet", self.cost)
        self.with_profit = QCheckBox("Bu rakam kâr dahil satış fiyatı (kâr oranı düşülsün)")
        form.addRow(self.with_profit)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Ekle")
        bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(self, "STEP dosyası seç", "", "STEP (*.step *.stp *.STEP *.STP)")
        if p:
            self.path.setText(p)
            if not self.name.text():
                from pathlib import Path
                self.name.setText(Path(p).stem)

    def _ok(self):
        if not self.path.text() or self.cost.value() <= 0:
            self.setWindowTitle("STEP dosyası ve maliyet gerekli")
            return
        self.accept()
