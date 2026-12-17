"""PDF ve Excel teklif raporu."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from importlib import resources

from .process import MACHINE_NAMES


def tl(x: float) -> str:
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} TL"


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


def _rows(ctx: ReportContext):
    pa, ev, st = ctx.part, ctx.evaluation, ctx.settings
    R, G = pa.rec, pa.geom
    mat = st.prices.materials[ctx.material]
    e = R.extents
    dims = f"Ø{num(e[0])} × {num(e[2])} mm" if R.part_class == "donel" else \
        f"{num(e[0])} × {num(e[1])} × {num(e[2])} mm"
    info = [
        ("Parça", pa.name), ("Tarih", date.today().strftime("%d.%m.%Y")),
        ("Malzeme", f"{mat.name} ({mat.code})"), ("Adet", str(ctx.qty)),
        ("Tip", "Dönel" if R.part_class == "donel" else "Prizmatik"), ("Ölçüler", dims),
        ("Parça ağırlığı", f"{num(G.volume / 1e6 * mat.density, 3)} kg"),
        ("Ham parça", f"{R.stock.label()} ({num(ev.best.material_kg, 3)} kg)"),
        ("Delik / diş", f"{len(R.holes)} / {sum(1 for h in R.holes if h.thread)}"),
        ("Keskin iç köşe", f"{len(R.corners)} (keskin kalacak: {pa.sharp_count()}, diğerleri "
                           f"R{num(st.params.min_corner_radius)} kabul)"),
        ("Hesap modu", "Optimize (kalibrasyon)" if ev.mode == "optimize" else "Manuel / TXT değerleri"),
        ("Fiyat kaynağı", st.prices.source),
    ]
    b = ev.best
    cost = [("Hammadde", b.material_cost)]
    for m in b.machines:
        cost.append((f"{m.name} ({num(m.run_min)} dk)", m.run_cost))
    for m in b.machines:
        cost.append((f"{m.name} hazırlık ({num(m.setup_min, 0)} dk ÷ {b.qty})", m.setup_cost / b.qty))
    cost += list(b.extras)
    routes = [(r.route.name, r.total_minutes, r.unit_cost, r.unit_price) for r in ev.results]
    ops = [(MACHINE_NAMES.get(o.machine, o.machine), o.setup_no, o.name, o.detail, o.minutes) for o in b.route.ops]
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
    ws.append(["STEP Maliyet – teklif özeti"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    for k, v in info:
        ws.append([k, v])
    ws.append([])
    ws.append(["Maliyet kırılımı (önerilen rota: " + ev.best.route.name + ")", "TL/parça"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    for k, v in cost:
        ws.append([k, round(v, 2)])
    ws.append(["Birim maliyet", round(ev.best.unit_cost, 2)])
    ws[ws.max_row][0].font = ws[ws.max_row][1].font = bold
    ws.append(["Teklif birim fiyatı (kâr dahil)", round(ev.best.unit_price, 2)])
    ws[ws.max_row][0].font = ws[ws.max_row][1].font = bold
    ws.append([])
    ws.append(["Adet", "Birim maliyet", "Teklif"])
    for c in ws[ws.max_row]:
        c.font, c.fill = bold, head
    for q, c, p in ev.qty_table:
        ws.append([q, round(c, 2), round(p, 2)])
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 16
    for row in ws.iter_rows(min_col=2, max_col=3):
        for c in row:
            if isinstance(c.value, float):
                c.number_format = '#,##0.00 "TL"'
                c.alignment = Alignment(horizontal="right")

    w2 = wb.create_sheet("Rotalar")
    w2.append(["Rota", "Süre dk/parça", "Birim maliyet", "Teklif"])
    for c in w2[1]:
        c.font, c.fill = bold, head
    for r in routes:
        w2.append([r[0], round(r[1], 2), round(r[2], 2), round(r[3], 2)])
    w2.column_dimensions["A"].width = 34

    w3 = wb.create_sheet("İşlemler")
    w3.append(["Tezgah", "Bağlama", "İşlem", "Ayrıntı", "dk/parça"])
    for c in w3[1]:
        c.font, c.fill = bold, head
    for o in ops:
        w3.append([o[0], o[1], o[2], o[3], round(o[4], 3)])
    for col, wd in zip("ABCDE", (24, 9, 30, 50, 10)):
        w3.column_dimensions[col].width = wd

    w4 = wb.create_sheet("Delikler")
    w4.append(["Çap mm", "Derinlik mm", "Diş", "Tip"])
    for c in w4[1]:
        c.font, c.fill = bold, head
    for h in ctx.part.rec.holes:
        w4.append([round(h.diameter, 2), round(h.depth, 2), h.thread or "", "boydan" if h.through else "kör"])
    wb.save(path)


def _fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        base = resources.files("stepmaliyet.fonts")
        pdfmetrics.registerFont(TTFont("DejaVu", str(base.joinpath("DejaVuSans.ttf"))))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(base.joinpath("DejaVuSans-Bold.ttf"))))


def write_pdf(ctx: ReportContext, path: str):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    _fonts()
    info, cost, routes, ops = _rows(ctx)
    ev = ctx.evaluation
    h1 = ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=16, leading=20, spaceAfter=6)
    h2 = ParagraphStyle("h2", fontName="DejaVu-Bold", fontSize=11, leading=14, spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("b", fontName="DejaVu", fontSize=9, leading=12)
    small = ParagraphStyle("s", fontName="DejaVu", fontSize=7.5, leading=10, textColor=colors.grey)

    def tbl(data, widths, right_cols=(), bold_last=0):
        t = Table(data, colWidths=widths, repeatRows=1)
        st = [("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
              ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE3EC")),
              ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C0CC")),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
        for c in right_cols:
            st.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
        for i in range(bold_last):
            st.append(("FONTNAME", (0, -1 - i), (-1, -1 - i), "DejaVu-Bold"))
        t.setStyle(TableStyle(st))
        return t

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title=f"{ctx.part.name} teklif")
    W = A4[0] - 32 * mm
    s = [Paragraph(f"Teklif özeti – {ctx.part.name}", h1),
         Paragraph(f"Önerilen rota: <b>{ev.best.route.name}</b> · Birim maliyet <b>{tl(ev.best.unit_cost)}</b> · "
                   f"Teklif birim fiyatı <b>{tl(ev.best.unit_price)}</b> ({ctx.qty} adet)", body), Spacer(1, 6)]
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
    s.append(Paragraph("Maliyet kırılımı", h2))
    s.append(tbl([["Kalem", "TL/parça"]] + [[k, tl(v)] for k, v in cost]
                 + [["Birim maliyet", tl(ev.best.unit_cost)],
                    [f"Teklif birim fiyatı (kâr %{num(ctx.settings.prices.profit * 100, 0)})",
                     tl(ev.best.unit_price)]], [W - 40 * mm, 40 * mm], (1,), 2))
    s.append(Paragraph("Adet tablosu", h2))
    s.append(tbl([["Adet", "Birim maliyet", "Teklif"]] + [[str(q), tl(c), tl(p)] for q, c, p in ev.qty_table],
                 [30 * mm, 45 * mm, 45 * mm], (0, 1, 2)))
    s.append(Paragraph("Rota karşılaştırması", h2))
    s.append(tbl([["Rota", "dk/parça", "Birim maliyet", "Teklif"]]
                 + [[r[0], num(r[1]), tl(r[2]), tl(r[3])] for r in routes],
                 [W - 105 * mm, 25 * mm, 40 * mm, 40 * mm], (1, 2, 3)))
    lo, hi = ev.low_high
    s.append(Paragraph(f"Rotalar arası ortalama {tl(ev.average)}, aralık {tl(lo)} – {tl(hi)}.", body))
    s.append(Paragraph("İşlem listesi (önerilen rota)", h2))
    s.append(tbl([["Tezgah", "Bğl.", "İşlem", "Ayrıntı", "dk"]]
                 + [[o[0], str(o[1]), o[2], Paragraph(o[3], body), num(o[4], 2)] for o in ops],
                 [34 * mm, 10 * mm, 42 * mm, W - 104 * mm, 18 * mm], (1, 4)))
    s.append(Spacer(1, 8))
    s.append(Paragraph("Süreler talaş hacmi, işlenen alan ve delik ölçülerinden tahmin edilmiştir; takım yolu "
                       "(CAM) hesabı değildir. Keskin bırakılmış iç köşeler, işaretlenmedikçe minimum radyusla "
                       "işlenmiş kabul edilir. STEP Maliyet ile hazırlanmıştır.", small))
    doc.build(s)
