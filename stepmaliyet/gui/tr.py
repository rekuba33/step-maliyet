"""Türkçe arayüz: Qt'nin kendi düğme/pencere metinleri (Evet, Hayır, Vazgeç, Aç ...) ve soru pencereleri."""
from __future__ import annotations

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QMessageBox

_keep: list[QTranslator] = []


class _KeepKeyNames(QTranslator):
    """Kısayol adları atölyede bilinen haliyle kalsın: Ctrl+Shift+S (Kontrol+Üst Karakter+S değil)."""

    def translate(self, context, source, disambiguation=None, n=-1):  # noqa: D102
        if context == "QShortcut":
            return source
        return None


def uninstall(app):
    for t in _keep:
        app.removeTranslator(t)
    _keep.clear()


def install(app, lang: str = "tr") -> bool:
    """Qt'nin Türkçe çevirilerini yükler; sayılar Türkçe biçimde (virgül) gösterilir. İngilizcede Qt'nin kendisi."""
    uninstall(app)
    if lang == "en":
        QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))
        keep = _KeepKeyNames(app)
        app.installTranslator(keep)
        _keep.append(keep)
        return True
    QLocale.setDefault(QLocale(QLocale.Turkish, QLocale.Turkey))
    path = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
    ok = False
    for name in ("qtbase_tr", "qt_tr"):
        t = QTranslator(app)
        if t.load(name, path):
            app.installTranslator(t)
            _keep.append(t)
            ok = True
    keep = _KeepKeyNames(app)      # en son kurulan önce sorulur
    app.installTranslator(keep)
    _keep.append(keep)
    return ok


def ask(parent, title: str, text: str, buttons: list[tuple[str, QMessageBox.ButtonRole]],
        default: int = 0, icon=QMessageBox.Question) -> int:
    """Türkçe düğmeli soru penceresi; basılan düğmenin sırasını döndürür (kapatılırsa son düğme)."""
    box = QMessageBox(icon, title, text, QMessageBox.NoButton, parent)
    made = [box.addButton(label, role) for label, role in buttons]
    box.setDefaultButton(made[default])
    box.setEscapeButton(made[-1])
    box.exec()
    clicked = box.clickedButton()
    return made.index(clicked) if clicked in made else len(made) - 1


def yes_no(parent, title: str, text: str) -> bool:
    return ask(parent, title, text, [("Evet", QMessageBox.YesRole), ("Hayır", QMessageBox.NoRole)]) == 0
