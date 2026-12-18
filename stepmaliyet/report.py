"""PDF ve Excel teklif raporu."""
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date
from importlib import resources

from .process import MACHINE_NAMES


from . import money
from .i18n import t


def _ap(ws, row):
    """Excel satırı ekle; yazılar seçili dile çevrilir."""
    ws.append([t(v) if isinstance(v, str) else v for v in row])


def tl(x: float) -> str:
    return money.fmt(x)


def num(x: float, d: int = 1) -> str:
    from .i18n import num as _num
    return _num(x, d)


@dataclass
class ReportContext:
    part: object
    evaluation: object
    settings: object
    material: str
    qty: int
    image: str | None = None
    result: object = None        # seçili rota sonucu (yoksa en ucuz)

    @property
    def chosen(self):
        return self.result or self.evaluation.best


def _rows(ctx: ReportContext):
    pa, ev, st = ctx.part, ctx.evaluation, ctx.settings
    R, G = pa.rec, pa.geom
    mat = st.prices.materials[ctx.material]
    e = R.extents
    dims = f"Ø{num(e[0])} × {num(e[2])} mm" if R.part_class == "donel" else \
        f"{num(e[0])} × {num(e[1])} × {num(e[2])} mm"
    b = ctx.chosen
    info = [
        ("Parça", pa.name), ("Tarih", date.today().strftime("%d.%m.%Y")),
        ("Malzeme", f"{mat.name} ({mat.code})"), ("Adet", str(ctx.qty)),
        ("Tip", "Dönel" if R.part_class == "donel" else "Prizmatik"), ("Ölçüler", dims),
        ("Parça Ağırlığı", f"{num(G.volume / 1e6 * mat.density, 3)} kg"),
        ("Ham Parça", f"{R.stock.label()} ({num(b.material_kg, 3)} kg)"),
        ("Delik / Diş", f"{len(R.holes)} / {sum(1 for h in R.holes if h.thread)}"),
        ("Keskin İç Köşe", f"{len(R.corners)} (keskin kalacak: {pa.sharp_count()}, diğerleri "
                           f"R{num(st.params.min_corner_radius)} kabul)"),
        ("Fiyat Kaynağı", st.prices.source),
    ]
    cost = [("Hammadde", b.material_cost)]
    for m in b.machines:
        cost.append((f"{m.name} ({num(m.run_min)} dk)", m.run_cost))
    for m in b.machines:
        cost.append((f"{m.name} Hazırlık ({num(m.setup_min, 0)} dk ÷ {b.qty})", m.setup_cost / b.qty))
    cost += list(b.extras)
    routes = [(r.route.name, r.total_minutes, r.unit_cost, r.unit_price) for r in ev.results]
    ops = [(MACHINE_NAMES.get(o.machine, o.machine), o.setup_no, o.name, o.detail, o.minutes, o.tool)
           for o in b.route.ops]
    return info, cost, routes, ops


def write_xlsx(ctx: ReportContext, path: str):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    info, cost, routes, ops = _rows(ctx)
    ev = ctx.evaluation
    wb = Workbook()
    ws = wb.active
    ws.title = t("Özet")
    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="DDE3EC")
    _ap(ws, ["TEKLİF ÖZETİ"])
    ws.merge_cells("A1:C1")
    ws["A1"].font = Font(bold=True, size=16)
    ws["A1"].alignment = Alignment(horizontal="center")
    _ap(ws, [ctx.part.name])
    ws.merge_cells("A2:C2")
    ws["A2"].font = Font(bold=True, size=12)
    ws["A2"].alignment = Alignment(horizontal="center")
    _ap(ws, [])
    for k, v in info:
        _ap(ws, [k, v])
    _ap(ws, [])
    b = ctx.chosen
    _ap(ws, ["Maliyet Kırılımı (Rota: " + b.route.name + ")", f"{money.symbol()}/Parça"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    for k, v in cost:
        _ap(ws, [k, round(money.convert(v), 2)])
    _ap(ws, ["Birim Maliyet", round(money.convert(b.unit_cost), 2)])
    ws[ws.max_row][0].font = ws[ws.max_row][1].font = bold
    _ap(ws, ["Teklif Birim Fiyatı (Kâr Dahil)", round(money.convert(b.unit_price), 2)])
    ws[ws.max_row][0].font = ws[ws.max_row][1].font = bold
    _ap(ws, [])
    _ap(ws, ["Adet", "Birim Maliyet", "Teklif"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    for q, c, p in ev.qty_table_for(ctx.chosen.route.name):
        _ap(ws, [q, round(money.convert(c), 2), round(money.convert(p), 2)])
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 16
    for row in ws.iter_rows(min_col=2, max_col=3):
        for c in row:
            if isinstance(c.value, float):
                c.number_format = f'#,##0.00 "{money.symbol()}"'
                c.alignment = Alignment(horizontal="right")

    w2 = wb.create_sheet(t("Rotalar"))
    _ap(w2, ["Rota", "Süre dk/Parça", "Birim Maliyet", "Teklif"])
    for c in w2[1]:
        c.font, c.fill = bold, head
    for r in routes:
        _ap(w2, [r[0], round(r[1], 2), round(money.convert(r[2]), 2), round(money.convert(r[3]), 2)])
    w2.column_dimensions["A"].width = 34

    w3 = wb.create_sheet(t("İşlemler"))
    _ap(w3, ["Tezgah", "Bağlama", "İşlem", "Takım", "Ayrıntı", "dk/Parça"])
    for c in w3[1]:
        c.font, c.fill = bold, head
    for o in ops:
        _ap(w3, [o[0], o[1], o[2], o[5], o[3], round(o[4], 3)])
    _ap(w3, [])
    _ap(w3, ["Kullanılan Takımlar", ", ".join(ctx.chosen.route.tool_list())])
    for col, wd in zip("ABCDEF", (24, 9, 30, 34, 50, 10)):
        w3.column_dimensions[col].width = wd

    w4 = wb.create_sheet(t("Delikler"))
    _ap(w4, ["Çap mm", "Derinlik mm", "Diş", "Hatve", "Diş Boyu mm", "Tip"])
    for c in w4[1]:
        c.font, c.fill = bold, head
    for h in ctx.part.rec.holes:
        _ap(w4, [round(h.diameter, 2), round(h.depth, 2), h.thread or "", h.pitch or "",
                   round(h.thread_len, 1) if h.thread else "", "Boydan" if h.through else "Kör"])
    plan_rows = _control_plan(ctx)
    if plan_rows:
        w5 = wb.create_sheet(t("Kontrol Planı"))
        _ap(w5, plan_rows[0])
        for c in w5[1]:
            c.font, c.fill = bold, head
        for r in plan_rows[1:]:
            _ap(w5, r)
        for col, wd in zip("ABCDEFG", (5, 20, 20, 16, 30, 22, 30)):
            w5.column_dimensions[col].width = wd
    wb.save(path)


def _control_plan(ctx) -> list[list[str]]:
    """Teknik resim / PMI toleranslarından kontrol planı satırları."""
    dr = getattr(ctx.part, "drawing", None)
    if dr is None or not getattr(dr, "tols", None):
        return []
    from . import drawing as D
    rows = [["#", "Ölçü", "Tür", "Tolerans", "Model Özelliği", "Ölçüm Aleti", "Ek İşleme"]]
    for x in dr.tols:
        m = D.method_of(x)
        ex, why = D.extra_minutes(x)
        txt = x.text
        if x.kind == "gdt":          # simge yazı tipinde olmayabilir: tür sütunu adını verir
            txt = "".join(ch for ch in txt if ch not in D.GDT and ch != "/").strip() or txt
        rows.append([str(x.id), (f"{x.count}x " if x.count > 1 and not x.text.lower().startswith(f"{x.count}x") else "")
                     + txt, t(x.kind_name()), x.tol_text(), t(x.feature) if x.feature else "-",
                     t(D.METHODS[m][0]), f"{num(ex, 1)} dk · {t(why)}" if ex > 0 else "-"])
    return rows


def write_xlsx_many(ctxs: list[ReportContext], path: str):
    """Toplu Excel rapor: Özet sayfası ve her parça için ayrı sayfa."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="DDE3EC")
    sym = money.symbol()
    wb = Workbook()
    ws = wb.active
    ws.title = t("Özet")
    _ap(ws, [f"RS MAP – Toplu Teklif ({len(ctxs)} Parça)"])
    ws["A1"].font = Font(bold=True, size=14)
    _ap(ws, [])
    _ap(ws, ["Parça", "Malzeme", "Adet", "Rota", f"Birim Maliyet ({sym})", f"Teklif ({sym})",
               f"Toplam Teklif ({sym})"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    total = 0.0
    for c in ctxs:
        b = c.chosen
        _ap(ws, [c.part.name, c.material, c.qty, b.route.name, round(money.convert(b.unit_cost), 2),
                   round(money.convert(b.unit_price), 2), round(money.convert(b.unit_price * c.qty), 2)])
        total += b.unit_price * c.qty
    _ap(ws, ["Toplam", "", "", "", "", "", round(money.convert(total), 2)])
    for c in ws[ws.max_row]:
        c.font = bold
    for col, wd in zip("ABCDEFG", (30, 12, 8, 34, 18, 16, 20)):
        ws.column_dimensions[col].width = wd
    used = {"Özet"}
    for c in ctxs:
        info, cost, _routes, ops = _rows(c)
        name = "".join(ch for ch in c.part.name if ch not in "[]:*?/\\")[:28] or "Parça"
        base, k = name, 2
        while name in used:
            name = f"{base[:25]}_{k}"
            k += 1
        used.add(name)
        w = wb.create_sheet(name)
        for kk, v in info:
            _ap(w, [kk, v])
        _ap(w, [])
        _ap(w, [f"Maliyet Kırılımı (Rota: {c.chosen.route.name})", f"{sym}/Parça"])
        for x in w[w.max_row]:
            x.font, x.fill = bold, head
        for kk, v in cost:
            _ap(w, [kk, round(money.convert(v), 2)])
        _ap(w, ["Birim Maliyet", round(money.convert(c.chosen.unit_cost), 2)])
        _ap(w, ["Teklif Birim Fiyatı (Kâr Dahil)", round(money.convert(c.chosen.unit_price), 2)])
        _ap(w, [])
        _ap(w, ["Tezgah", "Bağlama", "İşlem", "Takım", "Ayrıntı", "dk/Parça"])
        for x in w[w.max_row]:
            x.font, x.fill = bold, head
        for o in ops:
            _ap(w, [o[0], o[1], o[2], o[5], o[3], round(o[4], 3)])
        _ap(w, ["Kullanılan Takımlar", ", ".join(c.chosen.route.tool_list())])
        for col, wd in zip("ABCDEF", (48, 30, 30, 34, 50, 10)):
            w.column_dimensions[col].width = wd
    wb.save(path)


def _fonts():
    """Rapor yazı tipi: IBM Plex Sans (kurumsal); simgeler için DejaVu yedek."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "RS" not in pdfmetrics.getRegisteredFontNames():
        base = resources.files("stepmaliyet.fonts")
        pdfmetrics.registerFont(TTFont("DejaVu", str(base.joinpath("DejaVuSans.ttf"))))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(base.joinpath("DejaVuSans-Bold.ttf"))))
        pdfmetrics.registerFont(TTFont("RS", str(base.joinpath("IBMPlexSans-Regular.ttf"))))
        pdfmetrics.registerFont(TTFont("RS-Semi", str(base.joinpath("IBMPlexSans-SemiBold.ttf"))))
        pdfmetrics.registerFont(TTFont("RS-Bold", str(base.joinpath("IBMPlexSans-Bold.ttf"))))
        from reportlab.lib.fonts import addMapping
        addMapping("RS", 0, 0, "RS")
        addMapping("RS", 1, 0, "RS-Bold")
        addMapping("RS", 0, 1, "RS")
        addMapping("RS", 1, 1, "RS-Bold")


_CMAP: set[int] | None = None


def _has_missing(text: str) -> bool:
    global _CMAP
    if _CMAP is None:
        from reportlab.pdfbase import pdfmetrics
        _fonts()
        _CMAP = set(pdfmetrics.getFont("RS").face.charToGlyph)
    return any(ord(c) > 127 and ord(c) not in _CMAP for c in text)


def _sym(text: str) -> str:
    """Plex'te olmayan simgeleri (⌀, ⌓, ⌖, ✓ ...) DejaVu ile yaz (Paragraph işaretlemesi)."""
    if not _has_missing(text):
        return text
    out = []
    for ch in text:
        if ord(ch) > 127 and ord(ch) not in _CMAP:
            out.append(f'<font name="DejaVu">{ch}</font>')
        else:
            out.append(ch)
    return "".join(out)


def _para(text, style, _no=False):
    from reportlab.platypus import Paragraph as _RP
    return _RP(_sym(text if _no else t(text)), style)


def _pdf_story(ctx: ReportContext, W):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    _fonts()
    info, cost, routes, ops = _rows(ctx)
    ev = ctx.evaluation
    h1 = ParagraphStyle("h1", fontName="RS-Bold", fontSize=18, leading=22, spaceAfter=2, alignment=1)
    hname = ParagraphStyle("hn", fontName="RS-Bold", fontSize=12, leading=15, spaceAfter=8, alignment=1,
                           textColor=colors.HexColor("#2f3b52"))
    h2 = ParagraphStyle("h2", fontName="RS-Bold", fontSize=11, leading=14, spaceBefore=6, spaceAfter=3,
                        keepWithNext=1)
    body = ParagraphStyle("b", fontName="RS", fontSize=9, leading=12)
    center = ParagraphStyle("c", parent=body, alignment=1)
    small = ParagraphStyle("s", fontName="RS", fontSize=7.5, leading=10, textColor=colors.grey)
    cell = ParagraphStyle("cell", fontName="RS", fontSize=8.5, leading=10.5)
    cell_bold = ParagraphStyle("cellb", parent=cell, fontName="RS-Bold")
    from reportlab.platypus import Paragraph as _RP

    def tbl(data, widths, right_cols=(), bold_last=0):
        data = [[t(c) if isinstance(c, str) else c for c in row] for row in data]
        data = [[_RP(_sym(_esc(c)), cell_bold if r == 0 else cell) if isinstance(c, str) and _has_missing(c) else c
                 for c in row] for r, row in enumerate(data)]
        tb = Table(data, colWidths=widths, repeatRows=1)
        st = [("FONTNAME", (0, 0), (-1, -1), "RS"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
              ("FONTNAME", (0, 0), (-1, 0), "RS-Bold"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE3EC")),
              ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C0CC")),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
        for c in right_cols:
            st.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
        for i in range(bold_last):
            st.append(("FONTNAME", (0, -1 - i), (-1, -1 - i), "RS-Bold"))
        tb.setStyle(TableStyle(st))
        return tb

    b = ctx.chosen
    s = [PartMark(ctx.part.name), _para("TEKLİF ÖZETİ", h1), _para(_esc(ctx.part.name), hname, _no=True),
         _para(f"Rota: <b>{b.route.name}</b> · Birim Maliyet <b>{tl(b.unit_cost)}</b> · "
                   f"Teklif Birim Fiyatı <b>{tl(b.unit_price)}</b> ({ctx.qty} adet)", center), Spacer(1, 4)]
    info_t = tbl([["Bilgi", ""]] + [[k, _para(v, body)] for k, v in info], [38 * mm, None])
    if ctx.image:
        try:
            img = Image(ctx.image, width=70 * mm, height=52 * mm, kind="proportional")
            s.append(Table([[img, info_t]], colWidths=[74 * mm, W - 74 * mm],
                           style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))
        except Exception:  # noqa: BLE001
            s.append(info_t)
    else:
        s.append(info_t)
    s.append(_para("Maliyet Kırılımı", h2))
    s.append(tbl([["Kalem", f"{money.symbol()}/Parça"]] + [[k, tl(v)] for k, v in cost]
                 + [["Birim Maliyet", tl(b.unit_cost)],
                    [f"Teklif Birim Fiyatı (Kâr %{num(ctx.settings.prices.profit * 100, 0)})",
                     tl(b.unit_price)]], [W - 40 * mm, 40 * mm], (1,), 2))
    s.append(_para(f"Adet Tablosu (Rota: {ctx.chosen.route.name})", h2))
    s.append(tbl([["Adet", "Birim Maliyet", "Teklif"]] + [[str(q), tl(c), tl(p)]
                                                         for q, c, p in ev.qty_table_for(ctx.chosen.route.name)],
                 [30 * mm, 45 * mm, 45 * mm], (0, 1, 2)))
    s.append(_para("Rota Karşılaştırması", h2))
    s.append(tbl([["Rota", "dk/Parça", "Birim Maliyet", "Teklif"]]
                 + [[r[0], num(r[1]), tl(r[2]), tl(r[3])] for r in routes],
                 [W - 105 * mm, 25 * mm, 40 * mm, 40 * mm], (1, 2, 3)))
    lo, hi = ev.low_high
    s.append(_para(f"Rotalar arası ortalama {tl(ev.average)}, aralık {tl(lo)} – {tl(hi)}.", body))
    plan_rows = _control_plan(ctx)
    if plan_rows:
        dr = ctx.part.drawing
        s.append(_para("Kontrol Planı (Teknik Resim Toleransları)", h2))
        pc = ParagraphStyle("pc", fontName="RS", fontSize=7.5, leading=9)
        pcb = ParagraphStyle("pcb", parent=pc, fontName="RS-Bold")
        data = [[_RP(_sym(_esc(c if r == 0 else c)), pcb if r == 0 else pc) for c in row]
                for r, row in enumerate([[t(c) for c in plan_rows[0]]] + plan_rows[1:])]
        ptb = Table(data, colWidths=[8 * mm, 24 * mm, 25 * mm, 23 * mm, None, 25 * mm, 31 * mm], repeatRows=1)
        ptb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE3EC")),
                                 ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C0CC")),
                                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
        s.append(ptb)
        gen = f"ISO 2768-{dr.general}" + ("" if dr.general_found else t(" (varsayılan)"))
        s.append(_para(f"Genel tolerans: {gen}. Ölçüm aleti tolerans aralığına ve geometrik tolerans türüne göre "
                       f"seçilmiştir; CMM ölçümü ilk parçada tam, sonra numune oranında maliyete eklenmiştir.", small))
    s.append(Spacer(1, 3))
    s.append(_para("Süreler talaş hacmi, işlenen alan ve delik ölçülerinden tahmin edilmiştir; takım yolu "
                       "(CAM) hesabı değildir. Keskin bırakılmış iç köşeler, işaretlenmedikçe minimum radyusla "
                       "işlenmiş kabul edilir.", small))
    return s


def _esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _flowable_base():
    from reportlab.platypus import Flowable
    return Flowable


class PartMark(_flowable_base()):
    """Görünmez işaret: bu sayfadan itibaren üst bilgideki parça adı."""

    def __init__(self, name: str):
        super().__init__()
        self.name = name
        self.width = self.height = 0

    def wrap(self, *a):
        return 0, 0

    def draw(self):
        self.canv._rs_part = self.name


def _numbered_canvas():
    """Sayfa şablonu: üstte logo + RS MAP, parça adı, tarih; altta Sayfa X / Y."""
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    try:
        logo = ImageReader(io.BytesIO(resources.files("stepmaliyet.data.icons").joinpath("app.png").read_bytes()))
    except Exception:  # noqa: BLE001
        logo = None
    today = date.today().strftime("%d.%m.%Y")

    class NumberedCanvas(Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._rs_part = ""
            self._pages = []

        def showPage(self):  # noqa: N802
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            n = len(self._pages)
            for st in self._pages:
                self.__dict__.update(st)
                self._decorate(n)
                Canvas.showPage(self)
            Canvas.save(self)

        def _decorate(self, n):
            w, h = self._pagesize
            self.saveState()
            x0, x1 = 16 * mm, w - 16 * mm
            top, bot = h - 9 * mm, h - 29 * mm           # başlık tablosu
            xa, xb = x0 + 56 * mm, x1 - 58 * mm            # sütun sınırları
            ym = (top + bot) / 2
            line = colors.HexColor("#8C97A8")
            self.setFillColor(colors.HexColor("#F4F6F9"))
            self.rect(x0, bot, x1 - x0, top - bot, stroke=0, fill=1)
            self.setStrokeColor(line)
            self.setLineWidth(0.6)
            self.rect(x0, bot, x1 - x0, top - bot, stroke=1, fill=0)
            self.line(xa, bot, xa, top)
            self.line(xb, bot, xb, top)
            self.line(xb, ym, x1, ym)
            # sol hücre: logo + ad
            if logo is not None:
                self.drawImage(logo, x0 + 2.5 * mm, bot + 2 * mm, 16 * mm, 16 * mm, mask="auto",
                               preserveAspectRatio=True)
            self.setFillColor(colors.HexColor("#1c2230"))
            self.setFont("RS-Bold", 15)
            self.drawString(x0 + 21 * mm, ym + 0.8 * mm, "RS MAP")
            self.setFont("RS", 7.5)
            self.setFillColor(colors.HexColor("#4a5468"))
            self.drawString(x0 + 21 * mm, ym - 4 * mm, t("RS Maliyet Analiz Programı"))
            # orta hücre: belge adı
            self.setFillColor(colors.HexColor("#1c2230"))
            self.setFont("RS-Bold", 12.5)
            self.drawCentredString((xa + xb) / 2, ym + 0.6 * mm, t("MALİYET ANALİZİ VE TEKLİF"))
            self.setFont("RS", 7.5)
            self.setFillColor(colors.HexColor("#4a5468"))
            self.drawCentredString((xa + xb) / 2, ym - 4.2 * mm, t("CNC Talaşlı İmalat"))
            # sağ hücreler: parça adı / tarih
            def cell(label, value, yc):
                self.setFont("RS", 7)
                self.setFillColor(colors.HexColor("#5a6478"))
                self.drawString(xb + 2.5 * mm, yc + 1.2 * mm, t(label))
                fs = 9.5
                maxw = x1 - xb - 5 * mm
                while fs > 6 and self.stringWidth(value, "RS-Semi", fs) > maxw:
                    fs -= 0.5
                self.setFont("RS-Semi", fs)
                self.setFillColor(colors.HexColor("#1c2230"))
                self.drawString(xb + 2.5 * mm, yc - 2.8 * mm, value)
            cell("Parça", self._rs_part or "-", ym + (top - ym) / 2)
            cell("Tarih", today, bot + (ym - bot) / 2)
            # alt bilgi
            self.setStrokeColor(colors.HexColor("#B8C0CC"))
            self.setLineWidth(0.5)
            self.line(x0, 12 * mm, x1, 12 * mm)
            self.setFont("RS", 7.5)
            self.setFillColor(colors.HexColor("#5a6478"))
            self.drawString(x0, 8 * mm, t("RS MAP (RS Maliyet Analiz Programı) ile hazırlanmıştır"))
            self.drawRightString(x1, 8 * mm, t(f"Sayfa {self._pageNumber} / {n}"))
            self.restoreState()

    return NumberedCanvas


def _doc(path, title):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate
    _fonts()
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=35 * mm,
                            bottomMargin=18 * mm, title=title, author="RS MAP – RS Maliyet Analiz Programı")
    return doc, A4[0] - 32 * mm


def write_pdf(ctx: ReportContext, path: str):
    doc, W = _doc(path, f"{ctx.part.name} teklif")
    doc.build(_pdf_story(ctx, W), canvasmaker=_numbered_canvas())


def write_pdf_many(ctxs: list[ReportContext], path: str):
    """Toplu rapor: her parça yeni sayfada, başta özet tablo."""
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, Spacer, Table, TableStyle
    _fonts()
    doc, W = _doc(path, t("Toplu teklif"))
    h1 = ParagraphStyle("h1", fontName="RS-Bold", fontSize=16, leading=20, spaceAfter=6)
    rows = [["Parça", "Malzeme", "Adet", "Rota", "Birim Maliyet", "Teklif", "Toplam Teklif"]]
    total = 0.0
    for c in ctxs:
        b = c.chosen
        rows.append([c.part.name, c.material, str(c.qty), b.route.name, tl(b.unit_cost), tl(b.unit_price),
                     tl(b.unit_price * c.qty)])
        total += b.unit_price * c.qty
    rows.append(["Toplam", "", "", "", "", "", tl(total)])
    rows = [[t(c) if isinstance(c, str) and i != 0 or r == 0 or c == "Toplam" else c for i, c in enumerate(row)]
            for r, row in enumerate(rows)]
    tb = Table(rows, colWidths=[None, 20 * mm, 12 * mm, 40 * mm, 25 * mm, 25 * mm, 28 * mm], repeatRows=1)
    tb.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "RS"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                           ("FONTNAME", (0, 0), (-1, 0), "RS-Bold"), ("FONTNAME", (0, -1), (-1, -1), "RS-Bold"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE3EC")),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C0CC")),
                           ("ALIGN", (2, 0), (2, -1), "RIGHT"), ("ALIGN", (4, 0), (-1, -1), "RIGHT")]))
    story = [PartMark(t(f"Toplu Teklif – {len(ctxs)} Parça")), _para(f"Toplu Teklif – {len(ctxs)} Parça", h1),
             Spacer(1, 4), tb]
    for c in ctxs:
        story.append(PageBreak())
        story += _pdf_story(c, W)
    doc.build(story, canvasmaker=_numbered_canvas())
