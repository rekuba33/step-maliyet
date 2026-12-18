"""Teknik Resim sekmesi: PDF görüntüleyici, tolerans tablosu, ölçüm metodu ve maliyet özeti.

Ayrıca boş 3B ekranda gösterilen sürükle-bırak kartları (DropZone) burada.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QFrame, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QSplitter,
                               QTableWidget, QVBoxLayout, QWidget)

from .. import drawing as D
from ..i18n import num
from ..i18n import t as _t
from . import theme
from .common import _item

STEP_EXT = (".step", ".stp")
PDF_EXT = (".pdf",)
METHOD_COLORS = {"kumpas": "#1f9d55", "mikrometre": "#2f6fd6", "ic_mikrometre": "#2f6fd6", "tampon": "#0e9aa7",
                 "catal": "#0e9aa7", "dis_mastar": "#7b5cd6", "komparator": "#d68a00", "puruz": "#8a6d3b",
                 "gorsel": "#7a8696", "cmm": "#d0342c"}


# ====================================================================== sürükle-bırak kartları
_ICON_CACHE: dict = {}


def _drop_icon(kind: str) -> QPixmap:
    if kind not in _ICON_CACHE:
        from importlib import resources
        pm = QPixmap()
        try:
            pm.load(str(resources.files("stepmaliyet.data.icons").joinpath(f"drop_{kind}.png")))
        except Exception:  # noqa: BLE001
            pass
        _ICON_CACHE[kind] = pm
    return _ICON_CACHE[kind]


class DropCard(QFrame):
    """Görselli kart: dosya sürükle ya da tıklayıp seç. Dosya gelince hemen açılmaz: ikonun altında
    yükleme çizgisi dolar, sonra yeşil tikli düğme çıkar (diğer dosyayı beklemeden açmak için)."""
    chosen = Signal(str, str)        # tür (step/pdf), yol
    go = Signal()                    # yeşil tike basıldı

    W, H = 280, 300

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(self.W, self.H)
        self._hot = False
        self._drag = False
        self.path: str | None = None
        self.progress = 0.0
        self.opened = False
        self.setToolTip(_t("Dosyayı buraya sürükleyin ya da tıklayıp seçin"))
        from PySide6.QtCore import QVariantAnimation
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setDuration(900)
        self.anim.valueChanged.connect(self._tick)
        self.anim.finished.connect(self._loaded)
        self.btn = QPushButton("✓  " + _t("Aç"), self)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setToolTip(_t("Diğer dosyayı beklemeden aç"))
        self.btn.setStyleSheet("QPushButton { background:#1f9d55; color:white; border:none; border-radius:17px; "
                               "font-weight:bold; font-size:13px; padding:0 18px; }"
                               "QPushButton:hover { background:#23b462; }")
        self.btn.setFixedHeight(34)
        self.btn.adjustSize()
        self.btn.setMinimumWidth(110)
        self.btn.clicked.connect(self.go)
        self.btn.hide()

    @property
    def exts(self):
        return STEP_EXT if self.kind == "step" else PDF_EXT

    @property
    def ready(self) -> bool:
        return self.path is not None and self.progress >= 1.0

    def title(self):
        return "STEP Dosyasını Sürükleyin" if self.kind == "step" else "Teknik Resmi (PDF) Sürükleyin"

    def subtitle(self):
        return ("Katı model: .step / .stp" if self.kind == "step"
                else "İsteğe bağlı: toleranslara göre maliyet")

    # --- yükleme
    def stage(self, path: str):
        """Dosyayı kabul et: çizgi dolar, sonra tik çıkar."""
        self.path, self.opened, self.progress = path, False, 0.0
        self.btn.hide()
        self.anim.stop()
        self.anim.start()
        self.update()

    def _tick(self, v):
        self.progress = float(v)
        self.update()

    def _loaded(self):
        self.progress = 1.0
        if not self.opened:
            self._place_btn()
            self.btn.show()
        self.update()
        self.chosen.emit(self.kind, self.path)

    def mark_opened(self):
        self.opened = True
        self.btn.hide()
        self.update()

    def _place_btn(self):
        self.btn.move((self.width() - self.btn.width()) // 2, self.height() - self.btn.height() - 14)

    # --- olaylar
    def enterEvent(self, e):  # noqa: N802
        self._hot = True
        self.update()

    def leaveEvent(self, e):  # noqa: N802
        self._hot = False
        self.update()

    def _path(self, e):
        if not e.mimeData().hasUrls():
            return None
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith(self.exts):
                return p
        return None

    def dragEnterEvent(self, e):  # noqa: N802
        if self._path(e):
            self._drag = True
            self.update()
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):  # noqa: N802
        self._drag = False
        self.update()

    def dropEvent(self, e):  # noqa: N802
        p = self._path(e)
        self._drag = False
        self.update()
        if p:
            e.acceptProposedAction()
            self.stage(p)

    def mouseReleaseEvent(self, e):  # noqa: N802
        if e.button() != Qt.LeftButton:
            return
        if self.kind == "step":
            p, _ = QFileDialog.getOpenFileName(self, "STEP Dosyası Aç", "", "STEP (*.step *.stp *.STEP *.STP)")
        else:
            p, _ = QFileDialog.getOpenFileName(self, "Teknik Resim Aç", "", "PDF (*.pdf *.PDF)")
        if p:
            self.stage(p)

    # --- çizim
    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        acc = theme.c("accent")
        ok = QColor("#1f9d55")
        bg = theme.c("box_sel") if self._drag else theme.c("box")
        path = QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.fillPath(path, bg)
        loaded = self.path is not None
        col = ok if (loaded and self.progress >= 1.0) else (acc if (self._hot or self._drag or loaded)
                                                              else theme.c("edge"))
        pen = QPen(col, 2.2 if (self._drag or loaded) else 1.4)
        pen.setStyle(Qt.SolidLine if (self._drag or loaded) else Qt.DashLine)
        p.setPen(pen)
        p.drawPath(path)
        # ikon
        top = r.top() + 16
        icon = QRectF(r.left() + 40, top, r.width() - 80, 118)
        pm = _drop_icon(self.kind)
        if not pm.isNull():
            sz = pm.size().scaled(int(icon.width()), int(icon.height()), Qt.KeepAspectRatio)
            tr = QRectF(icon.center().x() - sz.width() / 2, icon.center().y() - sz.height() / 2,
                        sz.width(), sz.height())
            p.drawPixmap(tr, pm, QRectF(pm.rect()))
        # yükleme çizgisi
        y = icon.bottom() + 10
        if loaded:
            bar = QRectF(r.left() + 40, y, r.width() - 80, 6)
            bp = QPainterPath()
            bp.addRoundedRect(bar, 3, 3)
            p.fillPath(bp, theme.c("edge"))
            fill = QRectF(bar.left(), bar.top(), bar.width() * max(0.0, min(1.0, self.progress)), bar.height())
            fp = QPainterPath()
            fp.addRoundedRect(fill, 3, 3)
            p.fillPath(fp, ok if self.progress >= 1.0 else acc)
        y += 16
        f = QFont(self.font())
        f.setPointSize(11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(theme.c("ink"))
        if loaded:
            name = Path(self.path).name
            name = p.fontMetrics().elidedText(name, Qt.ElideMiddle, int(r.width() - 24))
            p.drawText(QRectF(r.left() + 12, y, r.width() - 24, 24), Qt.AlignHCenter, name)
        else:
            p.drawText(QRectF(r.left() + 10, y, r.width() - 20, 44), Qt.AlignHCenter | Qt.TextWordWrap,
                       _t(self.title()))
        f.setPointSize(9)
        f.setBold(False)
        p.setFont(f)
        p.setPen(theme.c("quiet"))
        if loaded:
            if self.progress < 1.0:
                sub = _t("Yükleniyor...")
            elif self.opened:
                sub = "✓ " + _t("Açıldı")
            else:
                sub = _t("Hazır · diğer dosyayı da ekleyebilirsiniz")
            p.drawText(QRectF(r.left() + 12, y + 24, r.width() - 24, 40), Qt.AlignHCenter | Qt.TextWordWrap, sub)
        else:
            p.drawText(QRectF(r.left() + 12, y + 40, r.width() - 24, 56), Qt.AlignHCenter | Qt.TextWordWrap,
                       _t(self.subtitle()) + "\n" + _t("ya da tıklayıp seçin"))
        p.end()


class DropZone(QWidget):
    """Boş ekran katmanı: STEP ve teknik resim kartları. Dosyalar hemen açılmaz; ikisi de yüklenince ya da
    kartlardan birinin yeşil tikine basılınca açılır (open_files)."""
    chosen = Signal(str, str)              # tek dosya kabul edildi (bilgi)
    open_files = Signal(str, str)          # STEP yolu, PDF yolu ("" = yok)

    def __init__(self, kinds=("step", "pdf"), heading="Başlamak İçin Dosya Sürükleyin", parent=None):
        super().__init__(parent)
        self.setAutoFillBackground(False)
        v = QVBoxLayout(self)
        v.addStretch(1)
        self.lbl = QLabel(heading)
        self.lbl.setAlignment(Qt.AlignCenter)
        f = self.lbl.font()
        f.setPointSize(14)
        f.setBold(True)
        self.lbl.setFont(f)
        v.addWidget(self.lbl)
        v.addSpacing(14)
        h = QHBoxLayout()
        h.addStretch(1)
        self.cards = {}
        for k in kinds:
            c = DropCard(k, self)
            c.chosen.connect(self._staged)
            c.go.connect(self._go)
            h.addWidget(c)
            h.addSpacing(18)
            self.cards[k] = c
        h.addStretch(1)
        v.addLayout(h)
        v.addSpacing(10)
        self.hint = QLabel("Dosyayı pencerenin herhangi bir yerine de bırakabilirsiniz.")
        self.hint.setAlignment(Qt.AlignCenter)
        theme.style(self.hint, "color:{muted}")
        v.addWidget(self.hint)
        v.addStretch(2)

    def stage(self, kind: str, path: str):
        """Pencereye bırakılan dosyayı ilgili karta yükle."""
        c = self.cards.get(kind)
        if c is not None:
            c.stage(path)

    def _staged(self, kind, path):
        self.chosen.emit(kind, path)
        pend = [c for c in self.cards.values() if c.path and not c.opened]
        if len(self.cards) > 1 and all(c.ready for c in self.cards.values()) and pend:
            self._go()                       # iki dosya da hazır: beklemeden aç

    def _go(self):
        pend = {k: c for k, c in self.cards.items() if c.ready and not c.opened}
        if not pend:
            return
        for c in pend.values():
            c.mark_opened()
        self.open_files.emit(pend["step"].path if "step" in pend else "",
                             pend["pdf"].path if "pdf" in pend else "")

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), theme.c("view_bg"))
        p.end()


# ====================================================================== PDF görüntüleyici
class PdfView(QGraphicsView):
    tolClicked = Signal(int)
    textPicked = Signal(int, str, tuple)      # sayfa, metin, rect

    GAP = 16

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setBackgroundBrush(QColor(128, 134, 144))
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.doc = None
        self.zoom = 1.0
        self.page_pos: list[tuple[float, float]] = []    # her sayfanın sahnedeki (x, y) konumu (pt)
        self.rects: dict[int, QGraphicsRectItem] = {}
        self.selected = None
        self._press = None

    def load(self, path: str):
        from PySide6.QtPdf import QPdfDocument
        self.doc = QPdfDocument(self)
        self.doc.load(path)
        self.render_pages()

    def clear_doc(self):
        self.scene().clear()
        self.doc = None
        self.rects = {}
        self.page_pos = []

    def render_pages(self, res: float = 2.0):
        """Sayfaları yüksek çözünürlükte çiz (sahne birimi: pt)."""
        sc = self.scene()
        sc.clear()
        self.rects = {}
        self.page_pos = []
        if self.doc is None:
            return
        y = 0.0
        for i in range(self.doc.pageCount()):
            sz = self.doc.pagePointSize(i)
            img = self.doc.render(i, QSize(int(sz.width() * res), int(sz.height() * res)))
            pm = QPixmap(img.size())
            pm.fill(QColor(255, 255, 255))          # şeffaf sayfa koyu temada da beyaz görünsün
            pp = QPainter(pm)
            pp.drawImage(0, 0, img)
            pp.end()
            it = QGraphicsPixmapItem(pm)
            it.setScale(1 / res)
            it.setPos(0, y)
            it.setTransformationMode(Qt.SmoothTransformation)
            sc.addItem(it)
            border = sc.addRect(QRectF(0, y, sz.width(), sz.height()), QPen(QColor(150, 158, 170), 0.8))
            border.setZValue(1)
            self.page_pos.append((0.0, y))
            y += sz.height() + self.GAP
        sc.setSceneRect(sc.itemsBoundingRect().adjusted(-20, -20, 20, 20))

    def show_tols(self, tols, selected=None):
        for it in self.rects.values():
            self.scene().removeItem(it)
        self.rects = {}
        if not self.page_pos:
            return
        for t in tols:
            if not t.rect or t.page >= len(self.page_pos):
                continue
            x, y, w, h = t.rect
            ox, oy = self.page_pos[t.page]
            col = QColor(METHOD_COLORS.get(D.method_of(t), "#2f6fd6"))
            fill = QColor(col)
            fill.setAlpha(70 if t.id == selected else 32)
            it = self.scene().addRect(QRectF(ox + x - 2, oy + y - 2, w + 4, h + 4),
                                      QPen(col, 2.2 if t.id == selected else 1.2), QBrush(fill))
            it.setZValue(5)
            it.setData(0, t.id)
            it.setToolTip(f"{t.text}\n{_t(t.kind_name())} · {_t(D.METHODS[D.method_of(t)][0])}")
            self.rects[t.id] = it

    def focus_tol(self, t):
        it = self.rects.get(t.id)
        if it is not None:
            self.centerOn(it)

    def fit(self):
        if self.page_pos and self.doc is not None:
            sz = self.doc.pagePointSize(0)
            self.fitInView(QRectF(0, 0, sz.width(), sz.height()), Qt.KeepAspectRatio)
            self.zoom = self.transform().m11()

    def set_zoom(self, factor):
        self.scale(factor, factor)
        self.zoom = self.transform().m11()

    def wheelEvent(self, e):  # noqa: N802
        self.set_zoom(1.15 if e.angleDelta().y() > 0 else 1 / 1.15)

    def mousePressEvent(self, e):  # noqa: N802
        self._press = e.position()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):  # noqa: N802
        super().mouseReleaseEvent(e)
        if self._press is None or (e.position() - self._press).manhattanLength() > 5 or e.button() != Qt.LeftButton:
            return
        sp = self.mapToScene(e.position().toPoint())
        for it in self.scene().items(sp):
            tid = it.data(0)
            if tid is not None:
                self.tolClicked.emit(int(tid))
                return
        self.pick_text(sp)

    def pick_text(self, sp: QPointF):
        """Tıklanan yerdeki yazıyı (kelime ve çevresi) bul."""
        if self.doc is None:
            return
        for i, (ox, oy) in enumerate(self.page_pos):
            sz = self.doc.pagePointSize(i)
            if oy <= sp.y() <= oy + sz.height():
                p = QPointF(sp.x() - ox, sp.y() - oy)
                sel = self.doc.getSelection(i, QPointF(p.x() - 30, p.y() - 2), QPointF(p.x() + 30, p.y() + 2))
                txt = sel.text().strip()
                if txt:
                    r = sel.boundingRectangle()
                    self.textPicked.emit(i, txt, (r.x(), r.y(), r.width(), r.height()))
                return


# ====================================================================== tolerans düzenleme penceresi
class TolDialog(QDialog):
    def __init__(self, parent, tol: D.Tol | None = None, text: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Ölçü / Tolerans" if tol is None else f"Ölçü {tol.id} – Düzenle")
        f = QFormLayout(self)
        self.ed = QLineEdit(tol.text if tol else text)
        self.ed.setPlaceholderText("Ø10 H7 · 25 ±0,02 · 40 +0,05/0 · ⌓ 0,05 A · M8-6H · Ra 0,8")
        f.addRow("Resimdeki Yazı", self.ed)
        sym = QHBoxLayout()
        for s in ("Ø", "±", "⏥", "⌓", "⌖", "⟂", "∥", "◎", "↗", "○"):
            b = QPushButton(s)
            b.setFixedWidth(30)
            b.setToolTip(_t(D.GDT[s][1]) if s in D.GDT else s)
            b.clicked.connect(lambda _=False, s=s: self.ed.insert(s))
            sym.addWidget(b)
        sym.addStretch(1)
        f.addRow("Simge Ekle", sym)
        self.lbl_parse = QLabel("")
        theme.style(self.lbl_parse, "color:{muted}")
        f.addRow("", self.lbl_parse)
        self.sp_count = QSpinBox()
        self.sp_count.setRange(1, 999)
        self.sp_count.setValue(tol.count if tol else 1)
        f.addRow("Tekrar Sayısı (4x gibi)", self.sp_count)
        self.cmb_method = QComboBox()
        self.cmb_method.addItem("Otomatik", "")
        for k, (name, sec) in D.METHODS.items():
            self.cmb_method.addItem(f"{name} ({sec} sn)", k)
        if tol and tol.method:
            self.cmb_method.setCurrentIndex(max(0, self.cmb_method.findData(tol.method)))
        f.addRow("Ölçüm Aleti", self.cmb_method)
        self.ed_feat = QLineEdit(tol.feature if tol else "")
        self.ed_feat.setPlaceholderText("Boş bırakılırsa program modelle eşleştirir")
        f.addRow("Model Özelliği", self.ed_feat)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Tamam")
        bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.tol = tol
        self.result_tol = None
        self.ed.textChanged.connect(self._preview)
        self._preview()
        self.resize(560, self.sizeHint().height())

    def _preview(self):
        t = D.parse_one(self.ed.text(), 1)
        if t is None:
            self.lbl_parse.setText(_t("Tanınmadı: ±, sapma, geçme (H7), diş (M8), GD&T simgesi ya da Ra yazın."))
            return
        self.lbl_parse.setText(f"{_t(t.kind_name())} · {t.tol_text()} · "
                               f"{_t('Otomatik alet')}: {_t(D.METHODS[D.auto_method(t)][0])}")

    def _ok(self):
        t = D.parse_one(self.ed.text(), self.tol.id if self.tol else 0)
        if t is None:
            QMessageBox.warning(self, "Ölçü / Tolerans", "Yazı tolerans olarak tanınmadı.")
            return
        if self.tol is not None:
            t.page, t.rect, t.source = self.tol.page, self.tol.rect, self.tol.source
        t.count = max(t.count, self.sp_count.value()) if t.count > 1 else self.sp_count.value()
        t.method = self.cmb_method.currentData() or ""
        t.feature = self.ed_feat.text().strip()
        t.user = True
        self.result_tol = t
        self.accept()


# ====================================================================== sekme
class DrawingPanel(QWidget):
    changed = Signal()               # toleranslar değişti: maliyet yeniden hesaplansın
    loaded = Signal()

    COLS = ["#", "Ölçü", "Tür", "Tolerans", "Model Özelliği", "Ölçüm Aleti", "sn/Parça", "Ek İşleme"]

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.dr: D.Drawing | None = None
        self.sel = None
        self.pick_add = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.btn_open = QPushButton("Teknik Resim Yükle (PDF)...")
        self.btn_open.clicked.connect(self.choose)
        bar.addWidget(self.btn_open)
        self.btn_remove = QPushButton("Kaldır")
        self.btn_remove.clicked.connect(self.remove)
        bar.addWidget(self.btn_remove)
        bar.addSpacing(10)
        for txt, tip, fn in (("−", "Uzaklaştır", lambda: self.view.set_zoom(1 / 1.25)),
                             ("+", "Yakınlaştır", lambda: self.view.set_zoom(1.25)),
                             ("Sığdır", "Sayfayı Sığdır", lambda: self.view.fit())):
            b = QPushButton(txt)
            b.setToolTip(tip)
            if len(txt) == 1:
                b.setFixedWidth(32)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addSpacing(10)
        bar.addWidget(QLabel("Genel Tolerans:"))
        self.cmb_gen = QComboBox()
        for k, name in (("f", "ISO 2768-f (İnce)"), ("m", "ISO 2768-m (Orta)"), ("c", "ISO 2768-c (Kaba)"),
                        ("v", "ISO 2768-v (Çok Kaba)")):
            self.cmb_gen.addItem(name, k)
        self.cmb_gen.setCurrentIndex(1)
        self.cmb_gen.currentIndexChanged.connect(self._gen_changed)
        bar.addWidget(self.cmb_gen)
        bar.addStretch(1)
        self.lbl_file = QLabel("")
        theme.style(self.lbl_file, "color:{muted}")
        bar.addWidget(self.lbl_file)
        lay.addLayout(bar)

        self.drop = DropZone(("pdf",), "Teknik Resim Yükleyin (İsteğe Bağlı)", self)
        self.drop.chosen.connect(lambda k, p: self.load(p))
        self.drop.hint.setText(_t("Teknik resim zorunlu değildir. Yüklenirse ölçüler, toleranslar ve ölçüm "
                                  "aletleri maliyete eklenir."))
        lay.addWidget(self.drop, 1)

        self.split = QSplitter(Qt.Horizontal)
        self.view = PdfView()
        self.view.tolClicked.connect(self.select_tol)
        self.view.textPicked.connect(self.on_text_picked)
        self.split.addWidget(self.view)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        rv.addWidget(self.lbl_info)
        self.tbl = QTableWidget(0, len(self.COLS))
        self.tbl.setHorizontalHeaderLabels(self.COLS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.itemSelectionChanged.connect(self._row_selected)
        self.tbl.cellDoubleClicked.connect(lambda r, c: self.edit_selected())
        rv.addWidget(self.tbl, 1)
        tb = QHBoxLayout()
        self.btn_add = QPushButton("Ölçü Ekle...")
        self.btn_add.setToolTip("Resimde bir yazıya tıklayın ya da ölçüyü elle yazın")
        self.btn_add.clicked.connect(lambda: self.add_tol(""))
        tb.addWidget(self.btn_add)
        self.btn_edit = QPushButton("Değiştir...")
        self.btn_edit.clicked.connect(self.edit_selected)
        tb.addWidget(self.btn_edit)
        self.btn_del = QPushButton("Sil")
        self.btn_del.clicked.connect(self.delete_selected)
        tb.addWidget(self.btn_del)
        tb.addStretch(1)
        rv.addLayout(tb)
        self.lbl_sum = QLabel("")
        self.lbl_sum.setWordWrap(True)
        self.lbl_sum.setTextFormat(Qt.RichText)
        rv.addWidget(self.lbl_sum)
        self.lbl_help = QLabel(_t("Resimdeki bir yazıya tıklayarak ölçü ekleyebilirsiniz. Kutu renkleri ölçüm "
                                  "aletini gösterir: yeşil kumpas, mavi mikrometre, turkuaz mastar, turuncu "
                                  "komparatör, kırmızı CMM."))
        self.lbl_help.setWordWrap(True)
        theme.style(self.lbl_help, "color:{muted}; font-size:11px")
        rv.addWidget(self.lbl_help)
        self.split.addWidget(right)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 2)
        self.split.setSizes([700, 560])
        lay.addWidget(self.split, 1)
        self._update_visibility()

    # ------------------------------------------------------------------ dosya
    def choose(self):
        p, _ = QFileDialog.getOpenFileName(self, "Teknik Resim Aç", "", "PDF (*.pdf *.PDF)")
        if p:
            self.load(p)

    def load(self, path: str, saved: D.Drawing | None = None):
        try:
            if saved is not None:
                dr = saved
                dr.path = path
            else:
                dr = D.read_pdf(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Teknik Resim", f"PDF okunamadı:\n{exc}")
            return False
        self.dr = dr
        try:
            self.view.load(path)
        except Exception:  # noqa: BLE001
            pass
        self.cmb_gen.blockSignals(True)
        self.cmb_gen.setCurrentIndex(max(0, self.cmb_gen.findData(dr.general)))
        self.cmb_gen.blockSignals(False)
        self.lbl_file.setText(Path(path).name)
        self.lbl_file.setToolTip(path)
        self.rematch()
        self._update_visibility()
        self.view.fit()
        self.refresh()
        self.loaded.emit()
        self.changed.emit()
        if saved is None and not dr.readable:
            QMessageBox.information(self, "Teknik Resim",
                                    "Bu PDF'te okunabilir yazı katmanı yok (yazılar çizgi olarak basılmış). "
                                    "Ölçüleri 'Ölçü Ekle...' ile elle girebilirsiniz.")
        return True

    def remove(self):
        self.dr = None
        self.view.clear_doc()
        self.lbl_file.setText("")
        self._update_visibility()
        self.refresh()
        self.changed.emit()

    def _update_visibility(self):
        has = self.dr is not None
        self.drop.setVisible(not has)
        self.split.setVisible(has)
        for w in (self.btn_remove, self.cmb_gen):
            w.setEnabled(has)

    def _gen_changed(self):
        if self.dr is not None:
            self.dr.general = self.cmb_gen.currentData()
            self.refresh()
            self.changed.emit()

    def rematch(self):
        if self.dr is not None and self.page.part is not None:
            D.match(self.dr, self.page.part)

    # ------------------------------------------------------------------ tablo
    def refresh(self):
        t = self.tbl
        dr = self.dr
        tols = dr.tols if dr else []
        t.blockSignals(True)
        t.setRowCount(len(tols))
        for r, x in enumerate(tols):
            m = D.method_of(x)
            ex, why = D.extra_minutes(x)
            n = max(1, x.count, len(x.hole_ids) if x.hole_ids else 1)
            sec = D.METHODS[m][1] * n
            vals = [str(x.id), (f"{x.count}x " if x.count > 1 and not x.text.lower().startswith(f"{x.count}x") else "")
                    + x.text, _t(x.kind_name()), x.tol_text(), _t(x.feature) if x.feature else "-",
                    _t(D.METHODS[m][0]), num(sec, 0),
                    (f"{num(ex, 1)} dk · {_t(why)}" if ex > 0 else "-")]
            for c, v in enumerate(vals):
                it = _item(v)
                if c == 5:
                    it.setForeground(QColor(METHOD_COLORS.get(m, "#2f6fd6")))
                    it.setToolTip(_t("Program seçti (Değiştir ile elle seçilebilir)") if not x.method
                                  else _t("Elle seçildi"))
                t.setItem(r, c, it)
        t.resizeColumnsToContents()
        t.blockSignals(False)
        self.view.show_tols(tols, self.sel)
        self._summary()

    def _summary(self):
        dr = self.dr
        if dr is None:
            self.lbl_info.setText("")
            self.lbl_sum.setText("")
            return
        q = D.plan(dr)
        n_cmm = sum(1 for _, m, *_ in q.rows if m == "cmm")
        info = (f"<b>{len(dr.tols)}</b> {_t('toleranslı ölçü')} · {_t('Genel tolerans')}: ISO 2768-{dr.general}"
                + ("" if dr.general_found else f" <i>({_t('resimde bulunamadı, varsayılan')})</i>"))
        if not dr.readable:
            info += f"<br><span style='color:{theme.css('{warn}')}'>" + _t(
                "PDF'te yazı katmanı yok: ölçüleri elle ekleyin.") + "</span>"
        self.lbl_info.setText(info)
        ev = getattr(self.page, "evaluation", None)
        lines = ""
        if ev is not None:
            res = self.page.current_result() if hasattr(self.page, "current_result") else None
            res = res or ev.results[0]
            from .common import tl
            keys = ("Ölçüm ve Kontrol (El Aletleri)", "CMM Ölçümü (Programlama Dahil)", "Hassas İşleme (Tolerans / Yüzey)")
            parts = [f"{_t(k)}: <b>{tl(v)}</b>" for k, v in res.extras if k in keys]
            if parts:
                lines = "<br>" + "<br>".join(parts) + f"<br>{_t('Parça başı')} ({res.qty} {_t('adet')})"
        self.lbl_sum.setText(
            f"{_t('El aletleriyle ölçüm')}: <b>{num(q.hand_sec, 0)} {_t('sn/Parça')}</b> · "
            f"CMM: <b>{n_cmm}</b> {_t('özellik')}, {num(q.cmm_sec, 0)} {_t('sn/Parça')}"
            + (f", {_t('programlama')} {num(q.cmm_program_min, 0)} {_t('dk')}" if q.cmm_features else "")
            + f" · {_t('Ek işleme')}: <b>{num(q.extra_min, 1)} {_t('dk/Parça')}</b>" + lines)

    def _row_selected(self):
        rows = self.tbl.selectionModel().selectedRows()
        if not rows or self.dr is None:
            return
        tol = self.dr.tols[rows[0].row()]
        self.sel = tol.id
        self.view.show_tols(self.dr.tols, self.sel)
        self.view.focus_tol(tol)

    def select_tol(self, tid: int):
        if self.dr is None:
            return
        for r, x in enumerate(self.dr.tols):
            if x.id == tid:
                self.tbl.selectRow(r)
                return

    def _current(self):
        rows = self.tbl.selectionModel().selectedRows()
        if not rows or self.dr is None:
            return None
        return self.dr.tols[rows[0].row()]

    def on_text_picked(self, page: int, text: str, rect: tuple):
        if self.dr is None:
            return
        t = D.parse_one(text, 0)
        if t is None:
            return self.add_tol(text, page, rect)
        if QMessageBox.question(self, "Ölçü Ekle", f"{_t('Bu ölçü tabloya eklensin mi?')}\n\n{text}") \
                == QMessageBox.Yes:
            self.add_tol(text, page, rect, direct=True)

    def add_tol(self, text: str = "", page: int = 0, rect=None, direct: bool = False):
        if self.dr is None:
            self.dr = D.Drawing()
            self._update_visibility()
        if direct:
            t = D.parse_one(text, self.dr.next_id())
        else:
            d = TolDialog(self, None, text)
            if not d.exec():
                return
            t = d.result_tol
        if t is None:
            return
        t.id = self.dr.next_id()
        t.page, t.rect = page, t.rect or rect
        if not t.feature and self.page.part is not None:
            t.user = False
            D.match(D.Drawing(tols=[t]), self.page.part)
            t.user = True
        self.dr.tols.append(t)
        self.sel = t.id
        self.refresh()
        self.select_tol(t.id)
        self.changed.emit()

    def edit_selected(self):
        tol = self._current()
        if tol is None:
            return
        d = TolDialog(self, tol)
        if not d.exec():
            return
        nt = d.result_tol
        if not nt.feature and self.page.part is not None:
            nt.user = False
            D.match(D.Drawing(tols=[nt]), self.page.part)
            nt.user = True
        i = self.dr.tols.index(tol)
        self.dr.tols[i] = nt
        self.refresh()
        self.select_tol(nt.id)
        self.changed.emit()

    def delete_selected(self):
        tol = self._current()
        if tol is None:
            return
        self.dr.tols.remove(tol)
        self.sel = None
        self.refresh()
        self.changed.emit()
