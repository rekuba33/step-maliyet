"""Teknik resim (PDF) okuma, tolerans ayrıştırma, ölçüm metodu ve tolerans maliyeti.

Akış:
1. ``read_pdf``: PDF'in yazı katmanından metni ve her parçanın sayfadaki yerini alır (QtPdf, internetsiz).
2. ``parse``: metinden toleranslı ölçüleri bulur: ±, +/- sapma, ISO 286 geçme (Ø10 H7), diş (M8-6H),
   geometrik tolerans (⌓ 0,05 A), yüzey pürüzlülüğü (Ra 1,6), genel tolerans sınıfı (ISO 2768-m).
3. ``match``: ölçüleri modeldeki özelliklerle eşleştirir (delik çapı, dış ölçüler).
4. ``plan``: her ölçüye ölçüm aleti (kumpas, mikrometre, tampon mastar, komparatör, CMM...) ve
   ölçüm süresi; sıkı toleransa ek işleme süresi (raybalama, hassas pasolar).
5. ``quality_cost``: adet ve numune oranına göre parça başı ölçüm + ek işleme maliyeti.

Yazısı çizgi olarak basılmış PDF'lerde metin bulunamaz: kullanıcı ölçüleri tablodan elle ekler.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

# ------------------------------------------------------------------ ISO 286 / ISO 2768
_SIZES = [3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500]
_IT = {   # µm
    4: [3, 4, 4, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20],
    5: [4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27],
    6: [6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40],
    7: [10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63],
    8: [14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97],
    9: [25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155],
    10: [40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250],
    11: [60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400],
    12: [100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630],
    13: [140, 180, 220, 270, 330, 390, 460, 540, 630, 720, 810, 890, 970],
}
# mil temel sapmaları (µm): e, f, g üst sapma (negatif); k, m, n, p, r, s alt sapma (pozitif)
_FD = {
    "d": [-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210, -230],
    "e": [-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125, -135],
    "f": [-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68],
    "g": [-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20],
    "h": [0] * 13,
    "k": [0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5],
    "m": [2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23],
    "n": [4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40],
    "p": [6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68],
    "r": [10, 15, 19, 23, 28, 34, 41, 48, 63, 77, 94, 108, 126],
    "s": [14, 19, 23, 28, 35, 43, 59, 71, 92, 122, 170, 190, 232],
}
GENERAL = {   # ISO 2768-1 doğrusal ± (mm): 0,5-3 / 3-6 / 6-30 / 30-120 / 120-400 / 400-1000 / 1000-2000
    "f": [0.05, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5],
    "m": [0.1, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2],
    "c": [0.2, 0.3, 0.5, 0.8, 1.2, 2.0, 3.0],
    "v": [0.5, 0.5, 1.0, 1.5, 2.5, 4.0, 6.0],
}
_GEN_SIZES = [3, 6, 30, 120, 400, 1000, 2000]


def _idx(size: float) -> int:
    for i, s in enumerate(_SIZES):
        if size <= s:
            return i
    return len(_SIZES) - 1


def iso286(nominal: float, letter: str, grade: int) -> tuple[float, float] | None:
    """Geçme toleransı (alt, üst sapma, mm). Büyük harf delik, küçük harf mil."""
    g = max(4, min(13, grade))
    it = _IT[g][_idx(nominal)] / 1000.0
    low = letter.lower()
    if low == "js":
        return -it / 2, it / 2
    if low not in _FD:
        return None
    fd = _FD[low][_idx(nominal)] / 1000.0
    if low in "defgh":            # mil: es = fd, ei = es - IT
        es, ei = fd, fd - it
    else:                         # mil: ei = fd, es = ei + IT
        ei, es = fd, fd + it
    if letter.isupper():          # delik: EI = -es, ES = -ei
        return -es, -ei
    return ei, es


def general_tol(nominal: float, cls: str = "m") -> float:
    """ISO 2768-1 genel tolerans (±mm)."""
    tab = GENERAL.get(cls, GENERAL["m"])
    for i, s in enumerate(_GEN_SIZES):
        if nominal <= s:
            return tab[i]
    return tab[-1]


# ------------------------------------------------------------------ tolerans kaydı
GDT = {   # simge: (kod, Türkçe ad, datum gerekir mi)
    "⏤": ("straightness", "Doğrusallık"), "⏥": ("flatness", "Düzlemsellik"), "○": ("circularity", "Dairesellik"),
    "⌭": ("cylindricity", "Silindiriklik"), "⌒": ("profile_line", "Çizgi Profili"),
    "⌓": ("profile_surface", "Yüzey Profili"), "∠": ("angularity", "Açısallık"),
    "⟂": ("perpendicularity", "Diklik"), "⊥": ("perpendicularity", "Diklik"),
    "∥": ("parallelism", "Paralellik"), "//": ("parallelism", "Paralellik"),
    "⌖": ("position", "Konum"), "◎": ("concentricity", "Eş Merkezlilik"), "⌯": ("symmetry", "Simetri"),
    "↗": ("runout", "Salgı"), "⌰": ("total_runout", "Toplam Salgı"),
}
GDT_NAMES = {code: name for code, name in GDT.values()}

KINDS = {"lin": "Doğrusal Ölçü", "dia": "Çap", "fit": "Geçme (ISO 286)", "thread": "Diş", "gdt": "Geometrik Tolerans",
         "ra": "Yüzey Pürüzlülüğü"}

# ölçüm aletleri: ad, parça başı süre (sn)
METHODS = {
    "kumpas": ("Kumpas", 10),
    "mikrometre": ("Mikrometre", 20),
    "ic_mikrometre": ("İç Mikrometre", 30),
    "tampon": ("Tampon Mastar", 8),
    "catal": ("Çatal Mastar", 8),
    "dis_mastar": ("Diş Tampon Mastarı", 15),
    "komparator": ("Komparatör", 45),
    "puruz": ("Yüzey Pürüzlülük Cihazı", 40),
    "gorsel": ("Görsel Kontrol", 5),
    "cmm": ("CMM", 20),
}


@dataclass
class Tol:
    id: int
    text: str                              # resimdeki yazı
    kind: str                              # lin, dia, fit, thread, gdt, ra
    nominal: float | None = None
    lo: float = 0.0                        # alt sapma (mm)
    hi: float = 0.0                        # üst sapma (mm)
    gdt: str | None = None                 # geometrik tolerans kodu
    value: float | None = None             # GD&T değeri ya da Ra (µm)
    datums: str = ""
    count: int = 1                         # 4x gibi tekrar
    hole: bool | None = None               # delik (iç) mi
    page: int = 0
    rect: tuple[float, float, float, float] | None = None   # sayfadaki yeri (pt, sol üst köşe)
    feature: str = ""                      # eşleşen model özelliği (metin)
    hole_ids: list[int] = field(default_factory=list)
    method: str = ""                       # boşsa otomatik
    user: bool = False                     # kullanıcı ekledi / düzenledi
    source: str = "pdf"                    # pdf, pmi, el

    @property
    def band(self) -> float | None:
        """Toplam tolerans aralığı (mm); GD&T için değer, Ra için None."""
        if self.kind == "gdt":
            return self.value
        if self.kind == "ra":
            return None
        if self.kind == "thread":
            return 0.1
        return abs(self.hi - self.lo)

    def kind_name(self) -> str:
        if self.kind == "gdt" and self.gdt:
            return GDT_NAMES.get(self.gdt, "Geometrik Tolerans")
        return KINDS.get(self.kind, self.kind)

    def tol_text(self) -> str:
        from .i18n import num
        if self.kind == "gdt":
            return f"{num(self.value or 0, 3)} mm" + (f" | {self.datums}" if self.datums else "")
        if self.kind == "ra":
            return f"Ra {num(self.value or 0, 1)} µm"
        if self.kind == "thread":
            return self.text
        if abs(self.hi + self.lo) < 1e-9:
            return f"±{num(self.hi, 3)}"
        return f"{'+' if self.hi >= 0 else ''}{num(self.hi, 3)} / {'+' if self.lo > 0 else ''}{num(self.lo, 3)}"

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Tol":
        d = dict(d)
        if d.get("rect") is not None:
            d["rect"] = tuple(d["rect"])
        known = {f for f in Tol.__dataclass_fields__}
        return Tol(**{k: v for k, v in d.items() if k in known})


@dataclass
class Drawing:
    path: str = ""
    pages: int = 0
    text: list[str] = field(default_factory=list)   # sayfa metinleri
    general: str = "m"                               # ISO 2768 sınıfı
    general_found: bool = False
    tols: list[Tol] = field(default_factory=list)
    readable: bool = True                            # yazı katmanı var mı

    def next_id(self) -> int:
        return max((t.id for t in self.tols), default=0) + 1

    def to_dict(self) -> dict:
        return {"path": self.path, "general": self.general, "general_found": self.general_found,
                "tols": [t.to_dict() for t in self.tols]}

    @staticmethod
    def from_dict(d: dict) -> "Drawing":
        dr = Drawing(path=d.get("path", ""), general=d.get("general", "m"),
                     general_found=d.get("general_found", False))
        dr.tols = [Tol.from_dict(x) for x in d.get("tols", [])]
        return dr


# ------------------------------------------------------------------ ayrıştırma
_NUM = r"\d+(?:[.,]\d+)?"


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def _norm(s: str) -> str:
    return (s.replace("⌀", "Ø").replace("∅", "Ø").replace("ø", "Ø").replace("Φ", "Ø").replace("φ", "Ø")
            .replace("−", "-").replace("–", "-").replace("\u00a0", " "))


_P_COUNT = r"(?:(?P<cnt>\d+)\s*[xX×]\s*)?"
_RE = [
    # geometrik tolerans: simge [Ø]değer [datumlar]
    ("gdt", re.compile(r"(?P<sym>⏤|⏥|○|⌭|⌒|⌓|∠|⟂|⊥|∥|//|⌖|◎|⌯|↗|⌰)\s*\|?\s*(?P<dz>Ø)?\s*(?P<val>" + _NUM +
                       r")(?:\s*[MLⓂⓁ])?\s*\|?\s*(?P<dat>(?:[A-Z](?:\s*[-|]?\s*[A-Z]){0,2})(?![a-zA-Zçğıöşü]))?")),
    # diş: M8, M8x1,25, M10-6H
    ("thread", re.compile(_P_COUNT + r"(?P<m>M\s?" + _NUM + r"(?:\s*[xX×]\s*" + _NUM + r")?)(?:\s*-\s*(?P<cls>\d[a-hA-H]{1,2}))?")),
    # geçme: Ø10 H7, 25g6, Ø20 h6
    ("fit", re.compile(_P_COUNT + r"(?P<dz>Ø)?\s*(?P<nom>" + _NUM + r")\s*(?P<let>JS|js|[A-HJ-NP-Za-hj-np-z])(?P<gr>\d{1,2})(?![\d.,])")),
    # ± tolerans
    ("pm", re.compile(_P_COUNT + r"(?P<dz>Ø|R)?\s*(?P<nom>" + _NUM + r")\s*±\s*(?P<t>" + _NUM + r")")),
    # sapma: 25 +0,05/0 , 25 +0,05/-0,02 , 25 +0,1 -0,05 , 25 -0,02
    ("dev", re.compile(_P_COUNT + r"(?P<dz>Ø)?[ \t]*(?P<nom>" + _NUM + r")[ \t]*(?P<a>[+-][ \t]*" + _NUM + r"|0)[ \t]*(?:/|\s)\s*(?P<b>[+-]?[ \t]*" + _NUM + r")")),
    ("dev1", re.compile(_P_COUNT + r"(?P<dz>Ø)?[ \t]*(?P<nom>" + _NUM + r")[ \t]*(?P<a>[+-][ \t]*" + _NUM + r")(?![\d.,/])")),
    # yüzey pürüzlülüğü
    ("ra", re.compile(r"\bRa\s*(?P<v>" + _NUM + r")")),
]
_GEN = re.compile(r"ISO\s*2768\s*-?\s*(?P<c>[fmcvFMCV])", re.I)


def parse_text(text: str, page: int = 0, start_id: int = 1, locate=None) -> tuple[list[Tol], str | None]:
    """Metinden toleranslar ve genel tolerans sınıfı. locate(page, start, length) -> rect."""
    src = _norm(text)
    tols: list[Tol] = []
    used: list[tuple[int, int]] = []
    gen = None
    gm = _GEN.search(src)
    if gm:
        gen = gm.group("c").lower()
        used.append((gm.start(), gm.end()))
    # "Belirtilmeyen yüzeyler Ra 3,2" gibi genel notlar da Ra olarak alınır (genel)
    nid = start_id

    def free(a, b):
        return all(b <= u0 or a >= u1 for u0, u1 in used)

    for kind, rx in _RE:
        for m in rx.finditer(src):
            a, b = m.span()
            if not free(a, b):
                continue
            try:
                t = _make(kind, m, nid, src, a)
            except (ValueError, KeyError, TypeError, AttributeError):
                t = None
            if t is None:
                continue
            t.page = page
            if locate is not None:
                try:
                    t.rect = locate(page, a, b - a)
                except Exception:  # noqa: BLE001
                    t.rect = None
            used.append((a, b))
            tols.append(t)
            nid += 1
    tols.sort(key=lambda x: (x.page, x.rect[1] if x.rect else 0, x.rect[0] if x.rect else 0))
    for i, x in enumerate(tols):
        x.id = start_id + i
    return tols, gen


def _make(kind, m, nid, src, a):
    """Bir eşleşmeden tolerans kaydı (uygun değilse None)."""
    gd = m.groupdict()
    cnt = int(gd["cnt"]) if gd.get("cnt") else 1
    t = None
    if kind == "gdt":
        code = GDT[gd["sym"]][0]
        t = Tol(nid, " ".join(m.group(0).split()), "gdt", gdt=code, value=_f(gd["val"]),
                datums=(gd.get("dat") or "").replace(" ", ""))
    elif kind == "thread":
        mm = re.match(r"M\s?(" + _NUM + r")", gd["m"])
        t = Tol(nid, " ".join(m.group(0).split()), "thread", nominal=_f(mm.group(1)), count=cnt, hole=True)
    elif kind == "fit":
        nom = _f(gd["nom"])
        let, gr = gd["let"], int(gd["gr"])
        if let in ("x", "X") or nom <= 0 or gr > 13:
            return None
        dev = iso286(nom, let, gr)
        if dev is None:
            return None
        t = Tol(nid, " ".join(m.group(0).split()), "fit", nominal=nom, lo=dev[0] + 0.0, hi=dev[1] + 0.0, count=cnt,
                hole=let.isupper())
    elif kind == "pm":
        nom, tt = _f(gd["nom"]), _f(gd["t"])
        t = Tol(nid, " ".join(m.group(0).split()), "dia" if gd.get("dz") == "Ø" else "lin", nominal=nom, lo=-tt, hi=tt,
                count=cnt)
    elif kind in ("dev", "dev1"):
        nom = _f(gd["nom"])
        av = _f(re.sub(r"\s", "", gd["a"])) if gd["a"] != "0" else 0.0
        bv = _f(re.sub(r"\s", "", gd["b"])) if kind == "dev" else 0.0
        if abs(av) > max(1.0, nom * 0.2) or abs(bv) > max(1.0, nom * 0.2) or (av == 0 and bv == 0):
            return None
        t = Tol(nid, " ".join(m.group(0).split()), "dia" if gd.get("dz") == "Ø" else "lin", nominal=nom,
                lo=min(av, bv), hi=max(av, bv), count=cnt)
    elif kind == "ra":
        v = _f(gd["v"])
        if not 0.01 <= v <= 50:
            return None
        t = Tol(nid, " ".join(m.group(0).split()), "ra", value=v)
        pre = src[max(0, a - 40):a].lower()
        if "belirtilmeyen" in pre or "unless" in pre or "genel" in pre:
            t.feature = "Genel (Belirtilmeyen Yüzeyler)"
    return t


def read_pdf(path: str) -> Drawing:
    """PDF teknik resmi oku: sayfa metinleri, toleranslar ve yerleri."""
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtPdf import QPdfDocument
    if QCoreApplication.instance() is None:   # komut satırından çağrı
        QCoreApplication([])
    doc = QPdfDocument()
    doc.load(path)
    if doc.status() != QPdfDocument.Status.Ready:
        raise ValueError(f"PDF açılamadı: {path}")
    dr = Drawing(path=path, pages=doc.pageCount())

    def locate(page, start, length):
        r = doc.getSelectionAtIndex(page, start, length).boundingRectangle()
        return (r.x(), r.y(), r.width(), r.height())

    for p in range(doc.pageCount()):
        txt = doc.getAllText(p).text()
        dr.text.append(txt)
        tols, gen = parse_text(txt, p, dr.next_id(), locate)
        dr.tols += tols
        if gen and not dr.general_found:
            dr.general, dr.general_found = gen, True
    dr.readable = any(len(t.strip()) > 10 for t in dr.text)
    doc.close()
    return dr


def parse_one(text: str, tid: int = 0) -> Tol | None:
    """Kullanıcının yazdığı tek ölçü (örn. 'Ø10 H7', '25 ±0,02', '⌓ 0,05 A', 'Ra 0,8')."""
    tols, _ = parse_text(text, 0, tid or 1)
    if not tols:
        return None
    t = tols[0]
    t.id = tid
    t.user = True
    t.source = "el"
    return t


# ------------------------------------------------------------------ model eşleştirme
def match(dr: Drawing, pa) -> None:
    """Ölçüleri modeldeki özelliklerle eşleştir (delik çapı, dış ölçüler, dönel çaplar)."""
    if pa is None:
        return
    from .i18n import num
    R, G = pa.rec, pa.geom
    ext = sorted(float(e) for e in R.extents)
    outer = sorted({round(2 * f.radius, 3) for f in G.faces if f.stype == "cylinder" and f.radius and not f.internal})
    for t in dr.tols:
        if t.user and t.feature:
            continue
        if t.kind in ("gdt", "ra"):
            if t.kind == "gdt" and t.gdt == "position":
                t.feature = t.feature or "Delik Konumları"
            elif not t.feature:
                t.feature = "Yüzey"
            continue
        nom = t.nominal or 0.0
        t.hole_ids = []
        if t.kind == "thread":
            ids = [h.id for h in R.holes if h.thread and abs(_f(h.thread[1:].split("x")[0]) - nom) < 1e-6]
            t.hole_ids = ids
            t.feature = f"{len(ids)} Dişli Delik ({t.text})" if ids else "Eşleşmedi"
            continue
        holes = [h for h in R.holes if abs(h.diameter - nom) <= max(0.06, abs(t.hi) + abs(t.lo) + 0.02)]
        if holes and t.hole is not False:
            t.hole_ids = [h.id for h in holes]
            t.hole = True
            t.feature = f"{len(holes)} Delik Ø{num(nom, 2)}"
            continue
        if any(abs(d - nom) <= 0.06 for d in outer):
            t.hole = False
            t.feature = f"Dış Çap Ø{num(nom, 2)}"
            continue
        axes = ["X", "Y", "Z"]
        for i, e in enumerate(R.extents):
            if abs(float(e) - nom) <= 0.06:
                t.feature = f"Dış Ölçü {axes[i]} ({num(nom, 1)} mm)"
                t.hole = False
                break
        else:
            t.feature = t.feature or "İç Ölçü / Cep"
            if t.hole is None:
                t.hole = True


# ------------------------------------------------------------------ ölçüm metodu
def auto_method(t: Tol) -> str:
    band = t.band
    if t.kind == "ra":
        return "puruz" if (t.value or 0) < 3.2 else "gorsel"
    if t.kind == "thread":
        return "dis_mastar"
    if t.kind == "gdt":
        g, v = t.gdt, t.value or 0.0
        if g in ("flatness", "straightness", "parallelism", "perpendicularity"):
            return "komparator" if v >= 0.02 else "cmm"
        if g in ("circularity", "cylindricity", "runout", "total_runout"):
            return "komparator" if v >= 0.01 else "cmm"
        return "cmm"        # profil, konum, eş merkezlilik, simetri, açısallık
    if band is None:
        return "kumpas"
    if t.kind == "fit":
        if band < 0.008:
            return "cmm"
        return "tampon" if t.hole else "catal"
    if band >= 0.1:
        return "kumpas"
    if band >= 0.02:
        return "ic_mikrometre" if t.hole else "mikrometre"
    return "cmm"


def method_of(t: Tol) -> str:
    return t.method or auto_method(t)


def extra_minutes(t: Tol) -> tuple[float, str]:
    """Sıkı tolerans için ek işleme süresi (dk/parça, tekrar sayısı dahil) ve açıklama."""
    n = max(1, t.count, len(t.hole_ids) if t.hole_ids else 1)
    band = t.band
    if t.kind == "ra":
        v = t.value or 3.2
        if t.feature.startswith("Genel"):
            return 0.0, ""
        if v <= 0.4:
            return 3.0, "taşlama / parlatma"
        if v <= 0.8:
            return 1.5, "ince finiş pasosu (Ra 0,8)"
        if v <= 1.6:
            return 0.5, "finiş pasosu (Ra 1,6)"
        return 0.0, ""
    if t.kind == "thread":
        return 0.0, ""
    if t.kind == "gdt":
        v = t.value or 1.0
        if t.gdt == "position":
            return (0.3 * n if v <= 0.05 else 0.0), "hassas konumlama (tek bağlama)"
        if v < 0.01:
            return 3.0, "taşlama / lepleme"
        if v < 0.02:
            return 1.0, "hassas finiş"
        if v < 0.05:
            return 0.4, "finiş pasosu"
        return 0.0, ""
    if band is None:
        return 0.0, ""
    if t.hole and t.kind in ("fit", "dia"):
        if band <= 0.010:
            return 1.0 * n, "hassas bara ile işleme"
        if band <= 0.03:
            return 0.4 * n, "raybalama"
        if band <= 0.06:
            return 0.2 * n, "ince delik finişi"
        return 0.0, ""
    if band < 0.01:
        return 2.0 * n, "taşlama"
    if band < 0.02:
        return 1.0 * n, "hassas finiş pasosu"
    if band < 0.05:
        return 0.5 * n, "finiş pasosu"
    return 0.0, ""


@dataclass
class QualityPlan:
    hand_sec: float = 0.0          # el aletleriyle ölçüm (sn/parça)
    cmm_sec: float = 0.0           # CMM ölçüm (sn/parça, yükleme dahil)
    cmm_features: int = 0
    cmm_program_min: float = 0.0   # CMM programlama (dk/iş)
    extra_min: float = 0.0         # ek işleme (dk/parça)
    rows: list = field(default_factory=list)   # (tol, method, sn, ek_dk, açıklama)

    @property
    def empty(self) -> bool:
        return not self.rows


def plan(dr: Drawing | None) -> QualityPlan:
    q = QualityPlan()
    if dr is None:
        return q
    for t in dr.tols:
        m = method_of(t)
        sec = METHODS[m][1] * max(1, t.count, len(t.hole_ids) if t.hole_ids else 1)
        if t.kind == "ra" and t.feature.startswith("Genel"):
            sec = METHODS[m][1]
        if m == "cmm":
            q.cmm_sec += sec
            q.cmm_features += max(1, t.count)
        else:
            q.hand_sec += sec
        ex, why = extra_minutes(t)
        q.extra_min += ex
        q.rows.append((t, m, sec, ex, why))
    if q.cmm_features:
        q.cmm_sec += 180.0          # parça yükleme, hizalama
        q.cmm_program_min = 20.0 + 2.0 * q.cmm_features
    return q


def inspected_count(qty: int, rate: float) -> int:
    """İlk parça tam, kalanlar numune oranında ölçülür."""
    qty = max(1, int(qty))
    return min(qty, 1 + math.ceil((qty - 1) * max(0.0, min(1.0, rate))))


def quality_cost(qp: QualityPlan, qty: int, params, prices, machine_tl_h: float) -> list[tuple[str, float]]:
    """Parça başı maliyet satırları (TL)."""
    if qp.empty:
        return []
    qty = max(1, int(qty))
    out = []
    qc_tl_h = prices.to_tl(params.qc_usd_h, "USD")
    cmm_tl_h = prices.to_tl(params.cmm_usd_h, "USD")
    n_hand = inspected_count(qty, params.hand_rate)
    n_cmm = inspected_count(qty, params.cmm_rate)
    hand = qp.hand_sec / 3600 * qc_tl_h * n_hand / qty
    cmm = (qp.cmm_sec / 3600 * cmm_tl_h * n_cmm + qp.cmm_program_min / 60 * cmm_tl_h) / qty if qp.cmm_features else 0.0
    if hand > 0:
        out.append(("Ölçüm ve Kontrol (El Aletleri)", hand))
    if cmm > 0:
        out.append(("CMM Ölçümü (Programlama Dahil)", cmm))
    if qp.extra_min > 0:
        out.append(("Hassas İşleme (Tolerans / Yüzey)", qp.extra_min / 60 * machine_tl_h))
    return out


# ------------------------------------------------------------------ STEP PMI (AP242)
def read_pmi(path: str) -> list[Tol]:
    """STEP dosyasındaki anlamsal PMI (boyut ve geometrik toleranslar). Yoksa boş liste."""
    out: list[Tol] = []
    try:   # yalnız AP242 başlıklı dosyalar (PMI taşıyabilen); diğerlerinde ikinci okuma yapılmaz
        with open(path, "rb") as fh:
            head = fh.read(6000).decode("latin-1", "ignore").upper()
        if "AP242" not in head and "MANAGED_MODEL_BASED_3D_ENGINEERING" not in head:
            return out
    except OSError:
        return out
    try:
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPCAFControl import STEPCAFControl_Reader
        from OCP.TCollection import TCollection_ExtendedString
        from OCP.TDF import TDF_LabelSequence
        from OCP.TDocStd import TDocStd_Document
        from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_Dimension, XCAFDoc_GeomTolerance
        doc = TDocStd_Document(TCollection_ExtendedString("pmi"))
        r = STEPCAFControl_Reader()
        r.SetGDTMode(True)
        r.SetNameMode(True)
        if r.ReadFile(str(path)) != IFSelect_RetDone or not r.Transfer(doc):
            return out
        tool = XCAFDoc_DocumentTool.DimTolTool_s(doc.Main())
        nid = 1
        labs = TDF_LabelSequence()
        tool.GetDimensionLabels(labs)
        for i in range(1, labs.Length() + 1):
            obj = XCAFDoc_Dimension.Set_s(labs.Value(i)).GetObject()
            tname = str(obj.GetType())
            if "Angular" in tname or "Presentation" in tname:
                continue
            try:
                nom = float(obj.GetValue())
            except Exception:  # noqa: BLE001
                continue
            lo = hi = 0.0
            try:
                if obj.IsDimWithPlusMinusTolerance():
                    lo, hi = -abs(float(obj.GetLowerTolValue())), abs(float(obj.GetUpperTolValue()))
            except Exception:  # noqa: BLE001
                pass
            if lo == 0 and hi == 0:
                continue
            dia = "Diameter" in tname
            txt = f"{'Ø' if dia else ''}{nom:g} ±{hi:g}" if abs(hi + lo) < 1e-9 else \
                f"{'Ø' if dia else ''}{nom:g} +{hi:g}/{lo:g}"
            out.append(Tol(nid, txt.replace(".", ","), "dia" if dia else "lin", nominal=nom, lo=lo, hi=hi,
                           source="pmi"))
            nid += 1
        labs = TDF_LabelSequence()
        tool.GetGeomToleranceLabels(labs)
        names = {"Flatness": "flatness", "Straightness": "straightness", "Circularity": "circularity",
                 "Cylindricity": "cylindricity", "ProfileOfLine": "profile_line",
                 "ProfileOfSurface": "profile_surface", "Angularity": "angularity",
                 "Perpendicularity": "perpendicularity", "Parallelism": "parallelism", "Position": "position",
                 "Concentricity": "concentricity", "Coaxiality": "concentricity", "Symmetry": "symmetry",
                 "CircularRunout": "runout", "TotalRunout": "total_runout"}
        for i in range(1, labs.Length() + 1):
            obj = XCAFDoc_GeomTolerance.Set_s(labs.Value(i)).GetObject()
            tname = str(obj.GetType()).split("_")[-1]
            code = names.get(tname)
            if not code:
                continue
            v = float(obj.GetValue())
            sym = next((k for k, (c, _) in GDT.items() if c == code), "")
            if v <= 0:                     # değer modelde okunamadı: tipik değer, kullanıcı düzeltebilir
                v = 0.05
            out.append(Tol(nid, f"{sym} {v:g}".replace(".", ","), "gdt", gdt=code, value=v, source="pmi"))
            nid += 1
    except Exception:  # noqa: BLE001
        return out
    return out
