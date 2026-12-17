"""3B görüntünün üzerinde, sol tarafta duran işlem ağacı (CATIA ağacı gibi).

Pencere değil: yalnız kutular ve bağlantı çizgileri çizilir, aradaki alanlarda
3B model görünmeye devam eder (pencere maskesi). Fare tekerleği ağacı kaydırır.
"""
from __future__ import annotations

from importlib import resources

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

W = 196            # kutu genişliği
GAP = 22           # kutular arası (ok)
HEADER_H = 26
ACCENT = QColor(47, 111, 214)
INK = QColor(30, 36, 48)
QUIET = QColor(96, 106, 122)
EDGE = QColor(150, 160, 175)


def tl(x: float) -> str:
    from .. import money
    return f"{money.convert(x):,.0f}".replace(",", ".") + " " + money.symbol()


def num(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


ICON = 96          # proses görseli (px)
_ICONS: dict[str, object] = {}


def icon(machine: str):
    """Proses görseli: önce PNG (temsili çizim), yoksa SVG."""
    if machine not in _ICONS:
        _ICONS[machine] = None
        files = resources.files("stepmaliyet.data.icons")
        try:
            pm = QPixmap()
            if pm.loadFromData(files.joinpath(f"{machine}.png").read_bytes()):
                _ICONS[machine] = pm
        except Exception:  # noqa: BLE001
            pass
        if _ICONS[machine] is None:
            try:
                _ICONS[machine] = QSvgRenderer(files.joinpath(f"{machine}.svg").read_bytes())
            except Exception:  # noqa: BLE001
                pass
    return _ICONS[machine]


class TreeOverlay(QWidget):
    stateClicked = Signal(int)                 # ham / ara / son kutusu
    processClicked = Signal(int, QPoint)       # proses kutusu, global konum
    maskChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_NativeWindow)    # yerel OpenGL penceresinin üstünde kalsın
        self.setMouseTracking(True)
        self.stages = []
        self.thumbs: dict[int, QPixmap] = {}
        self.selected = -1
        self.hover = -1
        self.offset = 0
        self.collapsed = False
        self._rects: list[QRect] = []
        self._header = QRect()
        self.setVisible(False)

    # ---------------------------------------------------------------- veri
    def set_stages(self, stages, thumbs: dict[int, QPixmap]):
        self.stages = stages
        self.thumbs = thumbs
        if self.selected >= len(stages):
            self.selected = -1
        self._layout()
        self.setVisible(bool(stages))
        self.update()

    def set_selected(self, i: int):
        self.selected = i
        self.update()

    # ---------------------------------------------------------------- yerleşim
    def _box_h(self, st) -> int:
        if st.kind == "proses":
            return 150 + ICON - 72
        return 140

    def _layout(self):
        x = 8
        self._header = QRect(x, 6, W, HEADER_H)
        y = 6 + HEADER_H + GAP - self.offset
        self._rects = []
        for st in self.stages:
            h = self._box_h(st)
            self._rects.append(QRect(x, y, W, h))
            y += h + GAP
        self._content_h = y + self.offset
        self._update_mask()

    def _update_mask(self):
        r = QRegion(self._header.adjusted(-1, -1, 2, 2))
        if not self.collapsed:
            top = self._header.bottom()
            for rc in self._rects:
                if rc.bottom() < top or rc.top() > self.height():
                    continue
                r = r.united(QRegion(rc.adjusted(-1, -1, 2, 2)).intersected(
                    QRegion(QRect(0, top + 4, self.width(), self.height()))))
            # bağlantı çizgileri
            for a, b in zip(self._rects, self._rects[1:]):
                y0, y1 = max(a.bottom(), top + 4), b.top()
                if y1 > y0:
                    r = r.united(QRegion(QRect(a.center().x() - 6, y0, 13, y1 - y0 + 1)))
        self.setMask(r)
        self.maskChanged.emit()

    def resizeEvent(self, e):  # noqa: N802
        super().resizeEvent(e)
        self._clamp()
        self._layout()

    def _clamp(self):
        max_off = max(0, getattr(self, "_content_h", 0) - self.height() + 10)
        self.offset = max(0, min(self.offset, max_off))

    def wheelEvent(self, e):  # noqa: N802
        self.offset -= int(e.angleDelta().y() / 120 * 60)
        self._clamp()
        self._layout()
        self.update()
        e.accept()

    # ---------------------------------------------------------------- fare
    def _hit(self, pos) -> int:
        for i, rc in enumerate(self._rects):
            if rc.contains(pos) and pos.y() > self._header.bottom():
                return i
        return -1

    def mouseMoveEvent(self, e):  # noqa: N802
        i = self._hit(e.position().toPoint())
        if i != self.hover:
            self.hover = i
            self.setCursor(Qt.PointingHandCursor if i >= 0 else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, e):  # noqa: N802
        self.hover = -1
        self.update()

    def mousePressEvent(self, e):  # noqa: N802
        pos = e.position().toPoint()
        if self._header.contains(pos):
            self.collapsed = not self.collapsed
            self._layout()
            self.update()
            return
        i = -1 if self.collapsed else self._hit(pos)
        if i < 0 or e.button() != Qt.LeftButton:
            return
        self.selected = i
        self.update()
        if self.stages[i].kind == "proses":
            self.processClicked.emit(i, self.mapToGlobal(self._rects[i].bottomLeft()))
        else:
            self.stateClicked.emit(i)

    # ---------------------------------------------------------------- çizim
    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(245, 246, 248))
        f = QFont(self.font())
        f.setPointSizeF(9)
        bold = QFont(f)
        bold.setBold(True)
        # başlık
        hp = QPainterPath()
        hp.addRoundedRect(QRectF(self._header), 6, 6)
        p.fillPath(hp, QColor(40, 48, 62))
        p.setPen(QColor(255, 255, 255))
        p.setFont(bold)
        p.drawText(self._header.adjusted(10, 0, -10, 0), Qt.AlignVCenter | Qt.AlignLeft, "İşlem Ağacı")
        p.setFont(f)
        p.drawText(self._header.adjusted(10, 0, -10, 0), Qt.AlignVCenter | Qt.AlignRight,
                   "▸ Aç" if self.collapsed else "▾ Gizle")
        if self.collapsed:
            return
        p.setClipRect(QRect(0, self._header.bottom() + 4, self.width(), self.height()))
        # oklar
        pen = QPen(EDGE, 2)
        for a, b in zip(self._rects, self._rects[1:]):
            cx = a.center().x()
            p.setPen(pen)
            p.drawLine(cx, a.bottom() + 1, cx, b.top() - 6)
            path = QPainterPath()
            path.moveTo(cx - 5, b.top() - 8)
            path.lineTo(cx + 5, b.top() - 8)
            path.lineTo(cx, b.top() - 1)
            path.closeSubpath()
            p.fillPath(path, EDGE)
        for i, (st, rc) in enumerate(zip(self.stages, self._rects)):
            if rc.bottom() < 0 or rc.top() > self.height():
                continue
            sel, hov = i == self.selected, i == self.hover
            path = QPainterPath()
            path.addRoundedRect(QRectF(rc).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
            p.fillPath(path, QColor(232, 240, 252) if sel else QColor(255, 255, 255))
            p.setPen(QPen(ACCENT if sel else (QColor(120, 140, 170) if hov else EDGE), 2 if sel else 1))
            p.drawPath(path)
            inner = rc.adjusted(8, 6, -8, -6)
            if st.kind == "proses":
                r = icon(st.machine)
                if isinstance(r, QPixmap):
                    ir = QRectF(inner.left() + (inner.width() - ICON) / 2, inner.top(), ICON, ICON)
                    p.setRenderHint(QPainter.SmoothPixmapTransform)
                    p.drawPixmap(ir, r, QRectF(r.rect()))
                elif r:
                    r.render(p, QRectF(inner.left() + (inner.width() - 138) / 2, inner.top() + 2, 138, 92))
                y = inner.top() + ICON + 4
                p.setPen(INK)
                p.setFont(bold)
                p.drawText(QRect(inner.left(), y, inner.width(), 16), Qt.AlignLeft, st.title)
                p.setFont(f)
                p.setPen(QUIET)
                p.drawText(QRect(inner.left(), y + 17, inner.width(), 16), Qt.AlignLeft,
                           f"{num(st.minutes)} dk/Parça · {st.setups} Bağlama")
                p.drawText(QRect(inner.left(), y + 33, inner.width(), 16), Qt.AlignLeft,
                           f"Hazırlık {num(st.setup_min, 0)} dk/İş")
                p.setPen(INK)
                p.setFont(bold)
                p.drawText(QRect(inner.left(), y + 49, inner.width(), 16), Qt.AlignLeft, f"{tl(st.cost)} / Parça")
                n_alt = len(st.alternatives) - 1
                if n_alt > 0:
                    p.setFont(f)
                    p.setPen(ACCENT)
                    p.drawText(QRect(inner.left(), y + 49, inner.width(), 16), Qt.AlignRight, f"⇄ {n_alt}")
            else:
                pm = self.thumbs.get(i)
                tr = QRect(inner.left(), inner.top(), inner.width(), 90)
                if pm is not None and not pm.isNull():
                    x = tr.left() + (tr.width() - pm.width()) // 2
                    p.drawPixmap(x, tr.top() + (90 - pm.height()) // 2, pm)
                p.setPen(INK)
                p.setFont(bold)
                p.drawText(QRect(inner.left(), inner.top() + 92, inner.width(), 16), Qt.AlignLeft,
                           p.fontMetrics().elidedText(st.title, Qt.ElideRight, inner.width()))
                if st.note:
                    p.setFont(f)
                    p.setPen(QUIET)
                    p.drawText(QRect(inner.left(), inner.top() + 109, inner.width(), 16), Qt.AlignLeft,
                               p.fontMetrics().elidedText(st.note, Qt.ElideRight, inner.width()))
        p.end()
