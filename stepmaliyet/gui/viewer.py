"""OpenCascade 3B görüntüleyici (PySide6).

Sol tuş: döndür · sağ/orta tuş: kaydır · tekerlek: yakınlaştır
Köşe seçim modunda sol tık bir keskin köşeyi "keskin kalsın" olarak işaretler.
"""
from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

try:
    from OCP.AIS import AIS_ColoredShape, AIS_InteractiveContext, AIS_Shape, AIS_DisplayMode
    from OCP.Aspect import Aspect_DisplayConnection, Aspect_TypeOfTriedronPosition
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.OpenGl import OpenGl_GraphicDriver
    from OCP.Prs3d import Prs3d_LineAspect
    from OCP.Aspect import Aspect_TypeOfLine
    from OCP.Quantity import Quantity_Color, Quantity_TypeOfColor
    from OCP.V3d import V3d_Viewer
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    OCC_OK = True
except Exception:  # noqa: BLE001
    OCC_OK = False


def _rgb(r, g, b):
    return Quantity_Color(r / 255, g / 255, b / 255, Quantity_TypeOfColor.Quantity_TOC_sRGB)


PART = (176, 184, 196)
HOLE = (232, 190, 90)
FREE = (150, 120, 200)
CORNER = (220, 50, 50)        # radyus kabul edilen köşe
CORNER_SHARP = (20, 150, 90)  # keskin kalacak köşe
HOVER = (255, 140, 0)


class _OccWidget(QWidget):
    cornerClicked = Signal(int)

    def __init__(self, parent=None):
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
        self._last = None
        self._button = None
        self._moved = False
        self.corner_objs: dict[int, object] = {}
        self.pick_corners = False
        self._fit_pending = False

    # --- Qt / OCC bağlantısı ------------------------------------------------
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
        self.view.SetBackgroundColor(_rgb(245, 246, 248))
        self.view.TriedronDisplay(Aspect_TypeOfTriedronPosition.Aspect_TOTP_RIGHT_LOWER,
                                  Quantity_Color(), 0.08)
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
        if getattr(self, "_size", None) != self.size():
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

    # --- fare ------------------------------------------------------------------
    def _xy(self, e):
        r = self.devicePixelRatioF()
        p = e.position()
        return int(p.x() * r), int(p.y() * r)

    def wheelEvent(self, e):  # noqa: N802
        x, y = self._xy(e)
        d = e.angleDelta().y()
        step = 30 if d > 0 else -30
        self.view.StartZoomAtPoint(x, y)
        self.view.ZoomAtPoint(x, y, x + step, y + step)

    def mousePressEvent(self, e):  # noqa: N802
        self.setFocus()
        self._last = self._xy(e)
        self._button = e.button()
        self._moved = False
        if e.button() == Qt.LeftButton:
            self.view.StartRotation(*self._last)

    def mouseMoveEvent(self, e):  # noqa: N802
        x, y = self._xy(e)
        if self._button == Qt.LeftButton:
            if self._last and (abs(x - self._last[0]) + abs(y - self._last[1])) > 3:
                self._moved = True
            if self._moved:
                self.view.Rotation(x, y)
        elif self._button in (Qt.RightButton, Qt.MiddleButton):
            lx, ly = self._last
            self.view.Pan(x - lx, ly - y)
            self._last = (x, y)
            self._moved = True
        elif self.pick_corners:
            self.context.MoveTo(x, y, self.view, True)

    def mouseReleaseEvent(self, e):  # noqa: N802
        if e.button() == Qt.LeftButton and not self._moved and self.pick_corners:
            x, y = self._xy(e)
            self.context.MoveTo(x, y, self.view, True)
            if self.context.HasDetected():
                obj = self.context.DetectedInteractive()
                for cid, o in self.corner_objs.items():
                    if o is obj or (hasattr(o, "IsEqual") and o.IsEqual(obj)):
                        self.cornerClicked.emit(cid)
                        break
        self._button = None


class Viewer(QWidget):
    """3B görüntü; OpenGL açılamazsa açıklama gösterir."""
    cornerClicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.occ = None
        if OCC_OK:
            try:
                self.occ = _OccWidget(self)
                self.occ.cornerClicked.connect(self.cornerClicked)
                lay.addWidget(self.occ)
            except Exception as exc:  # noqa: BLE001
                self.occ = None
                self._fallback(lay, f"3B görüntü başlatılamadı: {exc}")
        else:
            self._fallback(lay, "3B görüntü kütüphanesi yüklenemedi")
        self._part = None
        self._stock = None
        self._corners = []

    def _fallback(self, lay, text):
        lab = QLabel(text + "\n\nHesaplama ve raporlar 3B görüntü olmadan da çalışır.")
        lab.setAlignment(Qt.AlignCenter)
        lab.setWordWrap(True)
        lay.addWidget(lab)

    @property
    def ok(self) -> bool:
        return self.occ is not None

    def set_pick_mode(self, on: bool):
        if not self.ok:
            return
        self.occ.pick_corners = on
        ctx = self.occ.context
        for o in self.occ.corner_objs.values():
            if on:
                ctx.Activate(o, 0, False)
            else:
                ctx.Deactivate(o)
        if not on:
            ctx.ClearDetected(True) if hasattr(ctx, "ClearDetected") else None

    def show_part(self, analysis, show_stock: bool = True):
        if not self.ok:
            return
        ctx = self.occ.context
        ctx.RemoveAll(False)
        self.occ.corner_objs.clear()
        G, R = analysis.geom, analysis.rec
        ais = AIS_ColoredShape(G.shape)
        ais.SetColor(_rgb(*PART))
        try:
            dr = ais.Attributes()
            dr.SetFaceBoundaryDraw(True)
            dr.SetFaceBoundaryAspect(Prs3d_LineAspect(_rgb(60, 66, 80), Aspect_TypeOfLine.Aspect_TOL_SOLID, 1.0))
        except Exception:  # noqa: BLE001
            pass
        for h in R.holes:
            for fi in h.faces:
                ais.SetCustomColor(G.face_shape(fi), _rgb(*HOLE))
        for f in G.faces:
            if f.stype in ("freeform", "other"):
                ais.SetCustomColor(G.face_shape(f.index), _rgb(*FREE))
        ctx.Display(ais, AIS_DisplayMode.AIS_Shaded.value if hasattr(AIS_DisplayMode.AIS_Shaded, "value") else 1,
                    -1, False)
        ctx.Deactivate(ais)
        self._part = ais
        self._stock = None
        if show_stock:
            self._show_stock(R)
        for c in R.corners:
            self._add_corner(G, c)
        self.set_pick_mode(self.occ.pick_corners)
        self.occ.view.SetProj(1, -1, 1) if hasattr(self.occ.view, "SetProj") else None
        self.occ._fit_pending = True
        if self.occ._initialized:
            self.occ.view.MustBeResized()
            self.occ.view.FitAll(0.1, True)
        ctx.UpdateCurrentViewer()
        self.occ.update()

    def _show_stock(self, R):
        ctx = self.occ.context
        center = R.stock_center
        if R.stock.kind == "cubuk":
            dia, length = R.stock.dims
            ax = R.axis
            base = center - ax * length / 2
            shape = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, base)), gp_Dir(*map(float, ax))),
                                             dia / 2, length).Shape()
        else:
            sx, sy, sz = R.stock.dims
            F = R.frame
            corner = center - F[0] * sx / 2 - F[1] * sy / 2 - F[2] * sz / 2
            ax2 = gp_Ax2(gp_Pnt(*map(float, corner)), gp_Dir(*map(float, F[2])), gp_Dir(*map(float, F[0])))
            shape = BRepPrimAPI_MakeBox(ax2, sx, sy, sz).Shape()
        st = AIS_Shape(shape)
        st.SetColor(_rgb(90, 140, 220))
        st.SetTransparency(0.85)
        ctx.Display(st, 1, -1, False)
        ctx.Deactivate(st)
        self._stock = st

    def toggle_stock(self, on: bool):
        if not self.ok or self._stock is None:
            return
        ctx = self.occ.context
        if on:
            ctx.Display(self._stock, 1, -1, True)
            ctx.Deactivate(self._stock)
        else:
            ctx.Erase(self._stock, True)

    def _add_corner(self, G, c):
        o = AIS_Shape(G.edge_shape(c.edge))
        o.SetWidth(5.0)
        o.SetColor(_rgb(*(CORNER_SHARP if c.keep_sharp else CORNER)))
        self.occ.context.Display(o, 0, 0, False)
        try:
            from OCP.Graphic3d import Graphic3d_ZLayerId_Topmost
            self.occ.context.SetZLayer(o, Graphic3d_ZLayerId_Topmost)
        except Exception:  # noqa: BLE001
            pass
        self.occ.corner_objs[c.id] = o

    def update_corner(self, c):
        if not self.ok:
            return
        o = self.occ.corner_objs.get(c.id)
        if o is None:
            return
        o.SetColor(_rgb(*(CORNER_SHARP if c.keep_sharp else CORNER)))
        self.occ.context.Redisplay(o, True)

    def highlight_corner(self, c):
        if not self.ok:
            return
        o = self.occ.corner_objs.get(c.id)
        if o is not None:
            ctx = self.occ.context
            ctx.ClearSelected(False)
            ctx.AddOrRemoveSelected(o, True)

    def fit(self):
        if self.ok and self.occ._initialized:
            self.occ.view.FitAll(0.1, True)
