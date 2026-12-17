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
    quantities: list[int] = field(default_factory=lambda: [1, 10, 50, 100])


@dataclass
class Settings:
    prices: PriceBook = field(default_factory=default_pricebook)
    params: Params = field(default_factory=Params)
    mode: str = MODE_MANUAL
    samples: list[dict] = field(default_factory=list)   # kalibrasyon örnekleri
    last_material: str = ""

    def to_dict(self) -> dict:
        return {"version": 1, "prices": self.prices.to_dict(), "params": asdict(self.params),
                "mode": self.mode, "samples": self.samples, "last_material": self.last_material}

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
        return s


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
