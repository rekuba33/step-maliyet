"""Kullanıcı ayarlarının kalıcı saklanması (Kaydet düğmesi).

Windows: %APPDATA%\\StepMaliyet\\ayarlar.json
Diğer:   ~/.config/StepMaliyet/ayarlar.json
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .prices import PriceBook, default_pricebook

SETTINGS_VERSION = 3
MODE_MANUAL = "manuel"      # manuel girilen / txt'den okunan fiyat ve katsayılar
MODE_OPTIMIZED = "optimize"  # kalibrasyon örneklerinden öğrenilen katsayılar


def config_dir() -> Path:
    env = os.environ.get("STEPMALIYET_CONFIG_DIR")
    if env:
        return Path(env)
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home())) / "StepMaliyet"
    return Path.home() / ".config" / "StepMaliyet"


@dataclass
class Params:
    """Hesap parametreleri (Maliyetler sekmesinde düzenlenir)."""
    min_corner_radius: float = 3.0     # keskin iç köşeler bu radyusla işlenmiş kabul edilir (mm)
    mill_allowance: float = 2.5        # prizmatik ham parça işleme payı, her yüz (mm)
    turn_allowance: float = 1.5        # dönel ham parça çap payı, yarıçapta (mm)
    face_allowance: float = 1.5        # alın payı, her uç (mm)
    chuck_allowance: float = 10.0      # aynaya bağlama payı (mm)
    saw_allowance: float = 3.0         # testere payı (mm)
    deburr_min: float = 2.0            # parça başı çapak/kontrol süresi (dk)
    rapid_ratio: float = 0.10          # boşta hareket oranı
    plate_mode: str = "otomatik"       # prizmatik ham: otomatik / standart (lama tablosu) / olcuye (kesilmiş plaka)
    plate_premium: float = 0.10        # ölçüye kesilmiş plaka için kg fiyatına ek (kesim ücreti), 0,10 = %10
    quantities: list[int] = field(default_factory=lambda: [1, 10, 50, 100])
    # takım aşınması / kırılması (karbür parmak freze, matkap, kılavuz)
    tool_base_usd: float = 8.0         # takım fiyatı = taban + çap × mm başı (USD)
    tool_usd_per_mm: float = 4.0
    tool_life_min: float = 120.0       # L/D <= 3 iken bir takımın kesme ömrü (dk)
    break_rate: float = 0.002          # L/D 3'te kesme dakikası başına kırılma olasılığı (6 mm takım)
    batch_size: int = 200              # bu adetten sonra hazırlık tekrarlanır (parti başına bağlama/sıfırlama)
    qc_usd_h: float = 25.0             # kalite kontrol (el aletleri) saat ücreti
    cmm_eur_h: float = 28.0            # CMM saat ücreti (operatör dahil, EUR; firma listesi 18.12.2026)
    hand_rate: float = 1.0             # toleranslı ölçülerin el aletiyle ölçülme oranı (1 = her parça)
    cmm_rate: float = 0.2              # CMM numune oranı (ilk parça her zaman ölçülür)


@dataclass
class Settings:
    prices: PriceBook = field(default_factory=default_pricebook)
    params: Params = field(default_factory=Params)
    mode: str = MODE_MANUAL
    samples: list[dict] = field(default_factory=list)   # kalibrasyon örnekleri
    last_material: str = ""
    currency: str = "USD"       # gösterim para birimi: TL, EUR, USD (varsayılan dolar)
    report_format: str = "pdf"  # rapor düğmesinin çıktısı: pdf veya xlsx
    theme: str = "acik"         # arayüz teması: acik / koyu
    language: str = "tr"        # arayüz dili: tr / en

    def __post_init__(self):
        migrate(self)

    def to_dict(self) -> dict:
        return {"version": SETTINGS_VERSION, "prices": self.prices.to_dict(), "params": asdict(self.params),
                "mode": self.mode, "samples": self.samples, "last_material": self.last_material,
                "currency": self.currency, "report_format": self.report_format, "theme": self.theme,
                "language": self.language}

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        s = cls()
        if "prices" in d:
            s.prices = PriceBook.from_dict(d["prices"])
        if "params" in d:
            known = {k: v for k, v in d["params"].items() if k in Params.__dataclass_fields__}
            s.params = Params(**known)
        s.mode = d.get("mode", MODE_MANUAL)
        s.samples = list(d.get("samples", []))
        s.last_material = d.get("last_material", "")
        s.currency = d.get("currency", "USD")
        if d.get("version", 1) < 2:
            s.currency = "USD"   # 0.3: varsayılan gösterim para birimi dolar
            _update_old_defaults(s.prices)
        if d.get("version", 1) < 3:
            _update_machine_rates(s.prices)
        s.report_format = d.get("report_format", "pdf")
        s.theme = d.get("theme", "acik")
        s.language = d.get("language", "tr") if d.get("language") in ("tr", "en") else "tr"
        migrate(s)
        return s


# 0.2'deki yerleşik örnek değerler: kullanıcı değiştirmediyse 17.12.2026 araştırma değerleriyle değişir
_OLD = {"usd": 35.0, "eur": 37.0,
        "materials": {"C45": 1.10, "S235": 0.90, "42CRMO4": 1.60, "OTOMAT": 1.20, "AISI304": 3.80, "AISI316": 4.60,
                      "AL6061": 4.20, "AL7075": 7.50, "AL5083": 4.00, "CUZN39": 8.00},
        "machines": {"TORNA": 900, "CYTORNA": 1400, "DIK": 1100, "FREZE": 700, "BESEKSEN": 2500},
        "extras": {"KESKIN_KOSE": 350, "CAPAK": 15, "ELOKSAL": 40, "GALVANIZ": 25, "ISIL": 30, "ALODIN": 30,
                   "PASIVASYON": 20}}


# 0.7.2'ye kadarki yerleşik saat ücretleri: kullanıcı değiştirmediyse firma listesindeki EUR değerlere geçer
_OLD_RATES = {"TORNA": 1250, "CYTORNA": 1800, "DIK": 1500, "BESEKSEN": 4000}


def _update_machine_rates(pb: PriceBook):
    new = default_pricebook().machines
    for code, old in _OLD_RATES.items():
        m = pb.machines.get(code)
        if m is not None and code in new and m.unit == "TL/saat" and abs(m.rate - old) < 1e-9:
            m.rate, m.unit = new[code].rate, new[code].unit


def _update_old_defaults(pb: PriceBook):
    new = default_pricebook()
    for key in ("usd", "eur"):
        if abs(getattr(pb, key) - _OLD[key]) < 1e-9:
            setattr(pb, key, getattr(new, key))
    for group, attr in (("materials", "price"), ("machines", "rate"), ("extras", "amount")):
        cur, ref = getattr(pb, group), getattr(new, group)
        for code, old in _OLD[group].items():
            x = cur.get(code)
            if x is not None and code in ref and abs(getattr(x, attr) - old) < 1e-9:
                setattr(x, attr, getattr(ref[code], attr))


def migrate(s: "Settings"):
    """Eski kayıtları güncel adlara/seçeneklere taşı; adlar büyük harfle başlar."""
    from .prices import Extra
    from .text import title
    pb = s.prices
    m = pb.machines.get("DIK")
    if m and m.name == "Dik İşleme Merkezi":
        m.name = "Dik İşleme"
    e = pb.extras.get("ELOKSAL")
    if e and e.name.strip().lower() == "eloksal":
        e.name = "Eloksal Kaplama"
    e = pb.extras.get("ISIL")
    if e and e.name.lower().startswith("islah"):
        e.name = "Isıl İşlem"
    for code, name, amount, unit in (("ALODIN", "Alodin Kaplama", 30, "TL/dm2"),
                                     ("PASIVASYON", "Pasivasyon", 20, "TL/dm2")):
        if code not in pb.extras:
            pb.extras[code] = Extra(code, name, amount, unit)
    for group in (pb.materials, pb.machines, pb.extras):
        for x in group.values():
            x.name = title(x.name)


def settings_path() -> Path:
    return config_dir() / "ayarlar.json"


def load() -> Settings:
    p = settings_path()
    if p.exists():
        try:
            return Settings.from_dict(json.loads(p.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001 - bozuk dosyada varsayılanla aç
            bak = p.with_suffix(".bozuk.json")
            p.replace(bak)
    return Settings()


def save(s: Settings) -> Path:
    p = settings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(s.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)
    return p


def save_key(key: str, value) -> Path:
    """Tek bir ayarı (ör. tema) hemen kaydeder; diğer kaydedilmemiş fiyat düzenlemelerine dokunmaz."""
    p = settings_path()
    try:
        d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else Settings().to_dict()
    except Exception:  # noqa: BLE001
        d = Settings().to_dict()
    d[key] = value
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)
    return p


def save_samples(samples: list[dict]) -> Path:
    """Yalnız kalibrasyon örneklerini kalıcı kaydeder (fiyat düzenlemelerine dokunmaz)."""
    p = settings_path()
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            d = Settings().to_dict()
    else:
        d = Settings().to_dict()
    d["samples"] = samples
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)
    return p


RECENT_MAX = 10


def recent_path() -> Path:
    return config_dir() / "son_dosyalar.json"


def load_recent() -> list[str]:
    try:
        return [x for x in json.loads(recent_path().read_text(encoding="utf-8")) if isinstance(x, str)][:RECENT_MAX]
    except Exception:  # noqa: BLE001 - yoksa ya da bozuksa boş liste
        return []


def add_recent(path: str) -> list[str]:
    """Son açılan dosyalar listesinin başına ekler ve kaydeder (ayarların Kaydet düğmesinden bağımsız)."""
    path = str(Path(path).resolve())
    items = [path] + [x for x in load_recent() if x != path]
    items = items[:RECENT_MAX]
    try:
        recent_path().parent.mkdir(parents=True, exist_ok=True)
        recent_path().write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return items
