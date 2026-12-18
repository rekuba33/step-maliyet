# RS MAP – RS Maliyet Analiz Programı (STEP Maliyet)

STEP dosyasından hammadde maliyeti, CNC işlem listesi, tezgah süreleri ve birim maliyet çıkaran internetsiz Windows masaüstü aracı (Python + OpenCascade + PySide6).

- Kullanım: [KULLANIM.md](KULLANIM.md)
- Windows paketi: her `main` gönderiminde GitHub Actions `StepMaliyet-windows.zip` üretir (Actions → son çalışma → Artifacts). `v*` etiketi atılınca Releases'e de eklenir.

## Geliştirme

```bash
python -m venv venv && venv/bin/pip install -r requirements.txt pytest
python -m stepmaliyet                       # arayüz
python -m stepmaliyet cli parca.step -m C45 -a 10 --pdf teklif.pdf
pytest -q
```

## Yapı

| Modül | Görev |
| --- | --- |
| `geometry.py` | STEP okuma, yüz/kenar bilgisi, içbükeylik, tesselasyon |
| `recognition.py` | dönel/prizmatik ayrımı, ham parça, delik/diş, erişim yönleri, keskin iç köşe |
| `process.py` | tezgah rotaları, işlem listesi, süre modeli |
| `cost.py` | hammadde + tezgah + hazırlık + ek gider maliyeti |
| `calibration.py` | bilinen maliyetli parçalardan tezgah katsayısı öğrenme |
| `prices.py` / `settings.py` | TXT fiyat dosyası, kalıcı ayarlar |
| `report.py` | PDF ve Excel teklif |
| `gui/` | ana pencere, 3B görüntü (OCC, CATIA fare düzeni), işlem ağacı katmanı, küçük resimler, diyaloglar |
| `stages.py` | işlem ağacı adımları ve ara ürün şekilleri |
| `threads.py` | standart metrik diş tablosu |

Örnek parçalar `stepmaliyet/data/ornekler/` altında; NIST dosyaları [NIST MBE PMI test modelleridir](https://www.nist.gov/el/systems-integration-division-73400/mbe-pmi-validation-and-conformance-testing/download-free-cad) (kamu malı).
