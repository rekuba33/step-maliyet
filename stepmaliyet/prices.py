"""Fiyat verisi: malzemeler, tezgahlar, ek giderler ve txt dosyası okuma/yazma."""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field, asdict
from datetime import date
from importlib import resources
from pathlib import Path


def _num(text: str) -> float:
    """'1.234,5' / '1,25' / '1.25' gibi sayıları okur."""
    t = text.strip().replace(" ", "")
    if not t:
        raise ValueError("boş sayı")
    if "," in t and "." in t:
        # binlik ayırıcıyı at: son görülen ayırıcı ondalıktır
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    else:
        t = t.replace(",", ".")
    return float(t)


def _fmt(x: float) -> str:
    s = f"{x:.4f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


@dataclass
class Material:
    code: str
    name: str
    density: float          # g/cm3
    price: float            # birim fiyat
    unit: str = "TL/kg"     # TL/kg, USD/kg, EUR/kg
    machinability: float = 1.0


@dataclass
class Machine:
    code: str
    name: str
    rate: float             # saat ücreti
    unit: str = "TL/saat"
    setup_min: float = 45   # iş başına hazırlık (dk)
    clamp_min: float = 3    # bağlama başına (dk)
    factor: float = 1.0     # atölye katsayısı (süre çarpanı)


@dataclass
class Extra:
    code: str
    name: str
    amount: float
    unit: str = "TL/adet"   # TL/adet, TL/kg, TL/dm2


@dataclass
class PriceBook:
    currency: str = "USD"
    usd: float = 35.0
    eur: float = 37.0
    profit: float = 0.20
    scrap: float = 0.05
    materials: dict[str, Material] = field(default_factory=dict)
    machines: dict[str, Machine] = field(default_factory=dict)
    extras: dict[str, Extra] = field(default_factory=dict)
    bars: list[float] = field(default_factory=list)
    plates: list[float] = field(default_factory=list)
    source: str = "yerleşik örnek"

    # ---- para birimi -------------------------------------------------
    def to_tl(self, amount: float, unit: str) -> float:
        u = unit.upper()
        if u.startswith("USD"):
            return amount * self.usd
        if u.startswith("EUR"):
            return amount * self.eur
        return amount

    def from_tl(self, amount: float, cur: str) -> float:
        """TL tutarı verilen para birimine çevir (TL, USD, EUR)."""
        u = cur.upper()
        if u.startswith("USD"):
            return amount / self.usd if self.usd else amount
        if u.startswith("EUR"):
            return amount / self.eur if self.eur else amount
        return amount

    def convert(self, amount: float, src: str, dst: str) -> float:
        """Tutarı bir para biriminden diğerine kurla çevir."""
        return self.from_tl(self.to_tl(amount, src), dst)

    def material_tl_per_kg(self, code: str) -> float:
        m = self.materials[code]
        return self.to_tl(m.price, m.unit)

    def machine_tl_per_hour(self, code: str) -> float:
        m = self.machines[code]
        return self.to_tl(m.rate, m.unit)

    def copy(self) -> "PriceBook":
        return copy.deepcopy(self)

    # ---- json (ayar dosyası için) ------------------------------------
    def to_dict(self) -> dict:
        d = asdict(self)
        d["materials"] = [asdict(m) for m in self.materials.values()]
        d["machines"] = [asdict(m) for m in self.machines.values()]
        d["extras"] = [asdict(m) for m in self.extras.values()]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "PriceBook":
        pb = cls(
            currency=d.get("currency", "TL"), usd=d.get("usd", 35.0), eur=d.get("eur", 37.0),
            profit=d.get("profit", 0.2), scrap=d.get("scrap", 0.05),
            bars=list(d.get("bars", [])), plates=list(d.get("plates", [])),
            source=d.get("source", "kayıtlı ayarlar"),
        )
        for m in d.get("materials", []):
            pb.materials[m["code"]] = Material(**m)
        for m in d.get("machines", []):
            pb.machines[m["code"]] = Machine(**m)
        for m in d.get("extras", []):
            pb.extras[m["code"]] = Extra(**m)
        return pb


class PriceFileError(Exception):
    def __init__(self, errors: list[str], partial: PriceBook | None = None):
        super().__init__("\n".join(errors))
        self.errors = errors
        self.partial = partial


def sample_text() -> str:
    return resources.files("stepmaliyet.data").joinpath("fiyatlar_ornek.txt").read_text(encoding="utf-8")


def default_pricebook() -> PriceBook:
    pb = parse_text(sample_text())
    pb.source = "yerleşik fiyatlar (17.12.2026 piyasa araştırması)"
    return pb


def parse_file(path: str | Path, base: PriceBook | None = None) -> tuple[PriceBook, list[str]]:
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    pb, warnings = parse_text_lenient(text, base)
    pb.source = f"{Path(path).name} ({date.today().isoformat()})"
    return pb, warnings


def parse_text(text: str) -> PriceBook:
    pb, errors = parse_text_lenient(text, None)
    if errors:
        raise PriceFileError(errors, pb)
    return pb


def parse_text_lenient(text: str, base: PriceBook | None) -> tuple[PriceBook, list[str]]:
    """TXT dosyasını okur. `base` verilirse dosyada olmayan kalemler korunur
    (toplu güncelleme). Hatalı satırlar atlanır ve uyarı listesine yazılır."""
    pb = base.copy() if base is not None else PriceBook()
    errors: list[str] = []
    section = None
    for ln, line in enumerate(text.splitlines(), 1):
        s = line.split("#", 1)[0].strip() if not line.strip().startswith("#") else ""
        if not s:
            continue
        m = re.fullmatch(r"\[(.+)\]", s)
        if m:
            section = m.group(1).strip().upper().replace("İ", "I")
            continue
        try:
            if section == "GENEL":
                k, v = [x.strip() for x in s.split("=", 1)]
                k = k.upper()
                if k == "PARA_BIRIMI":
                    pb.currency = v
                elif k == "USD_KUR":
                    pb.usd = _num(v)
                elif k == "EUR_KUR":
                    pb.eur = _num(v)
                elif k == "KAR_ORANI":
                    pb.profit = _num(v)
                elif k == "FIRE_ORANI":
                    pb.scrap = _num(v)
                else:
                    errors.append(f"Satır {ln}: bilinmeyen ayar '{k}'")
            elif section == "MALZEME":
                f = [x.strip() for x in s.split(";")]
                if len(f) < 4:
                    raise ValueError("en az 4 alan gerekli (kod;ad;yoğunluk;fiyat)")
                code = f[0].upper()
                pb.materials[code] = Material(
                    code=code, name=f[1], density=_num(f[2]), price=_num(f[3]),
                    unit=f[4] if len(f) > 4 and f[4] else "TL/kg",
                    machinability=_num(f[5]) if len(f) > 5 and f[5] else 1.0)
            elif section == "TEZGAH":
                f = [x.strip() for x in s.split(";")]
                if len(f) < 3:
                    raise ValueError("en az 3 alan gerekli (kod;ad;saat ücreti)")
                code = f[0].upper()
                old = pb.machines.get(code)
                pb.machines[code] = Machine(
                    code=code, name=f[1], rate=_num(f[2]),
                    unit=f[3] if len(f) > 3 and f[3] else "TL/saat",
                    setup_min=_num(f[4]) if len(f) > 4 and f[4] else (old.setup_min if old else 45),
                    clamp_min=_num(f[5]) if len(f) > 5 and f[5] else (old.clamp_min if old else 3),
                    factor=_num(f[6]) if len(f) > 6 and f[6] else (old.factor if old else 1.0))
            elif section == "STOK_OLCULERI":
                k, v = [x.strip() for x in s.split("=", 1)]
                # liste için virgül = ayırıcı (ölçüler tam sayı mm yazılır)
                vals = sorted(float(x) for x in re.findall(r"\d+(?:\.\d+)?", v.replace(",", " ")))
                if k.upper() == "CUBUK":
                    pb.bars = vals
                elif k.upper() == "LAMA":
                    pb.plates = vals
            elif section == "EK_GIDER":
                f = [x.strip() for x in s.split(";")]
                if len(f) < 3:
                    raise ValueError("en az 3 alan gerekli (kod;ad;tutar)")
                code = f[0].upper()
                pb.extras[code] = Extra(code=code, name=f[1], amount=_num(f[2]),
                                        unit=f[3] if len(f) > 3 and f[3] else "TL/adet")
            else:
                errors.append(f"Satır {ln}: bölüm başlığı yok veya tanınmıyor")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Satır {ln}: okunamadı ({exc}) -> '{line.strip()}'")
    return pb, errors


def to_text(pb: PriceBook) -> str:
    """Güncel fiyatları txt formatında yazar (dışa aktarma)."""
    out = [f"# RS MAP (RS Maliyet Analiz Programı) - fiyat dosyası, {date.today().isoformat()} tarihinde programdan aktarıldı", "",
           "[GENEL]", f"PARA_BIRIMI = {pb.currency}", f"USD_KUR = {_fmt(pb.usd)}", f"EUR_KUR = {_fmt(pb.eur)}",
           f"KAR_ORANI = {_fmt(pb.profit)}", f"FIRE_ORANI = {_fmt(pb.scrap)}", "", "[MALZEME]",
           "# kod ; ad ; yoğunluk g/cm3 ; fiyat ; birim ; işlenebilirlik"]
    for m in pb.materials.values():
        out.append(f"{m.code} ; {m.name} ; {_fmt(m.density)} ; {_fmt(m.price)} ; {m.unit} ; {_fmt(m.machinability)}")
    out += ["", "[TEZGAH]", "# kod ; ad ; saat ücreti ; birim ; hazırlık dk ; bağlama dk ; atölye katsayısı"]
    for m in pb.machines.values():
        out.append(f"{m.code} ; {m.name} ; {_fmt(m.rate)} ; {m.unit} ; {_fmt(m.setup_min)} ; "
                   f"{_fmt(m.clamp_min)} ; {_fmt(m.factor)}")
    out += ["", "[STOK_OLCULERI]",
            "CUBUK = " + ",".join(_fmt(x) for x in pb.bars),
            "LAMA  = " + ",".join(_fmt(x) for x in pb.plates), "", "[EK_GIDER]", "# kod ; ad ; tutar ; birim"]
    for e in pb.extras.values():
        out.append(f"{e.code} ; {e.name} ; {_fmt(e.amount)} ; {e.unit}")
    return "\n".join(out) + "\n"
