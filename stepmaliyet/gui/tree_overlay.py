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

from . import theme
from ..i18n import t as _t


def _dt(p, *args):
    """QPainter.drawText; yazı seçili dile çevrilir."""
    if args and isinstance(args[-1], str):
        args = args[:-1] + (_t(args[-1]),)
    p.drawText(*args)

W = 196            # kutu genişliği
GAP = 22           # kutular arası (ok)
HEADER_H = 26
ACCENT = QColor(47, 111, 214)
INK = QColor(30, 36, 48)
QUIET = QColor(96, 106, 122)
EDGE = QColor(150, 160, 175)


def tl(x: float) -> str:
    from .. import money
    v = money.convert(x)
    d = 0 if abs(v) >= 1000 else 2      # küçük tutarlar (ör. $) kuruşuyla
    return num(v, d) + " " + money.symbol()


def num(x: float, d: int = 1) -> str:
    from ..i18n import num as _num
    return _num(x, d)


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


PANEL_W = 214


def _icon_tile(p, r):
    """Koyu temada çizim görselinin arkasına açık bir zemin (görseller açık zemine göre çizildi)."""
    if theme.is_dark():
        path = QPainterPath()
        path.addRoundedRect(QRectF(r).adjusted(-3, -2, 3, 2), 6, 6)
        p.fillPath(path, QColor(222, 227, 234))


OP_H = 112         # işlem (operasyon) kutusu yüksekliği
OP_IND = 16        # işlem kutusu girintisi
OP_GAP = 10
OP_THUMB = 62


class TreeOverlay(QWidget):
    stateClicked = Signal(int)                 # ham / ara / son / işlem kutusu
    expandToggled = Signal(int, bool)          # proses kutusunun işlemleri açıldı/kapandı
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
        self._exp_rects: dict[int, QRect] = {}
        self.expanded: set[str] = set()          # işlemleri açık tezgahlar (tezgah kodu)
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
        self._fit_parent()
        self.update()

    def _fit_parent(self):
        """Gizli yerel pencere gösterilince bazı sistemlerde boyutu sıfırlanıyor: üst pencereye göre yeniden ayarla."""
        par = self.parentWidget()
        if par is not None and (self.width() != PANEL_W or self.height() != par.height()):
            self.setGeometry(0, 0, PANEL_W, par.height())

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        self._fit_parent()

    def set_selected(self, i: int):
        self.selected = i
        self.update()

    # ---------------------------------------------------------------- yerleşim
    def _box_h(self, st) -> int:
        if st.kind == "proses":
            return 150 + ICON - 72
        if st.kind == "op":
            return OP_H
        return 140

    def is_expanded(self, i: int) -> bool:
        st = self.stages[i]
        return st.kind == "proses" and st.machine in self.expanded

    def toggle_expand(self, i: int):
        st = self.stages[i]
        if st.kind != "proses" or not st.n_ops:
            return
        on = st.machine not in self.expanded
        if on:
            self.expanded.add(st.machine)
        else:
            self.expanded.discard(st.machine)
        self._layout()
        self.update()
        self.expandToggled.emit(i, on)

    def visible(self) -> list[int]:
        return [i for i, r in enumerate(self._rects) if not r.isNull()]

    def _layout(self):
        x = 8
        self._header = QRect(x, 6, W, HEADER_H)
        y = 6 + HEADER_H + GAP - self.offset
        self._rects = []
        self._exp_rects = {}
        for i, st in enumerate(self.stages):
            if st.kind == "op":
                par = self.stages[st.parent] if 0 <= st.parent < len(self.stages) else None
                if par is None or par.machine not in self.expanded:
                    self._rects.append(QRect())
                    continue
                y += OP_GAP - GAP
                self._rects.append(QRect(x + OP_IND, y, W - OP_IND, OP_H))
                y += OP_H + GAP
                continue
            h = self._box_h(st)
            rc = QRect(x, y, W, h)
            self._rects.append(rc)
            if st.kind == "proses" and st.n_ops:
                self._exp_rects[i] = QRect(rc.right() - 50, rc.top() + 6, 44, 20)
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
            vis = [self._rects[i] for i in self.visible()]
            for a, b in zip(vis, vis[1:]):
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

    def scroll_by(self, dy: int) -> int:
        """Ağacı kaydır; gerçekleşen kaydırma (piksel) döner."""
        old = self.offset
        self.offset -= dy
        self._clamp()
        self._layout()
        self.update()
        return old - self.offset

    def wheelEvent(self, e):  # noqa: N802
        self.scroll_by(int(e.angleDelta().y() / 120 * 60))
        e.accept()

    # ---------------------------------------------------------------- fare
    def _hit(self, pos) -> int:
        for i, rc in enumerate(self._rects):
            if not rc.isNull() and rc.contains(pos) and pos.y() > self._header.bottom():
                return i
        return -1

    def mouseMoveEvent(self, e):  # noqa: N802
        i = self._hit(e.position().toPoint())
        if i != self.hover:
            self.hover = i
            self.setCursor(Qt.PointingHandCursor if i >= 0 else Qt.ArrowCursor)
            proses = i >= 0 and self.stages[i].kind == "proses"
            op = i >= 0 and self.stages[i].kind == "op"
            self.setToolTip(_t("Tezgah tutarı yalnız bu tezgahın işleme süresi ve hazırlık payıdır; hammadde ve ek "
                            "giderler dahil değildir. Alternatifler için tıklayın; sağ üstteki düğme bu tezgahtaki "
                            "işlemleri açar.") if proses else
                            (_t(f"{self.stages[i].title}: tıklayınca bu işlemden sonraki ara ürün 3B'de görünür.")
                             if op else ""))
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
        if not self.collapsed and e.button() == Qt.LeftButton:
            for k, er in self._exp_rects.items():
                if er.contains(pos) and pos.y() > self._header.bottom():
                    self.toggle_expand(k)
                    return
        i = -1 if self.collapsed else self._hit(pos)
        if i < 0 or e.button() != Qt.LeftButton:
            return
        self.selected = i
        self.update()
        if self.stages[i].kind == "proses":
            self.processClicked.emit(i, self.mapToGlobal(self._rects[i].topRight()))
        else:
            self.stateClicked.emit(i)

    # ---------------------------------------------------------------- çizim
    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), theme.c("panel"))
        f = QFont(self.font())
        f.setPointSizeF(9)
        bold = QFont(f)
        bold.setBold(True)
        # başlık
        hp = QPainterPath()
        hp.addRoundedRect(QRectF(self._header), 6, 6)
        p.fillPath(hp, theme.c("header"))
        p.setPen(QColor(255, 255, 255))
        p.setFont(bold)
        _dt(p, self._header.adjusted(10, 0, -10, 0), Qt.AlignVCenter | Qt.AlignLeft, "İşlem Ağacı")
        p.setFont(f)
        _dt(p, self._header.adjusted(10, 0, -10, 0), Qt.AlignVCenter | Qt.AlignRight,
                   "▸ Aç" if self.collapsed else "▾ Gizle")
        if self.collapsed:
            return
        p.setClipRect(QRect(0, self._header.bottom() + 4, self.width(), self.height()))
        # oklar
        pen = QPen(theme.c("edge"), 2)
        vis = [self._rects[i] for i in self.visible()]
        for a, b in zip(vis, vis[1:]):
            cx = a.center().x()
            p.setPen(pen)
            p.drawLine(cx, a.bottom() + 1, cx, b.top() - 6)
            path = QPainterPath()
            path.moveTo(cx - 5, b.top() - 8)
            path.lineTo(cx + 5, b.top() - 8)
            path.lineTo(cx, b.top() - 1)
            path.closeSubpath()
            p.fillPath(path, theme.c("edge"))
        for i, (st, rc) in enumerate(zip(self.stages, self._rects)):
            if rc.isNull() or rc.bottom() < 0 or rc.top() > self.height():
                continue
            sel, hov = i == self.selected, i == self.hover
            path = QPainterPath()
            path.addRoundedRect(QRectF(rc).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
            p.fillPath(path, theme.c("box_sel") if sel else theme.c("box"))
            p.setPen(QPen(theme.c("accent") if sel else (theme.c("hover") if hov else theme.c("edge")), 2 if sel else 1))
            p.drawPath(path)
            inner = rc.adjusted(8, 6, -8, -6)
            if st.kind == "op":
                pm = self.thumbs.get(i)
                tr = QRect(inner.left(), inner.top(), inner.width(), OP_THUMB)
                if pm is not None and not pm.isNull():
                    x = tr.left() + (tr.width() - pm.width()) // 2
                    p.drawPixmap(x, tr.top() + (OP_THUMB - pm.height()) // 2, pm)
                else:
                    p.setPen(theme.c("quiet"))
                    p.setFont(f)
                    _dt(p, tr, Qt.AlignCenter, "Hesaplanıyor...")
                p.setPen(theme.c("ink"))
                p.setFont(bold)
                _dt(p, QRect(inner.left(), inner.top() + OP_THUMB + 2, inner.width(), 16), Qt.AlignLeft,
                           p.fontMetrics().elidedText(_t(st.title), Qt.ElideRight, inner.width()))
                p.setFont(f)
                p.setPen(theme.c("quiet"))
                _dt(p, QRect(inner.left(), inner.top() + OP_THUMB + 19, inner.width(), 16), Qt.AlignLeft,
                           p.fontMetrics().elidedText(_t(st.note), Qt.ElideRight, inner.width()))
                continue
            if st.kind == "proses":
                r = icon(st.machine)
                if isinstance(r, QPixmap):
                    ir = QRectF(inner.left() + (inner.width() - ICON) / 2, inner.top(), ICON, ICON)
                    _icon_tile(p, ir)
                    p.setRenderHint(QPainter.SmoothPixmapTransform)
                    p.drawPixmap(ir, r, QRectF(r.rect()))
                elif r:
                    r.render(p, QRectF(inner.left() + (inner.width() - 138) / 2, inner.top() + 2, 138, 92))
                y = inner.top() + ICON + 4
                p.setPen(theme.c("ink"))
                p.setFont(bold)
                _dt(p, QRect(inner.left(), y, inner.width(), 16), Qt.AlignLeft, st.title)
                p.setFont(f)
                p.setPen(theme.c("quiet"))
                _dt(p, QRect(inner.left(), y + 17, inner.width(), 16), Qt.AlignLeft,
                           f"{num(st.minutes)} dk/Parça · {st.setups} Bağlama")
                _dt(p, QRect(inner.left(), y + 33, inner.width(), 16), Qt.AlignLeft,
                           f"Hazırlık {num(st.setup_min, 0)} dk/İş")
                p.setPen(theme.c("ink"))
                p.setFont(bold)
                _dt(p, QRect(inner.left(), y + 49, inner.width(), 16), Qt.AlignLeft, f"Tezgah: {tl(st.cost)}/Parça")
                n_alt = len(st.alternatives) - 1
                if n_alt > 0:
                    p.setFont(f)
                    p.setPen(theme.c("accent"))
                    _dt(p, QRect(inner.left(), y + 49, inner.width(), 16), Qt.AlignRight, f"⇄ {n_alt}")
                er = self._exp_rects.get(i)
                if er is not None:
                    bp = QPainterPath()
                    bp.addRoundedRect(QRectF(er), 5, 5)
                    on = self.is_expanded(i)
                    p.fillPath(bp, theme.c("accent") if on else theme.c("box"))
                    p.setPen(QPen(theme.c("accent"), 1))
                    p.drawPath(bp)
                    p.setFont(bold)
                    p.setPen(QColor(255, 255, 255) if on else theme.c("accent"))
                    _dt(p, er, Qt.AlignCenter, f"{'▴' if on else '▾'} {st.n_ops}")
            else:
                pm = self.thumbs.get(i)
                tr = QRect(inner.left(), inner.top(), inner.width(), 90)
                if pm is not None and not pm.isNull():
                    x = tr.left() + (tr.width() - pm.width()) // 2
                    p.drawPixmap(x, tr.top() + (90 - pm.height()) // 2, pm)
                p.setPen(theme.c("ink"))
                p.setFont(bold)
                _dt(p, QRect(inner.left(), inner.top() + 92, inner.width(), 16), Qt.AlignLeft,
                           p.fontMetrics().elidedText(_t(st.title), Qt.ElideRight, inner.width()))
                if st.note:
                    p.setFont(f)
                    p.setPen(theme.c("quiet"))
                    _dt(p, QRect(inner.left(), inner.top() + 109, inner.width(), 16), Qt.AlignLeft,
                               p.fontMetrics().elidedText(_t(st.note), Qt.ElideRight, inner.width()))
        p.end()


# ---------------------------------------------------------------------- alternatifler
CW, CH = 164, 150      # alternatif kutusu (ana proses kutusundan küçük)
CI = 56                # alternatif kutusundaki görsel


class AltPopup(QWidget):
    """Proses kutusunun sağında açılan, görselli alternatif proses kutuları (3B'nin üstünde)."""
    chosen = Signal(str)

    def __init__(self, alts, parent=None, max_right: int | None = None, origin: QPoint | None = None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self.alts = alts
        self.hover = -1
        cur = next((a for a in alts if a.current), None)
        self.cur_cost = cur.cost if cur else None
        pad, gap, head = 8, 8, 24
        n = len(alts)
        cols = n
        if max_right is not None and origin is not None:
            room = max(CW + 2 * pad, max_right - origin.x())
            cols = max(1, min(n, (room - 2 * pad + gap) // (CW + gap)))
        rows = (n + cols - 1) // cols
        self._rects = []
        for i in range(n):
            r, c = divmod(i, cols)
            self._rects.append(QRect(pad + c * (CW + gap), head + pad + r * (CH + gap), CW, CH))
        self.setFixedSize(2 * pad + cols * CW + (cols - 1) * gap, head + 2 * pad + rows * CH + (rows - 1) * gap)

    def _hit(self, pos):
        return next((i for i, r in enumerate(self._rects) if r.contains(pos)), -1)

    def mouseMoveEvent(self, e):  # noqa: N802
        i = self._hit(e.position().toPoint())
        if i != self.hover:
            self.hover = i
            self.setCursor(Qt.PointingHandCursor if i >= 0 else Qt.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):  # noqa: N802
        i = self._hit(e.position().toPoint())
        if i >= 0 and e.button() == Qt.LeftButton:
            self.chosen.emit(self.alts[i].name)
        self.close()

    def keyPressEvent(self, e):  # noqa: N802
        if e.key() == Qt.Key_Escape:
            self.close()

    def wheelEvent(self, e):  # noqa: N802
        """Açılır pencere fareyi yakalar: tekerlek ağacı kaydırsın, pencere kutusuyla birlikte kaysın."""
        tree = getattr(self, "scroll_target", None)
        if tree is None:
            return
        moved = tree.scroll_by(int(e.angleDelta().y() / 120 * 60))
        if moved:
            self.move(self.x(), self.y() + moved)
        e.accept()

    def paintEvent(self, e):  # noqa: N802
        from ..process import MACHINE_NAMES
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), theme.c("panel"))
        p.setPen(QPen(theme.c("edge"), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        f = QFont(self.font())
        f.setPointSizeF(8.5)
        bold = QFont(f)
        bold.setBold(True)
        p.setFont(bold)
        p.setPen(theme.c("ink"))
        _dt(p, QRect(10, 4, self.width() - 20, 20), Qt.AlignVCenter | Qt.AlignLeft, "Alternatif Prosesler")
        p.setFont(f)
        p.setPen(theme.c("quiet"))
        _dt(p, QRect(10, 4, self.width() - 20, 20), Qt.AlignVCenter | Qt.AlignRight, "Seçmek için tıklayın")
        for i, (a, rc) in enumerate(zip(self.alts, self._rects)):
            path = QPainterPath()
            path.addRoundedRect(QRectF(rc).adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
            p.fillPath(path, theme.c("box_sel") if a.current else theme.c("box"))
            p.setPen(QPen(theme.c("accent") if a.current else (theme.c("hover") if i == self.hover else theme.c("edge")),
                          2 if a.current or i == self.hover else 1))
            p.drawPath(path)
            inner = rc.adjusted(7, 6, -7, -6)
            ms = a.machines or []
            size = CI if len(ms) <= 2 else 44
            total = len(ms) * size + max(0, len(ms) - 1) * 4
            x = inner.left() + (inner.width() - total) / 2
            for m in ms:
                ic = icon(m)
                tr = QRectF(x, inner.top(), size, size)
                _icon_tile(p, tr)
                if isinstance(ic, QPixmap):
                    p.drawPixmap(tr, ic, QRectF(ic.rect()))
                elif ic:
                    ic.render(p, tr)
                x += size + 4
            y = inner.top() + CI + 2
            p.setPen(theme.c("ink"))
            p.setFont(bold)
            _dt(p, QRect(inner.left(), y, inner.width(), 30), Qt.AlignLeft | Qt.TextWordWrap, a.name)
            p.setFont(f)
            p.setPen(theme.c("quiet"))
            _dt(p, QRect(inner.left(), y + 31, inner.width(), 15), Qt.AlignLeft,
                       f"{num(a.minutes)} dk/Parça · Hz. {num(a.setup_min, 0)} dk")
            p.setPen(theme.c("ink"))
            p.setFont(bold)
            _dt(p, QRect(inner.left(), y + 47, inner.width(), 16), Qt.AlignLeft, f"{tl(a.cost)} / Parça")
            p.setFont(f)
            if a.current:
                p.setPen(theme.c("accent"))
                _dt(p, QRect(inner.left(), y + 47, inner.width(), 16), Qt.AlignRight, "✓ Seçili")
            elif self.cur_cost is not None:
                d = a.cost - self.cur_cost
                p.setPen(theme.c("up") if d > 0 else theme.c("down"))
                _dt(p, QRect(inner.left(), y + 47, inner.width(), 16), Qt.AlignRight,
                           ("+" if d > 0 else "−") + tl(abs(d)))
        p.end()
