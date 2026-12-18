"""Bir maliyet analizi sekmesi: 3B görüntü + işlem ağacı + parça sekmeleri."""
from __future__ import annotations

import json
import traceback
from pathlib import Path

from importlib import resources

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QFont, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton,
                               QSpinBox, QSplitter, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from .. import stages as stagemod
from ..i18n import t as _t
from ..analysis import PartAnalysis, analyse_file
from ..process import MACHINE_NAMES
from ..settings import MODE_MANUAL, MODE_OPTIMIZED
from . import theme
from .common import _item, _table, num, tl
from .dialogs import ThreadDialog
from .viewer import Viewer

TASK_CORNER = "Parça üzerinde keskin kalmasını istediğiniz köşelere tıklayın (maliyeti artırır). Program köşeyi " \
              "tanımadıysa o iç köşenin kenarına tıklayın, köşe eklenir. Seçili bir köşeye tekrar tıklarsanız seçim kalkar. " \
              "Bitirince 3B ekranın sağ üstündeki ✓ düğmesine basın."
TASK_HOLE = "Diş tanımlamak istediğiniz deliğin iç yüzeyine tıklayın. Bitirmek için Dişli Delik Ekle düğmesine " \
            "tekrar basın."
PROJECT_EXT = "smaliyet"
DEFAULT_MATERIAL = "AL6061"


def icon(name: str) -> QIcon:
    pm = QPixmap()
    try:
        pm.loadFromData(resources.files("stepmaliyet.data.icons").joinpath(name).read_bytes())
    except Exception:  # noqa: BLE001
        return QIcon()
    return QIcon(pm)


MEASURE_TOOLS = {
    "item": ("Öğe Ölç", "caliper.png",
             "Yuvarlak kenar ya da yüze tıklayın: çap ve yarıçapı gösterir (düz kenarda boy, düz yüzde alan). "
             "Esc: Kapat"),
    "thick": ("Et Kalınlığı Ölç", "thickness.png",
              "Fareyi parçanın üzerinde gezdirin: imlecin altındaki yüzeye dik et kalınlığı imlecin yanında "
              "görünür. Esc: Kapat"),
    "between": ("Mesafe Ölç", "ruler.png",
                "İki yüz ya da kenar seçin: aralarındaki en kısa mesafe ile dx, dy, dz görünür. Esc: Kapat"),
}
TOOL_STYLE = ("QToolButton { padding:2px 6px; background: palette(button); color: palette(button-text); "
              "border:1px solid palette(mid); border-radius:3px; } QToolButton:hover { border-color: palette(highlight); } "
              "QToolButton:checked { background:#2f6fd6; color:white; font-weight:bold; border:1px solid #2559ad; }"
              "QToolButton[popupMode=\"1\"] { padding-right:18px; }")


class _OnButton(QPushButton):
    """Tıklayınca yalnız açılan basılı düğme; kapatma başka yerden (✓) yapılır."""

    def nextCheckState(self):  # noqa: N802
        self.setChecked(True)


class PartPage(QWidget):
    """Tek parça analizi. Ayarlar ve durum çubuğu ana pencereden (win) gelir."""

    def __init__(self, win, title: str = "Yeni Analiz"):
        super().__init__()
        self.win = win
        self.title = title
        self.project_path: str | None = None
        self.part: PartAnalysis | None = None
        self.evaluation = None
        self.route_name = None      # kullanıcının seçtiği rota (yoksa en ucuz)
        self.stages = []

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.viewer = Viewer()
        self.viewer.cornerClicked.connect(self.on_corner_clicked)
        self.viewer.holeClicked.connect(self.edit_hole)
        self.viewer.faceClicked.connect(self.on_face_for_hole)
        self.viewer.edgeClicked.connect(self.on_edge_for_corner)
        self.viewer.doneClicked.connect(lambda: self.cb_pick.setChecked(False))
        self.viewer.tree.stateClicked.connect(self.on_tree_state)
        self.viewer.tree.processClicked.connect(self.on_tree_process)
        self.viewer.tree.expandToggled.connect(self.on_tree_expand)
        lv.addWidget(self.viewer, 1)
        self.lbl_task = QLabel("")
        self.lbl_task.setWordWrap(True)
        theme.style(self.lbl_task, "background:{note_bg}; color:{note_fg}; border:1px solid {note_edge}; "
                    "border-radius:4px; padding:6px 8px; font-weight:bold")
        self.lbl_task.setVisible(False)
        lv.addWidget(self.lbl_task)
        vb = QHBoxLayout()
        self.cb_stock = QCheckBox("Ham Parçayı Göster")
        self.cb_stock.setChecked(True)
        self.cb_stock.toggled.connect(self.viewer.toggle_stock)
        # düğme: basınca seçim başlar, 3B'deki ✓ ile biter (tekrar basmak seçimi kapatmaz)
        self.cb_pick = _OnButton("Keskin Köşe Seç")
        self.cb_pick.setCheckable(True)
        self.cb_pick.setToolTip("Keskin kalacak iç köşeleri 3B'de seçin; bitince sağ üstteki ✓ düğmesine basın.")
        self.cb_pick.setStyleSheet("QPushButton { padding:3px 12px; background: palette(button); color: palette(button-text); border:1px solid palette(mid); border-radius:3px; } QPushButton:hover { border-color: palette(highlight); } "
                                   "QPushButton:checked { background:#1f9d55; "
                                   "color:white; font-weight:bold; border:1px solid #17804a; border-radius:3px; }")
        self.cb_pick.toggled.connect(self.set_corner_mode)
        self.cb_pick.setIcon(icon("corner.png"))
        self.cb_pick.setIconSize(QSize(22, 22))
        # ölçü araçları (CATIA gibi): Öğe Ölç / Et Kalınlığı Ölç (açılır ok) ve Mesafe Ölç
        self.measure_tool = "item"
        self.btn_measure = QToolButton()
        self.btn_measure.setCheckable(True)
        self.btn_measure.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_measure.setIconSize(QSize(22, 22))
        self.btn_measure.setPopupMode(QToolButton.MenuButtonPopup)
        self.btn_measure.setStyleSheet(TOOL_STYLE)
        mm = QMenu(self.btn_measure)
        self.measure_actions = {}
        for key in ("item", "thick"):
            name, ic, tip = MEASURE_TOOLS[key]
            a = mm.addAction(icon(ic), name)
            a.setToolTip(tip)
            a.triggered.connect(lambda _=False, k=key: self.choose_measure_tool(k))
            self.measure_actions[key] = a
        self.btn_measure.setMenu(mm)
        self.btn_measure.clicked.connect(lambda on: self.set_measure(self.measure_tool if on else None))
        self.btn_dist = QToolButton()
        self.btn_dist.setCheckable(True)
        self.btn_dist.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_dist.setIconSize(QSize(22, 22))
        self.btn_dist.setStyleSheet(TOOL_STYLE)
        self.btn_dist.setText(MEASURE_TOOLS["between"][0])
        self.btn_dist.setIcon(icon(MEASURE_TOOLS["between"][1]))
        self.btn_dist.setToolTip(MEASURE_TOOLS["between"][2])
        self.btn_dist.clicked.connect(lambda on: self.set_measure("between" if on else None))
        self._set_measure_button()
        for b in (self.btn_measure, self.btn_dist):
            b.setEnabled(False)
        self.viewer.escPressed.connect(self.close_measure)
        sc = QShortcut(QKeySequence(Qt.Key_Escape), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self.close_measure)
        self.cb_labels = QCheckBox("Diş Etiketleri")
        self.cb_labels.setChecked(False)
        self.cb_labels.toggled.connect(self.viewer.set_labels)
        for w in (self.cb_pick, self.btn_measure, self.btn_dist, self.cb_stock, self.cb_labels):
            vb.addWidget(w)
        vb.addStretch(1)
        lv.addLayout(vb)
        vb = QHBoxLayout()          # renk açıklaması ayrı satırda (İngilizcede düğme satırı taşmasın)
        vb.addStretch(1)
        legend = QLabel("<span style='color:#dc3232'>■</span> Radyuslu Kabul  "
                        "<span style='color:#14965a'>■</span> Keskin Kalacak  "
                        "<span style='color:#e8be5a'>■</span> Delik  "
                        "<span style='color:#cd37a0'>■</span> Dişli Delik  "
                        "<span style='color:#00a0e6'>■</span> Seçili Delik")
        vb.addWidget(legend)
        lv.addLayout(vb)
        hint = QLabel("Orta Tuş: Kaydır · Orta + Sağ Basılı: Döndür · Orta Basılıyken Sağ Tıkla Bırak ve Orta ile "
                      "Sürükle: Yakınlaştır · Orta Tık: Merkeze Al · Deliğe Sol Tık: Diş Düzenle")
        self.lbl_hint = hint
        self.apply_theme()
        hint.setWordWrap(True)
        lv.addWidget(hint)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.lbl_mfg = QLabel("")
        self.lbl_mfg.setWordWrap(True)
        self.lbl_mfg.setTextFormat(Qt.RichText)
        self.lbl_mfg.setCursor(Qt.PointingHandCursor)
        self.lbl_mfg.setToolTip("Ayrıntılar için tıklayın")
        self.lbl_mfg.mousePressEvent = lambda e: self.toggle_mfg_details()
        self.lbl_mfg.setVisible(False)
        self.mfg = None
        self.mfg_open = False
        rv.addWidget(self.lbl_mfg)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_part_tab(), "Parça ve Maliyet")
        self.tabs.addTab(self._build_break_tab(), "Maliyet Kırılımı")
        self.tabs.addTab(self._build_ops_tab(), "İşlemler")
        self.tabs.addTab(self._build_holes_tab(), "Delikler / Dişler")
        self.tabs.addTab(self._build_corner_tab(), "Keskin Köşeler")
        self.tabs.setUsesScrollButtons(True)
        rv.addWidget(self.tabs, 1)
        rb = QHBoxLayout()
        rb.addStretch(1)
        self.btn_analyse = QPushButton("Analiz Et")
        self.btn_analyse.setMinimumHeight(32)
        self.btn_analyse.setToolTip("STEP modelini analiz eder: ham malzeme, işlemler, süreler ve maliyet.")
        self.btn_analyse.setStyleSheet("QPushButton { font-weight:bold; padding:4px 18px; background:#2f6fd6; "
                                       "color:white; border:1px solid #2559ad; border-radius:3px; } "
                                       "QPushButton:hover { background:#3b7be0; } "
                                       "QPushButton:disabled { background: palette(button); color: palette(mid); "
                                       "border:1px solid palette(mid); }")
        self.btn_analyse.clicked.connect(self.run_analysis)
        self.btn_analyse.setEnabled(False)
        rb.addWidget(self.btn_analyse)
        self.btn_report = QPushButton("Rapor Oluştur")
        self.btn_report.setMinimumHeight(32)
        self.btn_report.setStyleSheet("QPushButton { font-weight:bold; padding:4px 18px; background: palette(button); color: palette(button-text); border:1px solid palette(mid); border-radius:3px; } "
                                      "QPushButton:hover { border-color: palette(highlight); } "
                                      "QPushButton:disabled { color: palette(mid); }")
        self.btn_report.clicked.connect(lambda: self.export_report(None))
        self.btn_report.setEnabled(False)
        rb.addWidget(self.btn_report)
        rb.addSpacing(10)
        rv.addLayout(rb)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([820, 580])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        from .drawing_panel import DrawingPanel
        self.drawing_panel = DrawingPanel(self)
        self.drawing_panel.changed.connect(self.on_drawing_changed)
        self.subtabs = QTabWidget()
        self.subtabs.setDocumentMode(True)
        self.subtabs.addTab(split, "Katı Model")
        self.subtabs.addTab(self.drawing_panel, "Teknik Resim")
        lay.addWidget(self.subtabs)
        self.viewer.drop.open_files.connect(self.open_pair)
        self.refresh_choices()
        self.update_report_button()

    # ------------------------------------------------------------ ortak
    def apply_theme(self):
        from . import theme
        self.lbl_hint.setStyleSheet(f"color:{theme.c('hint')}; font-size:11px")
        for name in ("cb_pick", "btn_report", "btn_measure", "btn_dist"):
            b = getattr(self, name, None)
            if b is not None:
                b.setStyleSheet(b.styleSheet())      # palette(...) renklerini yeniden çöz
        self.viewer.apply_theme()

    @property
    def settings(self):
        return self.win.settings

    def status(self, msg: str, ms: int = 0):
        from ..i18n import t
        self.win.statusBar().showMessage(t(msg), ms)

    def update_report_button(self):
        fmt = "PDF" if self.settings.report_format == "pdf" else "Excel"
        self.btn_report.setText("Rapor Oluştur")
        self.btn_report.setToolTip(f"Ayarlar → Rapor Çıktı Formatı'ndaki formatta ({fmt}) rapor oluşturur.")

    def refresh_choices(self):
        """Malzeme listesi ve ek işlemler (fiyat listesi değişince)."""
        pb = self.settings.prices
        cur = self.cmb_mat.currentData()
        self.cmb_mat.blockSignals(True)
        self.cmb_mat.clear()
        self.cmb_mat.addItem("— Malzeme Seçin —", None)
        for code, m in pb.materials.items():
            self.cmb_mat.addItem(f"{m.name} ({code})", code)
        idx = self.cmb_mat.findData(cur) if cur else -1
        self.cmb_mat.setCurrentIndex(max(idx, 0))
        self.cmb_mat.blockSignals(False)
        prev = {k for k, c in self.extra_checks.items() if c.isChecked()}
        for c in self.extra_checks.values():
            c.setParent(None)
        self.extra_checks.clear()
        for i, (code, e) in enumerate(x for x in pb.extras.items() if x[0] not in ("CAPAK", "KESKIN_KOSE")):
            c = QCheckBox(e.name)
            c.setChecked(code in prev)
            c.toggled.connect(self.recalc)
            self.extra_lay.addWidget(c, i // 3, i % 3)
            self.extra_checks[code] = c
        self.sp_radius.blockSignals(True)
        self.sp_radius.setValue(self.settings.params.min_corner_radius)
        self.sp_radius.blockSignals(False)
        self.cmb_mode.blockSignals(True)
        self.cmb_mode.blockSignals(False)

    # ------------------------------------------------------------ ölçü araçları
    def _set_measure_button(self):
        name, ic, tip = MEASURE_TOOLS[self.measure_tool]
        self.btn_measure.setText(name)
        self.btn_measure.setIcon(icon(ic))
        self.btn_measure.setToolTip(tip + "\nYandaki ok: Öğe Ölç / Et Kalınlığı Ölç")

    def choose_measure_tool(self, key: str):
        self.measure_tool = key
        self._set_measure_button()
        self.set_measure(key)

    def set_measure(self, mode):
        """Ölçü aracını aç/kapat. Diğer seçim modlarını kapatır."""
        if mode and getattr(self, "shape", None) is None:
            mode = None
        if mode in ("item", "thick") and mode != self.measure_tool:
            self.measure_tool = mode
            self._set_measure_button()
        if mode:
            self.cb_pick.setChecked(False)
            self.btn_add_hole.setChecked(False)
            self._show_final()
        self.btn_measure.setChecked(mode in ("item", "thick"))
        self.btn_dist.setChecked(mode == "between")
        self.viewer.set_measure_mode(mode)
        self._update_task()

    def close_measure(self):
        if self.viewer.measure_mode or self.btn_measure.isChecked() or self.btn_dist.isChecked():
            self.set_measure(None)

    def set_corner_mode(self, on: bool):
        if on:
            self.close_measure()
            self.btn_add_hole.setChecked(False)
            self._show_final()
        self.viewer.set_pick_mode(on)
        self.viewer.show_done(on)
        self._update_task()
        if not on and self.part is not None:
            n = sum(1 for c in self.part.rec.corners if c.keep_sharp)
            self.status(f"Köşe seçimi bitti: {n} keskin köşe.", 5000)

    def _update_task(self):
        mode = self.viewer.measure_mode
        msg = TASK_CORNER if self.cb_pick.isChecked() else TASK_HOLE if self.btn_add_hole.isChecked() else \
            MEASURE_TOOLS[mode][2] if mode else ""
        self.lbl_task.setText(msg)
        self.lbl_task.setVisible(bool(msg))

    def _show_final(self):
        """3B'de bitmiş parçayı göster (işlem ağacında başka hal seçiliyse)."""
        if self.part is None:
            return
        if self.stages:
            last = len(self.stages) - 1
            if self.viewer.tree.selected != last:
                self.viewer.tree.set_selected(last)
        self.viewer.show_stage(None, "son")

    def _build_part_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Girdiler")
        f = QFormLayout(g)
        self.lbl_file = QLabel("—")
        self.lbl_file.setWordWrap(True)
        f.addRow("Dosya", self.lbl_file)
        self.btn_solids = QPushButton("Katı Seçimi...")
        self.btn_solids.setToolTip("Montaj modelinde analize dahil edilecek katıları değiştirir.")
        self.btn_solids.clicked.connect(self.choose_solids)
        self.btn_solids.setVisible(False)
        self.lbl_body = QLabel("Katılar")
        self.lbl_body.setVisible(False)
        f.addRow(self.lbl_body, self.btn_solids)
        self.cmb_mat = QComboBox()
        self.cmb_mat.currentIndexChanged.connect(self.recalc)
        f.addRow("Malzeme *", self.cmb_mat)
        self.sp_qty = QSpinBox()
        self.sp_qty.setRange(1, 1_000_000)
        self.sp_qty.setValue(10)
        self.sp_qty.valueChanged.connect(self.recalc)
        f.addRow("Adet", self.sp_qty)
        self.cmb_mode = QComboBox()
        self.cmb_mode.addItem("Manuel / TXT Değerleri", MODE_MANUAL)
        self.cmb_mode.addItem("Optimize (Bilinen Parçalardan Öğrenilen)", MODE_OPTIMIZED)
        self.cmb_mode.currentIndexChanged.connect(self.on_mode_changed)
        f.addRow("Hesap Modu", self.cmb_mode)
        self.extra_box = QWidget()
        self.extra_lay = QGridLayout(self.extra_box)
        self.extra_lay.setContentsMargins(0, 0, 0, 0)
        self.extra_checks: dict[str, QCheckBox] = {}
        f.addRow("Ek İşlemler", self.extra_box)
        v.addWidget(g)

        g2 = QGroupBox("Parça")
        f2 = QFormLayout(g2)
        self.lbl_class = QLabel("—")
        self.lbl_dims = QLabel("—")
        self.lbl_vol = QLabel("—")
        self.lbl_stock = QLabel("—")
        self.lbl_feat = QLabel("—")
        self.lbl_feat.setWordWrap(True)
        for k, l in (("Tip", self.lbl_class), ("Ölçüler", self.lbl_dims), ("Hacim / Ağırlık", self.lbl_vol),
                     ("Ham Parça", self.lbl_stock), ("Özellikler", self.lbl_feat)):
            f2.addRow(k, l)
        v.addWidget(g2)

        g3 = QGroupBox("Rotalar (Ucuzdan Pahalıya)")
        v3 = QVBoxLayout(g3)
        self.tbl_routes = _table(["Rota", "Süre dk/Parça", "Hazırlık dk/İş", "Birim Maliyet", "Teklif (Kâr Dahil)"])
        self.tbl_routes.setMinimumHeight(150)
        self.tbl_routes.itemSelectionChanged.connect(self.show_ops)
        v3.addWidget(self.tbl_routes)
        self.lbl_summary = QLabel("Dosya menüsünden STEP Aç ile bir parça açın.")
        self.lbl_summary.setWordWrap(True)
        fnt = QFont()
        fnt.setPointSize(11)
        self.lbl_summary.setFont(fnt)
        v3.addWidget(self.lbl_summary)
        v.addWidget(g3, 1)

        self.lbl_warn = QLabel("")
        self.lbl_warn.setWordWrap(True)
        theme.style(self.lbl_warn, "color:{warn}")
        v.addWidget(self.lbl_warn)
        return w

    def _build_break_tab(self):
        """Seçili rotanın maliyet kırılımı ve adet tablosu (geniş alan)."""
        w = QWidget()
        v = QVBoxLayout(w)
        self.lbl_break = QLabel("Seçili rotanın maliyet kalemleri. Rota, Parça ve Maliyet sekmesinden ya da işlem "
                                "ağacından değiştirilir.")
        self.lbl_break.setWordWrap(True)
        v.addWidget(self.lbl_break)
        g = QGroupBox("Maliyet Kırılımı (Parça Başına)")
        gv = QVBoxLayout(g)
        self.tbl_break = _table(["Kalem", "Tutar / Parça"])
        gv.addWidget(self.tbl_break)
        v.addWidget(g, 3)
        self.grp_qty = QGroupBox("Adet Tablosu")
        qv = QVBoxLayout(self.grp_qty)
        self.tbl_qty = _table(["Adet", "Birim Maliyet", "Teklif (Kâr Dahil)", "Toplam Teklif"], stretch_col=None)
        qv.addWidget(self.tbl_qty)
        v.addWidget(self.grp_qty, 2)
        return w

    def _build_ops_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.lbl_ops = QLabel("Seçili rotanın işlem listesi. Rota tablosundan başka bir rota seçebilirsiniz.")
        self.lbl_ops.setWordWrap(True)
        v.addWidget(self.lbl_ops)
        self.tbl_ops = _table(["Tezgah", "Bağlama", "İşlem", "Takım", "Ayrıntı", "dk/Parça"], stretch_col=4)
        self.tbl_ops.itemSelectionChanged.connect(self.on_ops_selected)
        v.addWidget(self.tbl_ops, 1)
        self.lbl_ops_total = QLabel("")
        v.addWidget(self.lbl_ops_total)
        return w

    def _build_holes_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        t = QLabel("Programın bulduğu delikler. Dişli delikler 3B ekranda <span style='color:#cd37a0'><b>eflatun"
                   "</b></span> renkte ve yanında diş bilgisiyle (M3 x 0,5 - 4: diş, hatve, diş boyu) görünür. "
                   "Düzeltmek için satırları seçip (Ctrl ve Shift ile birden çok) tablonun altındaki "
                   "<b>Değiştir</b>'e basın ya da satıra çift tıklayın; 3B ekranda deliğe tıklamak da olur. Program deliği hiç tanımadıysa "
                   "<b>Dişli Delik Ekle</b> ile 3B'de deliğin iç yüzeyini seçin. Diş boyu delik derinliğinden kısa olabilir.")
        t.setWordWrap(True)
        v.addWidget(t)
        self.tbl_holes = _table(["No", "Çap mm", "Derinlik mm", "Tip", "Diş", "Hatve", "Diş Boyu mm", "Not"],
                                stretch_col=7)
        self.tbl_holes.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tbl_holes.itemSelectionChanged.connect(self.on_hole_selected)
        self.tbl_holes.cellDoubleClicked.connect(lambda *_: self.edit_selected_holes())
        v.addWidget(self.tbl_holes, 1)
        hb = QHBoxLayout()
        self.btn_edit_holes = QPushButton("Değiştir...")
        self.btn_edit_holes.setEnabled(False)
        self.btn_edit_holes.setToolTip("Seçili deliklerin diş bilgisini birlikte değiştirir.")
        self.btn_edit_holes.clicked.connect(self.edit_selected_holes)
        hb.addWidget(self.btn_edit_holes)
        self.lbl_holes = QLabel("")
        hb.addWidget(self.lbl_holes, 1)
        self.btn_add_hole = QPushButton("Dişli Delik Ekle")
        self.btn_add_hole.setCheckable(True)
        self.btn_add_hole.setStyleSheet("QPushButton:checked { background: #cd37a0; color: white; font-weight: bold; }")
        self.btn_add_hole.setToolTip("Programın delik olarak tanımadığı ya da dişsiz okuduğu bir deliğe diş tanımlar. "
                                     "Düğme basılıyken 3B ekranda deliğin iç yüzeyine tıklayın.")
        self.btn_add_hole.toggled.connect(self.set_add_hole_mode)
        hb.addWidget(self.btn_add_hole)
        v.addLayout(hb)
        return w

    def set_add_hole_mode(self, on: bool):
        if on:
            self.close_measure()
            self.cb_pick.setChecked(False)
            self._show_final()
        self.viewer.add_hole_mode = on
        if self.viewer.ok and self.viewer.analysis is not None:
            self.viewer._activation()
        self._update_task()

    def on_hole_selected(self):
        """Tabloda seçilen deliği 3B'de vurgula (gerekirse bitmiş parçaya geç)."""
        if not self.part:
            return
        rows = {i.row() for i in self.tbl_holes.selectedIndexes()}
        hs = self.part.rec.holes
        n = len([r for r in rows if r < len(hs)])
        self.btn_edit_holes.setEnabled(n > 0)
        self.btn_edit_holes.setText(f"{n} Deliği Değiştir..." if n > 1 else "Değiştir...")
        if not rows or min(rows) >= len(hs):
            self.viewer.highlight_hole(None)
            return
        self._show_final()
        self.viewer.highlight_hole(hs[min(rows)].id)

    def on_face_for_hole(self, fi: int):
        from ..recognition import hole_from_face
        from .. import threads as thr
        if not self.part:
            return
        h = hole_from_face(self.part.geom, self.part.rec, fi)
        if h is None:
            self.status("Seçilen yüz bir delik iç yüzeyi (iç silindir) değil. "
                                         "Deliğin içine tıklayın.", 6000)
            return
        if h in self.part.rec.holes:
            self.edit_hole(h.id)
            return
        h.set_thread(*thr.guess(h.diameter))
        d = ThreadDialog(h, self)
        if not d.exec():
            return
        name, pitch, length = d.result_values()
        h.set_thread(name, pitch, length)
        self.part.rec.holes.append(h)
        self._holes_changed()
        self.tbl_holes.selectRow(len(self.part.rec.holes) - 1)
        self.status(f"Delik {h.id} eklendi: " + (h.thread_text() or "dişsiz"), 6000)

    def _holes_changed(self):
        self.part.routes.clear()
        self.part.__dict__.pop("_stage_shapes", None)
        self.viewer.refresh_holes()
        self.fill_holes()
        self.fill_part_info()
        self.recalc()

    def fill_holes(self):
        if not self.part:
            return
        hs = self.part.rec.holes
        t = self.tbl_holes
        t.setRowCount(len(hs))
        for i, h in enumerate(hs):
            note = h.thread_warning() or ("elle düzenlendi" if h.user_edited else "")
            vals = [h.id, num(h.diameter, 2), num(h.depth, 2), "Boydan" if h.through else "Kör",
                    h.thread or "—", num(h.pitch, 2) if h.thread else "", num(h.thread_len, 1) if h.thread else "",
                    note]
            for j, val in enumerate(vals):
                it = _item(val, j in (0, 1, 2, 5, 6), bold=(j == 4 and bool(h.thread)))
                if j == 4 and h.thread:
                    it.setForeground(Qt.magenta)
                t.setItem(i, j, it)
        n = sum(1 for h in hs if h.thread)
        self.lbl_holes.setText(f"{len(hs)} delik, {n} dişli.")

    def edit_hole(self, hid: int):
        self.edit_holes([hid])

    def selected_hole_ids(self) -> list[int]:
        if not self.part:
            return []
        hs = self.part.rec.holes
        rows = sorted({i.row() for i in self.tbl_holes.selectedIndexes()})
        return [hs[r].id for r in rows if r < len(hs)]

    def edit_selected_holes(self):
        ids = self.selected_hole_ids()
        if ids:
            self.edit_holes(ids)

    def edit_holes(self, ids: list[int]):
        """Bir ya da birden çok deliğin diş bilgisini tek pencerede birlikte değiştir."""
        if not self.part:
            return
        hs = [x for x in self.part.rec.holes if x.id in ids]
        if not hs:
            return
        self.tabs.setCurrentIndex(self.tabs.indexOf(self.tbl_holes.parentWidget()))
        if len(hs) == 1:
            self.tbl_holes.selectRow(self.part.rec.holes.index(hs[0]))
        d = self.thread_dialog(hs)
        if not d.exec():
            return
        name, pitch, length = d.result_values()
        for h in hs:
            h.set_thread(name, pitch, length)
            h.user_edited = True
        self._holes_changed()
        sel = self.tbl_holes.selectionModel()
        for h in hs:
            r = self.part.rec.holes.index(h)
            self.tbl_holes.selectionModel().select(self.tbl_holes.model().index(r, 0),
                                                   sel.Select | sel.Rows)
        label = f"Delik {hs[0].id}" if len(hs) == 1 else f"{len(hs)} delik"
        self.status(f"{label}: " + (hs[0].thread_text() or "dişsiz"), 5000)

    def thread_dialog(self, holes):
        """Testlerde değiştirilebilir."""
        d = ThreadDialog(holes[0], self)
        if len(holes) > 1:
            d.setWindowTitle(f"{len(holes)} Delik – Diş Özellikleri")
            dmin = min(h.diameter for h in holes)
            dmax = max(h.diameter for h in holes)
            d.info.setText(f"{len(holes)} delik seçili (Ø{dmin:.2f}–{dmax:.2f} mm). "
                           "Seçilen diş hepsine uygulanır.")
        return d

    # ------------------------------------------------------------ işlem ağacı

    def current_result(self):
        if not self.evaluation:
            return None
        for r in self.evaluation.results:
            if r.route.name == self.route_name:
                return r
        return self.evaluation.results[0]

    def rebuild_tree(self):
        res = self.current_result()
        if res is None or not self.part:
            self.viewer.tree.set_stages([], {})
            return
        try:
            self.stages = stagemod.build_stages(self.part, res, self.evaluation)
        except Exception as exc:  # noqa: BLE001
            self.status(f"İşlem ağacı oluşturulamadı: {exc}", 8000)
            return
        cache = self.part.__dict__.setdefault("_thumbs", {})
        thumbs = {}
        from .thumbs import render
        for i, st in enumerate(self.stages):
            if st.kind == "proses":
                continue
            if st.kind == "op":
                key = f"op:{res.route.name}:{st.op_index}"
                if key in cache:
                    thumbs[i] = cache[key]
                continue
            key = f"{st.kind}:{st.title}"
            if key not in cache:
                try:
                    col = (150, 175, 215) if st.kind == "ham" else (176, 184, 196)
                    cache[key] = render(st.shape, (176, 88), col)
                except Exception:  # noqa: BLE001
                    cache[key] = None
            thumbs[i] = cache[key]
        sel = self.viewer.tree.selected
        self.viewer.tree.set_stages(self.stages, thumbs)
        if 0 <= sel < len(self.stages):
            self.viewer.tree.set_selected(sel)
        for i, st in enumerate(self.stages):
            if st.kind == "proses" and self.viewer.tree.is_expanded(i):
                self.on_tree_expand(i, True)

    def op_shape(self, st):
        res = self.current_result()
        if res is None or self.part is None:
            return None
        return stagemod.op_shape(self.part, res.route, st.op_index)

    def on_tree_expand(self, i: int, on: bool):
        """Tezgah kutusunun işlemleri açılınca her işlemden sonraki ara ürünü (CAD) hesapla ve küçük resmini çiz.
        Karmaşık parçada bu saniyeler sürebilir: resimler arayüzü kilitlemeden, olay döngüsü arasında
        birer birer hesaplanır (kutu hemen açılır, hazır olmayanlarda "Hesaplanıyor..." yazar)."""
        if not on or self.part is None:
            self.viewer.repaint_3d()
            return
        res = self.current_result()
        cache = self.part.__dict__.setdefault("_thumbs", {})
        tree = self.viewer.tree
        todo = []
        for k, st in enumerate(self.stages):
            if st.kind != "op" or st.parent != i:
                continue
            key = f"op:{res.route.name}:{st.op_index}"
            if key in cache:
                tree.thumbs[k] = cache[key]
            else:
                todo.append((k, st, key))
        tree.update()
        self.viewer.repaint_3d()
        self._thumb_gen = getattr(self, "_thumb_gen", 0) + 1
        if todo:
            self._thumb_step(self._thumb_gen, self.part, res, todo)

    def _thumb_step(self, gen, part, res, todo):
        """Sıradaki tek işlemin ara ürününü ve küçük resmini hesapla, sonra olay döngüsüne dön."""
        from PySide6.QtCore import QTimer
        if gen != getattr(self, "_thumb_gen", 0) or part is not self.part or not todo:
            return
        k, st, key = todo[0]
        cache = part.__dict__.setdefault("_thumbs", {})
        if key not in cache:
            from .thumbs import render
            try:
                shp = stagemod.op_shape(part, res.route, st.op_index)
                rm = stagemod.op_removed(part, res.route, st.op_index)
                cache[key] = render(shp, (160, 60), (176, 184, 196),
                                    extra=(rm, (255, 140, 26))) if shp is not None else None
            except Exception:  # noqa: BLE001
                cache[key] = None
        tree = self.viewer.tree
        if k < len(self.stages) and self.stages[k] is st:
            tree.thumbs[k] = cache[key]
            tree.update()
        QTimer.singleShot(0, lambda: self._thumb_step(gen, part, res, todo[1:]))

    def on_tree_state(self, i: int):
        st = self.stages[i]
        if st.kind != "son":
            self.close_measure()
        if st.kind == "op":
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                shp = self.op_shape(st)
                rm = stagemod.op_removed(self.part, self.current_result().route, st.op_index)
            finally:
                QApplication.restoreOverrideCursor()
            self.viewer.show_stage(shp, "ara", rm)
            self.select_op_row(st.op_index)
            self.status(f"3B görüntü: {st.title} sonrası ara ürün · turuncu: bu işlemde kaldırılan talaş", 6000)
            return
        self.viewer.show_stage(st.shape, st.kind)
        self.tbl_ops.clearSelection()
        self.status(f"3B görüntü: {st.title}", 4000)

    def select_op_row(self, k: int):
        """İşlemler sekmesinde rotanın k. işlemini seç (tablo rota sırasıyla doldurulur)."""
        t = self.tbl_ops
        if 0 <= k < t.rowCount():
            t.blockSignals(True)
            t.clearSelection()
            t.selectRow(k)
            t.blockSignals(False)
            t.scrollToItem(t.item(k, 0))

    def on_tree_process(self, i: int, pos):
        """Proses kutusuna tıklanınca alternatif prosesler kutunun sağında, 3B'nin üstünde açılır."""
        from .tree_overlay import AltPopup
        st = self.stages[i]
        self.select_ops_for(st.machine)
        if len(st.alternatives) < 2:
            return
        right = self.viewer.mapToGlobal(QPoint(self.viewer.width(), 0)).x() - 8
        pop = AltPopup(st.alternatives, self, max_right=right, origin=pos + QPoint(10, 0))
        pop.chosen.connect(self._choose_route)
        pop.scroll_target = self.viewer.tree
        pop.move(pos + QPoint(10, 0))
        pop.show()
        self._alt_popup = pop

    def _choose_route(self, name: str):
        self.viewer.repaint_3d()
        if name and name != self.current_result().route.name:
            self.route_name = name
            self.select_route_row()
            self.status(f"Rota değiştirildi: {self.route_name}", 5000)

    def select_ops_for(self, machine: str | None):
        if not machine:
            return
        self.tabs.setCurrentIndex(self.tabs.indexOf(self.tbl_ops.parentWidget()))
        name = MACHINE_NAMES.get(machine, machine)
        t = self.tbl_ops
        t.blockSignals(True)
        t.clearSelection()
        t.setSelectionMode(QAbstractItemView.MultiSelection)
        first = None
        for r in range(t.rowCount()):
            it = t.item(r, 0)
            if it and it.text() in (name, _t(name)):
                t.selectRow(r)
                first = r if first is None else first
        t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.blockSignals(False)
        if first is not None:
            t.scrollToItem(t.item(first, 0))

    def on_ops_selected(self):
        rows = {i.row() for i in self.tbl_ops.selectedIndexes()}
        if not rows or not self.stages:
            return
        it = self.tbl_ops.item(min(rows), 0)
        if it is None:
            return
        for i, st in enumerate(self.stages):
            if st.kind == "proses" and it.text() in (MACHINE_NAMES.get(st.machine, st.machine),
                                                     _t(MACHINE_NAMES.get(st.machine, st.machine))):
                self.viewer.tree.set_selected(i)
                break

    def select_route_row(self):
        names = [r.route.name for r in self.evaluation.results]
        row = names.index(self.route_name) if self.route_name in names else 0
        self.tbl_routes.selectRow(row)
        self.show_ops()

    def _build_corner_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        txt = QLabel("Tasarımda keskin bırakılmış iç köşeler, parmak frezenin bırakacağı <b>minimum radyusla</b> "
                     "işlenmiş kabul edilir; bunlar için ek bağlama, özel takım veya özel proses hesaplanmaz. "
                     "Gerçekten keskin kalması gereken köşeleri işaretleyin (listeden veya 3B ekranda "
                     "'Keskin Köşe Seç' açıkken tıklayarak). İşaretli köşelere 'Keskin İç Köşe' ek gideri eklenir.")
        txt.setWordWrap(True)
        v.addWidget(txt)
        h = QHBoxLayout()
        h.addWidget(QLabel("Kabul Edilen Minimum İç Köşe Radyusu:"))
        self.sp_radius = QDoubleSpinBox()
        self.sp_radius.setRange(0.1, 50)
        self.sp_radius.setSuffix(" mm")
        self.sp_radius.setValue(self.settings.params.min_corner_radius)
        self.sp_radius.valueChanged.connect(self.on_radius_changed)
        h.addWidget(self.sp_radius)
        h.addStretch(1)
        v.addLayout(h)
        self.tbl_corners = _table(["Keskin Kalsın", "Köşe", "Uzunluk mm", "Konum (x, y, z)"], stretch_col=3)
        self.tbl_corners.itemChanged.connect(self.on_corner_item_changed)
        self.tbl_corners.itemSelectionChanged.connect(self.on_corner_selected)
        v.addWidget(self.tbl_corners, 1)
        hb = QHBoxLayout()
        self.lbl_corners = QLabel("")
        self.lbl_corners.setWordWrap(True)
        hb.addWidget(self.lbl_corners, 1)
        b = QPushButton("Köşe Ekle")
        b.setToolTip("Programın tanımadığı bir iç köşeyi 3B'de kenarına tıklayarak ekleyin.")
        b.clicked.connect(lambda: self.cb_pick.setChecked(True))
        hb.addWidget(b)
        v.addLayout(hb)
        return w

    def _edit_button(self, cb):
        b = QPushButton("Değiştir")
        b.clicked.connect(cb)
        return b

    def ask_bodies(self, names, volumes, checked=None):
        """Montaj modelinde katı seçimi penceresi (testlerde değiştirilebilir). None = vazgeçildi."""
        from .dialogs import SolidsDialog
        d = SolidsDialog(names, volumes, checked, self)
        return d.selected() if d.exec() else None

    def load(self, path: str, bodies: list[int] | int | None = None, analyse: bool = False):
        """STEP'i açar ve 3B'de gösterir. Analiz, Analiz Et düğmesiyle (ya da analyse=True) yapılır."""
        from .. import geometry
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.status(f"Okunuyor: {path}")
        QApplication.processEvents()
        try:
            parts = geometry.read_step_parts(path)
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Hata", f"Dosya okunamadı:\n{exc}\n\n{traceback.format_exc()[-800:]}")
            return
        QApplication.restoreOverrideCursor()
        if not parts:
            QMessageBox.critical(self, "Hata", "STEP dosyasında katı model bulunamadı.")
            return
        if isinstance(bodies, int):
            bodies = [bodies]
        if bodies is None:
            if len(parts) > 1:
                bodies = self.ask_bodies([n for n, _ in parts], [geometry.volume(s) for _, s in parts])
                if not bodies:
                    self.status("Açma iptal edildi.", 4000)
                    return
            else:
                bodies = [0]
            if hasattr(self.win, "add_recent"):
                self.win.add_recent(path)
        bodies = [b for b in bodies if 0 <= b < len(parts)] or [0]
        self.step_path = path
        self.step_parts = parts
        self.bodies = bodies
        self.shape = geometry.combine([parts[b][1] for b in bodies])
        self.part = None
        self.evaluation = None
        self.mfg = None
        self.lbl_mfg.setVisible(False)
        self.cb_pick.setChecked(False)
        self.btn_add_hole.setChecked(False)
        self.close_measure()
        self.title = Path(path).stem
        self.win.page_renamed(self)
        self.lbl_file.setText(Path(path).name)
        self.lbl_file.setToolTip(path)
        multi = len(parts) > 1
        self.btn_solids.setText(f"{len(bodies)} / {len(parts)} Katı Seçili · Değiştir...")
        self.btn_solids.setVisible(multi)
        self.lbl_body.setVisible(multi)
        self.cmb_mat.blockSignals(True)
        i = self.cmb_mat.findData(DEFAULT_MATERIAL)
        if not self.cmb_mat.currentData():
            self.cmb_mat.setCurrentIndex(i if i >= 0 else min(1, self.cmb_mat.count() - 1))
        self.cmb_mat.blockSignals(False)
        self._clear_results()
        self.viewer.show_shape(self.shape)
        for b in (self.btn_measure, self.btn_dist):
            b.setEnabled(True)
        self.btn_analyse.setEnabled(True)
        self.btn_analyse.setText("Analiz Et")
        self.lbl_summary.setText("<b>Model yüklendi.</b> Malzeme ve adedi seçip sağ alttaki <b>Analiz Et</b> "
                                 "düğmesine basın.")
        self.status("Model yüklendi. Analiz için Analiz Et düğmesine basın.")
        self.win._update_actions()
        if analyse:
            self.run_analysis()

    def choose_solids(self):
        if not getattr(self, "step_parts", None):
            return
        from .. import geometry
        sel = self.ask_bodies([n for n, _ in self.step_parts], [geometry.volume(s) for _, s in self.step_parts],
                              self.bodies)
        if sel and sel != self.bodies:
            self.load(self.step_path, sel)

    def _clear_results(self):
        for t in (self.tbl_routes, self.tbl_break, self.tbl_qty, self.tbl_ops, self.tbl_holes, self.tbl_corners):
            t.setRowCount(0)
        for lab in (self.lbl_class, self.lbl_dims, self.lbl_vol, self.lbl_stock, self.lbl_feat):
            lab.setText("—")
        self.lbl_warn.setText("")
        self.viewer.tree.set_stages([], {})
        self.stages = []
        self.btn_report.setEnabled(False)

    def run_analysis(self):
        """Analiz Et: geometri tanıma, ham malzeme, rotalar ve maliyet."""
        from ..analysis import analyse_shape
        if getattr(self, "shape", None) is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.status("Analiz ediliyor...")
        QApplication.processEvents()
        try:
            self.part = analyse_shape(self.step_path, self.shape, self.settings, self.bodies, len(self.step_parts))
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Hata", f"Model analiz edilemedi:\n{exc}\n\n{traceback.format_exc()[-800:]}")
            return
        QApplication.restoreOverrideCursor()
        pa = self.part
        self.close_measure()
        self.viewer.show_part(pa, self.cb_stock.isChecked())
        self.fill_part_info()
        self.fill_holes()
        self.fill_corners()
        if self.drawing_panel.dr is None:       # teknik resim yoksa STEP içindeki PMI toleransları
            from .. import drawing as D
            pmi = D.read_pmi(self.step_path)
            if pmi:
                self.drawing_panel.dr = D.Drawing(path="", tols=pmi)
                self.drawing_panel.lbl_file.setText(_t("STEP PMI toleransları"))
                self.drawing_panel._update_visibility()
        pa.drawing = self.drawing_panel.dr
        self.drawing_panel.rematch()
        self.drawing_panel.refresh()
        self._drawing_tab_text()
        self.route_name = None
        self.viewer.tree.selected = -1
        self.btn_analyse.setEnabled(False)
        self.btn_analyse.setText("Analiz Edildi ✓")
        if not self.cmb_mat.currentData():
            self.status("Malzeme seçin: maliyet malzeme seçilince hesaplanır.")
        self.recalc()

    # ------------------------------------------------------------ teknik resim
    def on_file_chosen(self, kind: str, path: str):
        """Boş ekrandaki kartlardan ya da pencereye sürüklenen dosya."""
        if kind == "pdf" or path.lower().endswith(".pdf"):
            if self.drawing_panel.load(path):
                self.subtabs.setCurrentWidget(self.drawing_panel)
        else:
            self.load(path)

    def open_pair(self, step: str, pdf: str):
        """Giriş kartlarından: önce teknik resim (analiz toleransları kullansın), sonra STEP açılır."""
        if pdf:
            ok = self.drawing_panel.load(pdf)
            if ok and not step and self.part is None:
                self.subtabs.setCurrentWidget(self.drawing_panel)
        if step:
            self.subtabs.setCurrentIndex(0)
            self.load(step)

    def stage_file(self, kind: str, path: str) -> bool:
        """Pencereye bırakılan dosya: parça henüz açılmadıysa giriş kartına yüklenir (hemen açılmaz)."""
        if self.part is None and not self.viewer.drop.isHidden():
            self.subtabs.setCurrentIndex(0)
            self.viewer.drop.stage(kind, path)
            return True
        return False

    def _drawing_tab_text(self):
        dr = self.drawing_panel.dr
        self.subtabs.setTabText(1, _t("Teknik Resim") + (f" ({len(dr.tols)})" if dr is not None else ""))

    def on_drawing_changed(self):
        self._drawing_tab_text()
        if self.part is not None:
            self.part.drawing = self.drawing_panel.dr
            self.recalc()
            self.drawing_panel._summary()

    def update_mfg(self):
        """Üretilebilirlik bandı: 'Bu Parça CNC ile Üretiliyor' ya da uyarı."""
        from .. import manufacturability as mfg
        if not self.part:
            self.mfg = None
            self.lbl_mfg.setVisible(False)
            return
        try:
            self.mfg = mfg.check(self.part)
        except Exception:  # noqa: BLE001
            self.mfg = None
            self.lbl_mfg.setVisible(False)
            return
        self.show_mfg()

    def show_mfg(self):
        from .. import manufacturability as mfg
        c = self.mfg
        if c is None:
            return
        key = {mfg.CNC: "ok", mfg.CNC_EXTRA: "warnbox", mfg.NOT_CNC: "errbox"}[c.status]
        icon = {"ok": "✓", "warnbox": "⚠", "errbox": "✕"}[key]
        n_warn = sum(1 for lv, _ in c.items if lv != "ok")
        more = _t("Ayrıntıları Gizle") if self.mfg_open else _t("Ayrıntılar")
        html = f"<b>{icon} {_t(c.title)}</b>"
        if n_warn:
            html += f" &nbsp;·&nbsp; {n_warn} {_t('uyarı')}"
        html += f" &nbsp;<u>{more}</u>"
        if self.mfg_open:
            mark = {"ok": "✓", "uyari": "⚠", "hata": "✕"}
            html += "<br>" + "<br>".join(f"{mark[lv]} {_t(tx)}" for lv, tx in c.items)
        theme.style(self.lbl_mfg, "QLabel {{ background:{%s_bg}; color:{%s_fg}; border:1px solid {%s_edge}; "
                                  "border-radius:4px; padding:5px 8px; }}" % (key, key, key))
        self.lbl_mfg.setText(html)
        self.lbl_mfg.setVisible(True)

    def toggle_mfg_details(self):
        self.mfg_open = not self.mfg_open
        self.show_mfg()

    def on_mode_changed(self):
        self.settings.mode = self.cmb_mode.currentData()
        self.win.recalc_all()

    def on_radius_changed(self, v):
        self.settings.params.min_corner_radius = v
        self.win.mark_dirty()
        self.fill_corners()

    def fill_part_info(self):
        pa = self.part
        G, R = pa.geom, pa.rec
        self.lbl_class.setText("Dönel (Torna)" if R.part_class == "donel" else "Prizmatik (Frezeleme)")
        e = R.extents
        if R.part_class == "donel":
            self.lbl_dims.setText(f"Ø{num(e[0])} × {num(e[2])} mm")
        else:
            self.lbl_dims.setText(f"{num(e[0])} × {num(e[1])} × {num(e[2])} mm")
        self.lbl_stock.setText(R.stock.label())
        holes = len(R.holes)
        threads = sum(1 for h in R.holes if h.thread)
        parts = [f"{holes} delik ({threads} dişli)", f"{len(R.corners)} keskin iç köşe"]
        if R.side_dirs:
            parts.append(f"{len(R.side_dirs)} yan yön")
        if R.angled_dirs:
            parts.append(f"{len(R.angled_dirs)} açılı yön")
        if R.freeform_area > 0:
            parts.append(f"{num(R.freeform_area / 100)} cm² serbest yüzey")
        if R.min_fillet:
            parts.append(f"en küçük iç radyus R{num(R.min_fillet)}")
        self.lbl_feat.setText(", ".join(parts))
        warn = list(R.warnings)
        if pa.body_count > 1:
            warn.append(f"Montaj modeli: {pa.body_count} katıdan {len(pa.bodies)} tanesi analize dahil. "
                        "Değiştirmek için Katı Seçimi düğmesini kullanın.")
        self.lbl_warn.setText("\n".join(warn))

    def update_mass(self):
        if not self.part:
            return
        code = self.cmb_mat.currentData()
        v = self.part.geom.volume
        if code:
            m = self.settings.prices.materials[code]
            self.lbl_vol.setText(f"{num(v / 1000)} cm³ / {num(v / 1e6 * m.density, 3)} kg  "
                                 f"(ham: {num(self.part.rec.stock.volume / 1e6 * m.density, 3)} kg)")
        else:
            self.lbl_vol.setText(f"{num(v / 1000)} cm³")

    def recalc(self):
        if not self.part:
            return
        self.update_mass()
        code = self.cmb_mat.currentData()
        if not code:
            self.tbl_routes.setRowCount(0)
            self.tbl_break.setRowCount(0)
            self.tbl_qty.setRowCount(0)
            self.lbl_summary.setText("<b>Malzeme seçin.</b> Maliyet ve işlem ağacı malzeme seçilince hesaplanır.")
            self.evaluation = None
            self.viewer.tree.set_stages([], {})
            self.btn_report.setEnabled(False)
            return
        extras = [k for k, c in self.extra_checks.items() if c.isChecked()]
        try:
            ev = self.part.evaluate(self.settings, code, self.sp_qty.value(), extras, self.cmb_mode.currentData())
        except Exception as exc:  # noqa: BLE001
            self.lbl_summary.setText(f"Hesaplanamadı: {exc}")
            return
        self.evaluation = ev
        self.drawing_panel._summary()
        t = self.tbl_routes
        t.blockSignals(True)
        t.setRowCount(len(ev.results))
        for i, r in enumerate(ev.results):
            vals = [r.route.name, num(r.total_minutes), num(sum(m.setup_min for m in r.machines), 0),
                    tl(r.unit_cost), tl(r.unit_price)]
            for j, val in enumerate(vals):
                t.setItem(i, j, _item(val, j >= 1, bold=(i == 0)))
        names = [r.route.name for r in ev.results]
        if self.route_name not in names:
            self.route_name = None
        t.selectRow(names.index(self.route_name) if self.route_name else 0)
        t.blockSignals(False)
        lo, hi = ev.low_high
        mode = "optimize" if ev.mode == MODE_OPTIMIZED else "manuel/TXT"
        cal = ""
        if ev.mode == MODE_OPTIMIZED:
            cal = f" · {ev.calib.n} kalibrasyon örneği" if ev.calib and ev.calib.n else \
                " · <span style='color:" + theme.css("{warn}") + "'>kalibrasyon örneği yok, manuel değerler kullanıldı</span>"
        self.lbl_summary.setText(
            f"Önerilen: <b>{ev.best.route.name}</b> · Birim Maliyet <b>{tl(ev.best.unit_cost)}</b> · "
            f"Teklif <b>{tl(ev.best.unit_price)}</b><br>Rotalar arası ortalama {tl(ev.average)} "
            f"(aralık {tl(lo)} – {tl(hi)}) · {self.sp_qty.value()} adet · mod: {mode}{cal}")
        self.btn_report.setEnabled(True)
        self.show_ops()
        self.win._update_actions()
        self.status(f"Hesaplandı · fiyat kaynağı: {self.settings.prices.source}")

    def fill_breakdown(self):
        """Seçili rotanın maliyet kırılımı."""
        ev = self.evaluation
        if not ev:
            return
        b = self.current_result() or ev.best
        st = self.part.rec.stock
        cut = f", +%{num((st.price_factor - 1) * 100, 0)} kesim" if st.cut_plate else ""
        rows = [(f"Hammadde ({num(b.material_kg, 3)} kg ham, %{num(self.settings.prices.scrap * 100, 0)} fire{cut})",
                 b.material_cost)]
        for m in b.machines:
            rows.append((f"{m.name}: {num(m.run_min)} dk × {tl(m.rate)}/saat", m.run_cost))
        for m in b.machines:
            rows.append((f"{m.name} Hazırlık: {num(m.setup_min, 0)} dk ÷ {b.qty} adet", m.setup_cost / b.qty))
        rows += list(b.extras)
        rows.append(("Birim Maliyet", b.unit_cost))
        rows.append((f"Kâr (%{num(self.settings.prices.profit * 100, 0)})", b.unit_price - b.unit_cost))
        rows.append(("Teklif Birim Fiyatı", b.unit_price))
        t = self.tbl_break
        t.setRowCount(len(rows))
        for i, (k, val) in enumerate(rows):
            bold = k in ("Birim Maliyet", "Teklif Birim Fiyatı")
            t.setItem(i, 0, _item(k, bold=bold))
            t.setItem(i, 1, _item(tl(val), True, bold))
        self.lbl_break.setText(f"Rota: <b>{b.route.name}</b> · {b.qty} adet · Birim Maliyet <b>{tl(b.unit_cost)}</b> "
                               f"· Teklif <b>{tl(b.unit_price)}</b>")
        self.grp_qty.setTitle(f"Adet Tablosu (Rota: {b.route.name})")
        table = ev.qty_table_for(b.route.name)
        t = self.tbl_qty
        t.setRowCount(len(table))
        for i, (q, c, p) in enumerate(table):
            for j, val in enumerate([q, tl(c), tl(p), tl(p * q)]):
                t.setItem(i, j, _item(val, True, bold=(q == self.sp_qty.value())))

    def show_ops(self):
        if not self.evaluation:
            return
        rows = {i.row() for i in self.tbl_routes.selectedIndexes()}
        r = self.evaluation.results[min(rows) if rows else 0]
        if rows:
            self.route_name = r.route.name if min(rows) > 0 else None
        ops = r.route.ops
        t = self.tbl_ops
        t.setRowCount(len(ops) + len(r.machines))
        i = 0
        for o in ops:
            for j, val in enumerate([MACHINE_NAMES.get(o.machine, o.machine), o.setup_no, o.name, o.tool,
                                     o.detail, num(o.minutes, 2)]):
                t.setItem(i, j, _item(val, j in (1, 5)))
            i += 1
        run = r.route.run_minutes()
        for m in r.machines:
            ops_min = sum(o.minutes for o in ops if o.machine == m.machine)
            other = run.get(m.machine, 0) - ops_min
            for j, val in enumerate([m.name, r.route.setups.get(m.machine, 1), "Takım Değişimi + Bağlama", "",
                                     f"{r.route.tool_changes.get(m.machine, 0)} takım değişimi, "
                                     f"{r.route.setups.get(m.machine, 1)} bağlama, katsayı ×{num(m.factor, 2)}",
                                     num(m.run_min - ops_min, 2)]):
                t.setItem(i, j, _item(val, j in (1, 5)))
            i += 1
        notes = "  ·  ".join(r.route.notes)
        self.lbl_ops.setText(f"Rota: <b>{r.route.name}</b>" + (f"  ·  {notes}" if notes else "")
                             + "<br>Kullanılan Takımlar: " + ", ".join(r.route.tool_list()))
        self.lbl_ops_total.setText(f"Toplam {num(r.total_minutes)} dk/parça, Hazırlık "
                                   f"{num(sum(m.setup_min for m in r.machines), 0)} dk/iş")
        self.fill_breakdown()
        self.rebuild_tree()

    def fill_corners(self):
        if not self.part:
            return
        self.update_mfg()
        t = self.tbl_corners
        t.blockSignals(True)
        cs = self.part.rec.corners
        t.setRowCount(len(cs))
        for i, c in enumerate(cs):
            chk = QTableWidgetItem("")
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if c.keep_sharp else Qt.Unchecked)
            t.setItem(i, 0, chk)
            t.setItem(i, 1, _item(f"Köşe {c.id}" + (" (Elle Eklendi)" if c.user_added else "")))
            t.setItem(i, 2, _item(num(c.length), True))
            x, y, z = c.mid
            t.setItem(i, 3, _item(f"{num(x)}, {num(y)}, {num(z)}"))
        t.blockSignals(False)
        n = self.part.sharp_count()
        r = self.settings.params.min_corner_radius
        self.lbl_corners.setText(f"{len(cs)} keskin iç köşe bulundu. {len(cs) - n} köşe R{num(r)} mm ile işlenmiş "
                                 f"kabul ediliyor (ek maliyet yok); {n} köşe keskin kalacak (ek gider).")

    def on_corner_item_changed(self, item):
        if item.column() != 0 or not self.part:
            return
        c = self.part.rec.corners[item.row()]
        c.keep_sharp = item.checkState() == Qt.Checked
        self.viewer.update_corner(c)
        self.fill_corners()
        self.recalc()

    def on_corner_selected(self):
        rows = {i.row() for i in self.tbl_corners.selectedIndexes()}
        if self.part and rows:
            self.viewer.highlight_corner(self.part.rec.corners[min(rows)])

    def on_edge_for_corner(self, ei: int):
        """Programın tanımadığı iç köşeyi kullanıcı ekler (keskin kalacak)."""
        from ..recognition import corner_from_edge
        if not self.part:
            return
        c = corner_from_edge(self.part.geom, self.part.rec, ei)
        if c is None:
            self.status("Seçilen kenar bir iç köşe değil (dış kenar ya da düz geçiş). İki yüzün içe doğru "
                        "birleştiği kenara tıklayın.", 6000)
            return
        if c in self.part.rec.corners:
            self.on_corner_clicked(c.id)
            return
        self.part.rec.corners.append(c)
        self.viewer.add_corner(c)
        self.fill_corners()
        self.tbl_corners.selectRow(len(self.part.rec.corners) - 1)
        self.recalc()
        self.status(f"Köşe {c.id} eklendi ve keskin kalacak olarak işaretlendi.", 5000)

    def on_corner_clicked(self, cid: int):
        if not self.part:
            return
        for i, c in enumerate(self.part.rec.corners):
            if c.id == cid and c.user_added:
                # elle eklenen köşeye tekrar tıklamak onu tamamen kaldırır
                self.part.rec.corners.pop(i)
                self.viewer.remove_corner(cid)
                self.fill_corners()
                self.recalc()
                self.status(f"Köşe {cid} kaldırıldı.", 4000)
                break
            if c.id == cid:
                c.keep_sharp = not c.keep_sharp
                self.viewer.update_corner(c)
                self.fill_corners()
                self.tbl_corners.selectRow(i)
                self.recalc()
                self.status(
                    f"Köşe {cid}: {'keskin kalacak' if c.keep_sharp else 'radyuslu kabul'}", 4000)
                break

    def report_context(self, with_image: bool = True):
        from .. import report
        return report.ReportContext(self.part, self.evaluation, self.settings, self.cmb_mat.currentData(),
                                    self.sp_qty.value(), image=self.viewer_image() if with_image else None,
                                    result=self.current_result())

    def export_report(self, kind: str | None = None):
        if not (self.part and self.evaluation):
            return
        from .. import report
        kind = kind or self.settings.report_format
        ext = "pdf" if kind == "pdf" else "xlsx"
        p, _ = QFileDialog.getSaveFileName(self, "Raporu Kaydet", f"{self.part.name}_teklif.{ext}",
                                           f"{ext.upper()} (*.{ext})")
        if not p:
            return
        try:
            ctx = self.report_context()
            if kind == "pdf":
                report.write_pdf(ctx, p)
            else:
                report.write_xlsx(ctx, p)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Rapor Yazılamadı", f"{exc}\n\n{traceback.format_exc()[-800:]}")
            return
        self.status(f"Rapor kaydedildi: {p}", 8000)

    # ------------------------------------------------------------ analiz dosyası
    def state(self) -> dict:
        """Kaydet: STEP yolu ve kullanıcı seçimleri (geometri STEP'ten yeniden okunur)."""
        pa = self.part
        return {"version": 1, "step": pa.path if pa else None, "body": pa.body_index if pa else None, "bodies": list(getattr(self, "bodies", []) or []),
                "material": self.cmb_mat.currentData(), "qty": self.sp_qty.value(),
                "extras": [k for k, c in self.extra_checks.items() if c.isChecked()],
                "route": self.route_name,
                "holes": [{"face": h.faces[0], "thread": h.thread, "pitch": h.pitch, "len": h.thread_len,
                           "edited": h.user_edited} for h in pa.rec.holes] if pa else [],
                "sharp": [c.id for c in pa.rec.corners if c.keep_sharp and not c.user_added] if pa else [],
                "added_corners": [c.edge for c in pa.rec.corners if c.user_added] if pa else [],
                "drawing": self.drawing_panel.dr.to_dict() if self.drawing_panel.dr is not None else None}

    def save_project(self, path: str):
        Path(path).write_text(json.dumps(self.state(), ensure_ascii=False, indent=1), encoding="utf-8")
        self.project_path = path

    def open_project(self, path: str):
        from ..recognition import hole_from_face
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        step = d.get("step")
        if not step or not Path(step).exists():
            raise FileNotFoundError(f"Analizin STEP dosyası bulunamadı: {step}")
        bodies = d.get("bodies")
        if bodies is None and d.get("body") is not None:
            bodies = [d["body"]]
        dd = d.get("drawing")
        if dd:
            from .. import drawing as D
            saved = D.Drawing.from_dict(dd)
            if saved.path and Path(saved.path).exists():
                self.drawing_panel.load(saved.path, saved=saved)
            else:
                self.drawing_panel.dr = saved
                self.drawing_panel._update_visibility()
                self.drawing_panel.refresh()
        self.load(step, bodies, analyse=True)
        pa = self.part
        if pa is None:
            return
        by_face = {h.faces[0]: h for h in pa.rec.holes}
        for hd in d.get("holes", []):
            h = by_face.get(hd["face"])
            if h is None:
                h = hole_from_face(pa.geom, pa.rec, hd["face"])
                if h is None:
                    continue
                pa.rec.holes.append(h)
            h.set_thread(hd.get("thread"), hd.get("pitch"), hd.get("len"))
            h.user_edited = bool(hd.get("edited"))
        from ..recognition import corner_from_edge
        sharp = set(d.get("sharp", []))
        for c in pa.rec.corners:
            c.keep_sharp = c.id in sharp
            self.viewer.update_corner(c)
        for ei in d.get("added_corners", []):
            c = corner_from_edge(pa.geom, pa.rec, ei)
            if c is not None and c not in pa.rec.corners:
                pa.rec.corners.append(c)
                self.viewer.add_corner(c)
        for k, c in self.extra_checks.items():
            c.blockSignals(True)
            c.setChecked(k in d.get("extras", []))
            c.blockSignals(False)
        self.sp_qty.blockSignals(True)
        self.sp_qty.setValue(int(d.get("qty", 10)))
        self.sp_qty.blockSignals(False)
        i = self.cmb_mat.findData(d.get("material"))
        self.cmb_mat.blockSignals(True)
        self.cmb_mat.setCurrentIndex(max(i, 0))
        self.cmb_mat.blockSignals(False)
        self.route_name = d.get("route")
        pa.routes.clear()
        self.viewer.refresh_holes()
        self.fill_holes()
        self.fill_corners()
        self.fill_part_info()
        self.recalc()
        self.project_path = path

    def viewer_image(self) -> str | None:
        import tempfile
        path = str(Path(tempfile.gettempdir()) / f"stepmaliyet_view_{id(self)}.png")
        if self.part is None:
            return None
        self.close_measure()
        self._show_final()
        if self.viewer.snapshot_plain(path):
            return path
        # 3B görüntü yoksa yazılımla çiz (renksiz izometrik)
        try:
            from .thumbs import render
            if render(self.part.geom.shape, (1200, 860), view=(1.0, -1.0, 1.0)).save(path):
                return path
        except Exception:  # noqa: BLE001
            pass
        return None

