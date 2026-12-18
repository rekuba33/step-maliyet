"""PDF ve Excel teklif raporu."""
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date
from importlib import resources

from .process import MACHINE_NAMES


from . import money


def tl(x: float) -> str:
    return money.fmt(x)


def num(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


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
    ws.title = "Özet"
    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="DDE3EC")
    ws.append(["TEKLİF ÖZETİ"])
    ws.merge_cells("A1:C1")
    ws["A1"].font = Font(bold=True, size=16)
    ws["A1"].alignment = Alignment(horizontal="center")
    ws.append([ctx.part.name])
    ws.merge_cells("A2:C2")
    ws["A2"].font = Font(bold=True, size=12)
    ws["A2"].alignment = Alignment(horizontal="center")
    ws.append([])
    for k, v in info:
        ws.append([k, v])
    ws.append([])
    b = ctx.chosen
    ws.append(["Maliyet Kırılımı (Rota: " + b.route.name + ")", f"{money.symbol()}/Parça"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    for k, v in cost:
        ws.append([k, round(money.convert(v), 2)])
    ws.append(["Birim Maliyet", round(money.convert(b.unit_cost), 2)])
    ws[ws.max_row][0].font = ws[ws.max_row][1].font = bold
    ws.append(["Teklif Birim Fiyatı (Kâr Dahil)", round(money.convert(b.unit_price), 2)])
    ws[ws.max_row][0].font = ws[ws.max_row][1].font = bold
    ws.append([])
    ws.append(["Adet", "Birim Maliyet", "Teklif"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    for q, c, p in ev.qty_table_for(ctx.chosen.route.name):
        ws.append([q, round(money.convert(c), 2), round(money.convert(p), 2)])
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 16
    for row in ws.iter_rows(min_col=2, max_col=3):
        for c in row:
            if isinstance(c.value, float):
                c.number_format = f'#,##0.00 "{money.symbol()}"'
                c.alignment = Alignment(horizontal="right")

    w2 = wb.create_sheet("Rotalar")
    w2.append(["Rota", "Süre dk/Parça", "Birim Maliyet", "Teklif"])
    for c in w2[1]:
        c.font, c.fill = bold, head
    for r in routes:
        w2.append([r[0], round(r[1], 2), round(money.convert(r[2]), 2), round(money.convert(r[3]), 2)])
    w2.column_dimensions["A"].width = 34

    w3 = wb.create_sheet("İşlemler")
    w3.append(["Tezgah", "Bağlama", "İşlem", "Takım", "Ayrıntı", "dk/Parça"])
    for c in w3[1]:
        c.font, c.fill = bold, head
    for o in ops:
        w3.append([o[0], o[1], o[2], o[5], o[3], round(o[4], 3)])
    w3.append([])
    w3.append(["Kullanılan Takımlar", ", ".join(ctx.chosen.route.tool_list())])
    for col, wd in zip("ABCDEF", (24, 9, 30, 34, 50, 10)):
        w3.column_dimensions[col].width = wd

    w4 = wb.create_sheet("Delikler")
    w4.append(["Çap mm", "Derinlik mm", "Diş", "Hatve", "Diş Boyu mm", "Tip"])
    for c in w4[1]:
        c.font, c.fill = bold, head
    for h in ctx.part.rec.holes:
        w4.append([round(h.diameter, 2), round(h.depth, 2), h.thread or "", h.pitch or "",
                   round(h.thread_len, 1) if h.thread else "", "Boydan" if h.through else "Kör"])
    wb.save(path)


def write_xlsx_many(ctxs: list[ReportContext], path: str):
    """Toplu Excel rapor: Özet sayfası ve her parça için ayrı sayfa."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="DDE3EC")
    sym = money.symbol()
    wb = Workbook()
    ws = wb.active
    ws.title = "Özet"
    ws.append([f"RS KMM – Toplu Teklif ({len(ctxs)} Parça)"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Parça", "Malzeme", "Adet", "Rota", f"Birim Maliyet ({sym})", f"Teklif ({sym})",
               f"Toplam Teklif ({sym})"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    total = 0.0
    for c in ctxs:
        b = c.chosen
        ws.append([c.part.name, c.material, c.qty, b.route.name, round(money.convert(b.unit_cost), 2),
                   round(money.convert(b.unit_price), 2), round(money.convert(b.unit_price * c.qty), 2)])
        total += b.unit_price * c.qty
    ws.append(["Toplam", "", "", "", "", "", round(money.convert(total), 2)])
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
            w.append([kk, v])
        w.append([])
        w.append([f"Maliyet Kırılımı (Rota: {c.chosen.route.name})", f"{sym}/Parça"])
        for x in w[w.max_row]:
            x.font, x.fill = bold, head
        for kk, v in cost:
            w.append([kk, round(money.convert(v), 2)])
        w.append(["Birim Maliyet", round(money.convert(c.chosen.unit_cost), 2)])
        w.append(["Teklif Birim Fiyatı (Kâr Dahil)", round(money.convert(c.chosen.unit_price), 2)])
        w.append([])
        w.append(["Tezgah", "Bağlama", "İşlem", "Takım", "Ayrıntı", "dk/Parça"])
        for x in w[w.max_row]:
            x.font, x.fill = bold, head
        for o in ops:
            w.append([o[0], o[1], o[2], o[5], o[3], round(o[4], 3)])
        w.append(["Kullanılan Takımlar", ", ".join(c.chosen.route.tool_list())])
        for col, wd in zip("ABCDEF", (48, 30, 30, 34, 50, 10)):
            w.column_dimensions[col].width = wd
    wb.save(path)


def _fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        base = resources.files("stepmaliyet.fonts")
        pdfmetrics.registerFont(TTFont("DejaVu", str(base.joinpath("DejaVuSans.ttf"))))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(base.joinpath("DejaVuSans-Bold.ttf"))))


def _pdf_story(ctx: ReportContext, W):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    _fonts()
    info, cost, routes, ops = _rows(ctx)
    ev = ctx.evaluation
    h1 = ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=18, leading=22, spaceAfter=2, alignment=1)
    hname = ParagraphStyle("hn", fontName="DejaVu-Bold", fontSize=12, leading=15, spaceAfter=8, alignment=1,
                           textColor=colors.HexColor("#2f3b52"))
    h2 = ParagraphStyle("h2", fontName="DejaVu-Bold", fontSize=11, leading=14, spaceBefore=8, spaceAfter=4,
                        keepWithNext=1)
    body = ParagraphStyle("b", fontName="DejaVu", fontSize=9, leading=12)
    center = ParagraphStyle("c", parent=body, alignment=1)
    small = ParagraphStyle("s", fontName="DejaVu", fontSize=7.5, leading=10, textColor=colors.grey)

    def tbl(data, widths, right_cols=(), bold_last=0):
        t = Table(data, colWidths=widths, repeatRows=1)
        st = [("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
              ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE3EC")),
              ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C0CC")),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
        for c in right_cols:
            st.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
        for i in range(bold_last):
            st.append(("FONTNAME", (0, -1 - i), (-1, -1 - i), "DejaVu-Bold"))
        t.setStyle(TableStyle(st))
        return t

    b = ctx.chosen
    s = [PartMark(ctx.part.name), Paragraph("TEKLİF ÖZETİ", h1), Paragraph(_esc(ctx.part.name), hname),
         Paragraph(f"Rota: <b>{b.route.name}</b> · Birim Maliyet <b>{tl(b.unit_cost)}</b> · "
                   f"Teklif Birim Fiyatı <b>{tl(b.unit_price)}</b> ({ctx.qty} adet)", center), Spacer(1, 6)]
    info_t = tbl([["Bilgi", ""]] + [[k, Paragraph(v, body)] for k, v in info], [38 * mm, None])
    if ctx.image:
        try:
            img = Image(ctx.image, width=70 * mm, height=52 * mm, kind="proportional")
            s.append(Table([[img, info_t]], colWidths=[74 * mm, W - 74 * mm],
                           style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))
        except Exception:  # noqa: BLE001
            s.append(info_t)
    else:
        s.append(info_t)
    s.append(Paragraph("Maliyet Kırılımı", h2))
    s.append(tbl([["Kalem", f"{money.symbol()}/Parça"]] + [[k, tl(v)] for k, v in cost]
                 + [["Birim Maliyet", tl(b.unit_cost)],
                    [f"Teklif Birim Fiyatı (Kâr %{num(ctx.settings.prices.profit * 100, 0)})",
                     tl(b.unit_price)]], [W - 40 * mm, 40 * mm], (1,), 2))
    s.append(Paragraph(f"Adet Tablosu (Rota: {ctx.chosen.route.name})", h2))
    s.append(tbl([["Adet", "Birim Maliyet", "Teklif"]] + [[str(q), tl(c), tl(p)]
                                                         for q, c, p in ev.qty_table_for(ctx.chosen.route.name)],
                 [30 * mm, 45 * mm, 45 * mm], (0, 1, 2)))
    s.append(Paragraph("Rota Karşılaştırması", h2))
    s.append(tbl([["Rota", "dk/Parça", "Birim Maliyet", "Teklif"]]
                 + [[r[0], num(r[1]), tl(r[2]), tl(r[3])] for r in routes],
                 [W - 105 * mm, 25 * mm, 40 * mm, 40 * mm], (1, 2, 3)))
    lo, hi = ev.low_high
    s.append(Paragraph(f"Rotalar arası ortalama {tl(ev.average)}, aralık {tl(lo)} – {tl(hi)}.", body))
    s.append(Spacer(1, 8))
    s.append(Paragraph("Süreler talaş hacmi, işlenen alan ve delik ölçülerinden tahmin edilmiştir; takım yolu "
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
    """Sayfa şablonu: üstte logo + RS KMM, parça adı, tarih; altta Sayfa X / Y."""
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
            top = h - 12 * mm
            if logo is not None:
                self.drawImage(logo, 16 * mm, top - 2.5 * mm, 9 * mm, 9 * mm, mask="auto",
                               preserveAspectRatio=True)
            self.setFont("DejaVu-Bold", 10)
            self.setFillColor(colors.HexColor("#1c2230"))
            self.drawString(27 * mm, top + 1 * mm, "RS KMM")
            self.setFont("DejaVu", 8)
            self.setFillColor(colors.HexColor("#5a6478"))
            self.drawRightString(w - 16 * mm, top + 3 * mm, self._rs_part or "")
            self.drawRightString(w - 16 * mm, top - 1 * mm, f"Tarih: {today}")
            self.setStrokeColor(colors.HexColor("#B8C0CC"))
            self.setLineWidth(0.5)
            self.line(16 * mm, top - 4 * mm, w - 16 * mm, top - 4 * mm)
            self.line(16 * mm, 12 * mm, w - 16 * mm, 12 * mm)
            self.drawString(16 * mm, 8 * mm, "RS KMM ile hazırlanmıştır")
            self.drawRightString(w - 16 * mm, 8 * mm, f"Sayfa {self._pageNumber} / {n}")
            self.restoreState()

    return NumberedCanvas


def _doc(path, title):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate
    _fonts()
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=22 * mm,
                            bottomMargin=18 * mm, title=title, author="RS KMM")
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
    doc, W = _doc(path, "Toplu teklif")
    h1 = ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=16, leading=20, spaceAfter=6)
    rows = [["Parça", "Malzeme", "Adet", "Rota", "Birim Maliyet", "Teklif", "Toplam Teklif"]]
    total = 0.0
    for c in ctxs:
        b = c.chosen
        rows.append([c.part.name, c.material, str(c.qty), b.route.name, tl(b.unit_cost), tl(b.unit_price),
                     tl(b.unit_price * c.qty)])
        total += b.unit_price * c.qty
    rows.append(["Toplam", "", "", "", "", "", tl(total)])
    t = Table(rows, colWidths=[None, 20 * mm, 12 * mm, 40 * mm, 25 * mm, 25 * mm, 28 * mm], repeatRows=1)
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                           ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"), ("FONTNAME", (0, -1), (-1, -1), "DejaVu-Bold"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE3EC")),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C0CC")),
                           ("ALIGN", (2, 0), (2, -1), "RIGHT"), ("ALIGN", (4, 0), (-1, -1), "RIGHT")]))
    story = [PartMark(f"Toplu Teklif – {len(ctxs)} Parça"), Paragraph(f"Toplu Teklif – {len(ctxs)} Parça", h1),
             Spacer(1, 4), t]
    for c in ctxs:
        story.append(PageBreak())
        story += _pdf_story(c, W)
    doc.build(story, canvasmaker=_numbered_canvas())
