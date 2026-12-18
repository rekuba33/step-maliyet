"""Açılış ekranı: büyük saydam logo ve aşağıdan yukarı yükselen füze animasyonu."""
from __future__ import annotations

import math
import random
import time
from importlib import resources

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget

from ..i18n import t as _t


def _dt(p, *args):
    if args and isinstance(args[-1], str):
        args = args[:-1] + (_t(args[-1]),)
    p.drawText(*args)

W, H = 640, 600
LOGO = 400
RISE_S = 2.0          # füzenin alttan üste çıkış süresi (sn)
SCALE = 1.4           # füze boyutu (çizim yedeği)
ROCKET_H = 140        # füze görseli yüksekliği (px)
PLUME_H = 100          # alev görseli yüksekliği (px)


def _pix(name: str) -> QPixmap:
    pm = QPixmap()
    try:
        pm.loadFromData(resources.files("stepmaliyet.data.icons").joinpath(name).read_bytes())
    except Exception:  # noqa: BLE001
        pass
    return pm


class Splash(QWidget):
    def __init__(self, version: str = ""):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFixedSize(W, H)
        self.version = version
        self.status = "Yükleniyor"
        self.logo = QPixmap()
        try:
            self.logo.loadFromData(resources.files("stepmaliyet.data.icons").joinpath("app.png").read_bytes())
        except Exception:  # noqa: BLE001
            pass
        self.img_rocket = _pix("rocket.png")
        self.img_plume = _pix("plume.png")
        self.img_smoke = _pix("smoke.png")
        self.t0 = time.monotonic()
        self.smoke: list[list[float]] = []      # [x, y, r, yaş, ömür]
        self._rng = random.Random(7)
        self._last = self.t0
        scr = QApplication.primaryScreen()
        if scr is not None:
            g = scr.availableGeometry()
            self.move(g.center().x() - W // 2, g.center().y() - H // 2)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # ------------------------------------------------------------------ durum
    def set_status(self, text: str):
        self.status = text
        self.update()

    def elapsed(self) -> float:
        return time.monotonic() - self.t0

    def rocket_pos(self, t: float | None = None) -> QPointF:
        """Füzenin burnu: alttan (ekran dışı) üste (ekran dışı) hızlanarak çıkar; yükleme sürerse yeniden fırlar."""
        t = self.elapsed() if t is None else t
        k = (t % (RISE_S + 0.35)) / RISE_S
        k = min(1.0, k)
        ease = k * k * (1.6 - 0.6 * k)            # yavaş kalkış, hızlanma
        y = (H + 90) - ease * (H + 260)
        x = W - 70 + 6 * math.sin(t * 3.0) * (1 - k)
        return QPointF(x, y)

    def _tick(self):
        now = time.monotonic()
        dt = min(0.05, now - self._last)
        self._last = now
        p = self.rocket_pos()
        nozzle = QPointF(p.x(), p.y() + (ROCKET_H + PLUME_H * 0.6 if not self.img_rocket.isNull() else 92 * SCALE))
        if -40 < nozzle.y() < H + 60:
            if self._rng.random() < 0.55:
                self.smoke.append([nozzle.x() + self._rng.uniform(-8, 8), nozzle.y() + self._rng.uniform(0, 14),
                                   self._rng.uniform(9, 14), 0.0, self._rng.uniform(0.8, 1.4)])
        for s in self.smoke:
            s[3] += dt
            s[1] += 40 * dt
            s[0] += self._rng.uniform(-40, 40) * dt
            s[2] += 30 * dt
        self.smoke = [s for s in self.smoke if s[3] < s[4]][-240:]
        self.update()

    # ------------------------------------------------------------------ çizim
    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        # duman
        for x, y, r, age, life in self.smoke:
            a = max(0.0, 1 - age / life)
            if not self.img_smoke.isNull():
                p.setOpacity(0.85 * a)
                rr = r * 1.6
                p.drawPixmap(QRectF(x - rr, y - rr * 0.85, 2 * rr, 1.7 * rr), self.img_smoke,
                             QRectF(self.img_smoke.rect()))
                p.setOpacity(1.0)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(200, 205, 212, int(150 * a)))
                p.drawEllipse(QPointF(x, y), r, r)
        # logo
        if not self.logo.isNull():
            p.drawPixmap(QRectF((W - LOGO) / 2 - 30, 40, LOGO, LOGO), self.logo, QRectF(self.logo.rect()))
        self._rocket(p, self.rocket_pos())
        # yazı
        pill = QRectF(W / 2 - 180 - 30, H - 124, 360, 90)
        path = QPainterPath()
        path.addRoundedRect(pill, 14, 14)
        p.fillPath(path, QColor(28, 34, 46, 225))
        f = QFont(self.font())
        f.setPointSize(16)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        _dt(p, pill.adjusted(0, 4, 0, -56), Qt.AlignCenter, f"RS MAP {self.version}".strip())
        f.setPointSize(12)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(200, 210, 225))
        _dt(p, pill.adjusted(0, 34, 0, -28), Qt.AlignCenter, "RS Maliyet Analiz Programı")
        f.setPointSize(10)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(255, 196, 64))
        dots = "." * (1 + int(self.elapsed() * 3) % 3)
        _dt(p, pill.adjusted(0, 62, 0, -4), Qt.AlignCenter, f"{self.status}{dots}")
        p.end()

    def _rocket(self, p: QPainter, tip: QPointF):
        if self.img_rocket.isNull():
            p.save()
            p.translate(tip)
            p.scale(SCALE, SCALE)
            self._rocket_shape(p, QPointF(0, 0))
            p.restore()
            return
        h = ROCKET_H
        w = h * self.img_rocket.width() / self.img_rocket.height()
        x, y = tip.x(), tip.y()
        if not self.img_plume.isNull():
            flick = 0.8 + 0.15 * math.sin(self.elapsed() * 38) + 0.08 * self._rng.random()
            ph = PLUME_H * flick
            pw = ph * self.img_plume.width() / self.img_plume.height() * (0.9 + 0.1 * flick)
            p.drawPixmap(QRectF(x - pw / 2, y + h - 10, pw, ph), self.img_plume, QRectF(self.img_plume.rect()))
        p.drawPixmap(QRectF(x - w / 2, y, w, h), self.img_rocket, QRectF(self.img_rocket.rect()))

    def _rocket_shape(self, p: QPainter, tip: QPointF):
        x, y = tip.x(), tip.y()
        bw, bh = 30, 78                     # gövde
        flick = 0.75 + 0.25 * math.sin(self.elapsed() * 40) + 0.1 * self._rng.random()
        # alev
        fl = QPainterPath()
        fy = y + bh + 10
        fl.moveTo(x - 11, fy)
        fl.quadTo(x - 8, fy + 34 * flick, x, fy + 58 * flick)
        fl.quadTo(x + 8, fy + 34 * flick, x + 11, fy)
        fl.closeSubpath()
        g = QLinearGradient(x, fy, x, fy + 58)
        g.setColorAt(0, QColor(255, 250, 200))
        g.setColorAt(0.35, QColor(255, 190, 40))
        g.setColorAt(1, QColor(240, 80, 20, 0))
        p.setPen(Qt.NoPen)
        p.fillPath(fl, g)
        glow = QRadialGradient(QPointF(x, fy + 8), 30)
        glow.setColorAt(0, QColor(255, 200, 80, 120))
        glow.setColorAt(1, QColor(255, 140, 0, 0))
        p.setBrush(glow)
        p.drawEllipse(QPointF(x, fy + 8), 30, 30)
        outline = QPen(QColor(28, 34, 46), 2.4)
        # kanatlar
        for sgn in (-1, 1):
            fin = QPainterPath()
            fin.moveTo(x + sgn * bw / 2, y + bh - 26)
            fin.lineTo(x + sgn * (bw / 2 + 16), y + bh + 6)
            fin.lineTo(x + sgn * bw / 2, y + bh + 2)
            fin.closeSubpath()
            p.fillPath(fin, QColor(242, 164, 0))
            p.setPen(outline)
            p.drawPath(fin)
        # nozul
        p.setPen(outline)
        p.setBrush(QColor(110, 118, 130))
        p.drawRect(QRectF(x - 9, y + bh, 18, 10))
        # gövde ve burun
        body = QPainterPath()
        body.moveTo(x, y)
        body.cubicTo(x + bw * 0.62, y + 16, x + bw / 2, y + 30, x + bw / 2, y + 34)
        body.lineTo(x + bw / 2, y + bh)
        body.lineTo(x - bw / 2, y + bh)
        body.lineTo(x - bw / 2, y + 34)
        body.cubicTo(x - bw / 2, y + 30, x - bw * 0.62, y + 16, x, y)
        gb = QLinearGradient(x - bw / 2, 0, x + bw / 2, 0)
        gb.setColorAt(0, QColor(196, 204, 216))
        gb.setColorAt(0.45, QColor(240, 243, 247))
        gb.setColorAt(1, QColor(160, 170, 184))
        p.fillPath(body, gb)
        p.setPen(outline)
        p.drawPath(body)
        # burun rengi ve pencere
        nose = QPainterPath()
        nose.moveTo(x, y)
        nose.cubicTo(x + bw * 0.62, y + 16, x + bw / 2, y + 22, x + bw / 2 - 1, y + 24)
        nose.lineTo(x - bw / 2 + 1, y + 24)
        nose.cubicTo(x - bw / 2, y + 22, x - bw * 0.62, y + 16, x, y)
        p.fillPath(nose, QColor(242, 164, 0))
        p.drawPath(nose)
        p.setBrush(QColor(60, 120, 200))
        p.drawEllipse(QPointF(x, y + 46), 7, 7)
