# RS MAP (RS Maliyet Analiz Programı) – Kullanım Kılavuzu

STEP dosyasından hammadde, CNC işlem listesi, kullanılan takımlar, tezgah süreleri ve birim maliyet çıkaran, **internetsiz** çalışan masaüstü programı.

## Kurulum

Her sürüm üç biçimde çıkar:

- **Kurulum sihirbazı:** `RS-MAP-Kurulum-<sürüm>.exe` (aşağıda *Kurulum Sihirbazı*).
- **Kurulumsuz tek exe:** `RS-MAP-<sürüm>-Kurulumsuz.exe`. İstediğiniz yere koyup çift tıklayın; kurulum, yönetici izni ve internet gerekmez. Her açılışta önce kendini geçici klasöre açtığı için ilk görüntü birkaç saniye (yavaş diskte 10-20 sn) gecikebilir.
- **Kurulumsuz klasör:** `RS-MAP-windows.zip` dosyasını bir klasöre açıp `RS-MAP\RS-MAP.exe` dosyasını çalıştırın. Tek exe'den hızlı açılır.

   Windows "bilinmeyen yayımcı" uyarısı verirse *Ek bilgi → Yine de çalıştır* deyin.

## Menüler

| Menü | İçerik |
|---|---|
| **Dosya** | Yeni Maliyet Analizi (yeni sekme), STEP Aç, Maliyet Analizi Aç, Son Açılan Dosyalar, Kaydet, Farklı Kaydet, Rapor Oluştur, Toplu Rapor Oluştur, Sekmeyi Kapat, Çıkış |
| **Ayarlar** | Maliyetler, Kalibrasyon (tüm parçalar için ortak), Rapor Çıktı Formatı (PDF / Excel), Para Birimi (TL / Euro / Dolar), Tema, Ayarları Kaydet |
| **Görünüm** | Sığdır, Ön, Arka, Sol, Sağ, Üst, Alt, İzometrik |

### Birden fazla parça

*Dosya → Yeni Maliyet Analizi* yeni bir sekme açar; o sekmeye *Dosya → STEP Aç* ile parça yüklenir. Sekmeler arasında gezerek parçaları kapatmadan karşılaştırabilirsiniz.
*Kaydet* analizi (STEP yolu, malzeme, adet, ek işlemler, seçili rota, diş düzenlemeleri, keskin köşeler) `.smaliyet` dosyasına yazar; *Maliyet Analizi Aç* ile geri açılır. STEP dosyası aynı yerde durmalıdır.

### Rapor

Her sekmenin sağ altındaki **Rapor Oluştur** düğmesi seçili rotanın raporunu verir. Varsayılan PDF'tir; Excel için *Ayarlar → Rapor Çıktı Formatı → Excel*.
*Dosya → Toplu Rapor Oluştur* açılan pencerede seçtiğiniz sekmeleri tek dosyada toplar: PDF'te başta özet tablo, sonra her parça ayrı sayfa; Excel'de Özet sayfası ve her parça ayrı sayfa. Rapor düğmeleri her zaman *Ayarlar → Rapor Çıktı Formatı*'ndaki formatta (PDF veya Excel) çıktı verir.

### Para birimi

Hesaplar TL ile yapılır; tutarlar varsayılan olarak **Dolar** gösterilir, *Ayarlar → Para Birimi* ile TL veya Euro seçilebilir (kurlar Maliyetler penceresinde). Malzeme, tezgah ve ek gider fiyatlarını girerken her satırın **para birimini** (USD / EUR / TL) ayrıca seçebilirsiniz; örneğin alüminyumun kg fiyatını dolar olarak yazın, program kurdan çevirir. Maliyetler penceresindeki çevrilmiş sütun (ör. EUR/saat) seçili gösterim para birimindedir; **Değiştir** penceresinde para birimini değiştirince yazan tutar da kura göre çevrilir (1500 TL/saat → EUR seçilince 27,21).

Yerleşik fiyatlar 17.12.2026 piyasa araştırmasıdır (kaynaklar örnek TXT dosyasının başında). Kendi tedarikçi fiyatlarınızla güncelleyin.

## Bir parçanın maliyeti

1. **STEP Aç** (Ctrl+O) ya da dosyayı boş ekrandaki karta (veya pencereye) sürükleyin. Karta gelen dosya hemen açılmaz: ikonun altındaki çizgi dolar ve yeşil tikli **Aç** düğmesi çıkar. Teknik resmi de eklemek isterseniz diğer karta bırakın, ikisi de yüklenince birlikte açılır; beklemek istemezseniz **Aç**a basın.
2. STEP açılınca 3B ekranda yalnız model görünür; analiz henüz yapılmaz. Dosyada birden çok katı (montaj) varsa önce **Katı Seçimi** penceresi açılır: ürün ağacında her katının yanında onay kutusu vardır (hepsi seçili gelir), **Hepsini Seç** / **Hepsini Kaldır** düğmeleri vardır; Tamam'a basınca yalnız seçili katılar kalır.
3. **Malzeme** (varsayılan Alüminyum 6061), **Adet** ve gerekiyorsa **Ek İşlemler**i (Eloksal Kaplama, Galvaniz, Isıl İşlem, Alodin Kaplama, Pasivasyon) seçin, sonra sağ alttaki **Analiz Et**'e basın. Analizden önce **Rapor Oluştur** gri ve kapalıdır.
4. **Hesap Modu**:
   - *Manuel / TXT Değerleri*: Maliyetler penceresindeki değerler aynen kullanılır.
   - *Optimize*: Kalibrasyon penceresine girilen bilinen parçalardan öğrenilen tezgah katsayıları uygulanır.
5. Sonuç: önerilen (en ucuz) rota, birim maliyet, kâr dahil teklif, rotalar arası ortalama ve aralık, adet tablosu.
6. **İşlemler** sekmesinde tezgah, bağlama, işlem, **takım** (ör. 12'lik ve 6'lık parmak freze, Ø6,8 matkap + M8 kılavuz) ve süreler görünür; üstte rotada kullanılan takımların listesi vardır. Kaba freze çapı parça boyutuna, ince freze çapı en küçük iç radyusa göre seçilir.

### 3B fare kontrolleri (CATIA düzeni)

| Hareket | Yapılış |
|---|---|
| Kaydır (öteleme) | Orta tuş basılı sürükle |
| Döndür | Orta tuş basılıyken sağ tuşa da bas, ikisi basılı sürükle |
| Yakınlaştır | Orta tuş basılıyken sağ tuşa bir kez tıkla bırak, orta tuş basılı yukarı sürükle = yakınlaş, aşağı = uzaklaş |
| Merkeze al | Orta tuşa tıkla (sürüklemeden) |
| Seçim | Sol tık (deliğe tıklayınca diş penceresi açılır) |

Fare tekerleği 3B görüntüde bir şey yapmaz (CATIA'daki gibi); yalnız işlem ağacını kaydırır.

Renkler: mavi saydam kutu ham parça, sarı yüzeyler delik, **mor** yüzeyler dişli delik, kırmızı çizgiler radyuslu kabul edilen köşe, yeşil çizgiler keskin kalacak köşe.

### İşlem ağacı

3B görüntünün solunda, görüntünün üzerinde duran bir işlem ağacı vardır:
Ham parça → proses → ara ürün → … → Bitmiş parça.

- **Durum kutularına** (ham, ara ürün, bitmiş) tıklayınca o hal 3B'de gösterilir. Ara ürün şekli temsilidir; yalnız tornalama adımlarından sonra hesaplanır.
- **Proses kutularında** programa ait temsili tezgah görseli, parça başı süre, bağlama sayısı, hazırlık süresi ve parça başı maliyet yazar. Tıklayınca sağdaki İşlemler sekmesinde o tezgahın satırları mavi seçilir ve diğer (optimum olmayan) rotalar listelenir; birini seçerseniz sağ taraf ve ağaç anında güncellenir.
- İmleç ağacın üzerindeyken tekerlek ağacı aşağı yukarı kaydırır. Başlıktaki *gizle* ağacı kapatır.

## Delikler ve dişler

Kılavuz matkabı çapındaki delikler otomatik olarak dişli kabul edilir (ör. Ø6,8 → M8×1,25). 3B'de her dişli deliğin yanında mor renkle `M8 × 1,25 – 12` (diş, hatve, diş boyu mm) yazar. *Diş etiketleri* kutusu ile gizlenebilir.

Program dişi yanlış okuduysa ya da STEP'te diş tanımlı değilse deliğe 3B'de tıklayın veya **Delikler / Dişler** sekmesinde *Değiştir*e basın: standart metrik dişler (M1,6 … M36, kaba ve ince hatve) arasından seçin ya da *Dişsiz* yapın. Program bir deliği hiç tanımadıysa (listede yoksa) **Dişli Delik Ekle** düğmesine basın, 3B ekranda deliğin iç yüzeyine tıklayın: delik oluşturulur ve diş penceresi açılır (delik çapı kılavuz matkabı ya da diş üst çapı ise diş otomatik önerilir). Dişsiz okunan deliklerde satırdaki düğme **Diş Tanımla** olarak görünür. Tabloda bir satır seçince o delik 3B'de mavi yanar (gerekirse bitmiş parçaya geçilir).

Diş boyu delik derinliğinden kısa olabilir (ör. 5 mm kör delikte 3 mm diş); matkap süresi delik derinliğiyle, kılavuz süresi diş boyuyla hesaplanır.

## Keskin iç köşeler

Tasarımda keskin bırakılmış iç köşeler, parmak frezenin bırakacağı **minimum radyusla** işlenmiş kabul edilir (varsayılan R3, Keskin köşeler sekmesinden değişir). Bunlar için ek bağlama, özel takım veya özel proses hesaplanmaz.

Bir köşenin gerçekten keskin kalması gerekiyorsa:
- **Keskin Köşeler** sekmesinde *Keskin Kalsın* kutusunu işaretleyin, ya da
- 3B ekranın altındaki **Keskin Köşe Seç** düğmesine basın; 3B ekranın sağ üstünde yeşil **✓** düğmesi belirir, ne yapmanız gerektiği sarı kutuda yazar. Köşelere tıklayın (yeşile döner). Bitince **✓** düğmesine basın.
- Yanlış ya da fazla seçtiyseniz **Keskin Köşe Seç**'e tekrar basın, seçili köşeye tekrar tıklayın: seçim kalkar (elle eklenen köşe tamamen silinir). Sonra yine **✓** ile bitirin.
- Program bir iç köşeyi tanımadıysa (listede yoksa) **Keskin Köşe Seç** açıkken o iç köşenin kenarına tıklayın ya da Keskin Köşeler sekmesindeki **Köşe Ekle** düğmesini kullanın: köşe "Elle Eklendi" olarak listeye girer ve keskin kalacak sayılır. Yalnız içe doğru birleşen kenarlar kabul edilir.

İşaretli her köşe için *Keskin iç köşe (erozyon)* ek gideri eklenir.

## Maliyetler (Ayarlar → Maliyetler)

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

## Kalibrasyon (Ayarlar → Kalibrasyon)

1. *Ayarlar → Kalibrasyon* penceresinde **Maliyet Girdisi Yap (Bilinen Parça)**'ya basın.
2. Gerçek maliyetini bildiğiniz parçanın STEP dosyasını, malzemesini, **sipariş adedini** ve tutarını girin. Tutar **Toplam Sipariş Tutarı** (örn. 100 adet toplam 8000 $) ya da **Birim Fiyat** olabilir; para birimini (USD / EUR / TL) yanında seçin. Kâr dahil fiyatsa kutuyu işaretleyin.
   Farklı adetlerde örnekler (örn. A: 100 adet 8000 $, B: 2 adet 2000 $) girilirse program **hazırlık katsayısını** da öğrenir; böylece adet tablosunun eğimi (az adette birim fiyatın ne kadar yüksek olduğu) gerçek tekliflerinize uyar.
3. Program kendi tahminini gerçek maliyetle karşılaştırır. 1-2 parçada tüm tezgahlar için tek katsayı, 3 ve üzeri parçada tezgah başına katsayı öğrenir; parça sayısı arttıkça katsayılar daha serbest ayarlanır.
4. Örnekler otomatik kaydedilir. Kullanmak için Hesap modu: **Optimize**.

Tabloda her örnek için gerçek maliyet, manuel tahmin ve optimize tahmin; altta ortalama sapma görünür.

## Ayarların yeri

`%APPDATA%\StepMaliyet\ayarlar.json` (kaydedilen fiyatlar, parametreler, kalibrasyon örnekleri).

## Sınırlar (prototip)

- Süreler talaş hacmi, işlenen alan ve delik ölçülerinden tahmin edilir; takım yolu (CAM) veya G-kod üretilmez.
- Tolerans ve yüzey pürüzlülüğü STEP'ten okunmaz.
- Dişli delikler, delik çapı standart kılavuz matkap çapına uyuyorsa tanınır (M3–M24).
- Ara ürün görselleri temsilidir: işlem sırasına göre ham parçadan, alın/blok halinden ve bitmiş parçadan CAD ile kurulur (delikler delindikleri işlemden sonra görünür).


## Dil (Türkçe / English)

*Ayarlar → Dil / Language* menüsünden **Türkçe** ya da **English** seçilir. İngilizcede menüler, düğmeler, tablolar, işlem ağacı, ölçü pencereleri, soru pencereleri ve PDF/Excel raporları İngilizce olur; sayılar İngilizce biçimde (1,234.50) yazılır. Seçim hemen kaydedilir.

## Maliyet Kırılımı Sekmesi

Seçili rotanın maliyet kalemleri (hammadde, tezgah süreleri, hazırlık payı, ek giderler, kâr) ve adet tablosu ayrı sekmededir. Adet tablosu da **seçili rotayı** izler; rotayı işlem ağacından ya da rota tablosundan değiştirince ikisi birlikte güncellenir. İşlem ağacındaki proses kutularında yazan **Tezgah** tutarı yalnız o tezgahın işleme ve hazırlık payıdır; hammadde ve ek giderler dahil değildir.

## Ham Malzeme: Standart Lama ya da Ölçüye Kesilmiş Plaka

Prizmatik parçalarda ham kalınlık normalde standart lama/plaka tablosundan seçilir. Kalın parçalarda bu, büyük kayıp verebilir (155 mm gereken yerde 200 mm). *Ayarlar → Maliyetler → Hesap Parametreleri → Prizmatik Ham Kalınlığı*:

- **Otomatik (Ucuz Olanı Seç)**: ölçüye kesilmiş plaka, kesim farkı (varsayılan %10) eklendiğinde bile daha az malzeme tutuyorsa onu seçer.
- **Standart Lama Kalınlığı**: her zaman tablodaki kalınlık.
- **Ölçüye Kesilmiş Plaka**: her zaman 5 mm adımlı kesilmiş plaka, kesim farkı eklenir.

Silindirik (dönel) parçalarda ham malzeme her zaman yuvarlak çubuktur.

## Kısayollar ve Son Dosyalar

Kısayollar Ctrl yazımıyla gösterilir (Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Shift+S, Ctrl+W, Ctrl+Q). *Dosya → Son Açılan Dosyalar* son 10 STEP ve analiz dosyasını listeler; açma pencereleri en son kullanılan klasörde açılır.

## Kurulum

`RS-MAP-Kurulum-<sürüm>.exe` dosyasını çalıştırın. Sihirbazda kurulum klasörünü ve seçenekleri belirlersiniz: **Masaüstü simgesi oluştur**, **Başlat menüsüne ekle**, **.smaliyet dosyalarını RS MAP ile aç**. Yalnız kendi kullanıcınız için kurarsanız yönetici izni gerekmez. Kaldırmak için Başlat menüsündeki *RS MAP Kaldır* ya da Windows *Uygulamalar* listesi kullanılır; ayarlarınız (%APPDATA%\StepMaliyet) silinmez.

## Tema (Açık / Koyu)

*Ayarlar → Tema* menüsünden **Açık Tema** ya da **Koyu Tema** seçilir. Seçim hemen kaydedilir, program bir sonraki açılışta aynı temayla başlar.

## Açılış Ekranı

Program açılırken logo ve yükleme animasyonu gösterilir; 3B çekirdeği bu sırada arka planda yüklenir. Komut satırından `--no-splash` ile kapatılabilir.

## Ölçü Araçları (CATIA Gibi)

3B ekranın altında, **Keskin Köşe Seç**'in sağında iki düğme vardır:

- **Öğe Ölç** (kumpas): yuvarlak bir kenara ya da yüze tıklayın; çap, yarıçap (ve merkez, eksen) küçük bir pencerede görünür. Düz kenarda uzunluk, düz yüzde alan verir. Yanındaki **ok**tan **Et Kalınlığı Ölç** seçilir: fareyi parçanın üzerinde gezdirdikçe imlecin altındaki yüzeye dik et kalınlığı imlecin yanında mm olarak yazar.
- **Mesafe Ölç** (cetvel): iki yüz ya da kenar seçin; aradaki en kısa mesafe ile dx, dy, dz görünür.

**Esc** ölçü penceresini kapatır ve aracı bırakır. Ölçüler analizden önce de yapılabilir.

## Delikler: Toplu Düzenleme

*Delikler / Dişler* sekmesinde satırları Ctrl ve Shift ile çoklu seçip tablonun altındaki **Değiştir** düğmesine basın (ya da satıra çift tıklayın); seçilen diş hepsine birlikte uygulanır.

## İşlem Ağacında İşlemler ve Ara Ürünler

Tezgah kutusunun sağ üstündeki **▾ N** düğmesi o tezgahtaki N işlemi kutunun altına açar. Bir işleme tıklayınca **o işlemden sonraki ara ürün** 3B'de görünür; **o işlemde kaldırılan talaş turuncu, yarı saydam** gösterilir. Her işlem kendi talaşını alır:

- Alın frezeleme / alın tornalama: üst-alt yüz ya da çubuk ucu.
- Kaba boşaltma / kaba tornalama: cep ve dış kontur, 0,5 mm finiş payı ve büyük takımın köşe radyusları kalır.
- İnce kontur / ince tornalama: finiş payı alınır.
- Kalan malzeme (köşe): küçük takımla köşelerde kalan malzeme.
- Delme: delik o işlemde açılır. Kesme/ayırma: çubuk kuyruğu ayrılır.

Ara ürünler CAD çıkarma/birleştirme ile hesaplanır.

## Derin İşleme ve Takım Gideri

- Küçük çaplı takımın inmesi gereken derinlik iç köşe boylarından bulunur. **L/D** (boy / çap) 3'ün üstündeyse kesme değerleri düşürülür (L/D 4 → %65, 5 → %46, 6 → %35), süre uzar.
- Büyük takım / küçük takım oranı yüksek ve derinse önce **ara çaplı takımla** kalan malzeme alınır, sonra küçük takımla bitirilir (*Kalan Malzeme (Köşe) İşleme* işlemi).
- Maliyet kırılımında **Takım Aşınması ve Kırılma Payı** vardır: kesme süresi / takım ömrü × takım fiyatı, artı derin ve küçük takımda kırılma olasılığı × takım fiyatı. Parça başı tutardır; adet arttıkça toplam takım gideri adetle birlikte artar. Takım fiyatı, ömrü ve kırılma oranı *Hesap Parametreleri*'nden değiştirilir.

## Adet Eğrisi

- İlk bağlama tam hazırlık, sonraki bağlamalar yarım hazırlık sayılır (program ve takımlar hazır).
- **Parti Büyüklüğü** (varsayılan 200): bu adetten sonra hazırlık tekrarlanır.
- Gerçek tekliflerinize uymak için kalibrasyona farklı adetlerde örnek girin (bkz. Kalibrasyon).

## Rapor

PDF raporun ilk sayfasında ortada **TEKLİF ÖZETİ** başlığı ve altında parça adı, solda bitmiş parçanın renksiz izometrik görseli vardır. Her sayfanın üstünde tablo düzeninde bir başlık vardır: solda büyük logo ve RS MAP, ortada belge adı, sağda alt alta parça adı ve tarih. Yazı tipi IBM Plex Sans'tır. Teknik resim yüklendiyse rapora **Kontrol Planı** (ölçü, tolerans, ölçüm aleti, ek işleme) eklenir. Toplu raporda her parçanın kendi görseli vardır. Her sayfanın altında *Sayfa X / Y* yazar; bir başlık sayfa sonunda tek başına kalmaz, sonraki sayfaya geçer. İşlem listesi ve hesap modu satırı rapordan çıkarıldı (Excel'deki İşlemler sayfası duruyor).

## Kaldırma

*Denetim Masası → Programlar ve Özellikler* (ya da *Ayarlar → Uygulamalar*) listesinde **RS MAP**'yi seçip Kaldır deyin. Program klasörü tamamen silinir; ayarlarınız (%APPDATA%\StepMaliyet) korunur.

## Başlarken: Sürükle-Bırak

Program açıldığında 3B ekranda iki kart görünür: **STEP Dosyasını Sürükleyin** ve **Teknik Resmi (PDF) Sürükleyin**. Dosyayı karta (ya da pencerenin herhangi bir yerine) bırakın ya da karta tıklayıp seçin.

## Teknik Resim (İsteğe Bağlı)

Her parça sekmesinin altında iki alt sekme vardır: **Katı Model** ve **Teknik Resim**. Teknik resim zorunlu değildir; yüklenirse maliyet toleranslara göre hesaplanır.

1. *Teknik Resim → Teknik Resim Yükle (PDF)* ya da PDF'i sürükleyin.
2. Program PDF'in yazı katmanından toleranslı ölçüleri bulur ve resim üzerinde renkli kutuyla işaretler:
   - ± tolerans (25 ±0,02), sapma (40 +0,05/0), ISO 286 geçme (Ø10 H7, Ø20 h6), diş (M8-6H),
   - geometrik tolerans (⌓ profil, ⌖ konum, ⏥ düzlemsellik, ⟂ diklik, ∥ paralellik, ◎ eş merkezlilik, ↗ salgı ...),
   - yüzey pürüzlülüğü (Ra 1,6) ve genel tolerans sınıfı (ISO 2768-m).
3. Ölçüler modelle eşleştirilir (delik çapı, dış ölçü, dönel çap).
4. Her ölçüye **ölçüm aleti** atanır:

   | Tolerans | Alet |
   |---|---|
   | ±0,05 ve üstü (aralık ≥ 0,1) | Kumpas |
   | aralık 0,02–0,1 | Mikrometre / iç mikrometre |
   | aralık < 0,02 | CMM |
   | Geçme (H7, h6) | Tampon / çatal mastar |
   | Diş | Diş tampon mastarı |
   | Düzlemsellik, diklik, paralellik ≥ 0,02; salgı, silindiriklik ≥ 0,01 | Komparatör |
   | Profil, konum, eş merkezlilik, simetri, açısallık | CMM |
   | Ra < 3,2 | Yüzey pürüzlülük cihazı |

5. Maliyet kırılımına eklenen satırlar:
   - **Ölçüm ve Kontrol (El Aletleri)**: el aleti süreleri × kalite kontrol saat ücreti.
   - **CMM Ölçümü (Programlama Dahil)**: CMM programlama (iş başına) + ölçüm; ilk parça tam, sonra numune oranında. Adet arttıkça parça başı düşer.
   - **Hassas İşleme (Tolerans / Yüzey)**: sıkı toleranslar için finiş pasosu, raybalama, hassas bara, taşlama; Ra 1,6 / 0,8 / 0,4 için ek pasolar.
6. Resimdeki bir yazıya tıklayarak ölçü ekleyebilir, satıra çift tıklayıp yazıyı, tekrar sayısını, ölçüm aletini ya da model özelliğini değiştirebilirsiniz. Yazıları çizgi olarak basılmış PDF'lerde ölçüler **Ölçü Ekle...** ile elle girilir.

Saat ücretleri ve numune oranları *Ayarlar → Maliyetler → Hesap Parametreleri*'ndedir (Kalite Kontrol, CMM, El Aletiyle Ölçüm Oranı, CMM Numune Oranı). Teknik resim ve düzenlemeler analiz dosyasına (.smaliyet) kaydedilir.

**STEP PMI:** STEP dosyası AP242 anlamsal PMI (toleranslar modelin içinde) taşıyorsa ve teknik resim yüklenmediyse toleranslar doğrudan modelden okunur.

## Üretilebilirlik Uyarısı

Analizden sonra sağ üstte bir bant çıkar: **Bu Parça CNC ile Üretiliyor** (yeşil), ek proses / dikkat gerekiyorsa sarı, yalnız CNC ile üretilemiyorsa kırmızı. Tıklayınca ayrıntılar açılır: kapalı iç boşluk, erişilemeyen delik, keskin kalacak köşe (tel erozyon), çok küçük iç radyus, çok ince et, çok derin delik.

## Fusion 360 CAM'den Alınanlar

Süre modeli Autodesk Fusion 360 CAM işlem mantığına göre iyileştirildi:

- **Adaptif boşaltma** (2D/3D Adaptive Clearing): derin ceplerde optimum yük (%15 D) ve takım boyu kadar kademe ile talaş incelmesi; cep derinliği takım çapını aştıkça kaba boşaltma süresi en çok %40 kısalır. CNC dik işleme ve 5 eksende uygulanır.
- **Delme çevrimleri**: L/D > 3 talaş kırma, > 5 gagalama, > 10 derin delik.
- **Diş frezeleme** (Thread): M20 ve üstü dişlerde kılavuz yerine helisel diş frezeleme.
- Kaba işlemede finiş payı (stock to leave) ve kalan malzeme (rest machining) işlemleri ara ürünlerde görünür.
