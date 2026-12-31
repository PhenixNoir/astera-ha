# Sürüm notları

## 1.17.39

- **Baskı dosyasını ürünün üzerine bırak:** `.gcode.3mf` dosyasını bilgisayardan sürükleyip ürünün üzerine bırakınca onay penceresi açılır, onaylayınca hazır baskı dosyalarına eklenir. Ürün kartlarında, listede, Gerekenler'de ve sağ tık menüsünün açıldığı diğer ürün satırlarında çalışır.
- Birden fazla dosya bırakılırsa onay pencereleri sırayla açılır; pencerede hangi ürüne ekleneceği yazar.
- Boşluğa bırakılan dosya artık paneli kapatıp tarayıcıda açılmaz.

## 1.17.38

- **Plakaya göre tabla ısısı:** baskı verirken plakayı seçince tabla ısısı kendiliğinden ayarlanır (Dokulu ve Pürüzsüz PEI 60°, Cool Plate SuperTack 45°). Değerler Ayarlar → Üretim → Tabla ısıları'ndan değişir; boş bırakılan plakada dosyadaki ısı kalır. Yalnız PLA baskılarda geçerlidir, yüklediğiniz dosyanın aslı değişmez.
- Plaka listesine Cool Plate SuperTack eklendi.
- Plaka seçimi artık hatırlanmaz: her baskı "Dosyadaki" ile açılır. "Tekrar bas" ve "Geçen seferki gibi" o baskının plakasını getirir.

## 1.17.37

- **Ürün sağ tık menüsü her yerde aynı:** hangi sekmede olursan ol aynı maddeler aynı sırada çıkar, "Trendyol'da aç" da içinde. O ürün için geçerli olmayan madde kaybolmaz, soluk durur.
- Menü artık ürün listesi, ürün sayfası, Terminler, Kuyruk, Buybox ve İstatistik satırlarında da açılır.
- Terminler: panel dışında değişen terminlerin açıklaması düzeltildi (Trendyol kendisi de değiştirmiş olabilir).

## 1.17.36

- **Yeni "Bas" penceresi:** adet tekerlekten seçilir (sürükle, çevir ya da yaz), plan ve bitiş saati anında görünür.
- Birden fazla yazıcı seçince her birinin renk → yuva yerleşimi ayrı ayarlanır; istersen tek dokunuşla hepsine uygulanır.
- "Geçen seferki gibi" düğmesi ürünün son baskısındaki adet, yazıcı, yuva ve seçenekleri getirir.
- **Renk değişimi penceresi:** panelden verilen baskı renk değişimi için durunca hangi yuvadan hangi rengin çıkıp hangisinin takılacağı gösterilir; bildirimde de renk ve yuva yazar.
- **Üç kısayol kutucuğu:** sol üstte, her profilin kendi seçtiği sayfa ya da işlem, canlı bilgisiyle.

## 1.17.35

- Ana menü: fareyle bir başlığın üzerine gelince alt sayfaları açılan panelde görünür, tek tıkla gidilir; bekleyen sayılar da yanında yazar
- Ayarlar'ın üzerine gelince ayar bölümleri açılır
- Klavyeyle de çalışır: başlıktayken ↓ açar, Esc kapatır

## 1.17.34

- Hepsiburada / HepsiJet: hazırlanan sipariş sonraki eşitlemede yeniden Yeni listesine düşmüyor, Hazırlanıyor'da kalıyor ve paket numarası silinmiyor
- Bu yüzden listede takılı kalmış paketlenmiş siparişler ilk eşitlemede kendiliğinden Hazırlanıyor'a geçer

## 1.17.33

- Kuyruk: "Kuyruğu temizle" düğmesi, sırada bekleyen tablaların hepsini çıkarır; yazıcı kartındaki "Temizle" yalnız o yazıcınınkileri. Önce sorar, sonra 10 saniye "Geri al" çıkar. Basan ve sonuç bekleyen tablalara dokunmaz

## 1.17.32

- Gerekenler: rafta olmayan adet baskıdaysa sipariş satırında yazar ("rafta yok ama 4 tane baskıda"); bir kısmı baskıdaysa kaç tane daha basılması gerektiği de görünür
- Baskıdaki adetler siparişlere son teslim sırasıyla dağıtılır

## 1.17.31

- Yeni baskı: "Tablada birden fazla ürün var" tiki. Pencere genişler, birden çok ürün işaretlenir, her birinin adedi ayrı girilir; aynı renkler tek satırda toplanır
- Tabla bitince bütün ürünlerin sağlam adedi tek pencerede sorulur; tek bildirim gelir, makine saati bir kez sayılır
- Makine çizelgesinde aynı tabladaki ürünler tek çubukta görünür
- Özel siparişte toplam fiyat her zaman elle yazılabilir
- Üst menüde Ayarlar düğmesi yenilendi, geçiş animasyonu düzeldi
- Cam görünümde sayfa kaydırılınca üstte kalan sert kenarlı bulanık şerit düzeldi
- Windows için yeni Baslat.bat ve görselli kurulum kılavuzu

## 1.17.30
- Mağazanızla aynı ilçeden sipariş bandı artık Kargoda ve Teslim siparişlerinde de çıkıyor (iptal ve iadelerde çıkmaz).

## 1.17.29
- Pano'nun en üstünde haftalık istatistik: pazartesiden pazara gelen siparişler (arkada bir önceki hafta), günün yoğun saatleri ve kategoriye göre satış. Oklarla eski haftalar, düğmeyle son 4 haftanın ortalaması.
- Mağazanızla aynı ilçeden sipariş açılınca üstten turkuaz bant iner ve kendi sesi çalar (il ve ilçe: Ayarlar → Kargo).
- Notu olan sipariş açılınca not kartı yanıp söner, hafif bir ses çalar. "Ses kapalı" ise yalnız görüntü çıkar.
- Profil menüsünde "Paketleme bitti": bugün paketlenen ve kalan sipariş sayısını gösterir.
- Telefonda Pano: uzun baskı adı sayfayı genişletip alt menüyü ekranın altına itmiyor; "Bölümler" düğmesi artık kırpılmıyor.
- Boş veriyle ilk kurulumda panelin açılmaması düzeltildi.

## 1.17.28
- Profiller: sağ üstteki düğmeden profil ekleyin, değiştirin. Hazırlanan her sipariş o an seçili profile yazılır; düğmede bugünkü sayı görünür.
- Yeni sayfa: Siparişler → Hazırlananlar. Günlük, haftalık ve aylık liste, kişi süzgeci, günün siparişleri ve kimin hazırladığı (yanlışsa oradan düzeltilir).
- Barkod, baskı, stok ve özel sipariş işlemleri de kişi başına kaydedilir.
- Tema, renk, cam görünüm, menü düzeni ve liste seçimleri profile kaydedilir, başka bilgisayarda da gelir. Yazıcı, Trendyol ve kargo ayarları ortaktır.
- Telefonda Ayarlar, profil düğmesinin altında.

## 1.17.27
- Akıcılık: durmadan yanıp sönen süsler artık sayfayı her karede yeniden hesaplatmıyor; panel boştayken neredeyse hiç iş yapmıyor, kaydırma hafifledi.
- Daha önce açılan sayfalar sunucuyu beklemeden geliyor, güncel veri arkadan yükleniyor.
- Uzun tablolar parça parça ekleniyor; üst menüdeki cam damla ekran kartında kayıyor.
- Cam görünümde pencerelerin arkası artık bulanık değil, neredeyse opak. Listelerdeki "gecikti" rozetleri yanıp sönmüyor.
- Ayarlar → Genel → Tema ve görünüm: Kare hızı göstergesi (bu cihaz).

## 1.17.26
- Telefon sürümü elden geçirildi: bölümler başlığa dokununca açılıp kapanıyor (Ayarlar, Giderler, Makine çizelgesi, istatistiklerin çoğu kapalı geliyor, son hali hatırlanıyor); az kullanılan düğmeler "Seçenekler" altında.
- Telefonda tablolar satır kartı olarak görünüyor; uzun bildirimler, makara penceresi ve Masa'daki paket şeridi ekrana sığıyor.
- iPhone'da kutuya dokununca sayfanın kendiliğinden yakınlaşması kapatıldı; pencereler görünen alana göre boylanıyor.
- + düğmesi küçüldü, aşağı kaydırınca çekiliyor, gerekmeyen sayfalarda çıkmıyor.
- Cam görünümde telefonda kaydırınca yazılar sekmelerin arkasından görünmüyor.

## 1.17.25
- Trendyol mikroihracat (yurt dışı) siparişleri ayrı görünüyor: mor rozet ve ülke, listede ve Masa'da mor şerit, Masa'da menşe ülke uyarısı; pazaryeri süzgecinde "Trendyol · yurt içi" ve "Mikroihracat" seçenekleri.
- Bas penceresi: adet değişince AMS renk panosu baştan çizilmiyor, pencere üstten sabit, +/− düğmeleri kaymıyor.
- Baskı bitti penceresinde "sıradaki baskıyı başlat" kutusu pencereyi taşırmıyor.
- Cam görünüm: üst menüdeki cam damla sekmeler arasında yeniden kayarak geçiyor.

## 1.17.24
- **WhatsApp'a kendime mesaj:** Ayarlar → Bildirimler → "WhatsApp (kendime)". Ücretsiz CallMeBot servisiyle kendi numarana mesaj; anahtar yalnız sunucuda durur. Varsayılan olarak yalnız **gün sonu özeti**: her gün seçilen saatte bekleyen, ürünleri hazır ve ürünü eksik sipariş sayısı (Siparişler ekranıyla aynı hesap). Panel kapalıyken de sunucudan gider; "Şimdi gönder" ve "Deneme mesajı" düğmeleri var. İstenirse baskı, alarm, sipariş, müşteri bildirimleri de seçilebilir; aynı anda gelenler tek mesajda toplanır.
- **Baskı bitti → sıradakini başlat:** Baskı bitti penceresinde, o yazıcıda kuyrukta bekleyen tabla varsa "Tabla temiz, sıradaki baskıyı başlat" seçeneği; işaretlenirse sonuç kaydedilince sıradaki tabla hemen yazıcıya gider.

## 1.17.23
- **Baskı alarmı:** Basan yazıcıya isteğe bağlı "bitince alarm" (Kuyruk kartındaki zil, yazıcı çubuğunda sağ tık, yazıcı ayrıntı penceresi). Baskı bitince panelde tam ekran pencere: büyük saat, hangi yazıcının ne zaman bitirdiği ve yavaşça yükselen alarm sesi. Yalnız "Ertele · 5 dk" var; ertelenince 5 dakikada bir yeniden çalar, o makineye yeni baskı verilince kendiliğinden kapanır. Kuruluyken sol altta durum hapı (bitiş tahmini / erteleme geri sayımı); alarm kuruluyken ekranın kapanması engellenir (destekleyen tarayıcılarda).

## 1.17.22
- **Cam görünüm akıcılığı:** Takılmalar giderildi (Ayarlar sayfasının açılmaması da buna bağlıydı). Renk lekeleri sabit, bulanıklık yalnız menü, alt dock, sağ tık menüsü, pencereler, sipariş çekmecesi ve kaydırınca üst şeritte; kartlar bulanıklıksız yarı saydam. Fare ışığı artık tek hafif katman. Ölçümde kare başı süre 136 ms → 17 ms.

## 1.17.21
- **Cam görünüm:** Ayarlar → Tema ve görünüm → "Cam görünüm (bu cihaz)". Yarı saydam buzlu cam yüzeyler, vurgu renginden yavaş akan renkli zemin, fareyi izleyen ışık; masaüstünde ortada yüzen hap menü (seçili sekmede kayan cam damla), telefonda yüzen alt dock; pencereler tıklanan yerden yaylanarak büyür, sağ tık menüsü ve bildirimler yaylı açılır. Başlık şeridi kaydırınca buzlanır. Sade modda kapalı; yazdırma etkilenmez; kapalıyken görünüm aynı.

## 1.17.20
- **Sağ tık → Baskı dosyaları:** Siparişlerdeki ürün satırlarında, Gerekenler'de ve Ürünler kartlarında sağ tık menüsüne "Baskı dosyası ekle (gcode / 3MF)" eklendi (dosyası varsa "Baskı dosyaları · N dosya"). Ürün sayfasını açar, Baskı dosyaları bölümüne kaydırır ve vurgular.

## 1.17.19
- **Özel sipariş: kalem ayrıntıları:** Her kalemde "Ayrıntı" düğmesi; açılınca renk, alt renk, gramaj, malzeme (filament / reçine türü) ve not. Listede görünmez; dolu alan sayısı düğmede, özeti üstüne gelince.
- **Excel şablonu:** İçe aktar → Excel'den "Kalemlerle indir" / "Boş şablon indir" ve kalem listesindeki ızgara düğmesi. Doldurulan dosya geri bırakılınca kodu olan kalemler güncellenir, kodsuzlar eklenir (Geri al ile dönülür). Klasörden içe aktarmada ayrıntılar boş kalır.
- **Yazıcıların günü:** Panel dışından gönderilen ya da "hangi baskı" seçilmemiş işler artık "basıyor" görünür ve şeritte kesikli blok olarak çizilir; plan önerileri bu baskı bittikten sonra başlar, boşta sayısı doğru sayılır.

## 1.17.18
- **Tekrar bas:** Yazıcı hata verdiğinde uyarı penceresinde "Gördüm"ün yanında "Tekrar bas" var; kuyruktaki başarısız kartın "Tekrar bas" düğmesi de aynı şeyi yapar. Bas penceresi son baskının yazıcısı, adedi, renk → yuva eşlemesi ve baskı seçenekleriyle dolu açılır, istenen değiştirilip gönderilir; gönderince başarısız kart kalkar.
- **Kuyruk görselleri:** Kayıt listesinde, şu anki ve başarısız baskı kartında panel ürününün resmi gösterilir; ürünün resmi yoksa dosyadaki görsel.
- Bas penceresinde "N kez" seçilince bildirimde tekrar sayısı yazmıyordu, düzeltildi.

## 1.17.17
- **Kuyruk: renk → yuva:** Basılmakta olan tablanın kartında, çok renkli (2+) baskıda dosyadaki her rengin hangi yuvaya gittiği gösterilir (örn. ⚫1 🔴2 🟡2). Birden çok AMS'te "2·3" biçiminde; eşleme seçilmediyse noktalı çerçeve.

## 1.17.16
- **Kargo takibi:** Kargoda sekmesinde takip numarası tıklanabilir (Trendyol bağlantısı ya da kargotakip.trendyol.com); kaç gündür kargoda olduğu yazıyor; 5 gün ve üstü uyarı şeridi ve "Yalnız bunları göster". Sipariş penceresinde de bağlantı ve uyarı var. Özet satırı artık dış bağlantıları yutmuyor.
- **İade kararı:** Müşteriden dönen ürün için "Stoğa ekle / Hasarlı · yeniden bas / Çöp" (geri alınabilir). Hasarlılar üretim planına "İade · hasarlı" olarak düşer. "İade edildi" ve "Teslim edilemedi" paketleri artık eşitlemeye dahil.
- **Masada dikkat şeridi:** Hediye, not ve uyarı kuralı olan siparişte paketlerken en üstte belirgin şerit; sıradaki listede 📝 işareti. Not düzenlerken "Vazgeç" masayı yenilemiyordu, düzeltildi.
- **Pause'lu baskı:** Başlatırken "Başında biri olmalı" uyarısı; yazıcı duraklayınca telefona bildirim, devam edince kapanır.
- **Sistem sağlığı:** Üst çubukta nabız düğmesi: Trendyol/Hepsiburada eşitleme, yazıcılar, disk, yerel yedek ve Google Drive durumu. Eşitleme durursa Siparişler'in üstünde uyarı şeridi.

## 1.17.15

- Bas penceresi ve Yeni baskı → Yazıcıya gönder: **kaç kez** sayacı (− 1× +). Aynı tablalar art arda o kadar kez kuyruğa girer (en fazla 20); "Tabla boş" işaretliyse ilki hemen gönderilir, diğerleri sırada bekler.
- Bas penceresinin alt satırı tek satıra sığıyor.

## 1.17.14

- Ayarlar → Uygulama → **Sipariş ekranı (bu cihaz)**: "Eski sipariş ekranı" seçilirse o bilgisayarda Siparişler → Trendyol her zaman eski liste görünümünde açılır; paketleme masası, Masa/Liste düğmesi ve ↑↓ kısayolu kapanır. Diğer cihazlar etkilenmez.

## 1.17.13

- Paketleme masası: sipariş hazırlandıktan sonra ekran artık en üste atlamıyor. Soldaki kuyruğun kaydırma konumu korunuyor, hazırlanan sipariş yerinde kalıyor, barkodu basılınca bir alttaki sipariş açılıyor.
- Masa görünümünde ↑ ↓ tuşlarıyla önceki / sonraki sipariş (← → da çalışır).
- Liste görünümünde pencere kapalıyken ↓ ilk, ↑ son siparişi açar.

## 1.17.12

- Termin: ürüne bağlı arşivdeki Trendyol ilanları artık "Trendyol'da şu an" hesabına ve profil gönderimine girmiyor (yanlış "1–2 gün" görünmüyor).
- Termin ekranında bir ürünün barkodlarının terminleri farklıysa hangisinin kaç gün olduğu satırın altında yazıyor.
- Termin gönderiminde Trendyol bir barkodun sonucunu bildirmezse artık "başarılı" sayılmıyor; 90 saniye sonra Trendyol'daki gerçek termin okunuyor.

## 1.17.11

- Baskı dosyasındaki **duraklatmalar** okunuyor (G-code taranmadan, dilimleyicinin katman listesinden): yükleme onayında, plaka hücresinde ve Bas penceresindeki planda "⏸ 12. katman" etiketi. Eski dosyalar açılışta bir kez taranır.
- Bir AMS yuvasına birden çok renk verildiğinde uyarı artık dosyada duraklatma olup olmadığını söylüyor (varsa hangi katmanda; yoksa nasıl ekleneceği).
- Gerekenler: bazı sipariş numaralarının üstüne gelince önizleme açılmıyordu (sipariş yüklü listede yoksa); artık sunucudan tazeden alınıyor.

## 1.17.10

- Özel siparişlere kendiliğinden **sipariş numarası** (PO-1001, PO-1002…). Var olan siparişler geliş sırasıyla numaralanır.
- Numara pano kartlarında (tıklayınca kopyalanır), sipariş penceresinin başlığında, sağ tık menüsünde ve Ctrl K aramasında ("PO-1002" ya da "1002").
- Ayarlar → Mağaza ve Kargo → Sipariş numarası: önek ve sıradaki numara değiştirilebilir (yalnız yeni siparişleri etkiler).

## 1.17.9

- Paketleme masası: soldaki sıradaki paketler listesi artık üstteki **Sırala** seçimine uyuyor (tarih, son teslim, tutar, kâr, adet, müşteri, şehir). Barkodu bekleyen yarım paketler yine en üstte; açık sipariş sıralama değişince değişmiyor.

## 1.17.8

- Yazıcı ekranından başlatılan bir baskıyı panelde kaydederken (Yeni baskı) artık "Yazıcıya gönder" kutusu çıkmıyor; yazıcı zaten basıyor.
- Bas penceresi ve Yeni baskı → Yazıcıya gönder: "Tabla boş" işaretlenmezse düğme **Kuyruğa ekle** olur; tabla kuyruğa girer, yazıcı boşalınca "Tabla boş · başlat" sorulur. Meşgul yazıcıda "Tabla boş" anahtarı hiç çıkmaz.
- Basan yazıcıya verilen tabla artık gönderilmeye çalışılmıyor ("Yazıcı şu an basıyor" hatası yok), doğrudan kuyruğa giriyor.
- Yeni baskı → Yazıcıya gönder kutusunda da baskı seçenekleri (tabla seviyeleme, kalibrasyonlar, timelapse, ilk katman, plaka).
- Kuyruk: her tablada **Çoğalt** (kopyası sıranın sonuna; "Bir tane daha"), kayıttaki eski tablalarda **Tekrar**. Uzun ürün adları iki satıra sığıyor.

## 1.17.7

- Ürüne **Üretim planına dahil** ayarı (Ürünü düzenle → En az stok altında). Kapalıyken ürün stok ve satış hızına göre plana girmez; yalnız sipariş gelip rafta yetmeyince girer (figürler, siparişe özel ürünler). Ayar renk varyantlarında ortak.
- Plan ekranında stok/satış kalemlerine × (plandan çıkar, geri alınabilir); Ürünler → Seç'te toplu "Plan…" seçimi.
- Paketleme masası: Trendyol panelinden hazırlanıp barkodu orada basılan siparişler artık kuyrukta birikmiyor (yalnız bugün hazırlananlar); "Barkodu başka yerden bastım, sıradakine geç" bağlantısı.
- Kendiliğinden işleme al açıkken sipariş çıkarınca "N adet stoktan düştü" bilgisi 0 görünüyordu, düzeldi.
- Özel sipariş sağ tık → "Kalem etiketleri" açılmıyordu, düzeldi.
- Silinmiş bir baskıda "Şimdi bitir" / "Ertele" sunucu hatası veriyordu; artık "Baskı bulunamadı" der.
- Bugün sayfasında zaman çizelgesindeki kargo saati etiketi telefonda taşıyordu, düzeldi.

## 1.17.6

- Siparişler → Trendyol → Yeni artık **paketleme masası**: her seferinde tek sipariş, büyük ürün görselleriyle. Ürünleri işaretle → Hazırlanıyor'a çek → barkodu bas → sıradaki kendiliğinden açılır. Üstte adım şeridi.
- Solda sıradaki paketler (barkod bekleyen yarım paket en üstte) ve bugün çıkanlar.
- Kargo saati şeridi: kalan süre, bugün çıkacak / gecikmiş / eksik ürün / bugün çıkan, sıradakilerin kârı; yeni sipariş sesi aç/kapat.
- Toplu işlem: seçilenleri Hazırlanıyor'a çek, barkodlarını toplu bas.
- Rafta eksik ürüne "Hemen bas" düğmesi.
- "Masa | Liste" düğmesiyle eski listeye dönülebilir; ← → ile önceki / sonraki sipariş.
- "Hazırla" sekmesinin adı **Gerekenler** oldu; ürün görselleri büyüdü.
- Bas penceresindeki × (kapat) düğmesi çalışmıyordu, düzeldi.

## 1.17.5
- Bas penceresi: baskı seçenekleri (tabla seviyeleme, akış / titreşim kalibrasyonu, timelapse, ilk katman denetimi, plaka); son seçim hatırlanır.
- Yazıcılar: karta tıklayınca ayrıntı penceresi (baskı durumu, hız, ışık, kamera, nozul / tabla sıcaklığı ayarı, fanlar, AMS nem ve kalan, tabla işareti algılama, eksen sıfırlama).
- Ürün sayfası: tek yükleme alanı; yazıcı modeli, tabladaki adet ve plaka (soğuk / sıcak) dosyadan okunur, kaydetmeden önce sorulur. Plaka hücrelerde ve Bas penceresinde görünür.
- Yazıcı dosyaları: seçerken liste yenilenmiyor; hızlı seçim (dışarıdan, çıkarılmış .gcode, hepsi).
- Başarısız baskı kartı "Kapat" ile gerçekten kapanır.

## 1.17.4
- AMS: Başlat'ta yuvanın yazıcıdaki renk ayarı dosya rengine göre güncellenir (Generic + renk); Panel her yazıcıda en son takılı renkleri hatırlar, renkler aynıysa kendisi eşler. Yuva makara kaydı yeni renge göre güncellenir.
- Renk eşleme çizimi: makaralar verilen renkte, numaralar üstünde; önceki renk küçük nokta. AMS altındaki yazılar artık kesilmiyor.
- Tabla işareti bulunamadı (0500-8062 / 0300-8006): Panel uyarıyı geçer, baskı devam eder; P2S / H2'de işaret algılama gönderimde kapatılır. Ayarlar'dan kapatılabilir.

## 1.17.3
- Yazıcıda zaten olan baskı dosyası yeniden yüklenmez (dosya adı sabit; varsa doğrudan basılır). Bas penceresinde "yazıcıda" etiketi.
- Hafıza kartı temizliği düzeltildi: Bambu'nun dosya listesi okunamadığı için eski dosyalar hiç silinmiyordu. Panel'in en son kullanılan 12 dosyası kalır, eskiler silinir; dışarıdan gönderilenlere dokunulmaz.
- Yazıcılar → 📁 Dosyalar: yazıcıdaki baskı dosyaları, ürün adı, boyut, son kullanım; Bas ve toplu silme.

## 1.17.2
- Renk eşleme: bir makaraya birden çok renk verilebilir (katman bazlı renk değişiminde makara elle değiştirilir); paylaşılan yuva için uyarı.
- Eşlenen rengi kaldırma (rozetteki ×); elle yapılan eşleme, makaralar bilinmese de yazıcıya gönderilir.

## 1.17.1
- Üretim → Hazır dosyalar: yalnız yazıcı dosyası yüklenmiş ürünler; adet düğmesiyle boştaki yazıcıda tek tıkla Bas penceresi.
- Sipariş penceresinde ürüne sağ tık → "Hemen baskı ver".
- Yeni baskı: hazır yazıcı dosyası önerisi sadeleşti ("… ile gönder" düğmesi, model başına adetler).

## 1.17.0 — Yeni düzen
- Menü üstte: Bugün, Siparişler, Üretim, Ürünler, Müşteri, Atölye, Para (Ayarlar → Görünüm'den sola alınabilir; telefonda altta).
- Bugün: günün akışı (yazıcı şeritleri, kargo saati, terminler) + önem sırasına göre yapılacaklar; Pano ikinci sekmede.
- Üretim panosu: Basılmalı listesinden yazıcı şeridine sürükle-bırak ile baskı.
- Ürün çekmecesi: stok, satış, Trendyol/buybox/termin, birim kâr, baskı dosyaları tek yerde.
- Müşteri → Gelen kutusu: sorular, iadeler, yorumlar tek listede.
- Sade mod (cihaz başına), komut çubuğunda "anka 4 p1s", "kalemlik stok +2", "termin yoğun".
- Renk eşlemesindeki makaradan gram otomatik düşer.
- Sıradaki tabla bekliyor bildirimi; telefonda "Tabla boş · başlat" düğmesiyle tek dokunuş.

## 1.16.25
- Terminler: "Şu anki terminlerden profil" — Trendyol'daki güncel terminler tek tuşla profile kaydedilir.
- Trendyol'da panel dışında (elle) değişen terminler için bildirim ve Terminler sayfasında liste; panelin kendi gönderdikleri uyarı vermez.
- Sunucu: gövdesi okunmayan isteklerin aynı bağlantıdaki sonraki isteği bozması düzeltildi.

## 1.16.24
- P2S ve H2 serisine doğrudan baskı düzeltildi ("Unsupported print file path or name", 0500-4002): dosya cache/ klasörüne yüklenip ftp:///cache/ adresiyle başlatılıyor, AMS eşlemesi yeni biçimde de gönderiliyor. A1 / P1 serisi değişmedi.

## 1.16.23
- Renk eşleme: Bas penceresinde ve Yeni baskı'da AMS / AMS Lite çizimi; dosyadaki renkleri makaralara sürükle-bırak ya da dokun-dokun ile eşle, en yakın renk otomatik eşlenir. Renk adları ürünün Renkler kaydından, yuvalar makara kaydından gelir.
- Yeni Yazıcılar sayfası: ürün resmiyle alttan yukarı dolan ilerleme, canlı sıcaklıklar, AMS yuvaları, duraklat/devam/ışık/hız/durdur, 20 sn'lik kamera düğmesi.
- Yeni baskı penceresine "Yazıcıya gönder" kutusu.
- Ürünlerde ve Hazırla'da sağ tık → "Hemen baskı ver".
- Yazıcı dosyaları (plates) artık HA yedeğine girmiyor.

## 1.16.22
- Makineler → "Bakım ekle" penceresi bozuk görünüyordu (alanlar dar bir şeride sıkışıyordu); düzeltildi.

## 1.16.21
- **Bambu'ya doğrudan baskı:** ürün sayfasında yazıcı modeli × tabladaki adet (1–6) başına dilimlenmiş .gcode.3mf dosyaları. Süre, gram ve filament renkleri dosyadan okunur; başka model için dilimlenmiş dosya kaydedilmez.
- **"Bas" penceresi:** adet, yazıcı seçimi (canlı durum), plan önizlemesi ("14 adet → 6 + 6 + 2 = 3 tabla"), birden çok yazıcıya süreye göre dengeli dağıtım. "Tablalar boş" onayıyla ilk tabla yazıcıya gönderilir, kalanı sıraya girer.
- **Üretim → Kuyruk:** yazıcı başına şu anki tabla ve sıradakiler. "Tabla boşaltıldı, başlat" atlanamayan "Tabla boş mu?" onayı ister. Bekleyen tabla iptal edilir, sırası değişir. Bitince "Tamamlandı — stoğa ekle"; hata / iptalde stok değişmez, "Tekrar bas" çıkar. Tüm tablaların kaydı tutulur.
- **Ayarlar → Makineler:** Bambu bağlantısına model ve "AMS ile bas" seçenekleri eklendi.
- **Yazıcı duraklama / hata penceresi:** sebep, hangi AMS / AMS Lite / yan makara ve hangi yuva olduğu animasyonla gösterilir. Yuva renkleri baskı dosyasından alınır. G-code'daki duraklatma "Filament değiştirme zamanı" olarak ayrı gösterilir.
- Pencereden "Yazıcıda devam ettir" düğmesiyle baskı devam ettirilebilir. Uyarı sesi çalar; bir cihazda "Gördüm" denince her cihazda kapanır.
- Duraklama artık "hata" sayılmıyor.

## 1.16.20
- Pano yenilendi: **Atölye zemini** görünümü. Makineler istasyon olarak (canlı halka, bitiş saati, hata/boşta ışığı), raf (siparişe ve en az stoğa yetmeyen ürünler), kargo masası (kargo saati, kanal sayıları, en acil paketler, ambalaj şeridi) ve mantar pano (yapılacaklar not kâğıdı olarak).
- Raftaki eksik ürünü boş makineye sürükleyince (telefonda dokun-dokun) o makinede baskı penceresi açılır.
- Eski bölümlü pano "Bölümler" düğmesiyle duruyor; seçim cihaz başına hatırlanır.
- Baskı bitti sorusu bir cihazda cevaplanınca (sağlam, sorunlu, yok say, süre ekle) diğer cihazlarda da kendiliğinden kapanır; toplu sonuç penceresi ve masaüstü bildirimi de güncellenir.

## 1.16.19

- Özel sipariş — Stoktan karşıla: ürüne bağlı kalemin eksiği raftaki üründen tamamlanır, kaydedince stoktan düşer (tekli ve toplu).
- Özel sipariş — müşteri hafızası: ad yazarken önceki müşteriler; seçince müşteri şeridi (geçmiş, harcama, not, son siparişi kopyala, eski siparişin kalemlerini ekle).
- Özel sipariş — şablonlar: "Şablon" menüsünden kayıtlı şablonu ekle, siparişi şablon olarak kaydet.
- Özel sipariş — aşamalar: Baskı · Zımpara · Astar · Boya · Vernik, kalem kalem ince çubukla.
- Fire takibi: sorunlu / eksik çıkan sipariş baskısında sağlam çıkmayan adet kaleme fire olarak yazılır, kalem yeniden basılacaklara döner.
- Özel siparişler — takvim görünümü (ay): terminler, geçmiş ve terminsiz siparişler, yoğun günler.
- Kalem etiketi (60×40 mm, Astera markalı): termal yazıcıya ya da tarayıcıdan; seçili kalemler veya bütün sipariş.

## 1.16.18

- Telefon görünümü (katlanan başlık):
  - Başlık kaydırınca tek satıra küçülür.
  - Makine şeridi tek satır özete döner ("2 basıyor · 3 boşta · …"), dokununca açılır.
  - Sekmeler başlığın altına yapışır, seçili sekme görünür alana kayar.
  - Siparişler'de filtreler varsayılan kapalı; kaydırınca yapışan araç çubukları tek satıra iner.
  - Bildirimler alttaki menünün üstünde tek satırlık şerit, üst üste gelenler "+N" ile sayılır; + düğmesi onlar için yukarı kayar.
- Hazırla: her sipariş satırında kanal (Trendyol / Hepsiburada) logosu ve rengiyle.

## 1.16.17

- Siparişler — gecikme takibi: rafta stoğu yetmeyen yeni siparişler son teslime 12 saat kala bildirilir (eksik ürün, adet ve baskı durumu: "baskıda, 14:20'de biter" / "baskıda değil"); baskı yetişmeyecekse kırmızı.
- Siparişler — kargo takibi: etiketi 20 saatten önce basılmış ama kargoya verilmemiş (ya da son teslimi geçmiş hazırlanan) paketler tek bildirimde.
- Siparişler — müşteri etiketleri geçmişten kendiliğinden: sadık müşteri, çok harcayan, daha önce iade / iptal etti, teslim almadığı sipariş var.
- Siparişler: listede olmayan eski bir siparişe (diğer siparişleri / bildirim) tıklanınca tarih aralığı o siparişin gününden bugüne genişler, sipariş açılır.
- Astera Print Manager bağlantısı (özel sipariş): klasörden sipariş açma / yeni dosyaları ekleme, açık siparişleri listeleme, siparişi klasöre bağlama (/api/pm/…). Bağlı siparişin başlığında klasör adı görünür.
- Kutucukların tıklama alanı büyüdü (özel sipariş kalemleri, içe aktarma paneli, baskı penceresinin sağ paneli).

## 1.16.16

- Özel sipariş kalemleri — toplu işlemler:
  - Adla seç: yazdıkça eşleşenler vurgulanır, Enter seçer (Shift+Enter ekler). "S0", aralık "A01-A12", virgülle birden çok.
  - Sırala: ada göre (doğal sıra), basılmamışlar / basılanlar üstte, adede göre.
  - Dışa aktar: listeyi kopyala (Excel'e yapıştırılır) ya da CSV indir.
  - Seçilenlere: adet (−1/+1/hepsi N), FDM/SLA, gram, fiyat, renk.
  - Grupla: seçilenleri tek parçalı kaleme toplar; basılanlar ve baskı kayıtları korunur.
  - Tablalara böl: "tabla başına N" ile baskı penceresi sırayla açılır (Tabla 1/3…).
  - Başka siparişe taşı: aynı müşteriyle yeni siparişe (basılanlar korunur).
  - Basıldı işaretle / Basılmadı yap; hepsinde Geri al.
- Baskı bitti ekranı: özel sipariş baskısında yalnız o baskıya seçilen kalemler görünür, ötekiler katlanmış.
- Birkaç küçük etiketin yazı tipi düzeltildi.

## 1.16.15

- Özel sipariş kalemleri: seçim şeridinde "Seçilenleri sil" (ikinci tıklamada siler) ve "Geri al". Parçalı kalemlerde yalnız seçilen parçalar silinir; bütün parçaları seçiliyse kalem gider. Kaydedince kesinleşir.

## 1.16.14

- Özel sipariş: kalem sınırı 60'tan 500'e çıktı (fazlası kaydedilirken siliniyordu); parçalı kalemde parça sınırı 200, bir baskıya yazılabilen kalem sınırı 1000.
- Özel sipariş kalemleri: listenin üstünde sabit seçim şeridi — tümünü seç, basılmamışlar, türe göre (Kalan FDM / SLA), temizle; Shift ile tıklayınca aradaki kalemler de seçilir.

## 1.16.13

- Baskı penceresi (Bambu'dan açılınca): sipariş elle seçildiğinde bütün kalemler işaretlenmiyor; yalnız tabladaki nesnelerle aynı adlı kalemler tabladaki adetle seçiliyor. Panelin üstünde kaç kalemin eşleştiği, kaç nesnenin kalemlerde olmadığı yazıyor; hiç eşleşme yoksa hiçbiri seçilmiyor.
- Bambu'dan açılan baskıda baskı türü FDM geliyor.
- "Hazır" aşamasındaki ama basılacak kalemi kalan siparişler de nesne eşleştirmesine dahil.

## 1.16.12

- Özel sipariş: kalemleri içe aktarma paneli (pencerenin sağında). 3MF içindeki nesneler ve kopya sayıları, Excel/CSV satırları (ad + adet), klasördeki model dosyalarının adları ya da Excel'den yapıştırılan hücreler; eklemeden önce ön izleme, ad/adet düzeltme, listede olanın adedini artırma. Dosyalar tarayıcıda okunur, yüklenmez.
- Bambu: tabladaki nesneler açık bir özel siparişin kalemleriyle (ya da parçalarıyla) eşleşirse baskı o sipariş için kendiliğinden açılır, kalemler "basılıyor"a geçer ve "doğru mu?" bildirimi çıkar. Kısmi eşleşmede baskı penceresi o siparişle, kalemler seçili açılır.
- Özel sipariş "Reçine / renk" alanı: ürünlerde kayıtlı filament/reçineler (renk yuvarlağıyla), markalar ve önceki siparişlerde yazılanlardan öneri.

## 1.16.11

- Hepsiburada: 1.16.10'da paket numarası kayıtlı siparişlerde barkod alırken çıkan "cannot unpack non-iterable NoneType object" hatası düzeltildi.
- Hazırla: yalnız sipariş listesi kayıyor; başlık, sekmeler ve özet çubuğu yerinde kalıyor. "Bugün paketlenenler" listenin sonuna taşındı.
- Sayfaların altındaki birkaç piksellik taşma giderildi.

## 1.16.10

- Hepsiburada: Hazırlanıyor'a çekerken Hepsiburada hata döndürse de paket orada oluştuysa Panel bunu paket listesinden/sipariş detayından bulup siparişi Hazırlanıyor'a alıyor, stoktan düşüyor ve paket numarasını kaydediyor.
- Hepsiburada: paket numarası kayıtlı olmayan siparişlerde barkod isterken paket otomatik bulunuyor; takılı kalan siparişlerin barkodu çıkıyor.
- Tanı raporuna Hepsiburada bölümü (son paketleme denemesi, hata metni, satır durumları).
- Bambu: nesne adında #P-kodu varsa otomatik başlamasa bile pencerede doğru ürün önceden seçili geliyor; neden kendiliğinden başlamadığı yazıyor.
- Bambu: dilimleyici profil adları (katman, duvar, dolgu, destek…) ürün adı sanılmıyor.

## 1.16.9
- Bambu: MakerWorld projelerinde yazıcıya giden "0.4mm NOZZLE, 4COLORS, AMS - FASTER PRINT" gibi genel profil adları artık ürün tanımada kullanılmaz ve öğretilmez (eski hatalı eşleşmeler de yok sayılır); tanıma tabladaki nesne adlarından yapılır.
- Ürün penceresi açıkken dosya okunursa: nesneler tanındıysa baskı başlar ve pencere kapanır; tanınmadıysa nesne adları pencereye eklenir.
- Yazıcıda aynı adlı birden çok dosya varsa önce adı tam tutan okunur. Tanı raporunda yazıcı dosyasının okunup okunmadığı ve tabladaki nesneler görünür.

## 1.16.8
- Bitmiş ama ürünü girilmemiş baskı: ürünü seçtiğin pencerenin altında sonuç şeridi (sağlam adet · Sağlam · Sorunlu); ikinci pencere açılmaz. Parçalı ürün ve kalemli özel siparişte eski sonuç penceresi kalır.
- Yeni baskı → "Diğer amaçlı" sekmesine geçince "Diğer" kaydı kendiliğinden seçilir; listeden seçmeden doğrudan baskıya verilebilir.

## 1.16.7
- Ayarlar → Üretim: "Bambu baskısını dosyadaki nesnelerden tanıyınca kendiliğinden başlat" aç/kapa. Kapalıyken her baskıda ürün sorulur; nesne adları yine pencerede görünür ve öğretilir.

## 1.16.6
- Bambu: baskı başlayınca yazıcıdaki dosyadan tabladaki nesnelerin adları okunur. Hepsi ürünlerle eşleşirse baskı ürün ürün, adetleriyle kendiliğinden başlar (karışık tabla da olur); sağda "baskı kendiliğinden başlatıldı" bildirimi çıkar, tıklayınca düzeltilebilir. Düzeltilen nesne adı öğrenilir.
- Eşleşme: nesne adındaki #kod (ürün kodu P-0012 ya da barkod), öğrenilmiş ad, ürün adı / dosya adı. Bambu'nun kopya ekleri (_1, (2)) yok sayılır.
- Tanınmayan nesne varsa bildirimde ve pencerede tabladaki nesneler adlarıyla görünür; seçilen ürüne nesne adı da öğretilir.
- Tabladaki gram ürünlere paylaştırılır; aynı tabladaki baskılar birlikte ilerler ve biter.

## 1.16.5
- Home Assistant güncellemesi: depo yenilendikten sonra Home Assistant'ın "Güncelleme" penceresi de hemen tazelenir; yeni sürüm birkaç saniyede görünür ve "Güncelle" beklemeden basılabilir.

## 1.16.4
- Hız: Siparişler sayfası boştayken işlemciyi %85 yerine ~%20 kullanır; arama harf başına 1 sn yerine ~0,1 sn; sekme değiştirme ve tik atma anında (liste baştan çizilmez). İstatistik, Müşteriler, Siparişler sayfaları 2-3 kat hızlı açılır.
- Animasyonlar aynı görünür ama ekran kartında oynar; uzun listelerde ekran dışındaki satırlar çizilmez. 90 sn kimse dokunmazsa süs animasyonları durur, fare kıpırdayınca sürer.
- Home Assistant yükü azaldı: açılışta aynı veri tek kez istenir, pano dakikada bir her şeyi baştan istemez, panoyu açmak Trendyol eşitlemesi başlatmaz, Trendyol sipariş ve Hazırla listeleri kısa süreli önbellekte tutulur. Eşitleme artık değişmeyen sipariş satırlarını yeniden yazmaz (SD kart daha az yorulur). Sık aranan alanlara veritabanı dizini.
- Pano arka planda tazelenirken bölümler baştan çizilmez; yalnız yeni gelen kayıtlar kayarak girer.
- Bitmiş baskıya ürün seçince ürün penceresi doğrudan sonuç penceresine döner (arada kapanıp açılma ve titreme yok); "Kaydet" çift basılınca iki kayıt açılmaz.

## 1.16.3
- Home Assistant güncellemesi: Astera 15 dakikada bir GitHub'daki sürüme bakar, yeni sürüm görünce Home Assistant'a eklenti deposunu hemen yeniletir (artık 10-15 dk "son sürüm" eski görünmez). Ayarlar → Genel → Uygulama'dan Home Assistant'ta da tek tuşla güncellenebilir; "Kontrol et" depoyu anında yeniletir. Bunun için eklentiye eklenti yönetimi yetkisi verildi (hassio_role: manager).
- Özel sipariş: kalemin basılan adedi elle değiştirilebilir (ilerleme çubuğuna tıkla: − / +, Sıfırla, Hepsi basıldı). Hepsi basılınca sipariş Hazır'a geçer, düşürülürse Yeni'ye döner.
- Özel sipariş: kalem adı yazarken ürün listesinden küçük resimli öneri; seçince ad, baskı türü ve gram üründen gelir.

## 1.16.2
- Hazırla: ürünün altındaki sipariş satırlarında stokta olanlar yeşil "stokta var" (birden fazla adetse "2 stokta var"), bir kısmı varsa yeşil "1 rafta" + kırmızı "1 rafta yok".

## 1.16.1
- Panel çok daha hızlı açılır: dosyalar sıkıştırılarak gönderilir ve tarayıcıda saklanır (yalnız yeni sürümde bir kez iner); büyük listeler de sıkıştırılır.
- Canlı güncelleme: yeni sipariş, stok, bildirim, baskı ve yapılacaklar değişince açık paneller hemen yenilenir (10 sn bekleme yok). Siz bir şeyle uğraşırken sayfa altından değişmez; kaydırma yeri korunur.
- Ayarlar → Genel → "Uygulama olarak kur": Astera kendi penceresinde açılır, Başlat menüsüne / görev çubuğuna eklenir; simgede sağ tıkla Siparişler, Hazırla, Ürünler, Makineler kısayolları.
- Yeni'ye geri alınan siparişlerde stok durumu doğru görünür: Hazırlanıyor'a çekilirken gerçekten düşülen adet bu siparişe ayrılmış sayılır, düşülemeyen kısım için satırda "eksik / hepsi eksik" çıkar.

## 1.16.0
- Termin profilleri (Ürünler → Terminler): "Normal", "Yoğun" gibi adlı profillere ürün ürün kargoya veriliş süresi yazılır; "Uygula" deyince değişecekler gruplu gösterilir, onaylanınca yalnız süresi farklı olan barkodlar Trendyol'a gönderilir. Kabul edilmeyenler nedeniyle listelenir, tekrar uygulamada yalnız onlar gider.
- Yapılacaklar: düzenleme penceresi sekmeli (İş / Görünüm / Kategoriler), üstte notun canlı hâli. Not başına renk (ya da kategorinin rengi), 8 çerçeve (bantlı, raptiyeli, kıvrık köşe, yırtık kâğıt, polaroid, defter, neon, damgalı) ve varsayılan çerçeve.
- Kendi kategorilerini ekle / sil; hazır kategorilerin adı, emojisi, rengi değiştirilebilir. Hızlı yazımdaki #kategori bunlarda da çalışır. Nota sağ tıkta Renk ve Çerçeve.

## 1.15.1
- Yeni Trendyol siparişleri Trendyol'da kendiliğinden "İşleme alındı" yapılır (müşteri hazırlandığını hemen görür). Panelde sipariş Yeni'de kalır ("TY'de işleme alındı" etiketiyle), stok düşmez; "Hazırlanıyor'a çek" deyince burada Hazırlanıyor'a geçer ve stok o an düşer. Ayarlar → Trendyol'dan kapatılabilir.
- Stok yetmezken Hazırlanıyor'a çekilen siparişte olmayan ürün Hazırla listesinde "raftan" sayılıyordu; artık yalnız gerçekten stoktan düşen adet sayılır, iptalde de yalnız o kadarı geri eklenir. Açık siparişler güncellemede düzeltilir.

## 1.15.0
- Ürün eşleştirme artık ayrı pencerede: arama, ürün görselleri, raftaki stok ve ada göre önerilen ürünler (benzerlik yüzdesiyle); ↑↓ ve Enter ile hızlı seçim.
- İadeler: Trendyol panelinden ya da Trendyol'un kendiliğinden onayladığı iadeler için "stoğa eklensin mi?" bildirimi; İadeler sayfasında ürün ürün "Stoğa ekle / Ekleme".
- Makine çizelgesi: baskının üzerine gelince bilgi kartı (ilerleme, katman, kalan süre, başlangıç–bitiş, malzeme, kimin için; biten baskıda sağlam / fire).
- Sipariş penceresinde ürüne sağ tık: stoğa ekle / çıkar, "rafta şu kadar var", baskı ver, ürünü düzenle, barkodu kopyala.
- Yeni baskıda sipariş seçmek seçili makineyi artık değiştirmiyor (aynı özel sipariş iki makineye verilince biri yanlış makineye düşüyordu). Seçilen makinede açık baskı varsa uyarı çıkar.
- Basılmakta olan baskıyı başka makineye taşıma ("Makineyi değiştir"; "Belirtilmedi" çubuğundan da). Yazıcı uyarısından açılan özel sipariş baskısı artık yazıcıya bağlanıyor.

## 1.14.2
- Yanlışlıkla Hazırlanıyor'a çekilen sipariş "Yeni'ye geri al" ile burada Yeni'ye döner (Trendyol / Hepsiburada'daki durum değişmez). Yeni listesinde "geri alındı" etiketiyle ve Hazırla listesinde görünür; "Hazırlandı" deyince yalnız burada işaretlenir, stok ikinci kez düşmez.
- Çoklu siparişlerdeki ürün tikleri artık zorunlu değil; işaretlenmemiş ürün olsa da sipariş hazırlanır, barkod basılır.

## 1.14.1
- Makine çizelgesi: makine basıyor ama ne bastığı seçilmemişse "Belirtilmedi" çubuğu çıkar; tıklayıp ya da sağ tıklayıp ne olduğunu seçebilirsin (kapatılmış uyarılar dahil). Baskı çubuklarına da sağ tık menüsü geldi.
- Hazırla: stoğu artırıp azaltınca liste artık başa atlamıyor. Sipariş listesinde de not, eşleştirme gibi işlemlerden sonra kaydırma yeri korunuyor.
- Sipariş kâr ayrıntısında komisyonu elle düzeltme (oran ya da tutar; ör. Trendyol Plus tarifesi). Komisyonun nereden alındığı artık her zaman yazıyor. Cari hesaptaki gerçek tutar gelince o kullanılır.
- Telefonda sipariş satırında tarih ile teslim etiketinin üst üste binmesi düzeltildi; "Elektrik NaN kWh" yazısı düzeltildi.

## 1.14.0
- Hepsiburada: siparişler Trendyol'la aynı listede (mor HB etiketiyle, son teslime göre iç içe sıralı), stok aynı kurala göre düşer, iptalde geri eklenir. Ürünler barkod, satıcı stok kodu ya da HB SKU ile eşleşir; eşleşmeyen satırda ürünü bir kez seçmek yeter. Ayarlar → Hepsiburada.
- Hepsiburada'da paketleme, paketi bozma ve HepsiJet etiketi ("Paketlemeyi Hepsiburada'ya gönder" açıkken). Stok ve fiyat gönderilmez.
- Siparişlerde Hepsi / Trendyol / Hepsiburada filtresi; Hepsiburada açıkken sekmenin adı "Pazaryeri".
- Makineler: düzenleme (liste, tür, fotoğraf, yazıcı bağlantısı) Ayarlar'dan Üretim → Makineler'e taşındı. Makinenin güncel toplam saati girilebilir. Makine başına en çok basılanlar, başarı oranı, sağlam adet, ortalama ve en uzun baskı.
- Yeni baskı penceresinde seçili ürünün bilgi kartı: görsel, stok öngörüsü ve son 3 baskı.
- Sipariş penceresinin başlığı daha kompakt ve renkli; hızlı not düğmeleri.

## 1.13.0
- Home Assistant: olaylar (baskı bitti/başarısız, yeni sipariş, sabah özeti, azalan stok, bakım, yeni yorum, kargo teslim) ve sensörler (bekleyen sipariş, bugün çıkacak, yazıcı kalan süre, azalan stok, bugünkü ciro). Ayarlar → Home Assistant.
- Elektrik: ölçer prizin kWh sensöründen tüketim yazıcılara paylaştırılır (güçler kendiliğinden öğrenilir); makine kartında aylık kWh ve ₺, kâr hesabında ürün başı elektrik.
- Plan: 24 saatlik gece/gündüz şeridi ve yatmadan önce başlatılacak iş önerisi; panoda akşamları "Bu geceki iş".
- Filament: açılış/kurutma takibi, makara kartında damla rozeti, sağ tık → Kuruttum.
- Trendyol yorumları: yeni Yorumlar sekmesi, düşük puanda bildirim; başka satıcıların yorumları ayrı.
- Özel siparişlerde Geliver ile kargo takibi; teslim edilince aşama kendiliğinden ilerler.
- Aksesuar stoğu (halka, mıknatıs…): ürüne bağlanır, baskı sonucunda düşer, baskı başlatırken yetmezse uyarır.
- Özel günler: panoda geri sayım, ürün bağlama ve basılacak adet önerisi.
- Ürün maliyet kartı: maliyet çubuğu ve hedef kâr kaydırıcısı.
- QR raf etiketi: 100×80 etikete 5 şerit; telefonla okutunca ürün kartı açılır.
- Günaydın kartı: günün ilk açılışında özet.
- Düzeltme: ambalaja eklenen malzemenin ilk stoğu iki kez sayılıyordu.

## 1.12.0
- Makineler (Üretim → Makineler): her yazıcının toplam baskı saati, son 30 gün kullanımı ve 6 aylık grafiği. Bakım kaydı: tarih, tür (bakım, parça değişimi, temizlik, yağlama, kalibrasyon, onarım), parça, not ve masraf; toplam / yıllık / saat başı masraf. Saat ya da gün aralığıyla bakım hatırlatması, uygulama öncesi saatler için başlangıç saati.
- Sağ tık menüleri her yerde: Trendyol ve özel siparişler, ürünler, baskılar, makine şeridi, yapılacaklar, ambalaj, makaralar, Hazırla, müşteriler, iadeler, sorular, bildirimler, plan. Telefonda basılı tutunca açılır; Shift + sağ tık tarayıcının menüsü.
- Pano: ambalaj stoğu şeridi; panoda gösterilecek malzemeleri seçebilirsin.
- Ambalaj: malzeme silme görünür oldu, "Geri al" ile geri gelir.
- Sipariş ayrıntısı: ürün sayısı ve toplam adet kutusu; "kalem" yerine "ürün".

## 1.11.0
- Yeni menü: solda 6 ikonlu ince şerit (Pano, Siparişler, Üretim, Ürünler, Para, Ayarlar); grubun sayfaları üstte sekme. Hazırla artık Siparişler'in sekmesi; Trendyol ve Özel siparişler ayrı sekmeler. Telefonda alt çubukta aynı gruplar.
- Pano: yapışkan notlu yapılacaklar listesi. Hızlı yazım ("yarın", "cuma", "#alışveriş", "her pazartesi"), tekrarlayan işler, siparişe/ürüne bağlama, tarihi gelince bildirim.
- Müşteriler: Trendyol ve özel sipariş müşterileri tek listede; müşteri kartında tüm geçmiş, not ve etiketler. Aynı isimli kayıtlar için "aynı kişi mi?" önerisi ve birleştirme. Müşteri notu siparişte sarı kutuda görünür.
- Ambalaj stoğu (Üretim → Ambalaj): malzemeler, kurallar (her sipariş / kategori / ürün), sipariş hazırlanınca otomatik düşüm, sayım ekranı, azalınca uyarı.
- Sıkı görünüm (Yoğunluk: Sıkı) yeni ekranları da kapsıyor; Ctrl+K → "Sıkı görünüm".
- Sipariş ayrıntısı: 3+ kalemli siparişte kalem kontrol listesi ve "N kalem daha" balonu; işaretlenmeden hazırla/barkod uyarır.

## 1.10.0
- Özel siparişler: aşamaları artık sen belirliyorsun. "Aşamaları düzenle" ile ekle, sil, yeniden adlandır, renk/simge seç, sürükleyerek sırala; hazır şablonlar (Basit, Kapora ile, Kargo ile, Atölye). İçinde sipariş olan aşama silinirken siparişler seçtiğin aşamaya taşınır.
- Her aşama bir türe bağlı ("Ne demek": Bekliyor / Üretimde / Hazır / Kapandı); plan, kâr ve ciro buna göre çalışmaya devam eder.
- Otomatik geçişler: baskı başlayınca / bitince seçilen aşamaya; aşama başına "ödeme tamamlanınca" ve "N gün sonra" kuralları.
- Ödeme rozeti (Ödendi / Kapora / Ödenmedi) ve "Ödemesi bekleyen", "Teslimi yaklaşan", "Takılı kalan" akıllı sekmeleri.
- Bekleme süresi uyarısı: aşamaya gün sınırı; aşan kart işaretlenir ve bildirim gelir.
- Geçişte zorunlu bilgi: teslimat (kargo + takip no ya da elden teslim / kurye), alınan ödeme ya da not.
- Etiketler: siparişe etiket ekle, yenisini yaz; istersen panoda sekme olarak göster.
- Aşama geçmişi: siparişin hangi gün hangi aşamaya geçtiği, ne kadar kaldığı ve notlar.

## 1.9.22
- Pano: yeni "Yeni siparişler" bölümü. En yeni üstte, gün gün ayrılmış zaman akışı; yanında bugünün sipariş sayısı, cirosu, tahmini kârı ve saat saat gelen siparişler. Yeni sipariş düşünce satır kayarak en üste girer.
- Siparişler: sekme sayıları durum renginde rozet oldu; seçili sekme kendi rengini alır.
- Bildirimler: geçmiş de Yazıcılar / Siparişler / Müşteri / Diğer diye bölümlere ayrıldı; tüm bölümler açılır kapanır ve seçim hatırlanır.
- Komisyon etiketi sipariş listesinden kalktı. Ayrıntıda her ürünün kendi komisyon oranı, başlıkta siparişin tutara göre ağırlıklı ortalaması yazar.

## 1.9.21
- Parça renkleri: beyaz/krem makaralar açık zeminde, siyah makaralar koyu temada artık kontur alıyor ve görünüyor.

## 1.9.20
- Acil düzeltme: Trendyol senkronu "Sunucu hatası: 'city'" ile duruyordu; iptaller ve yeni durumlar listeye düşmüyordu. Giderildi.

## 1.9.19
- Yeni baskı: parça listesi artık orta sütunu dolduruyor; 4 parçadan sonra çıkan küçük kaydırma ve alttaki boşluk giderildi.

## 1.9.18
- Yeni baskı penceresi düzeltildi: yazıcıdan gelen baskıyla açılınca sütunlar kayıyor, makineler alta düşüyor ve sağda kaydırma çubuğu çıkıyordu. Bilgi kutusu sol sütunun üstüne taşındı ve kısaldı; pencere ekran boyunca uzar, ürün listesi sıkı dizilir.

## 1.9.17
- Kısmi iptal düzeltildi: müşteri bir siparişteki ürünlerin bir kısmını iptal edince sipariş artık İptal'e düşmüyor; kalan adet Yeni'de kalır ve Hazırlanıyor'a çekilebilir. Paketlendikten sonra yapılan kısmi iptalde iptal edilen adet stoğa geri eklenir. Bu yüzden takılı kalan siparişler bir sonraki eşitlemede kendiliğinden düzelir.
- Barem süresini kaçıran (200 ₺ altı, son teslimden sonra kargolanan / kargolanacak) siparişlerin kâr hesabında kargo üst baremden düşülür. Kargoya verilme saati artık kaydedilir.
- Yeni baskı penceresi geniş ekranda üç sütun: ürünler | adet, parçalar, süre | makine kartları (durum ve kalan süreyle). Altta kısa özet; kaydırmadan her şey görünür.
- Siparişler: arama ve filtreler tek düğmeyle daraltılabilir (tercih hatırlanır), siparişler için yer açılır.
- Düzeltmeler: açık temada Tablada'daki "Sonucu gir" düğmesi görünmüyordu; baskı sonucu başlığında "birlikte gir" bağlantısı yazıyla çakışıyordu; örnek verilerde özel sipariş tarihleri hatalıydı (Plan sayfası boş açılıyordu).

## 1.9.16
- Siparişler: "Barem önceliği" düğmesi. Açıkken sepeti ilk kargo bareminin (200 ₺) altında kalan ve son teslimi geçmemiş siparişler en üste, en az süresi kalan önce; satırda kalan süre, süresi geçenlerde "barem indirimi kaçtı" etiketi; üstte geç kalınırsa fazladan kesilecek toplam kargo. Ücretler Kâr sayfasındaki kargo baremlerinden alınır.
- Yeni baskı: seçili makine pencere başlığında büyükçe görünür (basıyorsa yüzdesiyle); seçilmemişse uyarır.
- Siparişler araç çubuğu dar ekranda tek satıra sığar.

## 1.9.15
- Tekrar eden müşteri: siparişte "↻ 2. siparişi" etiketi; sipariş panelinde "Bu müşterinin 5. siparişi" ve tıklanabilir diğer siparişleri. Müşteri Trendyol müşteri numarasıyla (eski siparişlerde ad + şehir) tanınır, iptaller sayılmaz.
- Hazırla: sipariş numarasının üzerine gelince mini sipariş kartı (müşteri, şehir, teslim durumu, ürün görselleri, not, tutar ve kâr).

## 1.9.14
- Hazırla: bir ürünün altındaki sipariş numarasına tıklayınca Siparişler sayfası açılır ve o sipariş panelde açılır.

## 1.9.13
- Ürünler bölümlü: en üstte açılır kapanır "Siparişler için gerekenler" (açık Trendyol siparişlerindeki ürünler; rafta / baskıda / eksik çubuğuyla), altında kategori kategori tüm ürünler. Bölümlerin açık / kapalı hali hatırlanır; arama veya filtrede düz liste. Filtre menüsünden "Kategorilere ayır" kapatılabilir.
- Ürün düzenlemede stok en üste taşındı: büyük sayı, −/+ düğmeleri ve en az stok yan yana.

## 1.9.12
- Yeni sipariş bildirim şeridinde siparişteki ürünlerin küçük görselleri (adetleriyle) görünür.
- Siparişler sayfasının üst kısmı sıkılaştı: sekmeler tek satırda, arama ve filtreler tek satırda, özet çubuğu ince; laptop ekranlarında başlık küçülür.
- Müşteri soruları: müşterinin sorunun ürün sayfasında yayınlanmasını isteyip istemediği görünür.
- İadeler: müşterinin yeni açtığı talepler artık "Yolda" değil "Talep açıldı" olarak görünür; sekmenin adı "Gelecek", uzun bekleyenlerde kaç gündür beklendiği yazar.
- Hata raporuna Trendyol soru kaydının alan adları eklendi (değerler olmadan).

## 1.9.11
- Rekor gün şeridi panonun en üstüne taşındı ve büyüdü: ortalanmış büyük yazı, akan altın arka plan, dönen ışınlar, yıldızlar, sallanan taçlar; ilk görüşte konfeti, tıklayınca yine konfeti.

## 1.9.10
- Sipariş listesinde bir siparişin üzerine gelince altında ürünlerin büyük görselleri, adetleri ve eksikleri çıkar.
- Sipariş paneli küçük ekranlarda daha geniş açılır; ürünler ve işlemler panel genişliğine göre yan yana ya da alt alta dizilir.
- Alttaki bildirim şeridi artık takılı kalmıyor: imlecin altında açılsa da süresi dolunca kapanır, en geç 12 sn fazladan bekler.

## 1.9.9
- Sipariş notu: Trendyol siparişine not eklenebilir (hediye paketi, farklı renk, not kartı, acele hazır seçenekleriyle). Listede sarı not etiketi, sipariş panelinin üstünde yapışkan not olarak görünür; düzenlenir, silinir.
- Yazıcının bitirdiği ama ürünü girilmemiş baskıda artık süre istenmez: ürünü seçip "Kaydet, sonucu gir" ile sonuç girilir, sağlam çıkanlar stoğa eklenir.
- Ürün görselini büyütünce uzun görseller ekrandan taşmıyor, pencereye sığdırılıyor.

## 1.9.8
- Düşük kâr uyarısı: yeni bir Trendyol siparişinin tahmini kâr marjı eşiğin altındaysa ekranda uyarı çıkar ve "Gördüm" denene kadar kapanmaz. Eşik Ayarlar → Mağaza ve Kargo'dan değişir (varsayılan %10, kapatılabilir).
- Kurulum sihirbazı: yeni "Görünüm" (palet, açık/koyu mod, animasyon, yazı boyutu; tema dalga animasyonuyla değişir) ve "Uyarılar" (düşük kâr eşiği, sesler, keşif ipuçları) adımları.
- Kurulum sihirbazı daha canlı: kayan adım geçişleri, ilerleme çubuğu, zıplayan tikler, son adımda konfeti.
- Hata raporuna Trendyol paket alan adları eklendi (değerler olmadan).

## 1.9.7
- Trendyol'dan ürün alırken aynı ürünün varyantları (renk/beden) tek ürün altında grup olarak gelir; grubun bir parçası zaten sistemdeyse yeni varyantlar o gruba eklenir.
- Siparişler: müşteri Trendyol Plus ile ya da komisyon indirimli aldıysa siparişte turuncu rozet görünür.
- Zaman çizelgesi: "şu an boş" yazısı ve dar baskı çubukları artık taşmıyor.
- Açık tema: makine tablası paneli artık açık renkte.
- Alttaki yeni sipariş bildirimi daha geniş; arkadaki dolgu kalan süreyi gösterir, fare üstündeyken durur.
- Hata raporuna Trendyol indirim etiketleri ve komisyon dağılımı eklendi.

## 1.9.6
- Google Drive yedeği (Ayarlar → Veri ve Yedek): cihaz koduyla bağlanılır (google.com/device); her gece veritabanı yedeği ve yeni ürün görselleri Drive'daki "Astera Yedek" klasörüne gider, son 14 yedek saklanır. Drive'daki bir yedek tek tuşla geri yüklenir, eksik görseller de indirilir. Google uygulama kimliği (Client ID / secret) Ayarlar'dan girilir.
- İlk açılış: kurulum sihirbazı "Nasıl çalışıyorsunuz?" ile başlar (pazar yeri, özel sipariş, stok için üretim, çok makine); menü ve kurulum adımları seçime göre. Ayarlar → Genel'den değiştirilir.
- Örnek verilerle deneme: örnek ürünler, baskılar, makaralar, özel siparişler (ve pazar yeri seçildiyse Trendyol siparişleri); üstteki şeritten tek tuşla silinir.
- Keşif noktaları: henüz kullanılmamış özelliklerin yanında nabız gibi atan nokta ve kısa açıklama; Ayarlar'dan kapatılır ya da baştan gösterilir.
- Finans → Cezalar: ceza faturaları, son teslimden sonra hazırlanan siparişler, en çok geciken ürünler.
- Sorular: hazır cevaplar ({urun} ürün adıyla değişir), düzenlenebilir.
- Home Assistant yedeği almadan önce sağlam bir veritabanı kopyası alınır.

## 1.9.5
- Siparişler: çekmecede açık sipariş hazırlanınca çekmece listedeki sıradaki siparişe geçer (son sıradaysa bir öncekine; liste boşsa kapanır).
- Hazırlarken uyarı: bugün verilmesi gerekmeyen bir sipariş, listede (son teslim sırasında) daha önce gelen ve henüz hazırlanmamış siparişlere ayrılan raf stoğunu alıyorsa uyarı çıkar; hangi siparişin ürünsüz kalacağını gösterir. "Yine de hazırla" ile devam edilir.
- Uyarıda o ürün baskıdaysa: makine, adet, kalan süre, tahmini bitiş saati ve kargo saatine (Ayarlar → Kargo, boşsa 17:00) yetişip yetişmeyeceği; baskı bitince öndeki siparişlerin karşılanıp karşılanmayacağı.

## 1.9.4
- Finans: Trendyol bir kaydı vade gününden önceki son ödeme gününde öder (Pazartesi ödemesi Pazartesi–Çarşamba vadelerini, Perşembe ödemesi Perşembe–Pazar vadelerini kapsar). Gelecek ödemeler artık günlere bu kurala göre dağıtılır; kural geçmiş ödemelerden doğrulanır.
- Finans: komisyon faturaları gelecek ödemeden ayrıca düşülmez (komisyon satış kayıtlarında zaten var).

## 1.9.3
- Finans: Trendyol ekstresinde işlem türü Türkçe geldiği için satış kayıtları tanınmıyordu; bu yüzden kargo / hizmet bedeli / stopaj tahmini hiç düşülmüyordu. Artık satışlar tutarın yönünden tanınır.
- Finans: Trendyol'un bir kaydı vadesine göre hangi ödeme gününde ödediği geçmiş ödemelerden öğrenilir (ör. vadeden birkaç gün önceki ödeme günü); gelecek ödemeler günlere buna göre dağıtılır.
- Sipariş kârındaki gerçek komisyon da aynı sebeple okunamıyordu; düzeltildi.
- Hata raporuna finans ayrıntısı eklendi (ödemelerin hangi vadelerden oluştuğu, ödenmemiş kayıtların vadeye göre dağılımı, kayıt türleri).

## 1.9.2
- Hata raporu: Ayarlar → Veri ve Yedek → "Hata raporunu indir" (ya da Ctrl+K → Hata raporu). Tek bir .json dosyası: sunucunun son kayıtları, tarayıcıda oluşan hatalar, sürüm, makine ve Trendyol eşitleme durumu, finans hesabının ayrıntısı. API anahtarları, erişim kodları ve şifreler rapora girmez; müşteri adı, telefon ve e-posta gizlenir.
- Tarayıcıda oluşan hatalar ve başarısız işlemler artık sunucuya kaydedilir (rapora girer).

## 1.9.1
- Finans: ödeme günleri yanlış öğreniliyordu (erken ödeme ve bayram kayması yüzünden Cuma da sayılıyordu); artık yalnızca düzenli ödeme günleri (ör. Pazartesi ve Perşembe).
- Finans: gelecek ödemelerden kargo, platform hizmet bedeli ve %1 stopaj da tahminen düşülür (kargo faturası kesilmiş siparişte tekrar düşülmez). Önceden yalnızca komisyon düşüldüğü için gelecek ödemeler olduğundan yüksek görünüyordu.
- Finans: vadesi birkaç gün önce geçmiş ama ödenmemiş kayıtlar sıradaki ödemeye eklenir (önceden atlanıyordu, sıradaki ödeme düşük görünüyordu).
- Finans: "Onaylanan / kargolanan sipariş tutarı" teslim edilmemiş Trendyol siparişlerinden hesaplanır. Gelecek ödemede bir güne tıklayınca o günün siparişleri ve tahmini kesintileri açılır.
- Karttan açılan pencere artık yazılarıyla birlikte büyüyerek açılır (önceden içerik animasyon bitince beliriyordu); açılış daha hızlı.
- Sipariş çekmecesi daha geniş (ekranın yaklaşık %44'ü); büyük ekranda ürünler ve işlemler yan yana.

## 1.9.0
- Ayarlar → Tema ve görünüm: **Animasyonlar** (Tam / Sade / Kapalı). Sade'de geçişler kalır, süsler kapanır.
- Sağ çekmece: Trendyol siparişleri, iadeler ve sorular satıra tıklayınca sağdan kayan çekmecede açılır; ↑ ↓ ile gezilir, Esc kapatır. İade ve soru listeleri kısa satırlara dönüştü. Bildirimdeki siparişe tıklayınca o siparişin çekmecesi açılır.
- Ürün, baskı ve özel sipariş kartları tıklanınca büyüyerek sağ çekmeceye uçar, kapanınca kartına döner.
- Termin ısısı: sipariş satırının kenarı son teslime göre yeşilden kırmızıya döner, son 2 saatte nabız atar.
- Özet sayıları akarak değişir; Pano kartları fareye doğru hafifçe eğilir; tema değişimi tıklanan noktadan dairesel yayılır.
- Gün sonu kutlaması (bugünün son siparişi çıkınca konfeti) ve "Rekor gün!" rozeti.
- Sağ tık menüsü: sipariş satırı, ürün kartı ve baskı kartında hızlı işlemler.
- Makara kadranı: filament kartlarında kalan yüzdeyi gösteren dairesel gösterge.
- Baskı bitti sahnesi: tabla dışarı kayar, ürün rafa uçar, raf sayacı artar.
- Boş sayfalarda hareketli küçük çizimler.
- Makine ısısı (Bambu / Moonraker): üst bardaki makinenin üzerine gelince nozul / tabla termometreleri; baskı kartında canlı ısı rozetleri.
- Bildirimler sağa / sola kaydırılarak kapatılır; sipariş bildirimine tıklayınca o sipariş açılır.
- Sipariş satırında birden çok ürün rozeti süzülerek durur; görünmeyen küçük resimler düzeltildi.
- Düzeltme: yeni baskıda sağ paneldeki her tik / sayı değişiminde liste baştan animasyonla çiziliyordu.
- Düzeltme: istatistikte parçalı ürünlerin tahmini filament harcaması parça sayısıyla çarpılıp çok yüksek çıkıyordu.

## 1.8.5
- İstatistik: "filament + reçine harcandı" kutusuna tıklayınca baskı baskı döküm açılır (hangi baskıda hangi makaradan kaç gram düşüldü, beklenen gram). Beklenenden çok fazla düşen kayıtlar kırmızı işaretlenir; yanlış kayıt "Geri al" ile makaraya iade edilir.

## 1.8.4
- Siparişler rozeti artık yalnızca Siparişler sayfası son açıldıktan sonra gelen yeni siparişleri sayar; sayfa açılınca sıfırlanır (bu cihaza göre).

## 1.8.3
- Menüde Siparişler'in yanında yeni sipariş sayısı: Trendyol turuncu rozet; Hepsiburada için mavi rozet hazır (bağlantı kurulunca dolar).

## 1.8.2
- İstatistik → Trendyol kârı: yeni sütunlar (sipariş sayısı, harcanan gram, adet başı kâr, 100 g başı kâr, son satış tarihi), sıra numarası, kâr çubuğu; "Sırala" menüsü ve yön düğmesi. Sütun başlıklarına tıklayarak da sıralanır.
- Ürün satışları tablosu da başlıklardan sıralanabilir (ad, toplam, önceki ay, basılan). Seçilen sıralama bu cihazda hatırlanır.

## 1.8.1
- Özel sipariş kalemlerinde kalem başına FDM / SLA seçimi; üstte türlere göre parça sayısı (ör. SLA 4 · FDM 16).
- Özel sipariş düzenleyicisi genişleyerek açılır, kalemler sırayla belirir; pencere daha geniş.
- Yeni baskıda özel sipariş seçilince pencere genişler, sağda kalem/parça listesi açılır: hangi parçadan kaç tane basıldığı seçilir, seçilen baskı türüne göre kalanlar önerilir (Kalan FDM / Kalan hepsi / Temizle).

## 1.8.0
- Özel sipariş baskısı bitince sonuç penceresi sorar: kalemli siparişte hangi kalem/parçadan kaç tane sağlam çıktığı, kalemsizde sağlam adet. Girilenler siparişe işlenir; hepsi basılınca sipariş Hazır'a geçer.
- Baskıyı düzenle: yazıcının kendiliğinden açtığı (ör. Diğer amaçlı sanılan) bir baskı özel siparişe bağlanabilir; özel sipariş baskısı da başka ürüne/siparişe taşınabilir.

## 1.7.9
- Tema ve renk paleti ayrıldı (Ayarlar → Genel → Tema ve görünüm). Tema: Güncel ya da Atölye Gece (büyük başlıklar, kontur filigranı, belirgin menü). Palet: Güncel, Atölye Gece (kömür + kor), Dolgu (derin lacivert + limon), Pazar Yeri (beyaz + turuncu), Pazar Yeri Koyu. Her palet her temayla kullanılabilir.
- Yeni koyu tonlar (Gece kömürü, Derin lacivert) ve vurgu renkleri (Kor, Turuncu, Limon).

## 1.7.8
- Devam eden baskıyı düzenle: ürün, adet ve parçalı üründe her parçadan kaç tane basıldığı değiştirilebilir.
- Baskı sonucu girilirken parçalı üründe ürünün bütün parçaları sorulur; planda olmayan parça ya da planlanandan fazlası da girilebilir.

## 1.7.7
- Özel sipariş düzenleyicisi yenilendi (geniş pencere): solda müşteri, tarih ve ödeme; sağda kalemler. Her kalemin adedi, isteğe bağlı parçaları (kol, kafa, kaide…), basılan ilerlemesi; "Parçalı", "Ayrı fiyat / gram" ve "Filament rengi" tikleri; kalemi çoğaltma; seçilen kalem/parçaları baskıya verme. Baskı bitince basılan adetler kalemlere işlenir.
- Özel sipariş kartları sütunlar arasında sürükle-bırak ile taşınır (Baskıda'ya bırakınca baskı penceresi açılır).
- Sipariş notları: Ayarlar → Mağaza ve Kargo'da kurallar (ör. sipariş tutarı en az 500 ₺ → "🎁 Hediye koy"); birden çok koşul (hepsi / biri). Uyan Trendyol siparişinde kartta not görünür.

## 1.7.6
- Kendi bilgisayarında çalışan Astera için tek tuşla güncelleme: Ayarlar → Genel → Uygulama'da "Yeni sürüm hazır" kutusu, değişiklik listesi ve Güncelle düğmesi. Güncellemeden önce otomatik yedek alınır, eski dosyalar data/eski_surum'a saklanır, program kendiliğinden yeniden başlar. Yeni sürüm çıkınca bildirim gelir (6 saatte bir kontrol).

## 1.7.5
- İlk kurulum sihirbazı: mağaza adı ve logo, Trendyol bağlantısı (dene düğmesiyle), makineler, stok düşme aşaması / kargo saati / mağaza konumu, kategoriler ve özet. Hiç ürün ve Trendyol bağlantısı yokken kendiliğinden açılır; Ayarlar → Genel → "Kurulum sihirbazını aç" ile yeniden açılabilir.

## 1.7.4
- Ayarlar yeniden düzenlendi: solda gruplar (Genel, Mağaza ve Kargo, Trendyol, Üretim, Bildirimler, Uzaktan erişim, Veri ve Yedek) ve ayar arama kutusu.
- Yeni ayar: Trendyol siparişinde stok ne zaman düşsün (sipariş gelince / Hazırlanıyor'a çekilince / kargo barkodu basılınca / kargoya verilince). Varsayılan değişmedi.
- Trendyol bağlantı ayarları Satış sayfasından Ayarlar → Trendyol'a taşındı.

## 1.7.3
- Ürün kartında görsele tıklayınca düzenleme açılır; köşedeki küçük düğme görseli büyütür.
- Parçalı ürünlerde parçaların gramı girilince ürünün gramı otomatik toplam olur (kâr ve malzeme hesabı buna göre).

## 1.7.2
- Siparişlerde şehrin yanında ilçe. Ayarlar → Kargo'ya mağaza il/ilçesi eklendi; aynı yere giden siparişte yeşil "Yakın · not ekle" etiketi.
- Sipariş içindeki ürün adına tıklayınca menü: Ürünü düzenle, Satış istatistikleri, Trendyol'da aç (ayrı Trendyol bağlantısı kaldırıldı).
- Sipariş kartları hafif sıralı tonla (zebra) ayrışır; filtre satırı daraltıldı.

## 1.7.1
- Yeni sipariş, iade ve soru gelince ekranın alt ortasında kısa bir şerit çıkar ve ses çalar (siparişe yeni, neşeli bir ses); şeride tıklayınca ilgili sayfa açılır.
- Sipariş Hazırlanıyor'a çekilince altta 2 saniyelik "Sipariş çıkarıldı" şeridi.
- Cevap bekleyen Trendyol soruları artık her dakika kontrol edilir (önceden 5 dakikada bir).

## 1.7.0
- Özel siparişler parça parça basılabilir: aynı siparişe aynı anda birden çok makinede baskı açılır, kartta "Basılan 12/48 · baskıda 24" ilerlemesi ve "Kalan N adedi bas" düğmesi görünür; hepsi basılınca sipariş kendiliğinden Hazır'a geçer.
- Altyapı: uzaktan erişim şifresi (Cloudflare Tunnel için; şifre belirlenmedikçe kapalı, ev ağını etkilemez).

## 1.6.9
- Siparişler: "Ayrıntılı göster" anahtarı. Kapalıyken fiyat, kâr ve raf sayısı gizlenir; açıkken "rafta 19 → bu siparişten sonra 18" gibi kalan adet görünür.
- Son teslim günü bugün olan siparişlerde, kart kapalıyken bile "Bugün verilmeli" yazar.

## 1.6.8
- Etiket logosu Ayarlar'dan değiştirilebilir (yükle / paketle gelen / logo yok).

## 1.6.7
- Adet rozetindeki rakamlar büyütüldü.

## 1.6.6
- Sipariş ürünlerinde adet görselin köşesinde rozet; renk adede göre (gri → kırmızı → turkuaz → lila → 10+ elmas).

## 1.6.5
- Siparişte baskıdaki adetler de hesaba katılır ("Rafta yok · 20 baskıda", yetmezse eksik sayısı).
- Sipariş satırında adet görselin yanında; Trendyol ürün sayfasına bağlantı.

## 1.6.4
- Bildirim panelindeki titreme giderildi (veri değişmedikçe yeniden çizilmiyor).

## 1.6.3
- Bildirim paneli renkli bölümlere ayrıldı: Buybox (tıklanana kadar kalır), Yazıcılar, Siparişler, Müşteri, Diğer.

## 1.6.2
- Sipariş kârında komisyon siparişin kendi oranından (indirimli komisyon dahil); ödeme hesaplandıysa cari hesaptaki gerçek tutar.

## 1.6.1
- Stok uyarısı siparişler arasında sırayla hesaplanır (en eski önce): rafta 8, 10 siparişte 1'er adet varsa son 2 sipariş "Sıra gelince yetmiyor" der.

## 1.6.0
- "Trendyol'da düzenle": başlık, açıklama, görseller, özellikler, stok kodu ve kargoya veriliş süresi; değişenler turuncu, gönderim öncesi eski → yeni onayı.

## 1.5.0
- Trendyol fiyatı değiştirme ve sipariş kargo firması değiştirme; her seferinde "eski → yeni" onayı.
- Satış ayarlarında varsayılan kapalı "Trendyol'a değişiklik gönder" ana anahtarı.

## 1.4.0
- Siparişte adet yetmiyorsa uyarı (3 lazım, rafta 1); çok parçalı üründe eksik parça sayısı.
- Kapalı listede eksik siparişler yanıp söner (bazı kalemler sarı, hepsi kırmızı); son teslim ve "BUGÜN" vurgusu.
- Geç onaylanan baskı çizelgede bildirimin geldiği andan başlar.
- Sıralama seçimleri bilgisayarda hatırlanır; yazıcı bildirimleri panelde yanıp söner.

## 1.3.0
- Yeni sipariş kartı: büyük ürün satırları, belirgin adet, "Rafta yok" vurgusu, büyük Hazırlanıyor/Barkod düğmeleri, açılır kâr ayrıntısı.

## 1.2.0
- İadeler sayfası: onaylama, gerekçeli reddetme (dosya ekli), stoğa geri ekleme; iade için sesli uyarı.
- Müşteri soruları sayfası: cevaplama; soru için ayrı bildirim sesi.
- Trendyol Express dışı kargo etiketinde uyarı penceresi.

## 1.1.1
- Etikete yuvarlak köşeli çerçeve geri geldi; kargo firması alt köşede; ilçe/il yazısında Türkçe harflerin noktaları kesilmiyor.

## 1.1.0
- Kendi kargo etiketimiz (100×80): takip barkodu, alıcı ve adres (uzun adreste yazı küçülür), logo, ilçe/il, sipariş no, yedek barkod.
- "Barkod" düğmesi bilgisayarın yazdırma penceresini açar; hangi bilgisayardan basılırsa o yazıcı kullanılır.
- Trendyol hazır etiket yetkisi yoksa anlaşılır uyarı.

## 1.0.0
- Home Assistant eklentisi olarak ilk sürüm.
- Veriler eklenti yapılandırma klasöründe (`/addon_configs/..._astera`), güncellemelerde korunur.
- Etiket yazıcısı: Linux'tan Windows paylaşımına smbclient ile basma (isteğe bağlı kullanıcı/şifre).
- Ayarlar'da sürüm bilgisi.
