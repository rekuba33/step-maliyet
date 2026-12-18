"""Üretilebilirlik denetimi: parça talaşlı imalatla (CNC) üretilebilir mi?

Kontroller (hepsi modelden, internetsiz):
- kapalı iç boşluk (katı içinde ikinci kabuk): takım ulaşamaz;
- erişim yönü bulunamayan delikler;
- keskin kalması istenen iç köşeler (freze takımı radyus bırakır; tel erozyon gerekir);
- çok küçük iç radyus (takım çapı sınırı);
- çok ince et (titreşim, deformasyon);
- çok derin dar delik (L/D) ve serbest form yüzey oranı (5 eksen gerekir).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .i18n import num

CNC = "cnc"              # doğrudan CNC ile üretilebilir
CNC_EXTRA = "cnc_ek"     # CNC ile, ek proses / dikkat gerektirir
NOT_CNC = "degil"        # yalnız CNC ile üretilemez


@dataclass
class Check:
    status: str
    title: str
    items: list[tuple[str, str]] = field(default_factory=list)   # (seviye: ok/uyari/hata, metin)

    @property
    def is_cnc(self) -> bool:
        return self.status in (CNC, CNC_EXTRA)


def _shell_count(shape) -> int:
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID
    n_max = 0
    ex = TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        n = 0
        e2 = TopExp_Explorer(ex.Current(), TopAbs_SHELL)
        while e2.More():
            n += 1
            e2.Next()
        n_max = max(n_max, n)
        ex.Next()
    return n_max


def _min_wall(geom, limit: int = 120) -> float | None:
    """Düz yüzlerin merkezinden içe doğru et kalınlığı; en küçüğü."""
    try:
        from .measure import wall_thickness
    except Exception:  # noqa: BLE001
        return None
    best = None
    from OCP.gp import gp_Pnt
    faces = sorted([f for f in geom.faces if f.stype == "plane" and f.center is not None],
                   key=lambda f: -f.area)[:limit]
    for f in faces:
        try:
            r = wall_thickness(geom.shape, geom.face_shape(f.index), gp_Pnt(*map(float, f.center)))
        except Exception:  # noqa: BLE001
            continue
        if r is None:
            continue
        t = r[0] if isinstance(r, tuple) else r
        if t and t > 1e-3 and (best is None or t < best):
            best = t
    return best


def check(pa) -> Check:
    """PartAnalysis için üretilebilirlik."""
    R, G = pa.rec, pa.geom
    items: list[tuple[str, str]] = []
    hard = False
    extra = False
    try:
        shells = _shell_count(G.shape)
    except Exception:  # noqa: BLE001
        shells = 1
    if shells > 1:
        hard = True
        items.append(("hata", "Parçanın içinde kapalı boşluk var: takım ulaşamaz (döküm, 3B baskı ya da "
                              "parçayı bölüp kaynak/montaj gerekir)"))
    blind = [h for h in R.holes if not h.access]
    if blind:
        hard = True
        items.append(("hata", f"{len(blind)} deliğe dışarıdan erişim yönü bulunamadı"))
    sharp = [c for c in R.corners if c.keep_sharp]
    if sharp:
        extra = True
        items.append(("uyari", f"{len(sharp)} keskin iç köşe: frezeyle radyussuz olmaz, tel erozyon ek prosesi "
                               "hesaba katıldı"))
    open_sharp = [c for c in R.corners if not c.keep_sharp]
    if open_sharp:
        items.append(("ok", f"{len(open_sharp)} keskin iç köşe takım radyusuyla işlenecek (radyuslu kabul)"))
    if R.min_fillet is not None and R.min_fillet < 0.5:
        extra = True
        items.append(("uyari", f"En küçük iç radyus R{num(R.min_fillet, 2)} mm: Ø1 altı mikro takım gerekir"))
    deep = [h for h in R.holes if h.diameter > 0 and h.depth / h.diameter > 15]
    if deep:
        extra = True
        items.append(("uyari", f"{len(deep)} delik çok derin (L/D > 15): gun drill / derin delik delme gerekir"))
    if R.angled_dirs:
        items.append(("ok", f"{len(R.angled_dirs)} eğik erişim yönü: 4/5 eksen ya da açılı bağlama"))
    if R.freeform_area > 0.25 * max(G.area, 1e-9):
        items.append(("ok", "Serbest form yüzeyler: 3B / 5 eksen frezeleme"))
    if not hasattr(pa, "_min_wall_cache"):
        try:
            pa._min_wall_cache = _min_wall(G)
        except Exception:  # noqa: BLE001
            pa._min_wall_cache = None
    wall = pa._min_wall_cache
    if wall is not None:
        if wall < 0.5:
            extra = True
            items.append(("uyari", f"En ince et {num(wall, 2)} mm: titreşim ve deformasyon riski, "
                                   "hafif pasolarla işlenmeli"))
        else:
            items.append(("ok", f"En ince et {num(wall, 2)} mm"))
    for w in R.warnings:
        if not any(w in t for _, t in items):
            items.append(("uyari", w))
    if hard:
        return Check(NOT_CNC, "Bu Parça Yalnız CNC ile Üretilemez", items)
    if extra:
        return Check(CNC_EXTRA, "Bu Parça CNC ile Üretiliyor (Ek Proses / Dikkat Gerekli)", items)
    items.insert(0, ("ok", "Tüm yüzeyler ve delikler takımla erişilebilir"))
    return Check(CNC, "Bu Parça CNC ile Üretiliyor", items)
