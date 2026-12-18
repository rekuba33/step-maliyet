"""Dil desteği: Türkçe (kaynak) ve İngilizce.

Program metinleri Türkçe yazılır; İngilizce seçiliyse t() çevirir:
  1. metnin tamamı (EXACT), 2. değişkenli kalıplar (TEMPLATES, parçalar da çevrilir),
  3. kelime/ifade yedeği (WORDS).
Arayüzde retranslate(widget) pencere ağacını dolaşıp yazıları çevirir (Türkçeye dönüşte geri yükler).
"""
from __future__ import annotations

import re

LANGS = {"tr": "Türkçe", "en": "English"}
_lang = "tr"
_exact: dict[str, str] | None = None
_templates: list[tuple[re.Pattern, str]] | None = None
_generic: list[tuple[re.Pattern, str]] = []
_words: list[tuple[re.Pattern, str]] | None = None
_COLOR = re.compile(r"color:#(?:a05a00|f0b050|be3228|f06e64)", re.I)   # temaya bağlı uyarı renkleri
_cache: dict[str, str] = {}
_outputs: set[str] = set()      # üretilmiş İngilizce metinler: tekrar çevrilmez


def lang() -> str:
    return _lang


def set_lang(code: str):
    global _lang
    _lang = code if code in LANGS else "tr"
    _cache.clear()


def is_en() -> bool:
    return _lang == "en"


def _low(s: str) -> str:
    """Türkçe küçük harf (uzunluğu korur)."""
    return s.replace("İ", "i").replace("I", "ı").lower()


def _load():
    global _exact, _templates, _words, _generic
    if _exact is not None:
        return
    from .i18n_en import EXACT, GENERIC, TEMPLATES, WORDS
    _exact = {_low(k.strip()): v for k, v in EXACT.items()}
    tl = []
    for k, v in sorted(TEMPLATES.items(), key=lambda kv: -len(kv[0].replace("{}", ""))):
        parts = [re.escape(_low(p)) for p in k.split("{}")]
        body = ""
        for i, p in enumerate(parts):
            if i:
                # baştaki değişken bir liste parçasını (", " ile ayrılmış) yutmasın
                body += "((?:(?!, ).)*?)" if i == 1 and parts[0] == "" else "(.*?)"
            body += p
        pat = re.compile("^" + body + "$", re.S)
        tl.append((pat, v))
    _templates = tl
    _generic = [(re.compile("^" + "(.+?)".join(re.escape(_low(p)) for p in k.split("{}")) + "$", re.S), v)
                for k, v in GENERIC.items()]
    _words = [(re.compile(r"(?<![\wçğıöşü])" + re.escape(k) + r"(?![\wçğıöşü])"), v)
              for k, v in sorted(WORDS.items(), key=lambda kv: -len(kv[0]))]


_SIZE = re.compile(r"(\d+)'(?:l[iıuü]k)\b")
_NUM = re.compile(r"^[\d\s.,:;+\-–×÷/%()Ø°R≤≥<>=$€₺]*(mm|cm|kg|TL|USD|EUR|\$|€|mm²|cm²|cm³|dm²)?[\d\s.,]*$")


def t(s):
    """Metni seçili dile çevir (Türkçede aynen döner)."""
    if _lang != "en" or not isinstance(s, str) or not s.strip():
        return s
    if s in _cache:
        return _cache[s]
    if s in _outputs:
        return s
    _load()
    cols = _COLOR.findall(s)
    if cols:          # tema renkleri metnin anahtarını değiştirmesin
        out = _translate(_COLOR.sub("color:#a05a00", s), 0)
        it = iter(cols)
        out = _COLOR.sub(lambda m: next(it, m.group(0)), out)
    else:
        out = _translate(s, 0)
    if len(_cache) > 20000:
        _cache.clear()
        _outputs.clear()
    _cache[s] = out
    _outputs.add(out)
    return out


def _translate(s: str, depth: int) -> str:
    if depth > 4 or not s.strip():
        return s
    lead = s[: len(s) - len(s.lstrip())]
    trail = s[len(s.rstrip()):]
    core = _SIZE.sub(r"Ø\1", s.strip())      # 12'lik → Ø12 (atölye dili)
    low = _low(core)
    if low in _exact:
        return lead + _exact[low] + trail
    if _NUM.match(core):
        return lead + en_numbers(core) + trail
    r = _apply(_templates, core, low, depth)
    if r is not None:
        return lead + r + trail
    # satır satır / ' · ' parçalarına bölünmüşse parçaları ayrı çevir
    for sep in ("<br>", "\n", "  ·  ", " · ", " | ", ", "):
        if sep in core:
            return lead + sep.join(_translate(p, depth + 1) for p in core.split(sep)) + trail
    r = _apply(_generic, core, low, depth)
    if r is not None:
        return lead + r + trail
    out = core
    for pat, rep in _words:
        out = pat.sub(rep, out)
    return lead + en_numbers(out) + trail


def _apply(pats, core, low, depth):
    for pat, tmpl in pats:
        m = pat.match(low)
        if m:
            groups = [core[m.start(i):m.end(i)] for i in range(1, (m.lastindex or 0) + 1)]
            try:
                return tmpl.format(*[_translate(g, depth + 1) for g in groups])
            except (IndexError, KeyError):
                return None
    return None


_DEC = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d+),(\d{1,2})(?![\d,])")


def en_numbers(s: str) -> str:
    """Türkçe ondalıklı sayıyı (1.234,5 / 6,25) İngilizceye (1,234.5 / 6.25) çevir.
    Yalnız virgülden sonra 1-2 hane olan biçim çevrilir (İngilizce 1,234 ile karışmasın)."""
    if _lang != "en":
        return s
    return _DEC.sub(lambda m: m.group(1).replace(".", ",") + "." + m.group(2), s)


def num(x: float, d: int = 1) -> str:
    """Seçili dile göre sayı biçimi."""
    s = f"{x:,.{d}f}"
    if _lang == "en":
        return s
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------------- Qt pencere ağacı
_PROP = "_i18n_src"


def _swap(obj, key: str, current: str, setter):
    """Kaynak (Türkçe) metni nesnede sakla; seçili dile göre yaz. Kod metni değiştirdiyse yeni kaynak odur."""
    if current is None:
        return
    store = obj.property(_PROP) or {}
    if not isinstance(store, dict):
        store = {}
    src, last = store.get(key, (None, None))
    if src is None or current != last:
        src = current
    new = t(src) if _lang == "en" else src
    if new != current:
        setter(new)
    store[key] = (src, new)
    obj.setProperty(_PROP, store)


def retranslate(root):
    """Pencere ağacındaki tüm görünür yazıları seçili dile çevir."""
    from PySide6.QtWidgets import (QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit, QMenu, QTableWidget,
                                   QTabWidget, QTreeWidget, QWidget, QMainWindow, QDialog)
    if root is None:
        return
    widgets = [root] + root.findChildren(QWidget)
    for w in widgets:
        try:
            if w.isWindow() and isinstance(w, (QMainWindow, QDialog)):
                _swap(w, "title", w.windowTitle(), w.setWindowTitle)
            tip = w.toolTip()
            if tip:
                _swap(w, "tip", tip, w.setToolTip)
            if isinstance(w, QLabel):
                _swap(w, "text", w.text(), w.setText)
            elif isinstance(w, QAbstractButton):
                _swap(w, "text", w.text(), w.setText)
            elif isinstance(w, QGroupBox):
                _swap(w, "title", w.title(), w.setTitle)
            elif isinstance(w, QLineEdit):
                ph = w.placeholderText()
                if ph:
                    _swap(w, "ph", ph, w.setPlaceholderText)
            if isinstance(w, QTabWidget):
                for i in range(w.count()):
                    _swap(w, f"tab{i}", w.tabText(i), lambda v, i=i, w=w: w.setTabText(i, v))
            elif isinstance(w, QComboBox) and not w.isEditable():
                for i in range(w.count()):
                    _swap(w, f"item{i}", w.itemText(i), lambda v, i=i, w=w: w.setItemText(i, v))
            elif isinstance(w, QTableWidget):
                _table(w)
            elif isinstance(w, QTreeWidget):
                _tree(w)
            elif isinstance(w, QMenu):
                _menu(w)
            for a in w.actions():
                _action(a)
        except RuntimeError:       # silinmiş nesne
            continue


def _action(a):
    _swap(a, "text", a.text(), a.setText)
    if a.toolTip() and a.toolTip() != a.text():
        _swap(a, "tip", a.toolTip(), a.setToolTip)
    m = a.menu()
    if m is not None:
        _swap(m, "title", m.title(), m.setTitle)
        _menu(m)


def _menu(m):
    _swap(m, "title", m.title(), m.setTitle)
    for a in m.actions():
        if a.menu() is not m:
            _action(a)


def _item_swap(it, setter_text, text_now, store: dict, key):
    src, last = store.get(key, (None, None))
    if src is None or text_now != last:
        src = text_now
    new = t(src) if _lang == "en" else src
    if new != text_now:
        setter_text(new)
    store[key] = (src, new)


def _table(tw):
    from PySide6.QtCore import Qt
    store = tw.property(_PROP) or {}
    if not isinstance(store, dict):
        store = {}
    for c in range(tw.columnCount()):
        h = tw.horizontalHeaderItem(c)
        if h is not None:
            _item_swap(h, h.setText, h.text(), store, f"h{c}")
    for r in range(tw.rowCount()):
        for c in range(tw.columnCount()):
            it = tw.item(r, c)
            if it is None:
                continue
            txt = it.text()
            if txt:
                _item_swap(it, it.setText, txt, store, f"{r}:{c}")
            tip = it.toolTip()
            if tip and tip != txt:
                _item_swap(it, it.setToolTip, tip, store, f"{r}:{c}:tip")
    tw.setProperty(_PROP, store)
    _ = Qt


def _tree(tw):
    store = tw.property(_PROP) or {}
    if not isinstance(store, dict):
        store = {}
    hi = tw.headerItem()
    for c in range(tw.columnCount()):
        _item_swap(hi, lambda v, c=c: hi.setText(c, v), hi.text(c), store, f"h{c}")
    stack = [tw.topLevelItem(i) for i in range(tw.topLevelItemCount())]
    k = 0
    while stack:
        it = stack.pop()
        for c in range(tw.columnCount()):
            if it.text(c):
                _item_swap(it, lambda v, it=it, c=c: it.setText(c, v), it.text(c), store, f"n{k}:{c}")
        k += 1
        stack += [it.child(i) for i in range(it.childCount())]
    tw.setProperty(_PROP, store)


class _Watcher:
    """İngilizce seçiliyken pencereleri gösterildiklerinde ve kısa aralıklarla çevirir
    (hesap sonrası doldurulan tablolar ve durum yazıları için)."""

    def __init__(self, app):
        from PySide6.QtCore import QObject, QEvent, QTimer

        class F(QObject):
            def eventFilter(self, obj, ev):  # noqa: N802
                if _lang == "en" and ev.type() == QEvent.Show and getattr(obj, "isWindow", None) and obj.isWindow():
                    retranslate(obj)
                return False
        self.f = F()
        app.installEventFilter(self.f)
        self.timer = QTimer()
        self.timer.setInterval(350)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.app = app

    def tick(self):
        if _lang != "en":
            return
        for w in self.app.topLevelWidgets():
            if w.isVisible():
                retranslate(w)


_watcher = None


def install(app):
    """Uygulama başında çağrılır: mesaj kutuları ve pencere takipçisi."""
    global _watcher
    if _watcher is None:
        _watcher = _Watcher(app)
        _patch_messagebox()


def _patch_messagebox():
    from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox
    for name in ("critical", "warning", "information", "question"):
        orig = getattr(QMessageBox, name)

        def wrap(*a, _orig=orig, **k):
            a = list(a)
            for i in (1, 2):
                if len(a) > i and isinstance(a[i], str):
                    a[i] = t(a[i])
            return _orig(*a, **k)
        setattr(QMessageBox, name, staticmethod(wrap))
    for name in ("getOpenFileName", "getSaveFileName", "getExistingDirectory"):
        orig = getattr(QFileDialog, name)

        def wrap(*a, _orig=orig, **k):
            a = list(a)
            for i in (1, 3):
                if len(a) > i and isinstance(a[i], str):
                    a[i] = t(a[i])
            return _orig(*a, **k)
        setattr(QFileDialog, name, staticmethod(wrap))
    _ = QInputDialog
