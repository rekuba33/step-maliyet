"""Geometriden küçük resim (yazılımla gölgelendirme, OpenGL gerektirmez)."""
from __future__ import annotations

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap, QPolygonF


def triangles(shape) -> np.ndarray:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    x0, y0, z0, x1, y1, z1 = box.Get()
    diag = float(np.linalg.norm([x1 - x0, y1 - y0, z1 - z0])) or 1.0
    BRepMesh_IncrementalMesh(shape, diag / 250, False, 0.5, True)
    tris = []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face_s(ex.Current())
        loc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f, loc)
        if t is not None:
            tr = loc.Transformation()
            nodes = np.array([(lambda p: (p.X(), p.Y(), p.Z()))(t.Node(i).Transformed(tr))
                              for i in range(1, t.NbNodes() + 1)])
            rev = f.Orientation() == TopAbs_REVERSED
            for i in range(1, t.NbTriangles() + 1):
                a, b, c = t.Triangle(i).Get()
                if rev:
                    b, c = c, b
                tris.append(nodes[[a - 1, b - 1, c - 1]])
        ex.Next()
    return np.array(tris) if tris else np.zeros((0, 3, 3))


def render(shape, size=(150, 96), color=(176, 184, 196), view=(1.0, -1.0, 1.0), extra=None) -> QPixmap:
    """Yazılımla izometrik çizim. extra=(şekil, renk): üstüne ikinci şekil (ör. kaldırılan talaş, turuncu)."""
    w, h = size
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    T = triangles(shape)
    if len(T) == 0:
        return pm
    cols = np.tile(np.array(color, float), (len(T), 1))
    if extra is not None and extra[0] is not None:
        T2 = triangles(extra[0])
        if len(T2):
            T = np.concatenate([T, T2])
            cols = np.concatenate([cols, np.tile(np.array(extra[1], float), (len(T2), 1))])
    vz = np.array(view, float)
    vz /= np.linalg.norm(vz)
    up = np.array([0, 0, 1.0])
    vx = np.cross(up, vz)
    if np.linalg.norm(vx) < 1e-6:
        vx = np.array([1.0, 0, 0])
    vx /= np.linalg.norm(vx)
    vy = np.cross(vz, vx)
    P = T @ np.array([vx, vy, vz]).T            # (n, 3, 3) ekran koordinatı
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nn = np.linalg.norm(n, axis=1)
    keep = nn > 1e-12
    P, n, nn, cols = P[keep], n[keep], nn[keep], cols[keep]
    n = n / nn[:, None]
    facing = n @ vz
    light = np.array([0.4, 0.3, 1.0]) @ np.array([vx, vy, vz])
    light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.clip(np.abs(n @ light), 0, 1)
    order = np.argsort(P[:, :, 2].mean(axis=1))
    xy = P[:, :, :2]
    lo, hi = xy.reshape(-1, 2).min(0), xy.reshape(-1, 2).max(0)
    span = np.maximum(hi - lo, 1e-9)
    s = min((w - 8) / span[0], (h - 8) / span[1])
    off = np.array([w, h]) / 2 - (lo + hi) / 2 * s * np.array([1, -1])
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, False)
    p.setPen(Qt.NoPen)
    for i in order:
        if facing[i] < -0.05:
            continue
        c = np.clip(cols[i] * shade[i], 0, 255).astype(int)
        qc = QColor(int(c[0]), int(c[1]), int(c[2]))
        p.setBrush(qc)
        p.setPen(qc)
        pts = [QPointF(x * s + off[0], -y * s + off[1]) for x, y in xy[i]]
        p.drawPolygon(QPolygonF(pts))
    p.end()
    return pm
