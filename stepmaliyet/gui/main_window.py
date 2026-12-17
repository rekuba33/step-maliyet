"""Ana pencere."""
from __future__ import annotations

import traceback
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMenu,
                               QMessageBox,
                               QPushButton, QScrollArea, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem,
                               QTabWidget, QToolBar, QVBoxLayout, QWidget)

from .. import __version__, calibration, prices as pricemod, settings as setmod
from ..analysis import PartAnalysis, analyse_file
from ..prices import Extra, Machine, Material
from ..process import MACHINE_NAMES
from ..settings import MODE_MANUAL, MODE_OPTIMIZED
from .. import stages as stagemod
from .dialogs import FieldDialog, SampleDialog, ThreadDialog
from .viewer import Viewer


def tl(x: float) -> str:
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} TL"


def num(x: float, d: int = 1) -> str:
    s = f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def _item(text, align_right=False, bold=False):
    it = QTableWidgetItem(str(text))
    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
    if align_right:
        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if bold:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    return it


def _table(headers, stretch_col=0):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    if stretch_col is not None:
        t.horizontalHeader().setSectionResizeMode(stretch_col, QHeaderView.Stretch)
    return t


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"STEP Maliyet {__version__}")
        self.resize(1400, 880)
        self.settings = setmod.load()
        self.dirty = False
        self.part: PartAnalysis | None = None
        self.evaluation = None

        tb = QToolBar("Ana")
        tb.setMovable(False)
        self.addToolBar(tb)
        a_open = QAction("STEP aç", self)
        a_open.setShortcut(QKeySequence.Open)
        a_open.triggered.connect(self.open_step)
        tb.addAction(a_open)
        tb.addSeparator()
        self.a_pdf = QAction("PDF rapor", self)
        self.a_pdf.triggered.connect(lambda: self.export_report("pdf"))
        self.a_xls = QAction("Excel rapor", self)
        self.a_xls.triggered.connect(lambda: self.export_report("xlsx"))
        tb.addAction(self.a_pdf)
        tb.addAction(self.a_xls)
        self.a_pdf.setEnabled(False)
        self.a_xls.setEnabled(False)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.viewer = Viewer()
        self.viewer.cornerClicked.connect(self.on_corner_clicked)
        self.viewer.holeClicked.connect(self.edit_hole)
        self.viewer.faceClicked.connect(self.on_face_for_hole)
        self.viewer.tree.stateClicked.connect(self.on_tree_state)
        self.viewer.tree.processClicked.connect(self.on_tree_process)
        self.route_name = None      # kullanıcının seçtiği rota (yoksa en ucuz)
        self.stages = []
        lv.addWidget(self.viewer, 1)
        vb = QHBoxLayout()
        b_fit = QPushButton("Sığdır")
        b_fit.clicked.connect(self.viewer.fit)
        self.cb_stock = QCheckBox("Ham parçayı göster")
        self.cb_stock.setChecked(True)
        self.cb_stock.toggled.connect(self.viewer.toggle_stock)
        self.cb_pick = QCheckBox("Keskin köşe seç (3B'de tıkla)")
        self.cb_pick.toggled.connect(self.viewer.set_pick_mode)
        self.cb_pick.toggled.connect(lambda on: on and self.btn_add_hole.setChecked(False))
        legend = QLabel("<span style='color:#dc3232'>■</span> radyuslu kabul  "
                        "<span style='color:#14965a'>■</span> keskin kalacak  "
                        "<span style='color:#e8be5a'>■</span> delik  "
                        "<span style='color:#cd37a0'>■</span> dişli delik")
        self.cb_labels = QCheckBox("Diş etiketleri")
        self.cb_labels.setChecked(True)
        self.cb_labels.toggled.connect(self.viewer.set_labels)
        for w in (b_fit, self.cb_stock, self.cb_pick, self.cb_labels):
            vb.addWidget(w)
        vb.addStretch(1)
        lv.addLayout(vb)
        vb2 = QHBoxLayout()
        vb2.addWidget(legend)
        vb2.addStretch(1)
        lv.addLayout(vb2)
        hint = QLabel("Orta tuş: kaydır · orta + sağ basılı: döndür · orta basılıyken sağ tıkla bırak ve "
                      "orta ile sürükle: yakınlaştır · orta tık: merkeze al · sol tık deliğe: diş düzenle")
        hint.setStyleSheet("color:#667; font-size:11px")
        hint.setWordWrap(True)
        lv.addWidget(hint)
        split.addWidget(left)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_part_tab(), "Parça ve maliyet")
        self.tabs.addTab(self._build_ops_tab(), "İşlemler")
        self.tabs.addTab(self._build_holes_tab(), "Delikler / dişler")
        self.tabs.addTab(self._build_corner_tab(), "Keskin köşeler")
        self.tabs.addTab(self._build_prices_tab(), "Maliyetler")
        self.tabs.addTab(self._build_calib_tab(), "Kalibrasyon")
        split.addWidget(self.tabs)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([820, 580])
        self.tabs.setUsesScrollButtons(True)
        self.setCentralWidget(split)
        self.statusBar().showMessage("STEP dosyası açın (Ctrl+O) veya pencereye sürükleyip bırakın.")
        self.setAcceptDrops(True)
        self.refresh_prices()
        self.refresh_calib()

    # =====================================================================
    # Sekme: parça
    # =====================================================================
    def _build_part_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Girdiler")
        f = QFormLayout(g)
        self.lbl_file = QLabel("—")
        self.lbl_file.setWordWrap(True)
        f.addRow("Dosya", self.lbl_file)
        self.cmb_body = QComboBox()
        self.cmb_body.currentIndexChanged.connect(self.on_body_changed)
        self.cmb_body.setVisible(False)
        self.lbl_body = QLabel("Gövde")
        self.lbl_body.setVisible(False)
        f.addRow(self.lbl_body, self.cmb_body)
        self.cmb_mat = QComboBox()
        self.cmb_mat.currentIndexChanged.connect(self.recalc)
        f.addRow("Malzeme *", self.cmb_mat)
        self.sp_qty = QSpinBox()
        self.sp_qty.setRange(1, 1_000_000)
        self.sp_qty.setValue(10)
        self.sp_qty.valueChanged.connect(self.recalc)
        f.addRow("Adet", self.sp_qty)
        self.cmb_mode = QComboBox()
        self.cmb_mode.addItem("Manuel / TXT değerleri", MODE_MANUAL)
        self.cmb_mode.addItem("Optimize (bilinen parçalardan öğrenilen)", MODE_OPTIMIZED)
        self.cmb_mode.setCurrentIndex(1 if self.settings.mode == MODE_OPTIMIZED else 0)
        self.cmb_mode.currentIndexChanged.connect(self.on_mode_changed)
        f.addRow("Hesap modu", self.cmb_mode)
        self.extra_box = QWidget()
        self.extra_lay = QHBoxLayout(self.extra_box)
        self.extra_lay.setContentsMargins(0, 0, 0, 0)
        self.extra_checks: dict[str, QCheckBox] = {}
        f.addRow("Ek işlemler", self.extra_box)
        v.addWidget(g)

        g2 = QGroupBox("Parça")
        f2 = QFormLayout(g2)
        self.lbl_class = QLabel("—")
        self.lbl_dims = QLabel("—")
        self.lbl_vol = QLabel("—")
        self.lbl_stock = QLabel("—")
        self.lbl_feat = QLabel("—")
        self.lbl_feat.setWordWrap(True)
        for k, l in (("Tip", self.lbl_class), ("Ölçüler", self.lbl_dims), ("Hacim / ağırlık", self.lbl_vol),
                     ("Ham parça", self.lbl_stock), ("Özellikler", self.lbl_feat)):
            f2.addRow(k, l)
        v.addWidget(g2)

        g3 = QGroupBox("Rotalar (ucuzdan pahalıya)")
        v3 = QVBoxLayout(g3)
        self.tbl_routes = _table(["Rota", "Süre dk/parça", "Hazırlık dk/iş", "Birim maliyet", "Teklif (kâr dahil)"])
        self.tbl_routes.setMaximumHeight(140)
        self.tbl_routes.itemSelectionChanged.connect(self.show_ops)
        v3.addWidget(self.tbl_routes)
        self.lbl_summary = QLabel("STEP dosyası açın.")
        self.lbl_summary.setWordWrap(True)
        fnt = QFont()
        fnt.setPointSize(11)
        self.lbl_summary.setFont(fnt)
        v3.addWidget(self.lbl_summary)
        v.addWidget(g3)

        g4 = QGroupBox("Maliyet kırılımı (seçili rota) ve adet tablosu (en ucuz rota)")
        h4 = QHBoxLayout(g4)
        self.tbl_break = _table(["Kalem", "TL/parça"])
        self.tbl_qty = _table(["Adet", "Birim maliyet", "Teklif"], stretch_col=None)
        h4.addWidget(self.tbl_break, 3)
        h4.addWidget(self.tbl_qty, 2)
        v.addWidget(g4, 1)
        self.lbl_warn = QLabel("")
        self.lbl_warn.setWordWrap(True)
        self.lbl_warn.setStyleSheet("color:#a05a00")
        v.addWidget(self.lbl_warn)
        return w

    def _build_ops_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.lbl_ops = QLabel("Seçili rotanın işlem listesi. Rota tablosundan başka bir rota seçebilirsiniz.")
        self.lbl_ops.setWordWrap(True)
        v.addWidget(self.lbl_ops)
        self.tbl_ops = _table(["Tezgah", "Bağlama", "İşlem", "Ayrıntı", "dk/parça"], stretch_col=3)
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
                   "Yanlış okunan dişi düzeltmek için satırdaki <b>Değiştir</b>'e, dişsiz okunan deliğe "
                   "<b>Diş tanımla</b>'ya ya da 3B ekranda deliğe tıklayın. Program deliği hiç tanımadıysa "
                   "<b>Dişli delik ekle</b> ile 3B'de deliğin iç yüzeyini seçin. Diş boyu delik derinliğinden kısa olabilir.")
        t.setWordWrap(True)
        v.addWidget(t)
        self.tbl_holes = _table(["No", "Çap mm", "Derinlik mm", "Tip", "Diş", "Hatve", "Diş boyu mm", "Not", ""],
                                stretch_col=7)
        v.addWidget(self.tbl_holes, 1)
        hb = QHBoxLayout()
        self.lbl_holes = QLabel("")
        hb.addWidget(self.lbl_holes, 1)
        self.btn_add_hole = QPushButton("Dişli delik ekle (3B'de delik yüzeyine tıkla)")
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
            self.cb_pick.setChecked(False)
            if self.part is not None and self.stages:
                self.viewer.tree.set_selected(len(self.stages) - 1)
                self.viewer.show_stage(None, "son")
            self.statusBar().showMessage("Dişli delik ekle: 3B ekranda deliğin iç (silindir) yüzeyine tıklayın. "
                                         "Bitince düğmeyi tekrar basarak kapatın.")
        else:
            self.statusBar().clearMessage()
        self.viewer.add_hole_mode = on
        if self.viewer.ok and self.viewer.analysis is not None:
            self.viewer._activation()

    def on_face_for_hole(self, fi: int):
        from ..recognition import hole_from_face
        from .. import threads as thr
        if not self.part:
            return
        h = hole_from_face(self.part.geom, self.part.rec, fi)
        if h is None:
            self.statusBar().showMessage("Seçilen yüz bir delik iç yüzeyi (iç silindir) değil. "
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
        self.statusBar().showMessage(f"Delik {h.id} eklendi: " + (h.thread_text() or "dişsiz"), 6000)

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
            vals = [h.id, num(h.diameter, 2), num(h.depth, 2), "boydan" if h.through else "kör",
                    h.thread or "—", num(h.pitch, 2) if h.thread else "", num(h.thread_len, 1) if h.thread else "",
                    note]
            for j, val in enumerate(vals):
                it = _item(val, j in (0, 1, 2, 5, 6), bold=(j == 4 and bool(h.thread)))
                if j == 4 and h.thread:
                    it.setForeground(Qt.magenta)
                t.setItem(i, j, it)
            b = self._edit_button(lambda _=False, k=h.id: self.edit_hole(k))
            if not h.thread:
                b.setText("Diş tanımla")
            t.setCellWidget(i, 8, b)
        n = sum(1 for h in hs if h.thread)
        self.lbl_holes.setText(f"{len(hs)} delik, {n} dişli.")

    def edit_hole(self, hid: int):
        if not self.part:
            return
        h = next((x for x in self.part.rec.holes if x.id == hid), None)
        if h is None:
            return
        self.tabs.setCurrentIndex(self.tabs.indexOf(self.tbl_holes.parentWidget()))
        self.tbl_holes.selectRow(self.part.rec.holes.index(h))
        d = ThreadDialog(h, self)
        if not d.exec():
            return
        name, pitch, length = d.result_values()
        h.set_thread(name, pitch, length)
        h.user_edited = True
        self._holes_changed()
        self.statusBar().showMessage(f"Delik {hid}: " + (h.thread_text() or "dişsiz"), 5000)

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
            self.statusBar().showMessage(f"İşlem ağacı oluşturulamadı: {exc}", 8000)
            return
        cache = self.part.__dict__.setdefault("_thumbs", {})
        thumbs = {}
        from .thumbs import render
        for i, st in enumerate(self.stages):
            if st.kind == "proses":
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

    def on_tree_state(self, i: int):
        st = self.stages[i]
        self.viewer.show_stage(st.shape, st.kind)
        self.tbl_ops.clearSelection()
        self.statusBar().showMessage(f"3B görüntü: {st.title}", 4000)

    def on_tree_process(self, i: int, pos):
        st = self.stages[i]
        self.select_ops_for(st.machine)
        menu = QMenu(self)
        menu.addSection("Bu adım için proses seçenekleri")
        for name, cost, cur in st.alternatives:
            a = menu.addAction(f"{'✓ ' if cur else '   '}{name}  ·  rota birim maliyeti {tl(cost)}")
            a.setData(name)
        chosen = menu.exec(pos)
        self.viewer.repaint_3d()
        if chosen and chosen.data() and chosen.data() != (self.current_result().route.name):
            self.route_name = chosen.data()
            self.select_route_row()
            self.statusBar().showMessage(f"Rota değiştirildi: {self.route_name}", 5000)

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
            if it and it.text() == name:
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
            if st.kind == "proses" and MACHINE_NAMES.get(st.machine, st.machine) == it.text():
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
                     "'Keskin köşe seç' açıkken tıklayarak). İşaretli köşelere 'Keskin iç köşe' ek gideri eklenir.")
        txt.setWordWrap(True)
        v.addWidget(txt)
        h = QHBoxLayout()
        h.addWidget(QLabel("Kabul edilen minimum iç köşe radyusu:"))
        self.sp_radius = QDoubleSpinBox()
        self.sp_radius.setRange(0.1, 50)
        self.sp_radius.setSuffix(" mm")
        self.sp_radius.setValue(self.settings.params.min_corner_radius)
        self.sp_radius.valueChanged.connect(self.on_radius_changed)
        h.addWidget(self.sp_radius)
        h.addStretch(1)
        v.addLayout(h)
        self.tbl_corners = _table(["Keskin kalsın", "Köşe", "Uzunluk mm", "Konum (x, y, z)"], stretch_col=3)
        self.tbl_corners.itemChanged.connect(self.on_corner_item_changed)
        self.tbl_corners.itemSelectionChanged.connect(self.on_corner_selected)
        v.addWidget(self.tbl_corners, 1)
        self.lbl_corners = QLabel("")
        v.addWidget(self.lbl_corners)
        return w

    # =====================================================================
    # Sekme: maliyetler
    # =====================================================================
    def _build_prices_tab(self):
        outer = QWidget()
        ov = QVBoxLayout(outer)
        self.lbl_source = QLabel("")
        self.lbl_source.setWordWrap(True)
        ov.addWidget(self.lbl_source)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        v = QVBoxLayout(inner)

        self.tbl_general = _table(["Ayar", "Değer", ""], stretch_col=0)
        self.tbl_mat = _table(["Kod", "Malzeme", "Fiyat", "TL/kg", "Yoğunluk", "İşlenebilirlik", ""], stretch_col=1)
        self.tbl_mach = _table(["Kod", "Tezgah", "Saat ücreti", "TL/saat", "Hazırlık dk", "Bağlama dk",
                                "Atölye kats.", ""], stretch_col=1)
        self.tbl_extra = _table(["Kod", "Ek gider", "Tutar", ""], stretch_col=1)
        self.tbl_params = _table(["Parametre", "Değer", ""], stretch_col=0)
        for title, t, add in (("Genel", self.tbl_general, None),
                              ("Malzemeler", self.tbl_mat, self.add_material),
                              ("Tezgahlar", self.tbl_mach, self.add_machine),
                              ("Ek giderler", self.tbl_extra, self.add_extra),
                              ("Hesap parametreleri", self.tbl_params, None)):
            g = QGroupBox(title)
            gv = QVBoxLayout(g)
            gv.addWidget(t)
            if add:
                b = QPushButton(f"+ Yeni ekle")
                b.clicked.connect(add)
                hb = QHBoxLayout()
                hb.addWidget(b)
                hb.addStretch(1)
                gv.addLayout(hb)
            v.addWidget(g)
        scroll.setWidget(inner)
        ov.addWidget(scroll, 1)

        bar = QHBoxLayout()
        self.b_save = QPushButton("Kaydet")
        self.b_save.setToolTip("Güncel değerleri kaydeder; program bir sonraki açılışta bu değerlerle başlar.")
        self.b_save.clicked.connect(self.save_settings)
        b_revert = QPushButton("Kayıtlıya dön")
        b_revert.clicked.connect(self.revert_settings)
        b_default = QPushButton("Varsayılan değerler")
        b_default.clicked.connect(self.default_settings)
        b_txt = QPushButton("Maliyet girdisi yap (TXT)")
        b_txt.setToolTip("Bir fiyat dosyasını okuyup tüm maliyetleri toplu günceller.")
        b_txt.clicked.connect(self.import_txt)
        b_sample = QPushButton("Örnek TXT indir")
        b_sample.clicked.connect(self.download_sample)
        b_export = QPushButton("Güncel değerleri TXT'ye aktar")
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
            f"Kaynak: <b>{pb.source}</b>" + ("  ·  <span style='color:#b04000'><b>Kaydedilmemiş değişiklik "
                                              "var</b></span>" if self.dirty else "  ·  kayıtlı")
            + f"<br>Ayar dosyası: {setmod.settings_path()}")
        gen = [("Para birimi", pb.currency, "currency", "text"),
               ("USD kuru", num(pb.usd, 4), "usd", "float"),
               ("EUR kuru", num(pb.eur, 4), "eur", "float"),
               ("Kâr oranı", f"%{num(pb.profit * 100, 1)}", "profit", "float"),
               ("Fire oranı (malzeme)", f"%{num(pb.scrap * 100, 1)}", "scrap", "float")]
        t = self.tbl_general
        t.setRowCount(len(gen))
        for i, (lab, val, key, kind) in enumerate(gen):
            t.setItem(i, 0, _item(lab))
            t.setItem(i, 1, _item(val, True))
            t.setCellWidget(i, 2, self._edit_button(lambda _=False, k=key, l=lab, kd=kind: self.edit_general(k, l, kd)))
        t.setMinimumHeight(36 + 30 * len(gen))

        t = self.tbl_mat
        t.setRowCount(len(pb.materials))
        for i, m in enumerate(pb.materials.values()):
            vals = [m.code, m.name, f"{num(m.price, 2)} {m.unit}", num(pb.material_tl_per_kg(m.code), 2),
                    num(m.density, 2), num(m.machinability, 2)]
            for j, val in enumerate(vals):
                t.setItem(i, j, _item(val, j >= 2))
            t.setCellWidget(i, 6, self._edit_button(lambda _=False, c=m.code: self.edit_material(c)))
        t.setMinimumHeight(36 + 30 * min(len(pb.materials), 14))

        t = self.tbl_mach
        t.setRowCount(len(pb.machines))
        for i, m in enumerate(pb.machines.values()):
            vals = [m.code, m.name, f"{num(m.rate, 2)} {m.unit}", num(pb.machine_tl_per_hour(m.code), 2),
                    num(m.setup_min, 0), num(m.clamp_min, 1), num(m.factor, 2)]
            for j, val in enumerate(vals):
                t.setItem(i, j, _item(val, j >= 2))
            t.setCellWidget(i, 7, self._edit_button(lambda _=False, c=m.code: self.edit_machine(c)))
        t.setMinimumHeight(36 + 30 * len(pb.machines))

        t = self.tbl_extra
        t.setRowCount(len(pb.extras))
        for i, e in enumerate(pb.extras.values()):
            for j, val in enumerate([e.code, e.name, f"{num(e.amount, 2)} {e.unit}"]):
                t.setItem(i, j, _item(val, j == 2))
            t.setCellWidget(i, 3, self._edit_button(lambda _=False, c=e.code: self.edit_extra(c)))
        t.setMinimumHeight(36 + 30 * len(pb.extras))

        prm = [("Minimum iç köşe radyusu (mm)", "min_corner_radius"),
               ("Prizmatik işleme payı, her yüz (mm)", "mill_allowance"),
               ("Dönel çap payı, yarıçapta (mm)", "turn_allowance"),
               ("Alın payı, her uç (mm)", "face_allowance"),
               ("Aynaya bağlama payı (mm)", "chuck_allowance"),
               ("Testere payı (mm)", "saw_allowance"),
               ("Boşta hareket oranı", "rapid_ratio")]
        t = self.tbl_params
        t.setRowCount(len(prm) + 1)
        for i, (lab, key) in enumerate(prm):
            t.setItem(i, 0, _item(lab))
            t.setItem(i, 1, _item(num(getattr(p, key), 2), True))
            t.setCellWidget(i, 2, self._edit_button(lambda _=False, k=key, l=lab: self.edit_param(k, l)))
        i = len(prm)
        t.setItem(i, 0, _item("Adet tablosu"))
        t.setItem(i, 1, _item(", ".join(str(q) for q in p.quantities), True))
        t.setCellWidget(i, 2, self._edit_button(self.edit_quantities))
        t.setMinimumHeight(36 + 30 * (len(prm) + 1))

        # malzeme listesi ve ek işlemler
        cur = self.cmb_mat.currentData()
        self.cmb_mat.blockSignals(True)
        self.cmb_mat.clear()
        self.cmb_mat.addItem("— Malzeme seçin —", None)
        for code, m in pb.materials.items():
            self.cmb_mat.addItem(f"{m.name} ({code})", code)
        idx = self.cmb_mat.findData(cur) if cur else -1
        self.cmb_mat.setCurrentIndex(max(idx, 0))
        self.cmb_mat.blockSignals(False)
        prev = {k for k, c in self.extra_checks.items() if c.isChecked()}
        for c in self.extra_checks.values():
            c.setParent(None)
        self.extra_checks.clear()
        for code, e in pb.extras.items():
            if code in ("CAPAK", "KESKIN_KOSE"):
                continue
            c = QCheckBox(e.name)
            c.setChecked(code in prev)
            c.toggled.connect(self.recalc)
            self.extra_lay.addWidget(c)
            self.extra_checks[code] = c
        self.sp_radius.blockSignals(True)
        self.sp_radius.setValue(p.min_corner_radius)
        self.sp_radius.blockSignals(False)

    def _changed(self):
        self.dirty = True
        if self.part:
            self.part.routes.clear()
        self.refresh_prices()
        self.refresh_calib()
        self.recalc()

    def edit_general(self, key, label, kind):
        pb = self.settings.prices
        val = getattr(pb, key)
        if key in ("profit", "scrap"):
            d = FieldDialog(label, [(key, f"{label} (%)", val * 100, "float")], self)
        else:
            d = FieldDialog(label, [(key, label, val, kind)], self)
        if d.exec():
            v = d.values()[key]
            setattr(pb, key, v / 100 if key in ("profit", "scrap") else v)
            self._changed()

    def edit_material(self, code=None):
        pb = self.settings.prices
        m = pb.materials.get(code) or Material("", "", 7.85, 0, "TL/kg", 1.0)
        d = FieldDialog("Malzeme", [("code", "Kod", m.code, "text"), ("name", "Ad", m.name, "text"),
                                    ("price", "Fiyat", m.price, "float"),
                                    ("unit", "Birim", m.unit, ("choice", ["TL/kg", "USD/kg", "EUR/kg"])),
                                    ("density", "Yoğunluk (g/cm³)", m.density, "float"),
                                    ("machinability", "İşlenebilirlik (1,0 = otomat çeliği)", m.machinability,
                                     "float")], self)
        if d.exec():
            v = d.values()
            new = v["code"].upper() or code
            if not new:
                return
            if code and new != code:
                pb.materials.pop(code, None)
            pb.materials[new] = Material(new, v["name"] or new, v["density"], v["price"], v["unit"],
                                         v["machinability"])
            self._changed()

    def add_material(self):
        self.edit_material(None)

    def edit_machine(self, code=None):
        pb = self.settings.prices
        m = pb.machines.get(code) or Machine("", "", 0, "TL/saat", 45, 3, 1.0)
        d = FieldDialog("Tezgah", [("code", "Kod", m.code, "text"), ("name", "Ad", m.name, "text"),
                                   ("rate", "Saat ücreti", m.rate, "float"),
                                   ("unit", "Birim", m.unit, ("choice", ["TL/saat", "USD/saat", "EUR/saat"])),
                                   ("setup_min", "Hazırlık (dk, bağlama başına, iş başı)", m.setup_min, "float"),
                                   ("clamp_min", "Bağlama/sökme (dk, parça başı)", m.clamp_min, "float"),
                                   ("factor", "Atölye katsayısı (süre çarpanı)", m.factor, "float")], self)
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
            pb.machines[new] = Machine(new, v["name"] or new, v["rate"], v["unit"], v["setup_min"], v["clamp_min"],
                                       v["factor"] or 1.0)
            self._changed()

    def add_machine(self):
        self.edit_machine(None)

    def edit_extra(self, code=None):
        pb = self.settings.prices
        e = pb.extras.get(code) or Extra("", "", 0, "TL/adet")
        d = FieldDialog("Ek gider", [("code", "Kod", e.code, "text"), ("name", "Ad", e.name, "text"),
                                     ("amount", "Tutar", e.amount, "float"),
                                     ("unit", "Birim", e.unit, ("choice", ["TL/adet", "TL/kg", "TL/dm2", "USD/adet",
                                                                           "EUR/adet"]))], self)
        if d.exec():
            v = d.values()
            new = v["code"].upper() or code
            if not new:
                return
            if code and new != code:
                pb.extras.pop(code, None)
            pb.extras[new] = Extra(new, v["name"] or new, v["amount"], v["unit"])
            self._changed()

    def add_extra(self):
        self.edit_extra(None)

    def edit_param(self, key, label):
        d = FieldDialog("Parametre", [(key, label, getattr(self.settings.params, key), "float")], self)
        if d.exec():
            setattr(self.settings.params, key, d.values()[key])
            self._changed()

    def edit_quantities(self):
        d = FieldDialog("Adet tablosu", [("q", "Adetler (virgülle)",
                                          ", ".join(str(q) for q in self.settings.params.quantities), "text")], self)
        if d.exec():
            try:
                qs = sorted({int(x) for x in d.values()["q"].replace(";", ",").split(",") if x.strip()})
                self.settings.params.quantities = [q for q in qs if q > 0] or [1]
                self._changed()
            except ValueError:
                QMessageBox.warning(self, "Hata", "Adetler tam sayı olmalı, örn. 1, 10, 50, 100")

    def save_settings(self):
        self.settings.mode = self.cmb_mode.currentData()
        if self.cmb_mat.currentData():
            self.settings.last_material = self.cmb_mat.currentData()
        p = setmod.save(self.settings)
        self.dirty = False
        self.refresh_prices()
        self.statusBar().showMessage(f"Kaydedildi: {p}", 6000)

    def revert_settings(self):
        self.settings = setmod.load()
        self.dirty = False
        self._changed()
        self.dirty = False
        self.refresh_prices()

    def default_settings(self):
        if QMessageBox.question(self, "Varsayılan değerler",
                                "Tüm maliyetler yerleşik örnek değerlere dönsün mü? (Kalibrasyon örnekleri "
                                "korunur. Kalıcı olması için sonra Kaydet'e basın.)") != QMessageBox.Yes:
            return
        samples = self.settings.samples
        self.settings = setmod.Settings()
        self.settings.samples = samples
        self._changed()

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
        self._changed()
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
            self.statusBar().showMessage(f"Örnek dosya kaydedildi: {p}", 6000)

    def export_txt(self):
        p, _ = QFileDialog.getSaveFileName(self, "Güncel değerleri kaydet", "fiyatlar.txt", "Metin (*.txt)")
        if p:
            Path(p).write_text(pricemod.to_text(self.settings.prices), encoding="utf-8-sig")
            self.statusBar().showMessage(f"Aktarıldı: {p}", 6000)

    # =====================================================================
    # Sekme: kalibrasyon
    # =====================================================================
    def _build_calib_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        t = QLabel("Maliyetini bildiğin parçaları gir; program kendi tahminini gerçek maliyetle karşılaştırıp tezgah "
                   "süre katsayılarını öğrenir. 1-2 parçada tüm tezgahlar için tek katsayı, 3 ve üzeri parçada "
                   "tezgah başına katsayı hesaplanır. Örnekler otomatik kaydedilir. Öğrenilen katsayıları "
                   "kullanmak için 'Hesap modu' alanında <b>Optimize</b> seçin.")
        t.setWordWrap(True)
        v.addWidget(t)
        h = QHBoxLayout()
        b = QPushButton("Maliyet girdisi yap (bilinen parça)")
        b.clicked.connect(self.add_sample)
        self.b_del_sample = QPushButton("Seçili örneği sil")
        self.b_del_sample.clicked.connect(self.delete_sample)
        h.addWidget(b)
        h.addWidget(self.b_del_sample)
        h.addStretch(1)
        v.addLayout(h)
        self.tbl_samples = _table(["Parça", "Malzeme", "Adet", "Rota", "Gerçek", "Tahmin (manuel)",
                                   "Tahmin (optimize)"], stretch_col=0)
        v.addWidget(self.tbl_samples, 2)
        self.tbl_factors = _table(["Tezgah", "Öğrenilen katsayı"], stretch_col=0)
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
            t2.setItem(i, 0, _item(MACHINE_NAMES.get(m, m)))
            t2.setItem(i, 1, _item(num(k, 3), True))
        if res.n == 0:
            self.lbl_calib.setText("Henüz örnek yok. Optimize modu manuel değerlerle aynı sonucu verir.")
        else:
            self.lbl_calib.setText(
                f"{res.n} örnek. Ortalama sapma: manuel %{num((res.err_before or 0) * 100, 1)} → "
                f"optimize %{num((res.err_after or 0) * 100, 1)}.")

    def add_sample(self):
        d = SampleDialog(self.settings.prices.materials, self.settings.last_material, self)
        if not d.exec():
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pa = analyse_file(d.path.text(), self.settings)
            mat = d.material.currentData()
            ev = pa.evaluate(self.settings, mat, d.qty.value(), mode=MODE_MANUAL)
            known = d.cost.value()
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
        self.recalc()
        self.statusBar().showMessage(f"Örnek eklendi ve kaydedildi: {s['name']}", 6000)

    def delete_sample(self):
        rows = sorted({i.row() for i in self.tbl_samples.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for r in rows:
            del self.settings.samples[r]
        setmod.save_samples(self.settings.samples)
        self.refresh_calib()
        self.recalc()

    # =====================================================================
    # Dosya ve hesap
    # =====================================================================
    def dragEnterEvent(self, e):  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):  # noqa: N802
        urls = e.mimeData().urls()
        if urls:
            self.load(urls[0].toLocalFile())

    def open_step(self):
        p, _ = QFileDialog.getOpenFileName(self, "STEP dosyası aç", "", "STEP (*.step *.stp *.STEP *.STP)")
        if p:
            self.load(p)

    def load(self, path: str, body: int | None = None):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.statusBar().showMessage(f"Okunuyor: {path}")
        QApplication.processEvents()
        try:
            self.part = analyse_file(path, self.settings, body)
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Hata", f"Dosya analiz edilemedi:\n{exc}\n\n{traceback.format_exc()[-800:]}")
            return
        QApplication.restoreOverrideCursor()
        pa = self.part
        self.lbl_file.setText(path)
        self.cmb_body.blockSignals(True)
        self.cmb_body.clear()
        if pa.body_count > 1:
            for i in range(pa.body_count):
                self.cmb_body.addItem(f"Gövde {i + 1}", i)
            self.cmb_body.setCurrentIndex(pa.body_index)
        self.cmb_body.blockSignals(False)
        self.cmb_body.setVisible(pa.body_count > 1)
        self.lbl_body.setVisible(pa.body_count > 1)
        self.viewer.show_part(pa, self.cb_stock.isChecked())
        self.fill_part_info()
        self.fill_corners()
        self.fill_holes()
        self.route_name = None
        self.viewer.tree.selected = -1
        if body is None:
            # her yeni parça için malzeme elle seçilir
            self.cmb_mat.blockSignals(True)
            self.cmb_mat.setCurrentIndex(0)
            self.cmb_mat.blockSignals(False)
        if not self.cmb_mat.currentData():
            self.statusBar().showMessage("Malzeme seçin: maliyet malzeme seçilince hesaplanır.")
        self.recalc()

    def on_body_changed(self):
        if self.part and self.cmb_body.currentData() is not None:
            self.load(self.part.path, self.cmb_body.currentData())

    def on_mode_changed(self):
        self.settings.mode = self.cmb_mode.currentData()
        self.recalc()

    def on_radius_changed(self, v):
        self.settings.params.min_corner_radius = v
        self.dirty = True
        self.refresh_prices()
        self.fill_corners()

    def fill_part_info(self):
        pa = self.part
        G, R = pa.geom, pa.rec
        self.lbl_class.setText("Dönel (torna)" if R.part_class == "donel" else "Prizmatik (frezeleme)")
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
            warn.append(f"Dosyada {pa.body_count} gövde var; en büyüğü seçildi. Üstten değiştirebilirsiniz.")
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
            self.lbl_summary.setText("<b>Malzeme seçin.</b> Her parça için malzeme hazır listeden elle seçilir.")
            self.evaluation = None
            self.viewer.tree.set_stages([], {})
            self.a_pdf.setEnabled(False)
            self.a_xls.setEnabled(False)
            return
        extras = [k for k, c in self.extra_checks.items() if c.isChecked()]
        try:
            ev = self.part.evaluate(self.settings, code, self.sp_qty.value(), extras, self.cmb_mode.currentData())
        except Exception as exc:  # noqa: BLE001
            self.lbl_summary.setText(f"Hesaplanamadı: {exc}")
            return
        self.evaluation = ev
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
                " · <span style='color:#a05a00'>kalibrasyon örneği yok, manuel değerler kullanıldı</span>"
        self.lbl_summary.setText(
            f"Önerilen: <b>{ev.best.route.name}</b> · birim maliyet <b>{tl(ev.best.unit_cost)}</b> · "
            f"teklif <b>{tl(ev.best.unit_price)}</b><br>Rotalar arası ortalama {tl(ev.average)} "
            f"(aralık {tl(lo)} – {tl(hi)}) · {self.sp_qty.value()} adet · mod: {mode}{cal}")
        t = self.tbl_qty
        t.setRowCount(len(ev.qty_table))
        for i, (q, c, p) in enumerate(ev.qty_table):
            for j, val in enumerate([q, tl(c), tl(p)]):
                t.setItem(i, j, _item(val, True, bold=(q == self.sp_qty.value())))
        self.a_pdf.setEnabled(True)
        self.a_xls.setEnabled(True)
        self.show_ops()
        self.statusBar().showMessage(f"Hesaplandı · fiyat kaynağı: {self.settings.prices.source}")

    def fill_breakdown(self):
        """Seçili rotanın maliyet kırılımı."""
        ev = self.evaluation
        if not ev:
            return
        b = self.current_result() or ev.best
        rows = [(f"Hammadde ({num(b.material_kg, 3)} kg ham, %{num(self.settings.prices.scrap * 100, 0)} fire)",
                 b.material_cost)]
        for m in b.machines:
            rows.append((f"{m.name}: {num(m.run_min)} dk × {tl(m.rate)}/saat", m.run_cost))
        for m in b.machines:
            rows.append((f"{m.name} hazırlık: {num(m.setup_min, 0)} dk ÷ {b.qty} adet", m.setup_cost / b.qty))
        rows += list(b.extras)
        rows.append(("Birim maliyet", b.unit_cost))
        rows.append((f"Kâr (%{num(self.settings.prices.profit * 100, 0)})", b.unit_price - b.unit_cost))
        rows.append(("Teklif birim fiyatı", b.unit_price))
        t = self.tbl_break
        t.setRowCount(len(rows))
        for i, (k, val) in enumerate(rows):
            bold = k in ("Birim maliyet", "Teklif birim fiyatı")
            t.setItem(i, 0, _item(k, bold=bold))
            t.setItem(i, 1, _item(tl(val), True, bold))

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
            for j, val in enumerate([MACHINE_NAMES.get(o.machine, o.machine), o.setup_no, o.name, o.detail,
                                     num(o.minutes, 2)]):
                t.setItem(i, j, _item(val, j in (1, 4)))
            i += 1
        run = r.route.run_minutes()
        for m in r.machines:
            ops_min = sum(o.minutes for o in ops if o.machine == m.machine)
            other = run.get(m.machine, 0) - ops_min
            for j, val in enumerate([m.name, r.route.setups.get(m.machine, 1), "Takım değişimi + bağlama",
                                     f"{r.route.tool_changes.get(m.machine, 0)} takım değişimi, "
                                     f"{r.route.setups.get(m.machine, 1)} bağlama, katsayı ×{num(m.factor, 2)}",
                                     num(m.run_min - ops_min, 2)]):
                t.setItem(i, j, _item(val, j in (1, 4)))
            i += 1
        notes = "  ·  ".join(r.route.notes)
        self.lbl_ops.setText(f"Rota: <b>{r.route.name}</b>" + (f"  ·  {notes}" if notes else ""))
        self.lbl_ops_total.setText(f"Toplam {num(r.total_minutes)} dk/parça, hazırlık "
                                   f"{num(sum(m.setup_min for m in r.machines), 0)} dk/iş")
        self.fill_breakdown()
        self.rebuild_tree()

    # =====================================================================
    # Keskin köşeler
    # =====================================================================
    def fill_corners(self):
        if not self.part:
            return
        t = self.tbl_corners
        t.blockSignals(True)
        cs = self.part.rec.corners
        t.setRowCount(len(cs))
        for i, c in enumerate(cs):
            chk = QTableWidgetItem("")
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if c.keep_sharp else Qt.Unchecked)
            t.setItem(i, 0, chk)
            t.setItem(i, 1, _item(f"Köşe {c.id}"))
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

    def on_corner_clicked(self, cid: int):
        if not self.part:
            return
        for i, c in enumerate(self.part.rec.corners):
            if c.id == cid:
                c.keep_sharp = not c.keep_sharp
                self.viewer.update_corner(c)
                self.fill_corners()
                self.tbl_corners.selectRow(i)
                self.recalc()
                self.statusBar().showMessage(
                    f"Köşe {cid}: {'keskin kalacak' if c.keep_sharp else 'radyuslu kabul'}", 4000)
                break

    # =====================================================================
    # Rapor
    # =====================================================================
    def export_report(self, kind: str):
        if not (self.part and self.evaluation):
            return
        from .. import report
        ext = "pdf" if kind == "pdf" else "xlsx"
        p, _ = QFileDialog.getSaveFileName(self, "Raporu kaydet", f"{self.part.name}_teklif.{ext}",
                                           f"{ext.upper()} (*.{ext})")
        if not p:
            return
        try:
            ctx = report.ReportContext(self.part, self.evaluation, self.settings,
                                       self.cmb_mat.currentData(), self.sp_qty.value(),
                                       image=self.viewer_image())
            if kind == "pdf":
                report.write_pdf(ctx, p)
            else:
                report.write_xlsx(ctx, p)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Rapor yazılamadı", f"{exc}\n\n{traceback.format_exc()[-800:]}")
            return
        self.statusBar().showMessage(f"Rapor kaydedildi: {p}", 8000)

    def viewer_image(self) -> str | None:
        import tempfile
        path = str(Path(tempfile.gettempdir()) / "stepmaliyet_view.png")
        return path if self.viewer.dump(path) else None

    def closeEvent(self, e):  # noqa: N802
        if self.dirty:
            r = QMessageBox.question(self, "Kaydedilmemiş değişiklik",
                                     "Maliyetlerde kaydedilmemiş değişiklik var. Kaydedilsin mi?",
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                e.ignore()
                return
            if r == QMessageBox.Yes:
                self.save_settings()
        e.accept()
