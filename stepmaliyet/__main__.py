"""Çalıştırma: python -m stepmaliyet [dosya.step]   ·   python -m stepmaliyet cli ..."""
import sys


def selftest(out_path: str) -> int:
    """Paket testi: örnek parçaları arayüzsüz analiz eder, sonucu dosyaya yazar."""
    import os
    import tempfile
    from importlib import resources
    os.environ.setdefault("STEPMALIYET_CONFIG_DIR", tempfile.mkdtemp())
    from . import report
    from .analysis import analyse_file
    from .settings import Settings
    lines, ok = [], True
    S = Settings()
    base = resources.files("stepmaliyet.data.ornekler")
    for name, mat in (("ornek_cepli_blok.step", "AL6061"), ("ornek_mil.step", "C45"),
                      ("nist_ctc_01_asme1_ap242-e1.stp", "AL6061"), ("nist_ftc_10_asme1_ap242-e2.stp", "C45")):
        try:
            pa = analyse_file(str(base.joinpath(name)), S)
            ev = pa.evaluate(S, mat, 10)
            ctx = report.ReportContext(pa, ev, S, mat, 10)
            report.write_pdf(ctx, os.path.join(tempfile.gettempdir(), "selftest.pdf"))
            report.write_xlsx(ctx, os.path.join(tempfile.gettempdir(), "selftest.xlsx"))
            lines.append(f"OK {name}: {pa.rec.part_class} {ev.best.route.name} {ev.best.unit_cost:.2f} TL")
        except Exception as exc:  # noqa: BLE001
            ok = False
            lines.append(f"HATA {name}: {exc!r}")
    try:   # teknik resim (QtPdf) ve STEP PMI okuma
        from . import drawing as D
        dr = D.read_pdf(str(base.joinpath("ornek_cepli_blok.pdf")))
        pmi = D.read_pmi(str(base.joinpath("nist_ftc_10_asme1_ap242-e2.stp")))
        if len(dr.tols) < 8 or not pmi:
            raise ValueError(f"teknik resim {len(dr.tols)} ölçü, PMI {len(pmi)}")
        lines.append(f"OK Teknik resim: {len(dr.tols)} tolerans, PMI: {len(pmi)} tolerans")
    except Exception as exc:  # noqa: BLE001
        ok = False
        lines.append(f"HATA teknik resim: {exc!r}")
    try:
        from PySide6.QtCore import QLibraryInfo, QTranslator
        t = QTranslator()
        tr_ok = t.load("qtbase_tr", QLibraryInfo.path(QLibraryInfo.TranslationsPath))
        lines.append("OK Türkçe Qt çevirisi" if tr_ok else "UYARI: Türkçe Qt çevirisi bulunamadı")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"UYARI: çeviri denetlenemedi {exc!r}")
    lines.append("SONUC: " + ("BASARILI" if ok else "BASARISIZ"))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def _load_with_splash(app, splash, min_s: float = 2.0):
    """Ağır modülleri (3B çekirdek) arka planda yüklerken animasyonu oynat."""
    import threading
    import time
    err = []

    def work():
        try:
            import importlib
            importlib.import_module("stepmaliyet.gui.main_window")
        except Exception as exc:  # noqa: BLE001 - ana iş parçacığında yeniden denenecek
            err.append(exc)

    th = threading.Thread(target=work, daemon=True)
    th.start()
    t0 = time.monotonic()
    while th.is_alive() or time.monotonic() - t0 < min_s:
        app.processEvents()
        time.sleep(0.008)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2])
    if len(sys.argv) > 1 and sys.argv[1] == "cli":
        from .cli import main as cli_main
        sys.argv.pop(1)
        return cli_main()
    from PySide6.QtWidgets import QApplication
    from . import __version__
    no_splash = "--no-splash" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--no-splash"]
    app = QApplication(sys.argv)
    app.setApplicationName("RS MAP")
    from importlib import resources
    from PySide6.QtGui import QIcon
    app.setWindowIcon(QIcon(str(resources.files("stepmaliyet.data.icons").joinpath("app.png"))))
    if sys.platform == "win32":   # görev çubuğunda Python yerine uygulama simgesi
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RS.MAP")
        except Exception:  # noqa: BLE001
            pass
    from .gui import theme
    from .settings import load as load_settings
    from . import i18n
    try:
        st0 = load_settings()
        theme.apply(app, st0.theme)
        i18n.set_lang(st0.language)
    except Exception:  # noqa: BLE001
        theme.apply(app, "acik")
    from .gui.tr import install
    install(app, i18n.lang())
    i18n.install(app)
    splash = None
    if not no_splash:
        from .gui.splash import Splash
        splash = Splash(__version__)
        splash.show()
        _load_with_splash(app, splash)
        splash.set_status(i18n.t("Arayüz hazırlanıyor"))
        app.processEvents()
    from .gui.main_window import MainWindow
    w = MainWindow()
    w.show()
    if splash is not None:
        splash.close()
    if args and args[0].lower().endswith((".step", ".stp")):
        w.load(args[0])
    elif args and args[0].lower().endswith(".smaliyet"):
        w._open_project_path(args[0])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
