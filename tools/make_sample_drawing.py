"""Örnek teknik resim (ornek_cepli_blok.pdf) üretir: ölçüler, toleranslar, GD&T, Ra.

Çalıştırma: python tools/make_sample_drawing.py  (FreeSerif GD&T simgeleri için gerekir)
"""
import os
import sys

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "stepmaliyet", "data", "ornekler", "ornek_cepli_blok.pdf")
pdfmetrics.registerFont(TTFont("T", os.path.join(ROOT, "stepmaliyet", "fonts", "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("G", "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"))

c = canvas.Canvas(OUT, pagesize=landscape(A4))
W, H = landscape(A4)
c.setTitle("ornek_cepli_blok - teknik resim")
c.setLineWidth(0.8)
c.rect(10 * mm, 10 * mm, W - 20 * mm, H - 20 * mm)
S = 1.4 * mm          # ölçek 1:1 → 1,6 mm/mm


def P(x, y):
    return x * mm, y * mm


def dim_h(x1, x2, y, text, ty=3):
    c.setLineWidth(0.3)
    c.line(x1 * mm, y * mm, x2 * mm, y * mm)
    c.setFont("T", 9)
    c.drawCentredString((x1 + x2) / 2 * mm, (y + 1.2) * mm, text)


def dim_v(x, y1, y2, text):
    c.setLineWidth(0.3)
    c.line(x * mm, y1 * mm, x * mm, y2 * mm)
    c.saveState()
    c.translate((x - 1.2) * mm, (y1 + y2) / 2 * mm)
    c.rotate(90)
    c.setFont("T", 9)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def fcf(x, y, sym, val, datums=""):
    """Geometrik tolerans çerçevesi."""
    cells = [sym, val] + ([datums] if datums else [])
    widths = [8, 18] + ([12] if datums else [])
    cx = x
    c.setLineWidth(0.4)
    for t, w in zip(cells, widths):
        c.rect(cx * mm, y * mm, w * mm, 6 * mm)
        c.setFont("G" if t == sym else "T", 10 if t == sym else 9)
        c.drawCentredString((cx + w / 2) * mm, (y + 1.7) * mm, t)
        cx += w


# üst görünüş 100 x 60, cep 40 x 25, M8 delik
ox, oy = 40, 92
L, B = 100 * 1.4, 60 * 1.4
c.setLineWidth(0.8)
c.rect(ox * mm, oy * mm, L * mm, B * mm)
c.rect((ox + 30 * 1.4) * mm, (oy + 20 * 1.4) * mm, 40 * 1.4 * mm, 25 * 1.4 * mm)
c.circle((ox + 40 * 1.4 - 30 * 1.4 + 70 * 1.4) * mm, (oy + 20 * 1.4) * mm, 3.4 * 1.4 * mm)
dim_h(ox, ox + L, oy + B + 10, "100 ±0,1")
dim_v(ox - 10, oy, oy + B, "60")
dim_h(ox + 30 * 1.4, ox + 70 * 1.4, oy + 20 * 1.4 + 25 * 1.4 + 4, "40 ±0,02")
dim_v(ox + 30 * 1.4 - 5, oy + 20 * 1.4, oy + 45 * 1.4, "25 +0,05/0")
c.setFont("T", 9)
c.drawString((ox + L - 28) * mm, (oy + 20 * 1.4 - 12) * mm, "M8 - 6H DELİK BOYU")
fcf(ox + L - 28, oy + 20 * 1.4 - 22, "⌖", "Ø0,1", "A B")
fcf(ox + 32 * 1.4, oy + 20 * 1.4 + 8, "⌓", "0,05", "A")
c.drawString((ox + 50 * 1.4) * mm, (oy + 38 * 1.4) * mm, "Ra 1,6")
# ön görünüş 100 x 20
fy = 50
c.setLineWidth(0.8)
c.rect(ox * mm, fy * mm, L * mm, 20 * 1.4 * mm)
c.setDash(2, 2)
c.rect((ox + 30 * 1.4) * mm, (fy + 8 * 1.4) * mm, 40 * 1.4 * mm, 12 * 1.4 * mm)
c.setDash()
dim_v(ox + L + 10, fy, fy + 32, "20 ±0,05")
dim_v(ox + 30 * 1.4 - 6, fy + 8 * 1.4, fy + 20 * 1.4, "12")
fcf(ox + 10, fy - 12, "⏥", "0,02")
c.setFont("T", 10)
c.drawString((ox + 60) * mm, (fy - 10) * mm, "A")
# genel notlar ve antet
c.setFont("T", 8)
notes = ["NOTLAR:", "1. Genel toleranslar ISO 2768-mK.", "2. Belirtilmeyen yüzeyler Ra 3,2.",
         "3. Keskin kenarlar 0,3x45° pah kırılacak."]
for i, t in enumerate(notes):
    c.drawString(230 * mm, (150 - i * 5) * mm, t)
tx, ty = W - 10 * mm - 110 * mm, 10 * mm
c.setLineWidth(0.6)
c.rect(tx, ty, 110 * mm, 30 * mm)
c.line(tx, ty + 15 * mm, tx + 110 * mm, ty + 15 * mm)
c.line(tx + 60 * mm, ty, tx + 60 * mm, ty + 30 * mm)
c.setFont("T", 7)
c.drawString(tx + 2 * mm, ty + 26 * mm, "PARÇA ADI")
c.drawString(tx + 62 * mm, ty + 26 * mm, "MALZEME")
c.drawString(tx + 2 * mm, ty + 11 * mm, "RESİM NO")
c.drawString(tx + 62 * mm, ty + 11 * mm, "ÖLÇEK")
c.setFont("T", 10)
c.drawString(tx + 2 * mm, ty + 19 * mm, "ornek_cepli_blok")
c.drawString(tx + 62 * mm, ty + 19 * mm, "AL6061-T6")
c.drawString(tx + 2 * mm, ty + 4 * mm, "RS-0001")
c.drawString(tx + 62 * mm, ty + 4 * mm, "1:1,4")
c.showPage()
c.save()
print(OUT)
