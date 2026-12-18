"""Ana pencere: menüler ve maliyet analizi sekmeleri."""
from __future__ import annotations

import os
import traceback
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QLabel, QMainWindow,
                               QMessageBox, QTabWidget, QVBoxLayout)

from .. import APP_FULL, APP_NAME, __version__, money, settings as setmod
from . import theme
from .. import i18n
from .part_page import PROJECT_EXT, PartPage
from .settings_panels import CalibPanel, PanelDialog, PricesPanel

CURRENCIES = [("TL", "Türk Lirası (TL)"), ("EUR", "Euro (€)"), ("USD", "Dolar ($)")]
FORMATS = [("pdf", "PDF"), ("xlsx", "Excel")]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} – {i18n.t(APP_FULL)} {__version__}")
        self.resize(1400, 880)
        self.settings = setmod.load()
        money.set_currency(self.settings.currency, self.settings.prices)
        if theme.name() != self.settings.theme:
            from PySide6.QtWidgets import QApplication
            theme.apply(QApplication.instance(), self.settings.theme)
        self.dirty = False
        self._counter = 0
        if i18n.lang() != self.settings.language:
            from PySide6.QtWidgets import QApplication
            from . import tr
            i18n.set_lang(self.settings.language)
            tr.install(QApplication.instance(), self.settings.language)
        i18n.install(__import__("PySide6.QtWidgets", fromlist=["QApplication"]).QApplication.instance())
        sb = self.statusBar()
        _show = sb.showMessage
        sb.showMessage = lambda msg, ms=0: _show(i18n.t(msg), ms)

        self.docs = QTabWidget()
        self.docs.setTabsClosable(True)
        self.docs.setMovable(True)
        self.docs.setDocumentMode(True)
        self.docs.tabCloseRequested.connect(self.close_tab)
        self.docs.currentChanged.connect(lambda _i: self._update_actions())
        self.setCentralWidget(self.docs)

        # ayar pencereleri tek örnek: tüm sekmeler aynı ayarları kullanır
        self.prices_panel = PricesPanel(self)
        self.calib_panel = CalibPanel(self)
        self.dlg_prices = PanelDialog("Maliyetler", self.prices_panel, self)
        self.dlg_calib = PanelDialog("Kalibrasyon", self.calib_panel, self, (1000, 620))

        self._build_menus()
        self.new_analysis()
        self.statusBar().showMessage("Dosya > STEP Aç ile bir parça açın veya dosyayı pencereye sürükleyip bırakın.")
        self.setAcceptDrops(True)
        if i18n.is_en():
            i18n.retranslate(self)

    # ------------------------------------------------------------ menüler
    def _act(self, menu, text, slot, shortcut=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(shortcut)
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _build_menus(self):
        mb = self.menuBar()
        m = mb.addMenu("Dosya")
        self._act(m, "Yeni Maliyet Analizi", self.new_analysis, QKeySequence.New)
        self._act(m, "STEP Aç...", self.open_step, QKeySequence.Open)
        self._act(m, "Maliyet Analizi Aç...", self.open_project)
        self.menu_recent = m.addMenu("Son Açılan Dosyalar")
        self.menu_recent.aboutToShow.connect(self._fill_recent)
        m.addSeparator()
        self.a_save = self._act(m, "Kaydet", self.save_project, QKeySequence.Save)
        self.a_save_as = self._act(m, "Farklı Kaydet...", lambda: self.save_project(True), QKeySequence.SaveAs)
        m.addSeparator()
        self.a_report = self._act(m, "Rapor Oluştur", lambda: self.page and self.page.export_report())
        self.a_batch = self._act(m, "Toplu Rapor Oluştur...", self.batch_report)
        m.addSeparator()
        self._act(m, "Sekmeyi Kapat", lambda: self.close_tab(self.docs.currentIndex()), QKeySequence.Close)
        self._act(m, "Çıkış", self.close, QKeySequence.Quit)

        m = mb.addMenu("Ayarlar")
        self._act(m, "Maliyetler...", lambda: self._show(self.dlg_prices))
        self._act(m, "Kalibrasyon...", lambda: self._show(self.dlg_calib))
        m.addSeparator()
        sub = m.addMenu("Rapor Çıktı Formatı")
        g = QActionGroup(self)
        self.fmt_actions = {}
        for code, name in FORMATS:
            a = QAction(name, self, checkable=True)
            a.setChecked(self.settings.report_format == code)
            a.triggered.connect(lambda _=False, c=code: self.set_report_format(c))
            g.addAction(a)
            sub.addAction(a)
            self.fmt_actions[code] = a
        sub = m.addMenu("Para Birimi")
        g = QActionGroup(self)
        self.cur_actions = {}
        for code, name in CURRENCIES:
            a = QAction(name, self, checkable=True)
            a.setChecked(self.settings.currency == code)
            a.triggered.connect(lambda _=False, c=code: self.set_currency(c))
            g.addAction(a)
            sub.addAction(a)
            self.cur_actions[code] = a
        sub = m.addMenu("Dil / Language")
        g = QActionGroup(self)
        self.lang_actions = {}
        for code, name in i18n.LANGS.items():
            a = QAction(name, self, checkable=True)
            a.setChecked(self.settings.language == code)
            a.triggered.connect(lambda _=False, c=code: self.set_language(c))
            g.addAction(a)
            sub.addAction(a)
            self.lang_actions[code] = a
        sub = m.addMenu("Tema")
        g = QActionGroup(self)
        self.theme_actions = {}
        for code, name in theme.THEMES.items():
            a = QAction(name, self, checkable=True)
            a.setChecked(self.settings.theme == code)
            a.triggered.connect(lambda _=False, c=code: self.set_theme(c))
            g.addAction(a)
            sub.addAction(a)
            self.theme_actions[code] = a
        m.addSeparator()
        self._act(m, "Ayarları Kaydet", self.save_settings)

        m = mb.addMenu("Görünüm")
        self._act(m, "Sığdır", lambda: self.page and self.page.viewer.fit(), "F")
        m.addSeparator()
        for name, key in (("Ön", "1"), ("Arka", "Ctrl+1"), ("Sol", "Ctrl+3"), ("Sağ", "3"), ("Üst", "7"),
                          ("Alt", "Ctrl+7"), ("İzometrik", "0")):
            self._act(m, name, lambda _=False, n=name: self.page and self.page.viewer.set_view(n), key)

        m = mb.addMenu("Yardım")
        self._act(m, f"{APP_NAME} Hakkında", self.about)

    def _show(self, dlg):
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def about(self):
        QMessageBox.about(self, APP_NAME, f"<b>{APP_NAME}</b> {__version__}<br>{APP_FULL}<br><br>STEP dosyasından hammadde, CNC "
                                          "işlem, süre ve maliyet tahmini. İnternetsiz çalışır.")

    # ------------------------------------------------------------ sekmeler
    @property
    def page(self) -> PartPage | None:
        w = self.docs.currentWidget()
        return w if isinstance(w, PartPage) else None

    def pages(self) -> list[PartPage]:
        return [self.docs.widget(i) for i in range(self.docs.count())]

    def new_analysis(self) -> PartPage:
        self._counter += 1
        p = PartPage(self, f"Analiz {self._counter}")
        i = self.docs.addTab(p, p.title)
        self.docs.setCurrentIndex(i)
        self._update_actions()
        return p

    def page_renamed(self, page: PartPage):
        i = self.docs.indexOf(page)
        if i >= 0:
            self.docs.setTabText(i, page.title)
            self.docs.setTabToolTip(i, page.part.path if page.part else page.title)
        self._update_actions()

    def close_tab(self, i: int):
        if i < 0:
            return
        w = self.docs.widget(i)
        self.docs.removeTab(i)
        w.deleteLater()
        if self.docs.count() == 0:
            self.new_analysis()

    def _target_page(self) -> PartPage:
        """Boş sekme varsa onu, yoksa yeni sekme kullan."""
        p = self.page
        return p if p is not None and p.part is None else self.new_analysis()

    def _update_actions(self):
        p = self.page
        ok = bool(p and p.evaluation)
        self.a_report.setEnabled(ok)
        self.a_save.setEnabled(bool(p and p.part))
        self.a_save_as.setEnabled(bool(p and p.part))
        fmt = "PDF" if self.settings.report_format == "pdf" else "Excel"
        self.a_report.setToolTip(f"Ayarlar'daki formatta ({fmt}) rapor oluşturur.")

    # ------------------------------------------------------------ dosya
    def dragEnterEvent(self, e):  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):  # noqa: N802
        for u in e.mimeData().urls():
            path = u.toLocalFile()
            if path.lower().endswith("." + PROJECT_EXT):
                self._open_project_path(path)
            elif path.lower().endswith(".pdf"):
                p = self.page or self._target_page()
                if not p.stage_file("pdf", path):
                    p.on_file_chosen("pdf", path)
            else:
                p = self._target_page()
                if not p.stage_file("step", path):
                    p.load(path)

    # ------------------------------------------------------------ son dosyalar
    def _last_dir(self) -> str:
        r = setmod.load_recent()
        return os.path.dirname(r[0]) if r else ""

    def add_recent(self, path: str):
        setmod.add_recent(path)

    def _fill_recent(self):
        m = self.menu_recent
        m.clear()
        items = setmod.load_recent()
        if not items:
            a = m.addAction("(Henüz Dosya Yok)")
            a.setEnabled(False)
            return
        for i, path in enumerate(items):
            a = m.addAction(f"&{(i + 1) % 10}  {os.path.basename(path)}")
            a.setToolTip(path)
            a.setStatusTip(path)
            a.triggered.connect(lambda _=False, p=path: self.open_recent(p))

    def open_recent(self, path: str):
        if not os.path.exists(path):
            QMessageBox.warning(self, "Dosya Bulunamadı", f"Dosya taşınmış ya da silinmiş:\n{path}")
            return
        if path.lower().endswith("." + PROJECT_EXT):
            self._open_project_path(path)
        else:
            self._target_page().load(path)

    def open_step(self):
        p, _ = QFileDialog.getOpenFileName(self, "STEP Dosyası Aç", self._last_dir(),
                                           "STEP (*.step *.stp *.STEP *.STP)")
        if p:
            self.page.load(p) if self.page is not None else self.new_analysis().load(p)

    def load(self, path: str, bodies=None, analyse: bool = False):
        """Geçerli sekmeye STEP yükle (komut satırı ve testler için)."""
        (self.page or self.new_analysis()).load(path, bodies, analyse)

    def open_project(self):
        p, _ = QFileDialog.getOpenFileName(self, "Maliyet Analizi Aç", self._last_dir(), f"{APP_NAME} analizi (*.{PROJECT_EXT})")
        if p:
            self._open_project_path(p)

    def _open_project_path(self, path: str):
        page = self._target_page()
        try:
            page.open_project(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Analiz Açılamadı", f"{exc}\n\n{traceback.format_exc()[-600:]}")
            return
        self.add_recent(path)
        self.statusBar().showMessage(f"Analiz açıldı: {path}", 6000)

    def save_project(self, save_as: bool = False):
        p = self.page
        if not (p and p.part):
            return
        path = p.project_path
        if save_as or not path:
            path, _ = QFileDialog.getSaveFileName(self, "Analizi Kaydet", f"{p.part.name}.{PROJECT_EXT}",
                                                  f"{APP_NAME} analizi (*.{PROJECT_EXT})")
            if not path:
                return
            if not path.lower().endswith("." + PROJECT_EXT):
                path += "." + PROJECT_EXT
        p.save_project(path)
        self.add_recent(path)
        self.statusBar().showMessage(f"Analiz kaydedildi: {path}", 6000)

    def batch_report(self):
        ready = [p for p in self.pages() if p.part and p.evaluation]
        if not ready:
            QMessageBox.information(self, "Toplu Rapor", "Rapora eklenecek hesaplanmış analiz yok. Önce parçaları "
                                                         "açıp malzeme seçin.")
            return
        d = QDialog(self)
        d.setWindowTitle("Toplu Rapor Oluştur")
        v = QVBoxLayout(d)
        v.addWidget(QLabel("Rapora dahil edilecek sekmeler:"))
        boxes = []
        for p in ready:
            c = QCheckBox(f"{p.title}  ·  {p.cmb_mat.currentText()}  ·  {p.sp_qty.value()} adet")
            c.setChecked(True)
            v.addWidget(c)
            boxes.append((c, p))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Rapor Oluştur")
        bb.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        v.addWidget(bb)
        if not d.exec():
            return
        chosen = [p for c, p in boxes if c.isChecked()]
        if not chosen:
            return
        if self.settings.report_format == "xlsx":
            path, _ = QFileDialog.getSaveFileName(self, "Toplu Raporu Kaydet", "toplu_teklif.xlsx", "Excel (*.xlsx)")
        else:
            path, _ = QFileDialog.getSaveFileName(self, "Toplu Raporu Kaydet", "toplu_teklif.pdf", "PDF (*.pdf)")
        if not path:
            return
        self.write_batch(chosen, path)

    def write_batch(self, pages: list[PartPage], path: str):
        from .. import report
        try:
            if path.lower().endswith(".xlsx"):
                report.write_xlsx_many([p.report_context(with_image=False) for p in pages], path)
            else:
                cur = self.docs.currentWidget()
                ctxs = []
                for p in pages:      # her sekmeyi öne alıp kendi görselini çek
                    self.docs.setCurrentWidget(p)
                    for _ in range(4):
                        QApplication.processEvents()
                    ctxs.append(p.report_context(with_image=True))
                self.docs.setCurrentWidget(cur)
                report.write_pdf_many(ctxs, path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Rapor Yazılamadı", f"{exc}\n\n{traceback.format_exc()[-800:]}")
            return
        self.statusBar().showMessage(f"Toplu rapor kaydedildi: {path}", 8000)

    # ------------------------------------------------------------ ayarlar
    def mark_dirty(self):
        self.dirty = True
        self.prices_panel.refresh_prices()

    def prices_changed(self):
        """Maliyetler değişti: tüm sekmeleri yeniden hesapla."""
        self.dirty = True
        money.set_currency(self.settings.currency, self.settings.prices)
        for p in self.pages():
            if p.part:
                p.part.routes.clear()
            p.refresh_choices()
        self.prices_panel.refresh_prices()
        self.calib_panel.refresh_calib()
        self.recalc_all()

    def recalc_all(self):
        for p in self.pages():
            p.recalc()
        self._update_actions()

    def set_language(self, code: str):
        """Türkçe / English: tüm pencere yazıları, işlem ağacı, raporlar. Seçim hemen kaydedilir."""
        from PySide6.QtWidgets import QApplication
        from . import tr
        app = QApplication.instance()
        self.settings.language = code
        i18n.set_lang(code)
        tr.install(app, code)
        i18n.install(app)
        if code in self.lang_actions:
            self.lang_actions[code].setChecked(True)
        for p in self.pages():
            p.update_report_button()
            if p.evaluation is not None:
                p.recalc()
            p.viewer.tree.update()
        for w in app.topLevelWidgets():
            i18n.retranslate(w)
        try:
            setmod.save_key("language", code)
        except OSError:
            pass
        self.statusBar().showMessage(i18n.t("Dil değişikliği uygulandı."), 4000)

    def set_theme(self, code: str):
        """Açık / koyu tema; seçim hemen kaydedilir."""
        from PySide6.QtWidgets import QApplication
        self.settings.theme = code
        theme.apply(QApplication.instance(), code)
        if code in self.theme_actions:
            self.theme_actions[code].setChecked(True)
        for p in self.pages():
            p.apply_theme()
        try:
            setmod.save_key("theme", code)
        except OSError:
            pass

    def set_currency(self, code: str):
        self.settings.currency = code
        money.set_currency(code, self.settings.prices)
        if code in self.cur_actions:
            self.cur_actions[code].setChecked(True)
        self.dirty = True
        self.prices_panel.refresh_prices()
        self.calib_panel.refresh_calib()
        self.recalc_all()

    def set_report_format(self, code: str):
        self.settings.report_format = code
        self.fmt_actions[code].setChecked(True)
        self.dirty = True
        for p in self.pages():
            p.update_report_button()
        self._update_actions()

    def save_settings(self) -> Path:
        p = self.page
        if p and p.cmb_mat.currentData():
            self.settings.last_material = p.cmb_mat.currentData()
        path = setmod.save(self.settings)
        self.dirty = False
        self.prices_panel.refresh_prices()
        self.statusBar().showMessage(f"Ayarlar kaydedildi: {path}", 6000)
        return path

    def _changed(self):          # eski adı (testler)
        self.prices_changed()

    # geçerli sekmenin öğelerine kısa yol (ör. w.cmb_mat, w.part, w.viewer)
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        try:
            docs = QMainWindow.__getattribute__(self, "docs")
        except AttributeError:
            raise AttributeError(name) from None
        w = docs.currentWidget()
        if isinstance(w, PartPage) and hasattr(w, name):
            return getattr(w, name)
        raise AttributeError(name)

    def closeEvent(self, e):  # noqa: N802
        if self.dirty:
            from .tr import ask
            r = ask(self, "Kaydedilmemiş Değişiklik",
                    "Ayarlarda (maliyetler, kalibrasyon) kaydedilmemiş değişiklik var. Çıkmadan önce kaydedilsin mi?",
                    [("Kaydet ve Çık", QMessageBox.AcceptRole), ("Kaydetmeden Çık", QMessageBox.DestructiveRole),
                     ("Vazgeç", QMessageBox.RejectRole)])
            if r == 2:
                e.ignore()
                return
            if r == 0:
                self.save_settings()
        e.accept()
