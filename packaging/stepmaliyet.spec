# -*- mode: python ; coding: utf-8 -*-
# PyInstaller tanımı:  pyinstaller packaging/stepmaliyet.spec --noconfirm
import os
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas, binaries, hiddenimports = [], [], []
d, b, h = collect_all("OCP")
datas += d; binaries += b; hiddenimports += h
# OCP ikili dosyası VTK kütüphanelerine bağlı: yalnız ikili dosyaları al
binaries += collect_dynamic_libs("vtkmodules")
binaries += collect_dynamic_libs("cadquery_ocp")

# Qt'nin Türkçe düğme çevirileri (Evet, Hayır, Vazgeç ...)
import PySide6
_tr = os.path.join(os.path.dirname(PySide6.__file__), "Qt", "translations")
datas += [(os.path.join(_tr, f), os.path.join("PySide6", "Qt", "translations"))
          for f in ("qtbase_tr.qm", "qt_tr.qm") if os.path.exists(os.path.join(_tr, f))]
datas += [
    (os.path.join(ROOT, "stepmaliyet", "data"), os.path.join("stepmaliyet", "data")),
    (os.path.join(ROOT, "stepmaliyet", "fonts"), os.path.join("stepmaliyet", "fonts")),
]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + ["stepmaliyet.data", "stepmaliyet.fonts", "stepmaliyet.data.ornekler",
                                   "stepmaliyet.data.icons", "PySide6.QtSvg", "PySide6.QtPdf"],
    excludes=["cadquery", "matplotlib", "tkinter", "IPython", "pytest", "trame", "trame_vtk", "casadi",
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick",
              "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtCharts"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="RS-MAP",
    console=False,
    icon=os.path.join(ROOT, "stepmaliyet", "data", "icons", "app.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="RS-MAP")

# Kurulumsuz tek dosya: her şey tek exe içinde; açılışta geçici klasöre açılır
exe_one = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="RS-MAP-Tasinabilir",
    console=False,
    icon=os.path.join(ROOT, "stepmaliyet", "data", "icons", "app.ico"),
)
