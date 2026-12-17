# STEP Maliyet – kullanım kılavuzu

STEP dosyasından hammadde, CNC işlem listesi, tezgah süreleri ve birim maliyet çıkaran, **internetsiz** çalışan masaüstü programı.

## Kurulum

1. `StepMaliyet-windows.zip` dosyasını bir klasöre açın.
2. `StepMaliyet\StepMaliyet.exe` dosyasını çalıştırın. Kurulum veya internet gerekmez.
   Windows "bilinmeyen yayımcı" uyarısı verirse *Ek bilgi → Yine de çalıştır* deyin.

## Bir parçanın maliyeti

1. **STEP aç** (Ctrl+O) ya da dosyayı pencereye sürükleyin.
2. **Malzeme** seçin. Malzeme her parça için hazır listeden elle seçilir; seçilmeden maliyet hesaplanmaz.
3. **Adet** ve gerekiyorsa **Ek işlemler**i (eloksal, galvaniz, ısıl işlem) seçin.
4. **Hesap modu**:
   - *Manuel / TXT değerleri*: Maliyetler sekmesindeki değerler aynen kullanılır.
   - *Optimize*: Kalibrasyon sekmesine girilen bilinen parçalardan öğrenilen tezgah katsayıları uygulanır.
5. Sonuç: önerilen (en ucuz) rota, birim maliyet, kâr dahil teklif, rotalar arası ortalama ve aralık, adet tablosu.
6. **İşlemler** sekmesinde tezgah ve bağlama bazında işlem listesi ve süreler görünür.
7. **PDF rapor** / **Excel rapor** ile teklifi kaydedin.

### 3B fare kontrolleri (CATIA düzeni)

| Hareket | Yapılış |
|---|---|
| Kaydır (öteleme) | Orta tuş basılı sürükle |
| Döndür | Orta tuş basılıyken sol (veya sağ) tuşa da bas, ikisi basılı sürükle |
| Yakınlaştır | Orta tuş basılıyken sol (veya sağ) tuşa bir kez tıkla bırak, orta tuş basılı yukarı sürükle = yakınlaş, aşağı = uzaklaş |
| Merkeze al | Orta tuşa tıkla (sürüklemeden) |
| Seçim | Sol tık (deliğe tıklayınca diş penceresi açılır) |

Ek olarak fare tekerleği imlecin olduğu noktaya yakınlaştırır (CATIA'da tekerlek yoktur; istenirse kapatılabilir).

Renkler: mavi saydam kutu ham parça, sarı yüzeyler delik, **mor** yüzeyler dişli delik, kırmızı çizgiler radyuslu kabul edilen köşe, yeşil çizgiler keskin kalacak köşe.

### İşlem ağacı

3B görüntünün solunda, görüntünün üzerinde duran bir işlem ağacı vardır:
Ham parça → proses → ara ürün → … → Bitmiş parça.

- **Durum kutularına** (ham, ara ürün, bitmiş) tıklayınca o hal 3B'de gösterilir. Ara ürün şekli temsilidir; yalnız tornalama adımlarından sonra hesaplanır.
- **Proses kutularında** programa ait temsili tezgah görseli, parça başı süre, bağlama sayısı, hazırlık süresi ve parça başı maliyet yazar. Tıklayınca sağdaki İşlemler sekmesinde o tezgahın satırları mavi seçilir ve diğer (optimum olmayan) rotalar listelenir; birini seçerseniz sağ taraf ve ağaç anında güncellenir.
- İmleç ağacın üzerindeyken tekerlek ağacı aşağı yukarı kaydırır. Başlıktaki *gizle* ağacı kapatır.

## Delikler ve dişler

Kılavuz matkabı çapındaki delikler otomatik olarak dişli kabul edilir (ör. Ø6,8 → M8×1,25). 3B'de her dişli deliğin yanında mor renkle `M8 × 1,25 – 12` (diş, hatve, diş boyu mm) yazar. *Diş etiketleri* kutusu ile gizlenebilir.

Program dişi yanlış okuduysa ya da STEP'te diş tanımlı değilse deliğe 3B'de tıklayın veya **Delikler / dişler** sekmesinde *Değiştir*e basın: standart metrik dişler (M1,6 … M36, kaba ve ince hatve) arasından seçin ya da *Dişsiz* yapın. Program bir deliği hiç tanımadıysa (listede yoksa) **Dişli delik ekle** düğmesine basın, 3B ekranda deliğin iç yüzeyine tıklayın: delik oluşturulur ve diş penceresi açılır (delik çapı kılavuz matkabı ya da diş üst çapı ise diş otomatik önerilir). Dişsiz okunan deliklerde satırdaki düğme **Diş tanımla** olarak görünür.

Diş boyu delik derinliğinden kısa olabilir (ör. 5 mm kör delikte 3 mm diş); matkap süresi delik derinliğiyle, kılavuz süresi diş boyuyla hesaplanır.

## Keskin iç köşeler

Tasarımda keskin bırakılmış iç köşeler, parmak frezenin bırakacağı **minimum radyusla** işlenmiş kabul edilir (varsayılan R3, Keskin köşeler sekmesinden değişir). Bunlar için ek bağlama, özel takım veya özel proses hesaplanmaz.

Bir köşenin gerçekten keskin kalması gerekiyorsa:
- **Keskin köşeler** sekmesinde *Keskin kalsın* kutusunu işaretleyin, ya da
- 3B ekranın altındaki **Keskin köşe seç** kutusunu açıp köşeye tıklayın (yeşile döner).

İşaretli her köşe için *Keskin iç köşe (erozyon)* ek gideri eklenir.

## Maliyetler sekmesi

Programın kullandığı bütün değerler burada görünür: kur, kâr ve fire oranı, malzeme fiyatları, tezgah saat ücretleri, hazırlık ve bağlama süreleri, atölye katsayıları, ek giderler, ham parça payları.

- Her satırın yanındaki **Değiştir** ile tek değeri elle değiştirin; **+ Yeni ekle** ile malzeme, tezgah veya ek gider ekleyin.
- **Kaydet**: güncel değerler saklanır, program bir sonraki açılışta bu değerlerle başlar.
- **Kayıtlıya dön**: kaydedilmemiş değişiklikleri geri alır. **Varsayılan değerler**: yerleşik örnek değerlere döner.
- **Maliyet girdisi yap (TXT)**: toplu güncelleme. Dosyada olan satırlar güncellenir, olmayanlar korunur. Okunamayan satırlar listelenir.
- **Örnek TXT indir**: biçimi gösteren örnek dosyayı kaydeder. İçini değiştirip tekrar okutabilirsiniz.
- **Güncel değerleri TXT'ye aktar**: ekrandaki değerleri TXT olarak kaydeder.

Her parça için TXT okutmak gerekmez; TXT yalnız toplu fiyat güncellemesi içindir.

### TXT biçimi

```
[GENEL]
USD_KUR = 35,00
KAR_ORANI = 0,20

[MALZEME]
# kod ; ad ; yoğunluk g/cm3 ; fiyat ; birim ; işlenebilirlik
C45 ; İmalat çeliği C45 ; 7,85 ; 1,10 ; USD/kg ; 0,65

[TEZGAH]
# kod ; ad ; saat ücreti ; birim ; hazırlık dk ; bağlama dk ; atölye katsayısı
DIK ; Dik İşleme Merkezi ; 1100 ; TL/saat ; 60 ; 4 ; 1,0
```

Tam örnek: `fiyatlar_ornek.txt`. Rota hesabında kullanılan tezgah kodları: `TORNA`, `CYTORNA`, `DIK`, `FREZE`, `BESEKSEN`.

## Kalibrasyon (optimize modu)

1. **Kalibrasyon** sekmesinde **Maliyet girdisi yap (bilinen parça)**'ya basın.
2. Gerçek maliyetini bildiğiniz parçanın STEP dosyasını, malzemesini, adedini ve birim maliyetini girin (kâr dahil fiyatsa kutuyu işaretleyin).
3. Program kendi tahminini gerçek maliyetle karşılaştırır. 1-2 parçada tüm tezgahlar için tek katsayı, 3 ve üzeri parçada tezgah başına katsayı öğrenir; parça sayısı arttıkça katsayılar daha serbest ayarlanır.
4. Örnekler otomatik kaydedilir. Kullanmak için Hesap modu: **Optimize**.

Tabloda her örnek için gerçek maliyet, manuel tahmin ve optimize tahmin; altta ortalama sapma görünür.

## Ayarların yeri

`%APPDATA%\StepMaliyet\ayarlar.json` (kaydedilen fiyatlar, parametreler, kalibrasyon örnekleri).

## Sınırlar (prototip)

- Süreler talaş hacmi, işlenen alan ve delik ölçülerinden tahmin edilir; takım yolu (CAM) veya G-kod üretilmez.
- Tolerans ve yüzey pürüzlülüğü STEP'ten okunmaz.
- Dişli delikler, delik çapı standart kılavuz matkap çapına uyuyorsa tanınır (M3–M24).
- Dosyada birden çok gövde varsa en büyüğü seçilir; üstteki listeden değiştirilebilir.
