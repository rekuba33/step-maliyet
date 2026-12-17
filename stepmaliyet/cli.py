"""Komut satırı: arayüzsüz analiz ve rapor (test ve toplu iş için)."""
import argparse
import sys

from . import settings as setmod
from .analysis import analyse_file


def main():
    ap = argparse.ArgumentParser(prog="stepmaliyet cli", description="STEP dosyasından maliyet tahmini")
    ap.add_argument("step")
    ap.add_argument("-m", "--malzeme", required=True, help="malzeme kodu, örn. C45, AL6061")
    ap.add_argument("-a", "--adet", type=int, default=10)
    ap.add_argument("--mod", choices=["manuel", "optimize"], default=None)
    ap.add_argument("--keskin", default="", help="keskin kalacak köşe numaraları, virgülle")
    ap.add_argument("--pdf")
    ap.add_argument("--xlsx")
    a = ap.parse_args()
    S = setmod.load()
    pa = analyse_file(a.step, S)
    for c in pa.rec.corners:
        c.keep_sharp = str(c.id) in a.keskin.split(",")
    ev = pa.evaluate(S, a.malzeme.upper(), a.adet, mode=a.mod)
    R = pa.rec
    print(f"Parça: {pa.name}  tip: {R.part_class}  ölçü: {R.extents.round(1).tolist()}  ham: {R.stock.label()}")
    print(f"Delik: {len(R.holes)}  dişli: {sum(1 for h in R.holes if h.thread)}  keskin köşe: {len(R.corners)}"
          f"  açılı yön: {len(R.angled_dirs)}  serbest yüzey: {R.freeform_area / 100:.1f} cm²")
    for r in ev.results:
        print(f"  {r.route.name:28s} {r.total_minutes:7.1f} dk  maliyet {r.unit_cost:10.2f} TL  teklif {r.unit_price:10.2f} TL")
    for o in ev.best.route.ops:
        print(f"     {o.machine:8s} {o.setup_no}  {o.name:30s} {o.detail:45s} {o.minutes:6.2f}")
    print("  adet tablosu:", ", ".join(f"{q}: {c:.0f} TL" for q, c, _ in ev.qty_table))
    if a.pdf or a.xlsx:
        from . import report
        ctx = report.ReportContext(pa, ev, S, a.malzeme.upper(), a.adet)
        if a.pdf:
            report.write_pdf(ctx, a.pdf)
        if a.xlsx:
            report.write_xlsx(ctx, a.xlsx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
