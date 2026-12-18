"""Açık / koyu tema: Qt paleti ve özel çizilen parçaların (işlem ağacı, 3B arka plan) renkleri."""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

LIGHT = {
    "panel": (245, 246, 248), "box": (255, 255, 255), "box_sel": (232, 240, 252), "ink": (30, 36, 48),
    "quiet": (96, 106, 122), "edge": (150, 160, 175), "hover": (120, 140, 170), "accent": (47, 111, 214),
    "header": (40, 48, 62), "view_bg": (245, 246, 248), "hint": "#667", "up": (190, 50, 40), "down": (20, 140, 80),
    "warn": "#a05a00", "note_bg": "#fff4d6", "note_fg": "#6b4a00", "note_edge": "#e8c56a", "muted": "#556",
    "ok_bg": "#e3f5ea", "ok_fg": "#14532d", "ok_edge": "#7cc79a", "warnbox_bg": "#fff4d6", "warnbox_fg": "#6b4a00",
    "warnbox_edge": "#e8c56a", "errbox_bg": "#fde4e1", "errbox_fg": "#7a1a12", "errbox_edge": "#e59a90",
}
DARK = {
    "panel": (37, 40, 46), "box": (47, 51, 58), "box_sel": (40, 62, 96), "ink": (228, 232, 238),
    "quiet": (160, 168, 180), "edge": (95, 104, 118), "hover": (140, 160, 195), "accent": (98, 158, 255),
    "header": (20, 23, 28), "view_bg": (43, 46, 52), "hint": "#9aa3b0", "up": (240, 110, 100),
    "down": (90, 205, 140),
    "warn": "#f0b050", "note_bg": "#4a3c14", "note_fg": "#ffe2a0", "note_edge": "#8a6d20", "muted": "#a8b0bc",
    "ok_bg": "#163d27", "ok_fg": "#bdf0d0", "ok_edge": "#2f7d50", "warnbox_bg": "#4a3c14", "warnbox_fg": "#ffe2a0",
    "warnbox_edge": "#8a6d20", "errbox_bg": "#4d1d19", "errbox_fg": "#ffc9c2", "errbox_edge": "#9a3a30",
}
_state = {"name": "acik"}
THEMES = {"acik": "Açık Tema", "koyu": "Koyu Tema"}


def name() -> str:
    return _state["name"]


def is_dark() -> bool:
    return _state["name"] == "koyu"


def c(key: str):
    v = (DARK if is_dark() else LIGHT)[key]
    return QColor(*v) if isinstance(v, tuple) else v


def rgb(key: str) -> tuple[int, int, int]:
    return (DARK if is_dark() else LIGHT)[key]


def _dark_palette() -> QPalette:
    p = QPalette()
    win, base, alt, text = QColor(45, 48, 54), QColor(32, 35, 40), QColor(40, 43, 49), QColor(226, 230, 236)
    for group in (QPalette.Active, QPalette.Inactive):
        p.setColor(group, QPalette.Window, win)
        p.setColor(group, QPalette.WindowText, text)
        p.setColor(group, QPalette.Base, base)
        p.setColor(group, QPalette.AlternateBase, alt)
        p.setColor(group, QPalette.ToolTipBase, QColor(55, 59, 66))
        p.setColor(group, QPalette.ToolTipText, text)
        p.setColor(group, QPalette.PlaceholderText, QColor(140, 146, 156))
        p.setColor(group, QPalette.Text, text)
        p.setColor(group, QPalette.Button, QColor(55, 59, 66))
        p.setColor(group, QPalette.ButtonText, text)
        p.setColor(group, QPalette.BrightText, QColor(255, 90, 90))
        p.setColor(group, QPalette.Link, QColor(110, 165, 255))
        p.setColor(group, QPalette.Highlight, QColor(52, 110, 200))
        p.setColor(group, QPalette.HighlightedText, QColor(255, 255, 255))
        p.setColor(group, QPalette.Light, QColor(70, 74, 82))
        p.setColor(group, QPalette.Midlight, QColor(60, 64, 71))
        p.setColor(group, QPalette.Mid, QColor(80, 85, 94))
        p.setColor(group, QPalette.Dark, QColor(25, 27, 31))
        p.setColor(group, QPalette.Shadow, QColor(10, 10, 12))
    dis = QColor(115, 120, 130)
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, dis)
    p.setColor(QPalette.Disabled, QPalette.Base, QColor(38, 41, 46))
    p.setColor(QPalette.Disabled, QPalette.Button, QColor(48, 51, 57))
    p.setColor(QPalette.Disabled, QPalette.Window, win)
    return p


def apply(app, theme_name: str):
    """Temayı uygula (Fusion stili üzerinde palet)."""
    _state["name"] = theme_name if theme_name in THEMES else "acik"
    if app is None:
        return
    app.setStyle("Fusion")
    app.setPalette(_dark_palette() if is_dark() else app.style().standardPalette())
    restyle_all(app)


def css(template: str) -> str:
    """{warn} gibi tema renklerini doldur."""
    d = DARK if is_dark() else LIGHT
    vals = {k: (v if isinstance(v, str) else "#%02x%02x%02x" % v) for k, v in d.items()}
    return template.format(**vals)


def style(widget, template: str):
    """Temaya bağlı stil: şablon saklanır, tema değişince yeniden uygulanır."""
    widget.setProperty("_theme_css", template)
    widget.setStyleSheet(css(template))


def restyle_all(app=None):
    """Tüm pencerelerdeki stilleri yeni temaya göre yeniden çöz (palette(...) ve {renk} şablonları)."""
    from PySide6.QtWidgets import QApplication
    app = app or QApplication.instance()
    if app is None:
        return
    for w in app.allWidgets():
        tpl = w.property("_theme_css")
        if tpl:
            w.setStyleSheet(css(tpl))
        elif w.styleSheet() and "palette(" in w.styleSheet():
            w.setStyleSheet(w.styleSheet())
