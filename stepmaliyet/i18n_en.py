"""Türkçe → İngilizce çeviri tablosu (arayüz, rapor, işlem adları).

EXACT: metnin tamamı (büyük/küçük harf duyarsız).
TEMPLATES: değişken içeren metinler; {} yerine gelen parçalar da ayrıca çevrilir.
WORDS: hiçbir kalıba uymayan birleşik metinler için kelime/ifade yedeği (uzundan kısaya uygulanır).
"""

EXACT = {
    # --- genel / menüler
    "RS MAP": "RS MAP", "RS Maliyet Analiz Programı": "RS Cost Analysis Program",
    "Tamam": "OK", "Vazgeç": "Cancel", "Evet": "Yes", "Hayır": "No", "Kapat": "Close", "Uygula": "Apply",
    "Ekle": "Add", "Değiştir": "Edit", "Değiştir...": "Edit...", "Hata": "Error", "Bilgi": "Information",
    "Dosya": "File", "Yeni Maliyet Analizi": "New Cost Analysis", "STEP Aç...": "Open STEP...",
    "Maliyet Analizi Aç...": "Open Cost Analysis...", "Son Açılan Dosyalar": "Recent Files",
    "Kaydet": "Save", "Farklı Kaydet...": "Save As...", "Rapor Oluştur": "Create Report",
    "Toplu Rapor Oluştur...": "Create Batch Report...", "Toplu Rapor Oluştur": "Create Batch Report",
    "Sekmeyi Kapat": "Close Tab", "Çıkış": "Exit", "Ayarlar": "Settings", "Maliyetler": "Costs",
    "Maliyetler...": "Costs...", "Kalibrasyon": "Calibration", "Kalibrasyon...": "Calibration...",
    "Rapor Çıktı Formatı": "Report Output Format", "Para Birimi": "Currency", "Görünüm": "View", "Tema": "Theme",
    "Ayarları Kaydet": "Save Settings", "Sığdır": "Fit", "Yardım": "Help", "Dil": "Language",
    "Türkçe": "Türkçe", "English": "English",
    "Ön": "Front", "Arka": "Back", "Sol": "Left", "Sağ": "Right", "Üst": "Top", "Alt": "Bottom",
    "İzometrik": "Isometric", "Açık Tema": "Light Theme", "Koyu Tema": "Dark Theme",
    "Türk Lirası (TL)": "Turkish Lira (TL)", "Euro (€)": "Euro (€)", "Dolar ($)": "Dollar ($)",
    "Excel": "Excel", "PDF": "PDF",
    "Dosya > STEP Aç ile bir parça açın veya dosyayı pencereye sürükleyip bırakın.":
        "Open a part with File > Open STEP, or drag and drop the file onto the window.",
    "STEP Dosyası Aç": "Open STEP File", "Maliyet Analizi Aç": "Open Cost Analysis",
    "(Henüz Dosya Yok)": "(No Files Yet)", "Dosya Bulunamadı": "File Not Found",
    "Analizi Kaydet": "Save Analysis", "Toplu Rapor": "Batch Report",
    "Rapora eklenecek hesaplanmış analiz yok. Önce parçaları açıp malzeme seçin.":
        "There is no calculated analysis to add to the report. Open the parts and choose a material first.",
    "Rapora dahil edilecek sekmeler:": "Tabs to include in the report:",
    "Toplu Raporu Kaydet": "Save Batch Report", "Kaydedilmemiş Değişiklik": "Unsaved Changes",
    "Ayarlarda (maliyetler, kalibrasyon) kaydedilmemiş değişiklik var. Çıkmadan önce kaydedilsin mi?":
        "There are unsaved changes in the settings (costs, calibration). Save them before exiting?",
    "Analiz Açılamadı": "Analysis Could Not Be Opened", "Rapor Yazılamadı": "Report Could Not Be Written",
    "Kaydet ve Çık": "Save and Exit", "Kaydetmeden Çık": "Exit Without Saving",
    "Yükleniyor": "Loading", "Arayüz hazırlanıyor": "Preparing the interface",
    "Dil değişikliği uygulandı.": "Language change applied.",
    # --- parça sayfası
    "Yeni Analiz": "New Analysis", "Ham Parçayı Göster": "Show Raw Stock", "Keskin Köşe Seç": "Select Sharp Corners",
    "Keskin kalacak iç köşeleri 3B'de seçin; bitince sağ üstteki ✓ düğmesine basın.":
        "Select the inner corners that must stay sharp in 3D; when done, press the ✓ button at the top right.",
    "Diş Etiketleri": "Thread Labels",
    "<span style='color:#dc3232'>■</span> Radyuslu Kabul  <span style='color:#14965a'>■</span> Keskin Kalacak  "
    "<span style='color:#e8be5a'>■</span> Delik  <span style='color:#cd37a0'>■</span> Dişli Delik  "
    "<span style='color:#00a0e6'>■</span> Seçili Delik":
        "<span style='color:#dc3232'>■</span> Radius Accepted  <span style='color:#14965a'>■</span> Keep Sharp  "
        "<span style='color:#e8be5a'>■</span> Hole  <span style='color:#cd37a0'>■</span> Threaded Hole  "
        "<span style='color:#00a0e6'>■</span> Selected Hole",
    "Orta Tuş: Kaydır · Orta + Sağ Basılı: Döndür · Orta Basılıyken Sağ Tıkla Bırak ve Orta ile Sürükle: "
    "Yakınlaştır · Orta Tık: Merkeze Al · Deliğe Sol Tık: Diş Düzenle":
        "Middle Button: Pan · Middle + Right Held: Rotate · Hold Middle, Click and Release Right, Drag with Middle: "
        "Zoom · Middle Click: Center · Left Click on Hole: Edit Thread",
    "Parça ve Maliyet": "Part and Cost", "Maliyet Kırılımı": "Cost Breakdown", "İşlemler": "Operations",
    "Delikler / Dişler": "Holes / Threads", "Keskin Köşeler": "Sharp Corners", "Analiz Et": "Analyze",
    "Analiz Edildi ✓": "Analyzed ✓",
    "STEP modelini analiz eder: ham malzeme, işlemler, süreler ve maliyet.":
        "Analyzes the STEP model: raw material, operations, times and cost.",
    "— Malzeme Seçin —": "— Select Material —", "Girdiler": "Inputs", "Katı Seçimi...": "Solid Selection...",
    "Montaj modelinde analize dahil edilecek katıları değiştirir.":
        "Changes which solids of the assembly model are included in the analysis.",
    "Katılar": "Solids", "Malzeme *": "Material *", "Malzeme": "Material", "Adet": "Quantity",
    "Manuel / TXT Değerleri": "Manual / TXT Values",
    "Optimize (Bilinen Parçalardan Öğrenilen)": "Optimized (Learned From Known Parts)",
    "Hesap Modu": "Calculation Mode", "Ek İşlemler": "Additional Processes", "Parça": "Part",
    "Rotalar (Ucuzdan Pahalıya)": "Routes (Cheapest First)",
    "Dosya menüsünden STEP Aç ile bir parça açın.": "Open a part with Open STEP in the File menu.",
    "Seçili rotanın maliyet kalemleri. Rota, Parça ve Maliyet sekmesinden ya da işlem ağacından değiştirilir.":
        "Cost items of the selected route. The route is changed on the Part and Cost tab or in the process tree.",
    "Maliyet Kırılımı (Parça Başına)": "Cost Breakdown (Per Part)", "Adet Tablosu": "Quantity Table",
    "Seçili rotanın işlem listesi. Rota tablosundan başka bir rota seçebilirsiniz.":
        "Operation list of the selected route. You can choose another route in the route table.",
    "Programın bulduğu delikler. Dişli delikler 3B ekranda <span style='color:#cd37a0'><b>eflatun</b></span> "
    "renkte ve yanında diş bilgisiyle (M3 x 0,5 - 4: diş, hatve, diş boyu) görünür. Düzeltmek için satırları "
    "seçip (Ctrl ve Shift ile birden çok) tablonun altındaki <b>Değiştir</b>'e basın ya da satıra çift tıklayın; "
    "3B ekranda deliğe tıklamak da olur. Program deliği hiç tanımadıysa <b>Dişli Delik Ekle</b> ile 3B'de "
    "deliğin iç yüzeyini seçin. Diş boyu delik derinliğinden kısa olabilir.":
        "Holes found by the program. Threaded holes appear in <span style='color:#cd37a0'><b>magenta</b></span> "
        "in 3D with their thread data (M3 x 0.5 - 4: thread, pitch, thread length). To correct them, select rows "
        "(several with Ctrl and Shift) and press <b>Edit</b> below the table or double-click a row; clicking the "
        "hole in 3D also works. If the program did not recognize a hole at all, use <b>Add Threaded Hole</b> and "
        "select the inner surface of the hole in 3D. The thread may be shorter than the hole depth.",
    "Seçili deliklerin diş bilgisini birlikte değiştirir.": "Edits the thread data of the selected holes together.",
    "Dişli Delik Ekle": "Add Threaded Hole",
    "Programın delik olarak tanımadığı ya da dişsiz okuduğu bir deliğe diş tanımlar. Düğme basılıyken 3B "
    "ekranda deliğin iç yüzeyine tıklayın.":
        "Defines a thread on a hole the program did not recognize or read as unthreaded. While the button is "
        "pressed, click the inner surface of the hole in 3D.",
    "Tasarımda keskin bırakılmış iç köşeler, parmak frezenin bırakacağı <b>minimum radyusla</b> işlenmiş kabul "
    "edilir; bunlar için ek bağlama, özel takım veya özel proses hesaplanmaz. Gerçekten keskin kalması gereken "
    "köşeleri işaretleyin (listeden veya 3B ekranda 'Keskin Köşe Seç' açıkken tıklayarak). İşaretli köşelere "
    "'Keskin İç Köşe' ek gideri eklenir.":
        "Inner corners left sharp in the design are assumed to be machined with the <b>minimum radius</b> left "
        "by the end mill; no extra setup, special tool or special process is calculated for them. Mark the "
        "corners that really must stay sharp (in the list, or by clicking in 3D while 'Select Sharp Corners' is "
        "on). The 'Sharp Inner Corner' extra cost is added for marked corners.",
    "Köşe Ekle": "Add Corner",
    "Programın tanımadığı bir iç köşeyi 3B'de kenarına tıklayarak ekleyin.":
        "Add an inner corner the program did not recognize by clicking its edge in 3D.",
    "<b>Model yüklendi.</b> Malzeme ve adedi seçip sağ alttaki <b>Analiz Et</b> düğmesine basın.":
        "<b>Model loaded.</b> Choose the material and quantity, then press <b>Analyze</b> at the bottom right.",
    "Model yüklendi. Analiz için Analiz Et düğmesine basın.": "Model loaded. Press Analyze to run the analysis.",
    "Analiz ediliyor...": "Analyzing...", "manuel/TXT": "manual/TXT",
    "Tip": "Type", "Ölçüler": "Dimensions", "Hacim / Ağırlık": "Volume / Weight", "Ham Parça": "Raw Stock",
    "Özellikler": "Features", "Rota": "Route", "Süre dk/Parça": "Time min/Part", "Hazırlık dk/İş": "Setup min/Job",
    "Birim Maliyet": "Unit Cost", "Teklif (Kâr Dahil)": "Quote (Incl. Profit)", "Kalem": "Item",
    "Tutar / Parça": "Amount / Part", "Toplam Teklif": "Total Quote", "Tezgah": "Machine", "Bağlama": "Setup",
    "İşlem": "Operation", "Takım": "Tool", "Ayrıntı": "Details", "dk/Parça": "min/Part", "No": "No",
    "Çap mm": "Dia. mm", "Derinlik mm": "Depth mm", "Diş": "Thread", "Hatve": "Pitch", "Diş Boyu mm": "Thread Length mm",
    "Not": "Note", "Seçilen yüz bir delik iç yüzeyi (iç silindir) değil. Deliğin içine tıklayın.":
        "The selected face is not the inner surface of a hole (inner cylinder). Click inside the hole.",
    "Kabul Edilen Minimum İç Köşe Radyusu:": "Accepted Minimum Inner Corner Radius:",
    "Keskin Kalsın": "Keep Sharp", "Köşe": "Corner", "Uzunluk mm": "Length mm", "Konum (x, y, z)": "Position (x, y, z)",
    "STEP dosyasında katı model bulunamadı.": "No solid model was found in the STEP file.",
    "Malzeme seçin: maliyet malzeme seçilince hesaplanır.": "Choose a material: the cost is calculated once a material is chosen.",
    "Dönel (Torna)": "Rotational (Turning)", "Prizmatik (Frezeleme)": "Prismatic (Milling)",
    "<b>Malzeme seçin.</b> Maliyet ve işlem ağacı malzeme seçilince hesaplanır.":
        "<b>Choose a material.</b> The cost and process tree are calculated once a material is chosen.",
    " · <span style='color:#a05a00'>kalibrasyon örneği yok, manuel değerler kullanıldı</span>":
        " · <span style='color:#a05a00'>no calibration samples, manual values used</span>",
    "Teklif Birim Fiyatı": "Quoted Unit Price",
    "Seçilen kenar bir iç köşe değil (dış kenar ya da düz geçiş). İki yüzün içe doğru birleştiği kenara tıklayın.":
        "The selected edge is not an inner corner (outer edge or smooth transition). Click the edge where two faces meet inward.",
    "dişsiz": "unthreaded", "elle düzenlendi": "edited manually", "Boydan": "Through", "Kör": "Blind", "kör": "blind",
    "Takım Değişimi + Bağlama": "Tool Change + Setup", "Açma iptal edildi.": "Opening cancelled.",
    " (Elle Eklendi)": " (Added Manually)", "keskin kalacak": "keep sharp", "radyuslu kabul": "radius accepted",
    "Raporu Kaydet": "Save Report",
    "Diş tanımlamak istediğiniz deliğin iç yüzeyine tıklayın. Bitirmek için Dişli Delik Ekle düğmesine tekrar basın.":
        "Click the inner surface of the hole you want to define a thread for. Press Add Threaded Hole again to finish.",
    "Parça üzerinde keskin kalmasını istediğiniz köşelere tıklayın (maliyeti artırır). Program köşeyi tanımadıysa "
    "o iç köşenin kenarına tıklayın, köşe eklenir. Seçili bir köşeye tekrar tıklarsanız seçim kalkar. Bitirince "
    "3B ekranın sağ üstündeki ✓ düğmesine basın.":
        "Click the corners on the part that must stay sharp (this increases cost). If the program did not "
        "recognize a corner, click the edge of that inner corner and it is added. Clicking a selected corner "
        "again removes it. When done, press the ✓ button at the top right of the 3D view.",
    # ölçü
    "Öğe Ölç": "Measure Item", "Et Kalınlığı Ölç": "Measure Thickness", "Mesafe Ölç": "Measure Between",
    "Yuvarlak kenar ya da yüze tıklayın: çap ve yarıçapı gösterir (düz kenarda boy, düz yüzde alan). Esc: Kapat":
        "Click a round edge or face: shows diameter and radius (length for a straight edge, area for a flat face). Esc: Close",
    "Fareyi parçanın üzerinde gezdirin: imlecin altındaki yüzeye dik et kalınlığı imlecin yanında görünür. Esc: Kapat":
        "Move the mouse over the part: the wall thickness perpendicular to the surface under the cursor appears next to it. Esc: Close",
    "İki yüz ya da kenar seçin: aralarındaki en kısa mesafe ile dx, dy, dz görünür. Esc: Kapat":
        "Select two faces or edges: the minimum distance between them and dx, dy, dz are shown. Esc: Close",
    "\nYandaki ok: Öğe Ölç / Et Kalınlığı Ölç": "\nArrow next to it: Measure Item / Measure Thickness",
    "Esc: Kapat": "Esc: Close", "Kapat (Esc)": "Close (Esc)", "Seçimi Bitir": "Finish Selection",
    "Birinci yüzü ya da kenarı seçin.": "Select the first face or edge.",
    "İkinci yüzü ya da kenarı seçin.": "Select the second face or edge.",
    "Yeni ölçü için başka bir yüze tıklayın. Esc: Kapat": "Click another face for a new measurement. Esc: Close",
    "3B görüntü kütüphanesi yüklenemedi": "The 3D view library could not be loaded",
    "\n\nHesaplama ve raporlar 3B görüntü olmadan da çalışır.": "\n\nCalculation and reports also work without the 3D view.",
    "Et Kalınlığı": "Wall Thickness", "Mesafe": "Distance", "Yüz": "Face", "Düz Kenar": "Straight Edge",
    "Kenar": "Edge", "Uzunluk": "Length", "Küresel Yüz": "Spherical Face", "Radyus (Torus) Yüzü": "Fillet (Torus) Face",
    "Konik Yüz": "Conical Face", "Düz Yüz": "Planar Face", "Kalınlık": "Thickness", "En Kısa Mesafe": "Minimum Distance",
    "Daire Kenarı": "Circular Edge", "Yay Kenarı": "Arc Edge", "Çap": "Diameter", "Yarıçap": "Radius", "Merkez": "Center",
    "Kenar Boyu": "Edge Length", "Silindirik Yüz": "Cylindrical Face", "Silindirik Yüz (Delik)": "Cylindrical Face (Hole)",
    "Eksen": "Axis", "Alan": "Area", "Açı": "Angle", "Radyus": "Radius", "Büyük Yarıçap": "Major Radius",
    "Referans Çap": "Reference Diameter", "Yarım Açı": "Half Angle", "Normal": "Normal",
    # işlem ağacı
    "İşlem Ağacı": "Process Tree", "Alternatif Prosesler": "Alternative Processes",
    "Seçmek için tıklayın": "Click to select", "▸ Aç": "▸ Show", "▾ Gizle": "▾ Hide", "✓ Seçili": "✓ Selected",
    "Hesaplanıyor...": "Calculating...",
    "Tezgah tutarı yalnız bu tezgahın işleme süresi ve hazırlık payıdır; hammadde ve ek giderler dahil değildir. "
    "Alternatifler için tıklayın; sağ üstteki düğme bu tezgahtaki işlemleri açar.":
        "The machine amount is only this machine's machining time and setup share; raw material and extra costs "
        "are not included. Click for alternatives; the button at the top right expands the operations on this machine.",
    "Bitmiş Parça": "Finished Part", "Ara Ürün": "Intermediate Part",
    # dialoglar
    "Maliyet Girdisi Yap – Bilinen Parça": "Enter Cost – Known Part",
    "Gerçek maliyetini bildiğin bir parçanın STEP dosyasını, sipariş adedini ve tutarını gir (örn. 100 adet "
    "toplam 8000 $ ya da 2 adet toplam 2000 $). Program kendi tahminini bununla karşılaştırıp tezgah "
    "katsayılarını ayarlar. Farklı adetlerde örnekler girersen adet eğrisi (hazırlık payı) de öğrenilir.":
        "Enter the STEP file, order quantity and amount of a part whose real cost you know (e.g. 100 pcs total "
        "$8000 or 2 pcs total $2000). The program compares its own estimate with it and adjusts the machine "
        "factors. If you enter samples with different quantities, the quantity curve (setup share) is learned too.",
    "Seç…": "Browse…", "STEP Dosyası": "STEP File", "Parça Adı": "Part Name", "Sipariş Adedi": "Order Quantity",
    "Toplam Sipariş Tutarı": "Total Order Amount", "Birim Fiyat": "Unit Price", "Gerçek Tutar": "Real Amount",
    "Bu rakam kâr dahil satış fiyatı (kâr oranı düşülsün)": "This figure is a sale price including profit (deduct the profit rate)",
    "STEP dosyası seç": "Choose STEP file", "Dişsiz (Düz Delik)": "Unthreaded (Plain Hole)", "Hatve (Diş Adımı)": "Pitch",
    "Diş Boyu": "Thread Length", "Montaj Modeli: Katı Seçimi": "Assembly Model: Solid Selection", "Hepsini Seç": "Select All",
    "Hepsini Kaldır": "Clear All", "STEP Dosyası ve Maliyet Gerekli": "STEP File and Cost Required", "Katı Model": "Solid",
    "Hacim cm³": "Volume cm³", "Diş boyu delik derinliğinden uzun olamaz.": "The thread cannot be longer than the hole depth.",
    "Diş dibe çok yakın: dip kılavuz veya diş frezesi gerekebilir.":
        "Thread is very close to the bottom: a bottoming tap or thread mill may be needed.",
    " (Kaba)": " (Coarse)", " (İnce)": " (Fine)",
    # ayarlar
    "Otomatik (Ucuz Olanı Seç)": "Automatic (Choose Cheaper)", "Standart Lama Kalınlığı": "Standard Flat Bar Thickness",
    "Ölçüye Kesilmiş Plaka": "Cut-to-Size Plate",
    "Güncel değerleri kaydeder; program bir sonraki açılışta bu değerlerle başlar.":
        "Saves the current values; the program starts with them next time.",
    "Kayıtlıya Dön": "Revert to Saved", "Varsayılan Değerler": "Default Values", "Maliyet Girdisi Yap (TXT)": "Import Costs (TXT)",
    "Bir fiyat dosyasını okuyup tüm maliyetleri toplu günceller.": "Reads a price file and updates all costs at once.",
    "Örnek TXT İndir": "Download Sample TXT", "Güncel Değerleri TXT'ye Aktar": "Export Current Values to TXT",
    "Prizmatik Ham Kalınlığı": "Prismatic Stock Thickness", "Ek gider": "Extra cost", "Parametre": "Parameter",
    "Adet tablosu": "Quantity table", "Fiyat dosyası (TXT) seç": "Choose price file (TXT)", "Metin (*.txt);;Tümü (*)": "Text (*.txt);;All (*)",
    "Örnek TXT'yi kaydet": "Save sample TXT", "Metin (*.txt)": "Text (*.txt)", "Güncel değerleri kaydet": "Save current values",
    "Maliyetini bildiğin parçaları gir; program kendi tahminini gerçek maliyetle karşılaştırıp tezgah süre "
    "katsayılarını öğrenir. 1-2 parçada tüm tezgahlar için tek katsayı, 3 ve üzeri parçada tezgah başına katsayı "
    "hesaplanır. Örnekler otomatik kaydedilir. Öğrenilen katsayıları kullanmak için 'Hesap Modu' alanında "
    "<b>Optimize</b> seçin.":
        "Enter parts whose cost you know; the program compares its estimate with the real cost and learns machine "
        "time factors. With 1-2 parts a single factor is calculated for all machines, with 3 or more a factor per "
        "machine. Samples are saved automatically. To use the learned factors, choose <b>Optimized</b> in "
        "'Calculation Mode'.",
    "Maliyet Girdisi Yap (Bilinen Parça)": "Enter Cost (Known Part)", "Seçili Örneği Sil": "Delete Selected Sample",
    "Ayar": "Setting", "Değer": "Value", "Kod": "Code", "Fiyat (Girilen)": "Price (Entered)", "Yoğunluk": "Density",
    "İşlenebilirlik": "Machinability", "Saat Ücreti (Girilen)": "Hourly Rate (Entered)", "Hazırlık dk": "Setup min",
    "Bağlama dk": "Clamping min", "Atölye Kats.": "Shop Factor", "Ek Gider": "Extra Cost", "Tutar": "Amount",
    "Genel": "General", "Malzemeler": "Materials", "Tezgahlar": "Machines", "Ek Giderler": "Extra Costs",
    "Hesap Parametreleri": "Calculation Parameters", "Gösterim Para Birimi": "Display Currency",
    "USD Kuru (TL)": "USD Rate (TL)", "EUR Kuru (TL)": "EUR Rate (TL)", "Kâr Oranı": "Profit Rate",
    "Fire Oranı (Malzeme)": "Scrap Rate (Material)", "Minimum İç Köşe Radyusu (mm)": "Minimum Inner Corner Radius (mm)",
    "Prizmatik İşleme Payı, Her Yüz (mm)": "Prismatic Machining Allowance, Each Face (mm)",
    "Dönel Çap Payı, Yarıçapta (mm)": "Rotational Diameter Allowance, On Radius (mm)",
    "Alın Payı, Her Uç (mm)": "Facing Allowance, Each End (mm)", "Aynaya Bağlama Payı (mm)": "Chucking Allowance (mm)",
    "Testere Payı (mm)": "Saw Allowance (mm)", "Boşta Hareket Oranı": "Rapid Move Ratio",
    "Ölçüye Kesilmiş Plaka Kesim Farkı (0,10 = %10)": "Cut-to-Size Plate Surcharge (0.10 = 10%)",
    "Takım Fiyatı: Taban (USD)": "Tool Price: Base (USD)", "Takım Fiyatı: Çap Başına (USD/mm)": "Tool Price: Per Diameter (USD/mm)",
    "Takım Ömrü, L/D ≤ 3 (dk kesme)": "Tool Life, L/D ≤ 3 (cutting min)",
    "Takım Kırılma Oranı (L/D 3'te, dk başına)": "Tool Breakage Rate (at L/D 3, per min)",
    "Parti Büyüklüğü: Hazırlık Tekrarı (adet, 0 = yok)": "Batch Size: Setup Repeats (pcs, 0 = none)",
    "Tüm maliyetler yerleşik değerlere dönsün mü? (Kalibrasyon örnekleri korunur. Kalıcı olması için sonra "
    "Kaydet'e basın.)": "Reset all costs to the built-in values? (Calibration samples are kept. Press Save afterwards to make it permanent.)",
    "TXT okundu (uyarılarla)": "TXT read (with warnings)", "TXT okundu": "TXT read", "Gerçek": "Real",
    "Tahmin (Manuel)": "Estimate (Manual)", "Tahmin (Optimize)": "Estimate (Optimized)", "Öğrenilen Katsayı": "Learned Factor",
    "Henüz örnek yok. Optimize modu manuel değerlerle aynı sonucu verir.":
        "No samples yet. Optimized mode gives the same result as the manual values.",
    "+ Yeni Ekle": "+ Add New", "Kalınlık Seçimi": "Thickness Choice", "Ad": "Name", "Fiyat (1 kg)": "Price (1 kg)",
    "Fiyatın Para Birimi": "Price Currency", "Yoğunluk (g/cm³)": "Density (g/cm³)",
    "İşlenebilirlik (1,0 = otomat çeliği)": "Machinability (1.0 = free-cutting steel)", "Saat Ücreti": "Hourly Rate",
    "Ücretin Para Birimi": "Rate Currency", "Hazırlık (dk, bağlama başına, iş başı)": "Setup (min, per setup, per job)",
    "Bağlama/sökme (dk, parça başı)": "Clamp/unclamp (min, per part)", "Atölye katsayısı (süre çarpanı)": "Shop factor (time multiplier)",
    "Yeni tezgah kodu kaydedildi. Rota hesabında yalnız TORNA, CYTORNA, DIK, FREZE ve BESEKSEN kodları kullanılır.":
        "New machine code saved. Route calculation uses only the TORNA, CYTORNA, DIK, FREZE and BESEKSEN codes.",
    "Hesap Esası": "Basis", "Adetler (virgülle)": "Quantities (comma separated)", "Okunamadı": "Could Not Be Read",
    "Adetler tam sayı olmalı, örn. 1, 10, 50, 100": "Quantities must be whole numbers, e.g. 1, 10, 50, 100",
    "Hazırlık (Adet Eğrisi)": "Setup (Quantity Curve)", "  ·  kayıtlı": "  ·  saved",
    "  ·  <span style='color:#a05a00'><b>Kaydedilmemiş değişiklik var</b></span>":
        "  ·  <span style='color:#a05a00'><b>Unsaved changes</b></span>",
    "\n\nAtlanan satırlar:\n": "\n\nSkipped lines:\n", "TL/kg": "TL/kg", "TL/saat": "TL/hour", "TL/adet": "TL/pc",
    "/adet": "/pc", "kayıtlı": "saved",
    "<span style='color:#a05a00'><b>Kaydedilmemiş değişiklik var</b></span>": "<span style='color:#a05a00'><b>Unsaved changes</b></span>",
    # maliyet / rapor
    "Takım Aşınması ve Kırılma Payı": "Tool Wear and Breakage Allowance", "Hammadde": "Raw Material",
    "Özet": "Summary", "Rotalar": "Routes", "Delikler": "Holes", "Tarih": "Date", "Parça Ağırlığı": "Part Weight",
    "Delik / Diş": "Holes / Threads", "Keskin İç Köşe": "Sharp Inner Corner", "Fiyat Kaynağı": "Price Source",
    "TEKLİF ÖZETİ": "QUOTATION SUMMARY", "Teklif Birim Fiyatı (Kâr Dahil)": "Quoted Unit Price (Incl. Profit)",
    "Teklif": "Quote", "Kullanılan Takımlar": "Tools Used", "Toplam": "Total", "Rota Karşılaştırması": "Route Comparison",
    "Süreler talaş hacmi, işlenen alan ve delik ölçülerinden tahmin edilmiştir; takım yolu (CAM) hesabı değildir. "
    "Keskin bırakılmış iç köşeler, işaretlenmedikçe minimum radyusla işlenmiş kabul edilir.":
        "Times are estimated from chip volume, machined area and hole sizes; this is not a toolpath (CAM) "
        "calculation. Inner corners left sharp are assumed to be machined with the minimum radius unless marked.",
    "Dönel": "Rotational", "Prizmatik": "Prismatic", "RS MAP (RS Maliyet Analiz Programı) ile hazırlanmıştır": "Prepared with RS MAP (RS Cost Analysis Program)",
    "Bilgi": "Information", "İşlemler ": "Operations",
    "yerleşik fiyatlar (17.12.2026 piyasa araştırması)": "built-in prices (17.12.2026 market research)",
    "yerleşik örnek": "built-in sample",
    # tezgah ve işlem adları
    "CNC Torna": "CNC Lathe", "C-Y Eksen Torna": "C-Y Axis Lathe", "Dik İşleme": "Vertical Machining",
    "Freze": "Milling Machine", "5 Eksen İşleme Merkezi": "5-Axis Machining Center", "Dik İşleme Merkezi": "Vertical Machining Center",
    "C-Y Torna (Tek Tezgah)": "C-Y Lathe (Single Machine)", "CNC Torna + Dik İşleme": "CNC Lathe + Vertical Machining",
    "Kalan Malzeme (Köşe) İşleme": "Rest Material (Corner) Machining", "Delik (Frezeyle Büyütme)": "Hole (Enlarged by Milling)",
    "Delme": "Drilling", "Alın Tornalama": "Face Turning", "Her İki Uç": "Both Ends", "her iki uç": "both ends",
    "Kaba Tornalama": "Rough Turning", "İnce Tornalama": "Finish Turning", "Kesme / Ayırma": "Cut-Off / Parting",
    "Canlı Takım Frezeleme": "Live Tool Milling", "Canlı Takım İnce Frezeleme": "Live Tool Finish Milling",
    "Frezeleme (Düz Yüzey/Kanal)": "Milling (Flat/Slot)", "İnce Frezeleme": "Finish Milling",
    "Alın Frezeleme": "Face Milling", "Üst + Alt Yüz": "Top + Bottom Face", "üst + alt yüz": "top + bottom face",
    "Kaba Boşaltma": "Roughing", "İnce Kontur / Yüzey": "Finish Contour / Surface", "Blok Hazırlama: 6 Yüz Alın": "Block Preparation: Face 6 Sides",
    "Kaba Torna Kateri (CNMG)": "Roughing Turning Insert (CNMG)", "Finiş Kateri (VNMG)": "Finishing Insert (VNMG)",
    "Kesme Bıçağı": "Parting Blade", "Pah Kırma": "Chamfering", "3B Yüzey Bitirme": "3D Surface Finishing",
    "Ölçüye Getirme Talaşı": "Sizing Cut", "90° Pah Frezesi": "90° Chamfer Mill", "63'lük Tarama Frezesi": "Ø63 Face Mill",
    "50'lik Tarama Frezesi": "Ø50 Face Mill",
    "Açılı özellik var: C-Y tornada B ekseni veya aparat gerekebilir":
        "Angled feature: a B axis or fixture may be needed on the C-Y lathe",
    "Ham": "Raw", "Eloksal Kaplama": "Anodizing", "Isıl İşlem": "Heat Treatment", "Alodin Kaplama": "Alodine Coating",
    "Pasivasyon": "Passivation", "Galvaniz": "Galvanizing", "Keskin İç Köşe (Erozyon)": "Sharp Inner Corner (EDM)",
    "Çapak Alma ve Kontrol": "Deburring and Inspection",
    "İmalat Çeliği C45": "Carbon Steel C45", "Yapı Çeliği S235": "Structural Steel S235",
    "Islah Çeliği 42CrMo4": "Alloy Steel 42CrMo4", "Otomat Çeliği 11SMnPb30": "Free-Cutting Steel 11SMnPb30",
    "Paslanmaz 304": "Stainless 304", "Paslanmaz 316": "Stainless 316", "Alüminyum 6061-T6": "Aluminum 6061-T6",
    "Alüminyum 7075-T6": "Aluminum 7075-T6", "Alüminyum 5083": "Aluminum 5083", "Pirinç CuZn39Pb3": "Brass CuZn39Pb3",
    "Dökme Demir GG25": "Cast Iron GG25", "Delrin POM": "Delrin POM", "Poliamid PA6": "Polyamide PA6",
    "Fiyat listesinde bu parçaya uygun tezgah yok": "The price list has no machine suitable for this part",
    "STEP dosyasında geometri bulunamadı": "No geometry was found in the STEP file",
    "Dil / Language": "Language / Dil",
    "Dil değişikliği": "Language change",
}

TEMPLATES = {
    "{} Hakkında": "About {}",
    "<b>{}</b> {}<br>STEP dosyasından hammadde, CNC işlem, süre ve maliyet tahmini. İnternetsiz çalışır.":
        "<b>{}</b> {}<br>Raw material, CNC operation, time and cost estimate from a STEP file. Works offline.",
    "Analiz {}": "Analysis {}",
    "Ayarlar'daki formatta ({}) rapor oluşturur.": "Creates a report in the format chosen in Settings ({}).",
    "Ayarlar → Rapor Çıktı Formatı'ndaki formatta ({}) rapor oluşturur.":
        "Creates a report in the format chosen in Settings → Report Output Format ({}).",
    "{} analizi (*.{})": "{} analysis (*.{})", "Analiz açıldı: {}": "Analysis opened: {}",
    "Analiz kaydedildi: {}": "Analysis saved: {}", "Toplu rapor kaydedildi: {}": "Batch report saved: {}",
    "Ayarlar kaydedildi: {}": "Settings saved: {}", "Dosya taşınmış ya da silinmiş:\n{}": "The file was moved or deleted:\n{}",
    "{}  ·  {}  ·  {} adet": "{}  ·  {}  ·  {} pcs",
    "{} delik, {} dişli.": "Holes: {}, threaded: {}.", "Kâr (%{})": "Profit ({}%)", "Delik {}": "Hole {}", "{} delik": "{} holes",
    "3B görüntü: {}": "3D view: {}", "Okunuyor: {}": "Reading: {}",
    "{} / {} Katı Seçili · Değiştir...": "{} / {} Solids Selected · Change...",
    "{} delik ({} dişli)": "Holes: {} ({} threaded)", "{} keskin iç köşe": "Sharp inner corners: {}",
    "Önerilen: <b>{}</b> · Birim Maliyet <b>{}</b> · Teklif <b>{}</b><br>Rotalar arası ortalama {} (aralık {} – {}) · {} adet · mod: {}":
        "Recommended: <b>{}</b> · Unit Cost <b>{}</b> · Quote <b>{}</b><br>Average across routes {} (range {} – {}) · {} pcs · mode: {}",
    "Hesaplandı · fiyat kaynağı: {}": "Calculated · price source: {}", ", +%{} kesim": ", +{}% cutting",
    "Rota: <b>{}</b> · {} adet · Birim Maliyet <b>{}</b> · Teklif <b>{}</b>":
        "Route: <b>{}</b> · {} pcs · Unit Cost <b>{}</b> · Quote <b>{}</b>",
    "Adet Tablosu (Rota: {})": "Quantity Table (Route: {})", "Toplam {} dk/parça, Hazırlık {} dk/iş": "Total {} min/part, Setup {} min/job",
    "{} keskin iç köşe bulundu. {} köşe R{} mm ile işlenmiş kabul ediliyor (ek maliyet yok); {} köşe keskin kalacak (ek gider).":
        "{} sharp inner corners found. {} corners are assumed machined with R{} mm (no extra cost); {} corners stay sharp (extra cost).",
    "Köşe {} eklendi ve keskin kalacak olarak işaretlendi.": "Corner {} added and marked as keep sharp.",
    "Rapor kaydedildi: {}": "Report saved: {}", "Köşe seçimi bitti: {} keskin köşe.": "Corner selection finished: {} sharp corners.",
    "{} Deliği Değiştir...": "Edit {} Holes...", "Delik {} eklendi: {}": "Hole {} added: {}",
    "{} Delik – Diş Özellikleri": "{} Holes – Thread Properties", "Delik {} – Diş Özellikleri": "Hole {} – Thread Properties",
    "{} delik seçili (Ø{}–{} mm). Seçilen diş hepsine uygulanır.": "{} holes selected (Ø{}–{} mm). The chosen thread is applied to all.",
    "3B görüntü: {} sonrası ara ürün": "3D view: intermediate part after {}", "Rota değiştirildi: {}": "Route changed: {}",
    "{} yan yön": "{} side directions", "{} açılı yön": "{} angled directions", "{} cm² serbest yüzey": "{} cm² freeform surface",
    "en küçük iç radyus R{}": "smallest inner radius R{}",
    "Montaj modeli: {} katıdan {} tanesi analize dahil. Değiştirmek için Katı Seçimi düğmesini kullanın.":
        "Assembly model: {} of {} solids are included in the analysis. Use the Solid Selection button to change.",
    "{} cm³ / {} kg  (ham: {} kg)": "{} cm³ / {} kg  (raw: {} kg)", " · {} kalibrasyon örneği": " · {} calibration samples",
    "Hammadde ({} kg ham, %{} fire{})": "Raw Material ({} kg raw, {}% scrap{})",
    "Analizin STEP dosyası bulunamadı: {}": "The analysis's STEP file was not found: {}",
    "İşlem ağacı oluşturulamadı: {}": "The process tree could not be built: {}",
    "Dosya okunamadı:\n{}\n\n{}": "The file could not be read:\n{}\n\n{}", "Model analiz edilemedi:\n{}\n\n{}": "The model could not be analyzed:\n{}\n\n{}",
    "Hesaplanamadı: {}": "Could not be calculated: {}", "{}: {} dk × {}/saat": "{}: {} min × {}/hour",
    "{} Hazırlık: {} dk ÷ {} adet": "{} Setup: {} min ÷ {} pcs",
    "{} takım değişimi, {} bağlama, katsayı ×{}": "{} tool changes, {} setups, factor ×{}",
    "<br>Kullanılan Takımlar: {}": "<br>Tools Used: {}", "Köşe {} kaldırıldı.": "Corner {} removed.", "Köşe {}: {}": "Corner {}: {}",
    "Rota: <b>{}</b>": "Route: <b>{}</b>", "Köşe {}": "Corner {}",
    "{} okundu: {} malzeme, {} tezgah, {} ek gider. Kalıcı olması için Kaydet'e basın.":
        "{} read: {} materials, {} machines, {} extra costs. Press Save to make it permanent.",
    "Kaydedildi: {}": "Saved: {}", "Örnek eklendi ve kaydedildi: {}": "Sample added and saved: {}",
    "<br>Ayar dosyası: {}": "<br>Settings file: {}", "{}/kg": "{}/kg", "{}/saat": "{}/hour",
    "Örnek dosya kaydedildi: {}": "Sample file saved: {}", "Aktarıldı: {}": "Exported: {}",
    "{} örnek. Ortalama sapma: manuel %{} → optimize %{}.": "{} samples. Mean deviation: manual {}% → optimized {}%.",
    "Kaynak: <b>{}</b>": "Source: <b>{}</b>", "Parça analiz edilemedi:\n{}": "The part could not be analyzed:\n{}",
    "Birim: {} {} / parça": "Unit: {} {} / part", "Modeldeki delik: Ø{} mm, derinlik {} mm ({})": "Hole in model: Ø{} mm, depth {} mm ({})",
    "Bu STEP dosyasında {} katı model var. Analize dahil edilecekleri işaretleyin; işaretsizler modelden çıkarılır.":
        "This STEP file contains {} solids. Check the ones to include in the analysis; unchecked ones are removed from the model.",
    "İpucu: Ø{} için en yakın standart diş {}.": "Hint: the nearest standard thread for Ø{} is {}.",
    "Delik çapı (Ø{}) diş çapından büyük.": "The hole diameter (Ø{}) is larger than the thread diameter.",
    "Kılavuz matkabı Ø{} olmalı; modelde Ø{}.": "The tap drill should be Ø{}; the model has Ø{}.",
    "3B görüntü başlatılamadı: {}": "The 3D view could not be started: {}",
    "RS MAP {}": "RS MAP {}", "RS MAP – RS Maliyet Analiz Programı {}": "RS MAP – RS Cost Analysis Program {}",
    "{} dk/Parça · Hz. {} dk": "{} min/Part · Setup {} min", "{} / Parça": "{} / Part",
    "{} dk/Parça · {} Bağlama": "{} min/Part · {} Setups", "Hazırlık {} dk/İş": "Setup {} min/Job",
    "Tezgah: {}/Parça": "Machine: {}/Part", "{}: tıklayınca bu işlemden sonraki ara ürün 3B'de görünür.":
        "{}: click to see the intermediate part after this operation in 3D.",
    "{} Sonrası": "After {}", "{} Delik · {} Dişli": "Holes: {} · Threaded: {}", "{} dk · {}": "{} min · {}", "{} dk": "{} min",
    "{} · {} kg": "{} · {} kg",
    "{} teklif": "{} quote", "{} (keskin kalacak: {}, diğerleri R{} kabul)": "{} (keep sharp: {}, others R{} accepted)",
    "{}/Parça": "{}/Part", "RS MAP – Toplu Teklif ({} Parça)": "RS MAP – Batch Quote ({} Parts)",
    "Birim Maliyet ({})": "Unit Cost ({})", "Teklif ({})": "Quote ({})", "Toplam Teklif ({})": "Total Quote ({})",
    "Rota: <b>{}</b> · Birim Maliyet <b>{}</b> · Teklif Birim Fiyatı <b>{}</b> ({} adet)":
        "Route: <b>{}</b> · Unit Cost <b>{}</b> · Quoted Unit Price <b>{}</b> ({} pcs)",
    "Rotalar arası ortalama {}, aralık {} – {}.": "Average across routes {}, range {} – {}.",
    "Toplu Teklif – {} Parça": "Batch Quote – {} Parts", "{} ({} dk)": "{} ({} min)",
    "{} Hazırlık ({} dk ÷ {})": "{} Setup ({} min ÷ {})", "Maliyet Kırılımı (Rota: {})": "Cost Breakdown (Route: {})",
    "Tarih: {}": "Date: {}", "Sayfa {} / {}": "Page {} / {}", "Teklif Birim Fiyatı (Kâr %{})": "Quoted Unit Price (Profit {}%)",
    "{} Parmak Freze": "{} End Mill", "{} parmak freze": "{} end mill", "{}×{} Delme + Kılavuz": "{}×{} Drilling + Tapping",
    "Ø20 Matkap + {}": "Ø20 Drill + {}", "{} + {} Kılavuz": "{} + {} Tap", "Freze (Blok Hazırlama) + {}": "Milling Machine (Block Prep) + {}",
    "{} cm³ talaş": "{} cm³ chips", "{} cm² yüzey": "{} cm² surface", "Canlı Takım: {}": "Live Tool: {}",
    "{} cm³ (düz yüzey/kanal)": "{} cm³ (flat/slot)", "{} köşe, {} mm derinlik, küçük takım L/D {}": "{} corners, {} mm deep, small tool L/D {}",
    "{} açılı yön için özel bağlama/aparat": "special fixture for {} angled directions", "{} × {} × {} mm gönyeye": "squared to {} × {} × {} mm",
    "Ø{} Matkap": "Ø{} Drill", "Eksenel {}": "Axial {}", "{} mm kenar": "{} mm edge", "{} cm² serbest form": "{} cm² freeform",
    "{} Küresel Uçlu Freze": "{} Ball End Mill", "{} × {}": "{} × {}",
    "Köşe {}: L={} mm @ ({}, {}, {})": "Corner {}: L={} mm @ ({}, {}, {})", "{} × {} × {} mm blok": "{} × {} × {} mm block",
    "{} × {} × {} mm plaka": "{} × {} × {} mm plate", "{} × {} × {} mm plaka (ölçüye kesilmiş)": "{} × {} × {} mm plate (cut to size)",
    "{} × {} × {} mm lama": "{} × {} × {} mm flat bar",
    "Ø{} × {} mm çubuk": "Ø{} × {} mm bar", "Ø{} × {} çubuk": "Ø{} × {} bar", "{} × {} × {} blok": "{} × {} × {} block",
    "{}×{} diş {} mm (Ø{} matkap × {})": "{}×{} thread {} mm (Ø{} drill × {})",
    "Ø{} delik için erişim yönü bulunamadı (iç boşluk?)": "No access direction found for the Ø{} hole (internal cavity?)",
    "{} ({} kg)": "{} ({} kg)", "{} ({} dm²)": "{} ({} dm²)", "{} × {}": "{} × {}",
    "Katı {}": "Solid {}", "STEP dosyası okunamadı: {}": "The STEP file could not be read: {}",
    "Fiyat listesinde '{}' tezgahı yok": "The price list has no '{}' machine",
    "{} kg": "{} kg", "{} cm³": "{} cm³", "{} mm": "{} mm", "Ø{} × {} mm": "Ø{} × {} mm", "{} × {} × {} mm": "{} × {} × {} mm",
    "Dil: {}": "Language: {}", "Ayar dosyası: {}": "Settings file: {}",
    "{} Tarama Frezesi": "{} Face Mill", "{} tarama frezesi": "{} face mill",
}

# ayırıcılarla bölündükten sonra denenen genel kalıplar
GENERIC = {"{} ({})": "{} ({})", "{} + {}": "{} + {}", "{}: {}": "{}: {}"}

WORDS = {
    "Malzeme": "Material", "Parça": "Part", "parça": "part", "Delik": "Hole", "delik": "hole", "Dişli": "Threaded",
    "dişli": "threaded", "Diş": "Thread", "diş": "thread", "Köşe": "Corner", "köşe": "corner", "Tezgah": "Machine",
    "tezgah": "machine", "Hazırlık": "Setup", "hazırlık": "setup", "Bağlama": "Setup", "bağlama": "setup",
    "adet": "pcs", "Adet": "Quantity", "dk": "min", "saat": "hour", "Rota": "Route", "rota": "route",
    "Kaba": "Rough", "İnce": "Finish", "Matkap": "Drill", "matkap": "drill", "Kılavuz": "Tap", "kılavuz": "tap",
    "Parmak Freze": "End Mill", "parmak freze": "end mill", "Freze": "Mill", "Torna": "Lathe", "torna": "lathe",
    "Delme": "Drilling", "Teklif": "Quote", "Maliyet": "Cost", "maliyet": "cost", "Toplam": "Total", "toplam": "total",
    "Birim": "Unit", "Kör": "Blind", "kör": "blind", "Boydan": "Through", "dişsiz": "unthreaded", "Dişsiz": "Unthreaded",
    "blok": "block", "çubuk": "bar", "plaka": "plate", "lama": "flat bar", "ölçüye kesilmiş": "cut to size",
    "derinlik": "depth", "Derinlik": "Depth", "çap": "diameter", "Çap": "Diameter", "Ham": "Raw", "ham": "raw",
    "Sonrası": "After", "keskin": "sharp", "Keskin": "Sharp", "iç": "inner", "İç": "Inner", "yüzey": "surface",
    "Yüzey": "Surface", "kalacak": "kept", "eklendi": "added", "kaldırıldı": "removed", "ve": "and", "ile": "with",
    "için": "for", "veya": "or", "ya da": "or", "yok": "none", "var": "present", "Seçili": "Selected", "seçili": "selected",
    "Kaydedildi": "Saved", "kaydedildi": "saved", "Hata": "Error", "uyarı": "warning", "UYARI": "WARNING",
    "Tarama Frezesi": "Face Mill", "Küresel Uçlu": "Ball End", "Pah": "Chamfer", "Eksenel": "Axial",
    "Canlı Takım": "Live Tool", "Kesme": "Cut-Off", "Alın": "Face", "Tornalama": "Turning", "Frezeleme": "Milling",
    "Boşaltma": "Roughing", "Kontur": "Contour", "Kalan Malzeme": "Rest Material", "İşleme": "Machining",
}

EXACT.update({
    "Bu Parça CNC ile Üretiliyor": "This Part Is Made by CNC Machining",
    "Bu Parça CNC ile Üretiliyor (Ek Proses / Dikkat Gerekli)": "This Part Is Made by CNC Machining (Extra Process / Care Needed)",
    "Bu Parça Yalnız CNC ile Üretilemez": "This Part Cannot Be Made by CNC Alone",
    "Ayrıntılar": "Details", "Ayrıntıları Gizle": "Hide Details", "Ayrıntılar için tıklayın": "Click for details",
    "Tüm yüzeyler ve delikler takımla erişilebilir": "All faces and holes are reachable by tools",
    "Parçanın içinde kapalı boşluk var: takım ulaşamaz (döküm, 3B baskı ya da parçayı bölüp kaynak/montaj gerekir)":
        "The part has an enclosed internal void: no tool can reach it (casting, 3D printing or split + weld/assembly needed)",
    "Serbest form yüzeyler: 3B / 5 eksen frezeleme": "Freeform surfaces: 3D / 5-axis milling",
})
TEMPLATES.update({
    "{} deliğe dışarıdan erişim yönü bulunamadı": "No outside access direction found for {} holes",
    "{} keskin iç köşe: frezeyle radyussuz olmaz, tel erozyon ek prosesi hesaba katıldı":
        "{} sharp inner corners: milling leaves a radius, wire EDM added as an extra process",
    "{} keskin iç köşe takım radyusuyla işlenecek (radyuslu kabul)": "{} sharp inner corners will be cut with the tool radius (radius accepted)",
    "En küçük iç radyus R{} mm: Ø1 altı mikro takım gerekir": "Smallest inner radius R{} mm: micro tools below Ø1 needed",
    "{} delik çok derin (L/D > 15): gun drill / derin delik delme gerekir": "{} holes are very deep (L/D > 15): gun drilling needed",
    "{} eğik erişim yönü: 4/5 eksen ya da açılı bağlama": "{} angled access directions: 4/5-axis or angled fixturing",
    "En ince et {} mm: titreşim ve deformasyon riski, hafif pasolarla işlenmeli": "Thinnest wall {} mm: chatter and distortion risk, use light passes",
    "En ince et {} mm": "Thinnest wall {} mm",
})

EXACT.update({
    "Kalite Kontrol Saat Ücreti (USD/saat)": "Quality Control Hourly Rate (USD/h)",
    "CMM Saat Ücreti (EUR/saat)": "CMM Hourly Rate (EUR/h)",
    "El Aletiyle Ölçüm Oranı (1 = Her Parça)": "Hand-Gauge Inspection Rate (1 = Every Part)",
    "CMM Numune Oranı (İlk Parça Hariç)": "CMM Sampling Rate (Excluding First Article)",
    "Ölçüm ve Kontrol (El Aletleri)": "Inspection (Hand Gauges)",
    "CMM Ölçümü (Programlama Dahil)": "CMM Inspection (Incl. Programming)",
    "Hassas İşleme (Tolerans / Yüzey)": "Precision Machining (Tolerance / Surface)",
})

EXACT.update({
    # teknik resim
    "Katı Model": "Solid Model", "Teknik Resim": "Drawing", "Teknik Resim Yükle (PDF)...": "Load Drawing (PDF)...",
    "Kaldır": "Remove", "Uzaklaştır": "Zoom Out", "Yakınlaştır": "Zoom In", "Sığdır": "Fit",
    "Sayfayı Sığdır": "Fit Page", "Genel Tolerans:": "General Tolerance:",
    "ISO 2768-f (İnce)": "ISO 2768-f (Fine)", "ISO 2768-m (Orta)": "ISO 2768-m (Medium)",
    "ISO 2768-c (Kaba)": "ISO 2768-c (Coarse)", "ISO 2768-v (Çok Kaba)": "ISO 2768-v (Very Coarse)",
    "Teknik Resim Yükleyin (İsteğe Bağlı)": "Load a Drawing (Optional)",
    "Başlamak İçin Dosya Sürükleyin": "Drag a File to Start",
    "STEP Dosyasını Sürükleyin": "Drag a STEP File", "Teknik Resmi (PDF) Sürükleyin": "Drag a Drawing (PDF)",
    "Katı model: .step / .stp": "Solid model: .step / .stp",
    "İsteğe bağlı: toleranslara göre maliyet": "Optional: cost from tolerances",
    "ya da tıklayıp seçin": "or click to choose",
    "Dosyayı buraya sürükleyin ya da tıklayıp seçin": "Drag the file here or click to choose",
    "Dosyayı pencerenin herhangi bir yerine de bırakabilirsiniz.": "You can also drop the file anywhere in the window.",
    "Teknik resim zorunlu değildir. Yüklenirse ölçüler, toleranslar ve ölçüm aletleri maliyete eklenir.":
        "A drawing is optional. If loaded, dimensions, tolerances and inspection tools are added to the cost.",
    "Teknik Resim Aç": "Open Drawing", "Ölçü Ekle...": "Add Dimension...", "Değiştir...": "Edit...", "Sil": "Delete",
    "Resimde bir yazıya tıklayın ya da ölçüyü elle yazın": "Click a text on the drawing or type the dimension",
    "Resimdeki bir yazıya tıklayarak ölçü ekleyebilirsiniz. Kutu renkleri ölçüm aletini gösterir: yeşil kumpas, mavi mikrometre, turkuaz mastar, turuncu komparatör, kırmızı CMM.":
        "Click a text on the drawing to add a dimension. Box colours show the inspection tool: green caliper, blue micrometer, teal gauge, orange dial indicator, red CMM.",
    "Ölçü": "Dimension", "Tür": "Type", "Tolerans": "Tolerance", "Model Özelliği": "Model Feature",
    "Ölçüm Aleti": "Inspection Tool", "sn/Parça": "s/Part", "Ek İşleme": "Extra Machining",
    "Doğrusal Ölçü": "Linear Dimension", "Çap": "Diameter", "Geçme (ISO 286)": "Fit (ISO 286)", "Diş": "Thread",
    "Geometrik Tolerans": "Geometric Tolerance", "Yüzey Pürüzlülüğü": "Surface Roughness",
    "Doğrusallık": "Straightness", "Düzlemsellik": "Flatness", "Dairesellik": "Circularity",
    "Silindiriklik": "Cylindricity", "Çizgi Profili": "Profile of a Line", "Yüzey Profili": "Profile of a Surface",
    "Açısallık": "Angularity", "Diklik": "Perpendicularity", "Paralellik": "Parallelism", "Konum": "Position",
    "Eş Merkezlilik": "Concentricity", "Simetri": "Symmetry", "Salgı": "Runout", "Toplam Salgı": "Total Runout",
    "Kumpas": "Caliper", "Mikrometre": "Micrometer", "İç Mikrometre": "Inside Micrometer",
    "Tampon Mastar": "Plug Gauge", "Çatal Mastar": "Snap Gauge", "Diş Tampon Mastarı": "Thread Plug Gauge",
    "Komparatör": "Dial Indicator", "Yüzey Pürüzlülük Cihazı": "Surface Roughness Tester",
    "Görsel Kontrol": "Visual Check", "CMM": "CMM",
    "Yüzey": "Surface", "Delik Konumları": "Hole Positions", "İç Ölçü / Cep": "Inner Dimension / Pocket",
    "Genel (Belirtilmeyen Yüzeyler)": "General (Unspecified Surfaces)", "Eşleşmedi": "Not matched",
    "taşlama / parlatma": "grinding / polishing", "ince finiş pasosu (Ra 0,8)": "fine finishing pass (Ra 0.8)",
    "finiş pasosu (Ra 1,6)": "finishing pass (Ra 1.6)", "hassas konumlama (tek bağlama)": "precise positioning (single setup)",
    "taşlama / lepleme": "grinding / lapping", "hassas finiş": "precision finishing", "finiş pasosu": "finishing pass",
    "hassas bara ile işleme": "precision boring", "raybalama": "reaming", "ince delik finişi": "fine hole finishing",
    "taşlama": "grinding", "hassas finiş pasosu": "precision finishing pass",
    "Ölçü / Tolerans": "Dimension / Tolerance", "Resimdeki Yazı": "Text on Drawing", "Simge Ekle": "Insert Symbol",
    "Tekrar Sayısı (4x gibi)": "Repeat Count (like 4x)", "Otomatik": "Automatic",
    "Boş bırakılırsa program modelle eşleştirir": "If empty, the program matches it to the model",
    "Tanınmadı: ±, sapma, geçme (H7), diş (M8), GD&T simgesi ya da Ra yazın.":
        "Not recognised: type ±, deviation, fit (H7), thread (M8), a GD&T symbol or Ra.",
    "Otomatik alet": "Automatic tool", "Yazı tolerans olarak tanınmadı.": "The text was not recognised as a tolerance.",
    "Ölçü Ekle": "Add Dimension", "Bu ölçü tabloya eklensin mi?": "Add this dimension to the table?",
    "toleranslı ölçü": "toleranced dimensions", "Genel tolerans": "General tolerance",
    "resimde bulunamadı, varsayılan": "not found on drawing, default",
    "PDF'te yazı katmanı yok: ölçüleri elle ekleyin.": "The PDF has no text layer: add dimensions manually.",
    "El aletleriyle ölçüm": "Hand-gauge inspection", "özellik": "features", "programlama": "programming",
    "Ek işleme": "Extra machining", "Parça başı": "Per part", "adet": "pcs",
    "Program seçti (Değiştir ile elle seçilebilir)": "Chosen by the program (can be changed with Edit)",
    "Elle seçildi": "Chosen manually", "STEP PMI toleransları": "STEP PMI tolerances",
    "Bu PDF'te okunabilir yazı katmanı yok (yazılar çizgi olarak basılmış). Ölçüleri 'Ölçü Ekle...' ile elle girebilirsiniz.":
        "This PDF has no readable text layer (text is drawn as lines). You can enter dimensions with 'Add Dimension...'.",
    "Kontrol Planı": "Inspection Plan", "Kontrol Planı (Teknik Resim Toleransları)": "Inspection Plan (Drawing Tolerances)",
    " (varsayılan)": " (default)", "MALİYET ANALİZİ VE TEKLİF": "COST ANALYSIS AND QUOTE",
    "CNC Talaşlı İmalat": "CNC Machining", "Parça": "Part", "Tarih": "Date", "uyarı": "warnings",
    "Program Adı": "Program Name",
})
TEMPLATES.update({
    "Ölçü {} – Düzenle": "Dimension {} – Edit",
    "{} Delik Ø{}": "{} Holes Ø{}", "Dış Çap Ø{}": "Outer Diameter Ø{}", "Dış Ölçü {} ({} mm)": "Outer Size {} ({} mm)",
    "{} Dişli Delik ({})": "{} Threaded Holes ({})",
    "PDF okunamadı:\n{}": "PDF could not be read:\n{}",
    "{} cm³ talaş · adaptif, kademe {} mm": "{} cm³ chips · adaptive, step-down {} mm",
    "{} delme + diş frezeleme": "{} drilling + thread milling", "{} diş frezesi": "{} thread mill",
    "3B görüntü: {} sonrası ara ürün · turuncu: bu işlemde kaldırılan talaş":
        "3D view: workpiece after {} · orange: chips removed in this operation",
    "Genel tolerans: {}. Ölçüm aleti tolerans aralığına ve geometrik tolerans türüne göre seçilmiştir; CMM ölçümü ilk parçada tam, sonra numune oranında maliyete eklenmiştir.":
        "General tolerance: {}. Inspection tools are chosen by tolerance band and geometric tolerance type; CMM inspection is costed in full for the first article, then at the sampling rate.",
})

EXACT.update({
    "Aç": "Open", "Diğer dosyayı beklemeden aç": "Open without waiting for the other file",
    "Yükleniyor...": "Loading...", "Açıldı": "Opened",
    "Hazır · diğer dosyayı da ekleyebilirsiniz": "Ready · you can add the other file too",
    "Tema": "Theme", "CMM Saat Ücreti (EUR/saat)": "CMM Hourly Rate (EUR/h)",
})
