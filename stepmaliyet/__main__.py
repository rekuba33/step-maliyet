"""Çalıştırma: python -m stepmaliyet [dosya.step]   ·   python -m stepmaliyet cli ..."""
import sys


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "cli":
        from .cli import main as cli_main
        sys.argv.pop(1)
        return cli_main()
    from PySide6.QtWidgets import QApplication
    from .gui.main_window import MainWindow
    app = QApplication(sys.argv)
    app.setApplicationName("STEP Maliyet")
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith((".step", ".stp")):
        w.load(sys.argv[1])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
