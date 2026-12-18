"""OpenCascade 3B görüntüleyici (PySide6), CATIA V5 fare düzeni.

  Orta tuş sürükle ................ kaydır (pan)
  Orta tuş basılı + sağ basılı       döndür (ekran merkezi etrafında)
  Orta tuş basılı + sağ tıkla
     bırak, orta tuşla yukarı/aşağı  yakınlaştır / uzaklaştır
  Orta tuş tıklama ................ tıklanan noktayı ekran merkezine al
  Sol tık ........................ seçim (delik / keskin köşe)
  Tekerlek ....................... 3B'de kullanılmaz (CATIA gibi); işlem ağacını kaydırır
"""
from __future__ import annotations

import ctypes
import math
import sys
import time

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

try:
    from OCP.AIS import AIS_ColoredShape, AIS_DisplayMode, AIS_InteractiveContext, AIS_Shape, AIS_TextLabel
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.Aspect import Aspect_DisplayConnection, Aspect_TypeOfLine, Aspect_TypeOfTriedronPosition
    from OCP.Graphic3d import Graphic3d_ZLayerId_Topmost
    from OCP.OpenGl import OpenGl_GraphicDriver
    from OCP.Prs3d import Prs3d_LineAspect
    from OCP.Quantity import Quantity_Color, Quantity_TypeOfColor
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.V3d import V3d_Viewer
    from OCP.gp import gp_Pnt
    OCC_OK = True
except Exception:  # noqa: BLE001
    OCC_OK = False

from ..stages import stock_shape
from .tree_overlay import PANEL_W, TreeOverlay


def _rgb(r, g, b):
    return Quantity_Color(r / 255, g / 255, b / 255, Quantity_TypeOfColor.Quantity_TOC_sRGB)


PART = (176, 184, 196)
HOLE = (232, 190, 90)          # düz delik (sarı)
THREAD = (205, 55, 160)        # dişli delik (eflatun)
FREE = (150, 120, 200)
CORNER = (220, 50, 50)         # radyus kabul edilen köşe
CORNER_SHARP = (20, 150, 90)   # keskin kalacak köşe
STAGE = (160, 172, 190)
HOLE_SEL = (0, 160, 230)      # tabloda seçili delik (mavi)


class _OccWidget(QWidget):
    leftClicked = Signal(int, int)       # piksel (cihaz)
    hovered = Signal(int, int, int, int)  # cihaz x, y; mantıksal x, y (ölçü aracı için)
    escPressed = Signal()

    def __init__(self, parent=None):
        self._initialized = False   # setAttribute erken paintEvent tetikleyebilir
        super().__init__(parent)
        self.setAttribute(Qt.WA_NativeWindow)
        self.setAttribute(Qt.WA_PaintOnScreen)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAutoFillBackground(False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._conn = Aspect_DisplayConnection()
        self._driver = OpenGl_GraphicDriver(self._conn)
        self.viewer = V3d_Viewer(self._driver)
        self.viewer.SetDefaultLights()
        self.viewer.SetLightOn()
        self.view = self.viewer.CreateView()
        self.context = AIS_InteractiveContext(self.viewer)
        self.context.SetDisplayMode(AIS_DisplayMode.AIS_Shaded, True)
        self._initialized = False
        self._fit_pending = False
        self._size = None
        self.hover_pick = False
        self.hover_emit = False
        # CATIA fare durumu
        self._mid = False
        self._mode = None                # None, pan, rotate, zoom
        self._last = None
        self._mid_start = None
        self._mid_moved = False
        self._combo_start = None
        self._combo_moved = False
        self._combo_t = 0.0
        self._rot_start = None
        self._rot_center = None
        self._zoom_start = None
        self._zoom_scale = 1.0
        self._left_start = None

    # --- Qt / OCC bağlantısı --------------------------------------------------
    def paintEngine(self):  # noqa: N802
        return None

    def _window(self):
        wid = int(self.winId())
        if sys.platform.startswith("win"):
            from OCP.WNT import WNT_Window
            try:
                return WNT_Window(wid)
            except TypeError:
                ctypes.pythonapi.PyCapsule_New.restype = ctypes.py_object
                ctypes.pythonapi.PyCapsule_New.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p]
                return WNT_Window(ctypes.pythonapi.PyCapsule_New(wid, None, None))
        if sys.platform == "darwin":
            from OCP.Cocoa import Cocoa_Window
            ctypes.pythonapi.PyCapsule_New.restype = ctypes.py_object
            ctypes.pythonapi.PyCapsule_New.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p]
            return Cocoa_Window(ctypes.pythonapi.PyCapsule_New(wid, None, None))
        from OCP.Xw import Xw_Window
        return Xw_Window(self._conn, wid)

    def _init(self):
        if self._initialized:
            return
        self.view.SetWindow(self._window())
        from . import theme
        self.view.SetBackgroundColor(_rgb(*theme.rgb("view_bg")))
        self.view.TriedronDisplay(Aspect_TypeOfTriedronPosition.Aspect_TOTP_RIGHT_LOWER, Quantity_Color(), 0.08)
        try:
            p = self.view.ChangeRenderingParams()
            p.IsAntialiasingEnabled = True
            p.NbMsaaSamples = 4
        except Exception:  # noqa: BLE001
            pass
        self._initialized = True
        self.view.MustBeResized()

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        self._init()

    def paintEvent(self, e):  # noqa: N802
        self._init()
        if self._size != self.size():
            self._size = self.size()
            self.view.MustBeResized()
            if self._fit_pending:
                self.view.FitAll(0.1, False)
                self._fit_pending = False
        self.view.Redraw()

    def resizeEvent(self, e):  # noqa: N802
        super().resizeEvent(e)
        if self._initialized:
            self.view.MustBeResized()

    # --- fare: CATIA düzeni ----------------------------------------------------------
    def _xy(self, e):
        r = self.devicePixelRatioF()
        p = e.position()
        return int(p.x() * r), int(p.y() * r)

    def wheelEvent(self, e):  # noqa: N802
        e.accept()   # CATIA düzeni: tekerlekle yakınlaştırma yok

    def _start_pan(self, x, y):
        self._mode = "pan"
        self._last = (x, y)
        self.setCursor(Qt.SizeAllCursor)

    def _start_rotate(self, x, y):
        self._mode = "rotate"
        self._rot_start = (x, y)
        self._rot_center = self.view.At()
        cx, cy, cz = self._rot_center
        self.view.Rotate(0.0, 0.0, 0.0, cx, cy, cz, True)
        self.setCursor(Qt.ClosedHandCursor)

    def _start_zoom(self, x, y):
        self._mode = "zoom"
        self._zoom_start = (x, y)
        self._zoom_scale = self.view.Camera().Scale()
        self.setCursor(Qt.SizeVerCursor)

    def mousePressEvent(self, e):  # noqa: N802
        self.setFocus()
        x, y = self._xy(e)
        b = e.button()
        if b == Qt.MiddleButton:
            self._mid = True
            self._mid_start = (x, y)
            self._mid_moved = False
            if e.buttons() & Qt.RightButton:
                self._start_rotate(x, y)
            else:
                self._start_pan(x, y)
        elif b in (Qt.LeftButton, Qt.RightButton):
            if self._mid and b == Qt.RightButton:
                self._combo_start = (x, y)
                self._combo_moved = False
                self._combo_t = time.monotonic()
                self._start_rotate(x, y)
            elif b == Qt.LeftButton and not self._mid:
                self._left_start = (x, y)

    def mouseMoveEvent(self, e):  # noqa: N802
        x, y = self._xy(e)
        if self._mid and self._mid_start and abs(x - self._mid_start[0]) + abs(y - self._mid_start[1]) > 3:
            self._mid_moved = True
        if self._mode == "pan":
            lx, ly = self._last
            if (x, y) != (lx, ly):
                self.view.Pan(x - lx, ly - y)
                self._last = (x, y)
        elif self._mode == "rotate":
            sx, sy = self._rot_start
            if self._combo_start and abs(x - self._combo_start[0]) + abs(y - self._combo_start[1]) > 3:
                self._combo_moved = True
            k = math.pi / max(300, self.height() * self.devicePixelRatioF())
            cx, cy, cz = self._rot_center
            # nesne fareyi izler: sağa sürükle → ön yüz sağa döner
            self.view.Rotate((x - sx) * k, -(y - sy) * k, 0.0, cx, cy, cz, False)
        elif self._mode == "zoom":
            dy = y - self._zoom_start[1]
            self.view.Camera().SetScale(self._zoom_scale * math.exp(dy * 0.006))
            self.view.Redraw()
        elif self.hover_pick and not (e.buttons() & Qt.LeftButton):
            self.context.MoveTo(x, y, self.view, True)
        if self._mode is None and self.hover_emit and not (e.buttons() & Qt.LeftButton):
            pos = e.position()
            self.hovered.emit(x, y, int(pos.x()), int(pos.y()))

    def keyPressEvent(self, e):  # noqa: N802
        if e.key() == Qt.Key_Escape:
            self.escPressed.emit()
            return
        super().keyPressEvent(e)

    def leaveEvent(self, e):  # noqa: N802
        super().leaveEvent(e)
        if self.hover_emit:
            self.hovered.emit(-1, -1, -1, -1)

    def mouseReleaseEvent(self, e):  # noqa: N802
        x, y = self._xy(e)
        b = e.button()
        if b == Qt.MiddleButton:
            if self._mode == "pan" and not self._mid_moved:
                self.view.SetCenter(x, y)          # CATIA: orta tık = merkeze al
            self._mid = False
            self._mode = None
            self._combo_start = None
            self.unsetCursor()
        elif b == Qt.RightButton and self._mid:
            quick = time.monotonic() - self._combo_t < 0.6
            if self._mode == "rotate" and not self._combo_moved and quick:
                self._start_zoom(x, y)             # orta basılıyken tık-bırak: zoom modu
            else:
                self._start_pan(x, y)
            self._combo_start = None
        elif b == Qt.LeftButton and self._left_start:
            sx, sy = self._left_start
            self._left_start = None
            if abs(x - sx) + abs(y - sy) <= 3:
                self.leftClicked.emit(x, y)





class Viewer(QWidget):
    """3B görüntü + üstünde işlem ağacı. OpenGL açılamazsa açıklama gösterir."""
    cornerClicked = Signal(int)
    holeClicked = Signal(int)
    faceClicked = Signal(int)   # dişli delik ekleme modunda tıklanan yüz
    edgeClicked = Signal(int)   # köşe seçme modunda tanınmamış kenar
    doneClicked = Signal()      # sağ üstteki onay (✓) düğmesi
    escPressed = Signal()       # 3B ekranda Esc (ölçü aracını kapat)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.occ = None
        if OCC_OK:
            try:
                self.occ = _OccWidget(self)
                self.occ.leftClicked.connect(self._on_left_click)
                self.occ.hovered.connect(self._on_hover)
                self.occ.escPressed.connect(self.escPressed)
                lay.addWidget(self.occ)
            except Exception as exc:  # noqa: BLE001
                self.occ = None
                self._fallback(lay, f"3B görüntü başlatılamadı: {exc}")
        else:
            self._fallback(lay, "3B görüntü kütüphanesi yüklenemedi")
        self.tree = TreeOverlay(self)
        self.tree.maskChanged.connect(self.repaint_3d)
        self.tree.raise_()
        self.btn_done = QToolButton(self)
        self.btn_done.setText("✓")
        self.btn_done.setToolTip("Seçimi Bitir")
        self.btn_done.setCursor(Qt.PointingHandCursor)
        self.btn_done.setFixedSize(48, 48)
        self.btn_done.setStyleSheet(
            "QToolButton { background:#1f9d55; color:white; font-size:26px; font-weight:bold; "
            "border:2px solid #ffffff; border-radius:24px; }"
            "QToolButton:hover { background:#17804a; }")
        self.btn_done.clicked.connect(self.doneClicked)
        self.btn_done.hide()
        self.analysis = None
        self.pick_corners = False
        self.add_hole_mode = False
        self._hl_hole = None
        self.show_labels = False      # diş etiketleri varsayılan kapalı
        self._part = None
        self._stock = None
        self._stage = None
        self._removed = None
        self._stock_on = True
        self.corner_objs: dict[int, object] = {}
        self.label_objs: dict[int, object] = {}
        # ölçü araçları
        self.measure_mode = None       # None, "item", "thick", "between"
        self._shape = None
        self._m_first = None
        self._m_pair = False
        self._m_objs: list = []
        self._m_line = None
        self.last_measure = None
        self.pop = MeasurePopup(self)
        self.pop.closed.connect(self.escPressed)
        self.lbl_hover = QLabel(self)
        self.lbl_hover.setStyleSheet("background:#1c2230; color:#ffd166; border:1px solid #ffd166; "
                                     "border-radius:4px; padding:2px 6px; font-weight:bold")
        self.lbl_hover.hide()
        from .drawing_panel import DropZone
        self.drop = DropZone(("step", "pdf"), "Başlamak İçin Dosya Sürükleyin", self)
        self.drop.raise_()

    def _fallback(self, lay, text):
        lab = QLabel(text + "\n\nHesaplama ve raporlar 3B görüntü olmadan da çalışır.")
        lab.setAlignment(Qt.AlignCenter)
        lab.setWordWrap(True)
        lay.addWidget(lab)

    def resizeEvent(self, e):  # noqa: N802
        super().resizeEvent(e)
        self.tree.setGeometry(0, 0, PANEL_W, self.height())
        self.tree.raise_()
        self.drop.setGeometry(self.rect())
        if self.drop.isVisible():
            self.drop.raise_()
        self._place_done()
        self.pop.place()

    def _place_done(self):
        self.btn_done.move(self.width() - self.btn_done.width() - 14, 14)
        self.btn_done.raise_()

    def apply_theme(self):
        """Tema değişince 3B arka planı ve ağacı yeniden çiz."""
        from . import theme
        if self.ok and self.occ._initialized:
            self.occ.view.SetBackgroundColor(_rgb(*theme.rgb("view_bg")))
            self.occ.view.Redraw()
        self.tree.update()

    def show_done(self, on: bool):
        self._place_done()
        self.btn_done.setVisible(on)

    @property
    def ok(self) -> bool:
        return self.occ is not None

    @property
    def ctx(self):
        return self.occ.context

    # ------------------------------------------------------------------ parça
    def show_shape(self, shape):
        """Analizden önce: STEP modelini yalnız gri katı olarak göster."""
        self.drop.hide()
        self.analysis = None
        self.pick_corners = False
        self.add_hole_mode = False
        self.tree.set_stages([], {})
        if not self.ok:
            return
        ctx = self.ctx
        ctx.RemoveAll(False)
        self.corner_objs.clear()
        self.label_objs.clear()
        self._stage = None
        self._removed = None
        self._hl_hole = None
        self._stock = None
        self._shape = shape
        self._m_objs.clear()
        self._m_line = None
        ais = AIS_Shape(shape)
        ais.SetColor(_rgb(*PART))
        try:
            dr = ais.Attributes()
            dr.SetFaceBoundaryDraw(True)
            dr.SetFaceBoundaryAspect(Prs3d_LineAspect(_rgb(60, 66, 80), Aspect_TypeOfLine.Aspect_TOL_SOLID, 1.0))
        except Exception:  # noqa: BLE001
            pass
        self._part = ais
        ctx.Display(ais, 1, AIS_Shape.SelectionMode_s(TopAbs_FACE), False)
        ctx.Deactivate(ais)
        if self.measure_mode:
            self._activation()
        self.occ._fit_pending = True
        if self.occ._initialized:
            self.occ.view.SetProj(1, -1, 1)
            self.occ.view.MustBeResized()
            self.occ.view.FitAll(0.1, True)
        ctx.UpdateCurrentViewer()
        self.occ.update()

    def show_part(self, analysis, show_stock: bool = True):
        self.analysis = analysis
        self._stock_on = show_stock
        if not self.ok:
            return
        ctx = self.ctx
        ctx.RemoveAll(False)
        self.corner_objs.clear()
        self.label_objs.clear()
        self._stage = None
        self._removed = None
        self._hl_hole = None
        G, R = analysis.geom, analysis.rec
        self._shape = G.shape
        self._m_objs.clear()
        self._m_line = None
        ais = AIS_ColoredShape(G.shape)
        ais.SetColor(_rgb(*PART))
        try:
            dr = ais.Attributes()
            dr.SetFaceBoundaryDraw(True)
            dr.SetFaceBoundaryAspect(Prs3d_LineAspect(_rgb(60, 66, 80), Aspect_TypeOfLine.Aspect_TOL_SOLID, 1.0))
        except Exception:  # noqa: BLE001
            pass
        for f in G.faces:
            if f.stype in ("freeform", "other"):
                ais.SetCustomColor(G.face_shape(f.index), _rgb(*FREE))
        self._part = ais
        self._color_holes()
        ctx.Display(ais, 1, AIS_Shape.SelectionMode_s(TopAbs_FACE), False)
        self._stock = AIS_Shape(stock_shape(R))
        self._stock.SetColor(_rgb(90, 140, 220))
        self._stock.SetTransparency(0.85)
        if show_stock:
            ctx.Display(self._stock, 1, -1, False)
            ctx.Deactivate(self._stock)
        for c in R.corners:
            o = AIS_Shape(G.edge_shape(c.edge))
            o.SetWidth(5.0)
            o.SetColor(_rgb(*(CORNER_SHARP if c.keep_sharp else CORNER)))
            ctx.Display(o, 0, 0, False)
            ctx.SetZLayer(o, Graphic3d_ZLayerId_Topmost)
            self.corner_objs[c.id] = o
        self._labels()
        self._activation()
        self.occ._fit_pending = True
        if self.occ._initialized:
            self.occ.view.SetProj(1, -1, 1)
            self.occ.view.MustBeResized()
            self.occ.view.FitAll(0.1, True)
        ctx.UpdateCurrentViewer()
        self.occ.update()

    def _color_holes(self):
        G, R = self.analysis.geom, self.analysis.rec
        for h in R.holes:
            col = HOLE_SEL if h.id == self._hl_hole else THREAD if h.thread else HOLE
            for fi in h.faces:
                self._part.SetCustomColor(G.face_shape(fi), _rgb(*col))

    @staticmethod
    def entry_point(h):
        if any(np.dot(a, h.axis) > 0.999 for a in h.access):
            return h.origin + h.axis * h.depth, h.axis
        return h.origin, -h.axis

    def _labels(self):
        ctx = self.ctx
        for o in self.label_objs.values():
            ctx.Remove(o, False)
        self.label_objs.clear()
        if not self.show_labels or self._stage is not None:
            return
        for h in self.analysis.rec.holes:
            if not h.thread:
                continue
            p, d = self.entry_point(h)
            q = p + d * max(1.0, 0.3 * h.diameter)
            lab = AIS_TextLabel()
            txt = f"{h.thread} x {h.pitch:g} - {h.thread_len:g}".replace(".", ",")
            lab.SetText(TCollection_ExtendedString(txt, True))
            lab.SetPosition(gp_Pnt(*map(float, q)))
            lab.SetColor(_rgb(*THREAD))
            lab.SetHeight(15)
            lab.SetFont("Arial")
            ctx.Display(lab, False)
            ctx.SetZLayer(lab, Graphic3d_ZLayerId_Topmost)
            ctx.Deactivate(lab)
            self.label_objs[h.id] = lab

    def refresh_holes(self):
        """Diş bilgisi değişince renkleri ve etiketleri yenile."""
        if not self.ok or self.analysis is None or self._part is None:
            return
        self._color_holes()
        self.ctx.Redisplay(self._part, False)
        self._labels()
        self.ctx.UpdateCurrentViewer()

    def set_labels(self, on: bool):
        self.show_labels = on
        if self.ok and self.analysis is not None:
            self._labels()
            self.ctx.UpdateCurrentViewer()

    # ------------------------------------------------------------------ seçim
    def _activation(self):
        ctx = self.ctx
        if self.measure_mode:
            for o in self.corner_objs.values():
                ctx.Deactivate(o)
            if self._part is not None:
                ctx.Activate(self._part, AIS_Shape.SelectionMode_s(TopAbs_FACE), False)
                em = AIS_Shape.SelectionMode_s(TopAbs_EDGE)
                if self.measure_mode in ("item", "between"):
                    ctx.Activate(self._part, em, False)
                else:
                    ctx.Deactivate(self._part, em)
            self.occ.hover_pick = True
            self.occ.hover_emit = self.measure_mode == "thick"
            return
        self.occ.hover_emit = False
        for o in self.corner_objs.values():
            if self.pick_corners and self._stage is None:
                ctx.Activate(o, 0, False)
            else:
                ctx.Deactivate(o)
        if self._part is not None:
            fm = AIS_Shape.SelectionMode_s(TopAbs_FACE)
            em = AIS_Shape.SelectionMode_s(TopAbs_EDGE)
            if not self.pick_corners and self._stage is None:
                ctx.Activate(self._part, fm, False)
            else:
                ctx.Deactivate(self._part, fm)
            if self.pick_corners and self._stage is None:
                ctx.Activate(self._part, em, False)
            else:
                ctx.Deactivate(self._part, em)
        self.occ.hover_pick = self.pick_corners

    def set_pick_mode(self, on: bool):
        self.pick_corners = on
        if self.ok and self.analysis is not None:
            self._activation()
            self.ctx.ClearDetected(True)

    # ------------------------------------------------------------------ ölçü
    def set_measure_mode(self, mode):
        """mode: None, "item" (Öğe Ölç), "thick" (Et Kalınlığı Ölç), "between" (Mesafe Ölç)."""
        self.measure_mode = mode
        self._m_first = None
        self._m_pair = False
        self.pop.hide()
        self.lbl_hover.hide()
        if not self.ok:
            return
        self._clear_marks()
        if self._part is None:
            return
        if self.analysis is not None or mode:
            self._activation()
        else:
            self.occ.hover_pick = False
            self.occ.hover_emit = False
            self.ctx.Deactivate(self._part)
        if mode == "between":
            self.pop.show_text("Mesafe Ölç", "Birinci yüzü ya da kenarı seçin.")
        self.ctx.ClearDetected(True)

    def _clear_marks(self):
        ctx = self.ctx
        for o in self._m_objs:
            ctx.Remove(o, False)
        self._m_objs.clear()
        if self._m_line is not None:
            ctx.Remove(self._m_line, False)
            self._m_line = None
        ctx.ClearSelected(False)
        ctx.UpdateCurrentViewer()

    def _line(self, pts, color=(255, 140, 0), keep=True):
        if len(pts) < 2:
            return None
        a, b = gp_Pnt(*pts[0]), gp_Pnt(*pts[1])
        if a.Distance(b) < 1e-6:
            return None
        o = AIS_Shape(BRepBuilderAPI_MakeEdge(a, b).Edge())
        o.SetWidth(3.0)
        o.SetColor(_rgb(*color))
        self.ctx.Display(o, 0, -1, False)
        self.ctx.Deactivate(o)
        self.ctx.SetZLayer(o, Graphic3d_ZLayerId_Topmost)
        if keep:
            self._m_objs.append(o)
        return o

    def _mark(self, shape, color=(0, 170, 255)):
        """Seçilen yüz/kenarı belirgin renkli kalın çizgiyle işaretle."""
        o = AIS_Shape(shape)
        o.SetWidth(3.5)
        o.SetColor(_rgb(*color))
        self.ctx.Display(o, 0, -1, False)
        self.ctx.Deactivate(o)
        self.ctx.SetZLayer(o, Graphic3d_ZLayerId_Topmost)
        self._m_objs.append(o)

    def _measure_click(self, x, y):
        from .. import measure as M
        ctx = self.ctx
        ctx.MoveTo(x, y, self.occ.view, False)
        if not (ctx.HasDetected() and ctx.HasDetectedShape()):
            return
        shp = ctx.DetectedShape()
        if self.measure_mode == "item":
            self._clear_marks()
            self._mark(shp)
            m = M.measure_item(shp)
            self.last_measure = m
            if m is not None:
                self.pop.show_measure(m)
        elif self.measure_mode == "between":
            if self._m_first is None or self._m_pair:
                self._clear_marks()
                self._m_pair = False
                self._m_first = shp
                self._mark(shp)
                self.pop.show_text("Mesafe Ölç", "İkinci yüzü ya da kenarı seçin.")
            else:
                self._mark(shp, (0, 200, 120))
                m = M.min_distance(self._m_first, shp)
                self.last_measure = m
                self._m_pair = True
                if m is not None:
                    self._line(m.points)
                    self.pop.show_measure(m, "Yeni ölçü için başka bir yüze tıklayın. Esc: Kapat")
        ctx.UpdateCurrentViewer()

    def _on_hover(self, x, y, lx, ly):
        if self.measure_mode != "thick" or self._shape is None:
            return
        from OCP.TopoDS import TopoDS
        from .. import measure as M
        ctx = self.ctx
        if self._m_line is not None:
            ctx.Remove(self._m_line, False)
            self._m_line = None
        m = None
        if x >= 0 and ctx.HasDetected() and ctx.HasDetectedShape():
            shp = ctx.DetectedShape()
            sel = ctx.MainSelector()
            if shp.ShapeType() == TopAbs_FACE and sel.NbPicked() > 0:
                try:
                    m = M.thickness_at(self._shape, TopoDS.Face_s(shp), sel.PickedPoint(1))
                except Exception:  # noqa: BLE001
                    m = None
        self.last_measure = m
        if m is None:
            self.lbl_hover.hide()
        else:
            self._m_line = self._line(m.points, (255, 209, 102), keep=False)
            self.lbl_hover.setText(m.rows[0][1])
            self.lbl_hover.adjustSize()
            self.lbl_hover.move(min(lx + 18, self.width() - self.lbl_hover.width() - 4), max(4, ly - 28))
            self.lbl_hover.show()
            self.lbl_hover.raise_()
        ctx.UpdateCurrentViewer()

    def _on_left_click(self, x, y):
        if self.measure_mode:
            self._measure_click(x, y)
            return
        if self.analysis is None:
            return
        ctx = self.ctx
        ctx.MoveTo(x, y, self.occ.view, False)
        if not ctx.HasDetected():
            return
        if self.pick_corners:
            obj = ctx.DetectedInteractive()
            for cid, o in self.corner_objs.items():
                if o is obj or (hasattr(o, "IsEqual") and o.IsEqual(obj)):
                    self.cornerClicked.emit(cid)
                    break
            else:
                if ctx.HasDetectedShape():
                    shp = ctx.DetectedShape()
                    G = self.analysis.geom
                    ei = next((e.index for e in G.edges if G.edge_shape(e.index).IsSame(shp)), None)
                    ctx.ClearDetected(True)
                    if ei is not None:
                        self.edgeClicked.emit(ei)
        else:
            if ctx.HasDetectedShape():
                shp = ctx.DetectedShape()
                G = self.analysis.geom
                if self.add_hole_mode:
                    fi = next((f.index for f in G.faces if G.face_shape(f.index).IsSame(shp)), None)
                    ctx.ClearDetected(True)
                    if fi is not None:
                        self.faceClicked.emit(fi)
                    return
                for h in self.analysis.rec.holes:
                    if any(G.face_shape(fi).IsSame(shp) for fi in h.faces):
                        self.holeClicked.emit(h.id)
                        break
            ctx.ClearDetected(True)

    def add_corner(self, c):
        """Kullanıcının eklediği köşeyi göster."""
        if not self.ok or self.analysis is None:
            return
        o = AIS_Shape(self.analysis.geom.edge_shape(c.edge))
        o.SetWidth(5.0)
        o.SetColor(_rgb(*(CORNER_SHARP if c.keep_sharp else CORNER)))
        self.ctx.Display(o, 0, 0, False)
        self.ctx.SetZLayer(o, Graphic3d_ZLayerId_Topmost)
        self.corner_objs[c.id] = o
        self._activation()
        self.ctx.UpdateCurrentViewer()

    def remove_corner(self, cid: int):
        o = self.corner_objs.pop(cid, None)
        if o is not None and self.ok:
            self.ctx.Remove(o, True)

    def update_corner(self, c):
        if not self.ok:
            return
        o = self.corner_objs.get(c.id)
        if o is not None:
            o.SetColor(_rgb(*(CORNER_SHARP if c.keep_sharp else CORNER)))
            self.ctx.Redisplay(o, True)

    def highlight_corner(self, c):
        if not self.ok:
            return
        o = self.corner_objs.get(c.id)
        if o is not None:
            self.ctx.ClearSelected(False)
            self.ctx.AddOrRemoveSelected(o, True)

    # ------------------------------------------------------------------ aşamalar
    def show_stage(self, shape, kind: str, removed=None):
        """İşlem ağacında seçilen hali göster (son: parçanın kendisi). removed: o işlemin kaldırdığı talaş
        (turuncu, yarı saydam)."""
        if not self.ok or self.analysis is None:
            return
        ctx = self.ctx
        if self._stage is not None:
            ctx.Remove(self._stage, False)
            self._stage = None
        if getattr(self, "_removed", None) is not None:
            ctx.Remove(self._removed, False)
            self._removed = None
        if kind == "son" or shape is None:
            ctx.Display(self._part, 1, AIS_Shape.SelectionMode_s(TopAbs_FACE), False)
            for o in self.corner_objs.values():
                ctx.Display(o, 0, 0, False)
            if self._stock_on:
                ctx.Display(self._stock, 1, -1, False)
                ctx.Deactivate(self._stock)
        else:
            ctx.Erase(self._part, False)
            ctx.Erase(self._stock, False)
            for o in self.corner_objs.values():
                ctx.Erase(o, False)
            st = AIS_Shape(shape)
            st.SetColor(_rgb(*STAGE) if kind == "ara" else _rgb(150, 175, 215))
            try:
                dr = st.Attributes()
                dr.SetFaceBoundaryDraw(True)
                dr.SetFaceBoundaryAspect(Prs3d_LineAspect(_rgb(60, 66, 80), Aspect_TypeOfLine.Aspect_TOL_SOLID,
                                                          1.0))
            except Exception:  # noqa: BLE001
                pass
            ctx.Display(st, 1, -1, False)
            ctx.Deactivate(st)
            self._stage = st
            if removed is not None:
                rm = AIS_Shape(removed)
                rm.SetColor(_rgb(255, 140, 26))
                rm.SetTransparency(0.45)
                ctx.Display(rm, 1, -1, False)
                ctx.Deactivate(rm)
                self._removed = rm
        self._labels()
        self._activation()
        ctx.UpdateCurrentViewer()

    def toggle_stock(self, on: bool):
        self._stock_on = on
        if not self.ok or self._stock is None or self._stage is not None:
            return
        if on:
            self.ctx.Display(self._stock, 1, -1, True)
            self.ctx.Deactivate(self._stock)
        else:
            self.ctx.Erase(self._stock, True)

    def repaint_3d(self):
        if self.ok and self.occ._initialized:
            self.occ.view.Redraw()
            self.occ.update()

    def highlight_hole(self, hid):
        """Delik yüzlerini seçili renge boya (None: vurguyu kaldır)."""
        if hid == self._hl_hole:
            return
        self._hl_hole = hid
        if self.ok and self.analysis is not None and self._part is not None:
            self.refresh_holes()

    VIEWS = {"Ön": "V3d_Yneg", "Arka": "V3d_Ypos", "Sol": "V3d_Xneg", "Sağ": "V3d_Xpos",
             "Üst": "V3d_Zpos", "Alt": "V3d_Zneg", "İzometrik": "V3d_XposYnegZpos"}

    def set_view(self, name: str):
        if not (self.ok and self.occ._initialized):
            return
        from OCP import V3d
        orient = getattr(V3d.V3d_TypeOfOrientation, self.VIEWS[name])
        self.occ.view.SetProj(orient, False)
        self.occ.view.FitAll(0.1, True)

    def fit(self):
        if self.ok and self.occ._initialized:
            self.occ.view.FitAll(0.1, True)

    def snapshot_plain(self, path: str, size=(1400, 1000)) -> bool:
        """Rapor için: yalnız bitmiş parça, izometrik, renklendirmesiz (gri), beyaz zemin."""
        if not (self.ok and self.occ._initialized and self._shape is not None):
            return False
        from OCP.Graphic3d import Graphic3d_Camera
        from OCP.Image import Image_AlienPixMap
        from OCP.TCollection import TCollection_AsciiString
        from . import theme
        view, ctx = self.occ.view, self.ctx
        cam = Graphic3d_Camera()
        cam.Copy(view.Camera())
        ok = False
        try:
            ctx.RemoveAll(False)
            ais = AIS_Shape(self._shape)
            ais.SetColor(_rgb(*PART))
            dr = ais.Attributes()
            dr.SetFaceBoundaryDraw(True)
            dr.SetFaceBoundaryAspect(Prs3d_LineAspect(_rgb(40, 46, 58), Aspect_TypeOfLine.Aspect_TOL_SOLID, 1.2))
            ctx.Display(ais, 1, -1, False)
            view.TriedronErase()
            view.SetBackgroundColor(_rgb(255, 255, 255))
            view.SetProj(1, -1, 1)
            view.FitAll(0.06, False)
            img = Image_AlienPixMap()
            if view.ToPixMap(img, size[0], size[1]):
                ok = bool(img.Save(TCollection_AsciiString(path)))
            if not ok:
                view.Redraw()
                ok = bool(view.Dump(path))
        except Exception:  # noqa: BLE001
            ok = False
        finally:
            view.SetBackgroundColor(_rgb(*theme.rgb("view_bg")))
            view.TriedronDisplay(Aspect_TypeOfTriedronPosition.Aspect_TOTP_RIGHT_LOWER, Quantity_Color(), 0.08)
            if self.analysis is not None:
                self.show_part(self.analysis, self._stock_on)
            else:
                self.show_shape(self._shape)
            view.Camera().Copy(cam)
            view.Redraw()
        return ok

    def dump(self, path: str) -> bool:
        try:
            return bool(self.ok and self.occ._initialized and self.occ.view.Dump(path))
        except Exception:  # noqa: BLE001
            return False


class MeasurePopup(QFrame):
    """Ölçü sonucunu gösteren küçük pencere (3B ekranın sol üstünde). Esc ya da × kapatır."""
    closed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("measurePop")
        self.setStyleSheet("#measurePop { background: palette(base); border:1px solid palette(mid); "
                           "border-radius:6px; } QLabel { background: transparent; }")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 6, 6, 8)
        v.setSpacing(4)
        top = QHBoxLayout()
        self.title = QLabel("")
        self.title.setStyleSheet("font-weight:bold")
        top.addWidget(self.title, 1)
        x = QToolButton()
        x.setText("×")
        x.setToolTip("Kapat (Esc)")
        x.setAutoRaise(True)
        x.clicked.connect(self.closed)
        top.addWidget(x)
        v.addLayout(top)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(2)
        v.addLayout(self.grid)
        self.note = QLabel("")
        self.note.setStyleSheet("color: palette(mid); font-size:11px")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        self.hide()

    def _clear(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            wdg = it.widget()
            if wdg is not None:
                wdg.hide()
                wdg.setParent(None)
                wdg.deleteLater()

    def show_measure(self, m, note: str = "Esc: Kapat"):
        self.hide()
        self._clear()
        self.title.setText(m.title)
        for i, (k, val) in enumerate(m.rows):
            a, b = QLabel(k), QLabel(val)
            b.setStyleSheet("font-weight:bold")
            b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.grid.addWidget(a, i, 0)
            self.grid.addWidget(b, i, 1, Qt.AlignRight)
        self.note.setText(note)
        self._show()

    def show_text(self, title: str, text: str):
        self.hide()
        self._clear()
        self.title.setText(title)
        self.note.setText(text + " Esc: Kapat")
        self._show()

    def rows(self) -> list[tuple[str, str]]:
        out = []
        for i in range(self.grid.rowCount()):
            a, b = self.grid.itemAtPosition(i, 0), self.grid.itemAtPosition(i, 1)
            if a and b:
                out.append((a.widget().text(), b.widget().text()))
        return out

    def _show(self):
        self.setMinimumWidth(220)
        self.layout().invalidate()
        self.layout().activate()
        self.resize(self.layout().sizeHint().expandedTo(self.minimumSize()))
        self.place()
        self.show()
        self.raise_()

    def place(self):
        p = self.parentWidget()
        if p is not None:
            tree = getattr(p, "tree", None)
            x = PANEL_W + 16 if tree is not None and getattr(tree, "stages", None) else 14
            self.move(x, 14)
