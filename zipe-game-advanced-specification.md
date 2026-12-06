# Zipe Game

## Ürün Gereksinimleri, Oyun Tasarımı ve Teknik Geliştirme Şartnamesi

**Belge türü:** Ürün ve teknik geliştirme şartnamesi\
**Ürün:** Zipe Game\
**Platform:** Telegram Bot + Telegram Mini App + Yönetim Paneli\
**Öncelik:** Mobil uygulama hissi, gerçek zamanlı performans, güvenlik,
yönetilebilirlik ve saha kullanımında kararlılık

------------------------------------------------------------------------

# 1. Kesin Ürün Kuralları

Bu bölümdeki maddeler zorunludur. Geliştirme sırasında tasarım veya
uygulama kolaylığı gerekçesiyle ihlal edilemez.

1.  **Hiçbir yerde emoji kullanılmayacak.** Arayüz, buton, bildirim,
    oyuncu listesi, harita işaretçisi, boş durum ekranı, hata mesajı,
    dokümantasyon örneği ve yönetim paneli buna dahildir.
2.  İkon ihtiyacı emojiyle değil; Lucide gibi tutarlı bir SVG ikon
    kütüphanesiyle veya projeye ait özel SVG ikonlarla karşılanacaktır.
3.  Uygulama klasik web sitesi gibi değil, tam ekran bir mobil uygulama
    gibi tasarlanacaktır. Alt gezinme, sabit aksiyon alanları,
    çekmeceler, tam ekran harita ve uygulama seviyesinde geçişler
    kullanılacaktır.
4.  Oyuncular haritada birbirinden ayırt edilebilir, tutarlı ve
    erişilebilir özel işaretçilerle gösterilecektir. Renk tek başına
    ayırt etme yöntemi olmayacaktır; ikon şekli, kenarlık, kısa oyuncu
    kodu ve durum etiketi de kullanılacaktır.
5.  Oyun alanı oda bazında sınırlandırılacaktır. Oyun alanı dışında oda
    oluşturulamaz veya oyun başlatılamaz. Yönetici alanı harita
    üzerinden çizebilir ve düzenleyebilir.
6.  Oyun kurallarının tamamı yönetim panelinden ayarlanabilir olmalıdır.
    Sabit kodlanmış oyun değerleri yalnızca güvenli varsayılanlar olarak
    bulunabilir; etkin oda ayarları veritabanından okunur.
7.  Konum gizliliği sunucu tarafında uygulanacaktır. İstemciye
    gönderilmiş gizli koordinatları CSS veya JavaScript ile saklamak
    güvenlik sayılmaz.
8.  İstemci hiçbir zaman yakalama, takım değiştirme, oyun bitirme veya
    başka bir oyuncunun rolünü belirleme konusunda tek otorite
    olmayacaktır. Kritik kararları sunucu verir.
9.  GPS, ağ veya Telegram bağlantısı kesilirse uygulama bunu açıkça
    gösterecek; eski konum yeni konummuş gibi sunulmayacaktır.
10. Gerçek konum izni verilmeden canlı GPS oyunu başlatılamaz. Test
    ortamında yetkili Mock GPS modu kullanılabilir.
11. Arayüzde Türkçe başlangıç dili bulunmalı; metinler daha sonra çoklu
    dil eklenebilecek şekilde merkezi dil dosyalarında tutulmalıdır.
12. Tasarım tüm ekran boyutlarında çalışmalı; özellikle küçük telefon
    ekranlarında temel oyun aksiyonları tek elle erişilebilir olmalıdır.

------------------------------------------------------------------------

# 2. Ürün Vizyonu ve Kapsam

Zipe Game, oyuncuların Telegram grupları üzerinden oda kurduğu, Telegram
Mini App içerisinde gerçek dünya haritasında saklambaç ve kovalamaca
oynadığı çok oyunculu bir konum tabanlı oyundur.

Ürün üç ana parçadan oluşur:

-   **Telegram Bot:** Oda oluşturma, davet, oyun bağlantısı, grup
    duyuruları ve temel komutlar.
-   **Oyuncu Mini App:** Lobi, oyun haritası, oyuncu durumları, takım
    görünümü, sinyal sistemi, oyun içi sohbet ve sonuç ekranları.
-   **Yönetim Paneli:** Sistem, harita alanları, oyun modları, kurallar,
    odalar, kullanıcılar, güvenlik, bildirimler ve analizlerin yönetimi.

Yönetim paneli oyuncu uygulamasından ayrı bir yönetim rotasında ve ayrı
yetkilendirme katmanında çalışmalıdır. Panel de mobil uyumlu olmalı;
masaüstünde geniş yönetim çalışma alanı sunarken telefonda
kullanılabilir bir uygulama düzenine dönüşmelidir.

## 2.1 Hedef deneyim

Oyuncu Telegram grubundaki davet bağlantısına dokunur, Mini App açılır,
profilini ve izinlerini onaylar, lobiye katılır ve oyun başladığında tam
ekran haritada oynar. Oyuncunun rolüne göre yalnızca görmesine izin
verilen konumlar gösterilir.

Yönetici ise panelden oyun alanlarını ve kuralları belirler, aktif
odaları takip eder, gerektiğinde oyunu durdurur veya sonlandırır,
güvenlik olaylarını inceler ve sistemin tamamını yönetir.

## 2.2 Kapsam dışı bırakılmaması gereken konular

-   Kullanıcı hesabı ve Telegram kimliği eşleştirme
-   Oda ve davet bağlantısı yönetimi
-   Tekli ve takımlı oyun
-   Enfeksiyon ve izleyici kuralları
-   GPS ve WebSocket gerçek zamanlı iletişim
-   Harita alanı ve güvenli bölge
-   Yakalama doğrulama
-   Oyun geçmişi ve istatistikler
-   Yönetim paneli ve rol bazlı yetki
-   Hile önleme, konum sahteciliği sinyalleri ve denetim kayıtları
-   KVKK ve konum verisi saklama politikası
-   Test ve simülasyon modu
-   Hata, bağlantı ve izin durumları

------------------------------------------------------------------------

# 3. Kullanıcı Rolleri ve Yetkiler

## 3.1 Oyuncu

-   Telegram hesabıyla doğrulanır.
-   Oda oluşturabilir veya davet bağlantısıyla katılabilir.
-   Oda kurallarını ve oyun alanını görebilir.
-   Takım seçimi açıksa takım tercihi yapabilir.
-   Oyun sırasında rolünün izin verdiği konumları görür.
-   GPS paylaşımını yalnızca aktif oyun süresince yapar.
-   Yakalama, sinyal, sohbet ve oyun içi etkileşimleri kullanabilir.
-   Oyun sonunda sonucu ve kişisel istatistiklerini görebilir.

## 3.2 Oda sahibi

-   Oda oluşturur ve davet bağlantısını yönetir.
-   Yönetici tarafından izin verilen oda ayarlarını değiştirir.
-   Oyunu başlatır, beklemeye alır veya iptal eder.
-   Oyuncu listesini ve hazır durumlarını görür.
-   Yönetici tarafından kilitlenmiş kuralları değiştiremez.

## 3.3 Sistem yöneticisi

Sistem yöneticisi, yönetim panelinden aşağıdaki alanları yönetebilir:

-   Oyun modları ve kurallar
-   Varsayılan ayarlar ve oda bazlı ayar sınırları
-   Harita alanları, yasak bölgeler ve güvenli bölgeler
-   Kullanıcılar, roller ve engellemeler
-   Aktif odalar ve devam eden oyunlar
-   Oyunları duraklatma, devam ettirme ve sonlandırma
-   Oyuncu çıkarma ve oda kapatma
-   Bildirim şablonları ve duyuru ayarları
-   Konum saklama süreleri ve gizlilik seçenekleri
-   Hız limitleri, bağlantı limitleri ve güvenlik eşikleri
-   Sistem sağlık durumu, hata kayıtları ve performans metrikleri
-   Oyun geçmişi, raporlar ve dışa aktarma
-   Yönetici hesapları ve yetki grupları

## 3.4 Yetki modeli

Rol tabanlı erişim kontrolü (RBAC) uygulanmalıdır. En az şu roller
bulunmalıdır:

  Rol           Yetki
  ------------- -------------------------------------------
  Super Admin   Tüm sistem ayarları ve yönetici yetkileri
  Admin         Oyun, kullanıcı, alan ve oda yönetimi
  Moderator     Aktif oda ve oyuncu moderasyonu
  Support       Salt okunur kullanıcı ve oyun inceleme
  Player        Oyuncu uygulaması yetkileri

Her yönetim API uç noktası sunucuda yetki kontrolü yapmalıdır. Sadece
arayüzde buton gizlemek yetkilendirme değildir. Kritik yönetim işlemleri
denetim kaydına yazılmalıdır.

------------------------------------------------------------------------

# 4. Oyun Modları ve Kuralları

Oyun motoru konfigürasyon odaklı tasarlanmalıdır. Kurallar `GameConfig`
modeli üzerinden yönetilmeli, her oda oyun başında kendi ayarlarının
değişmez bir kopyasını (snapshot) almalıdır. Oyun başladıktan sonra
yapılan genel ayar değişiklikleri devam eden oyunları kendiliğinden
değiştirmemelidir. Yönetici, aktif oyun ayarını değiştirmek isterse
açıkça "aktif oyuna uygula" işlemi yapmalı ve bu işlem kayıt altına
alınmalıdır.

## 4.1 Tekli mod

-   Bir veya ayarlanabilir sayıda ebe seçilir.
-   Diğer oyuncular kaçak olur.
-   Saklanma süresince ebe hareket edemez; sunucu ebe hareketini oyun
    kuralına göre geçersiz sayar.
-   Saklanma süresi bitince ebe aramaya başlar.
-   Kaçakların konumları ebeye normal şartlarda gönderilmez.
-   Ebe konumu kaçaklara gönderilir.
-   Yakalanan oyuncu enfeksiyon ayarına göre ebe olur veya izleyiciye
    geçer.
-   Son kaçak, süre bitimi veya diğer bitiş koşulları oyunu tamamlar.

## 4.2 Takımlı mod

-   Avcı ve kaçak takımları bulunur.
-   Takım dağılımı otomatik veya oyuncu seçimiyle yapılabilir.
-   Takım büyüklüğü dengesi sunucu tarafından doğrulanır.
-   Kaçaklar kendi takım arkadaşlarının canlı konumunu görebilir.
-   Avcılar kendi takım arkadaşlarını görebilir.
-   Avcılar kaçakları doğrudan göremez.
-   Kaçaklar, oda ayarı izin veriyorsa avcıların konumunu görebilir.
-   Takım değişikliği oyun başladıktan sonra varsayılan olarak
    kapalıdır; yönetici izin verirse kontrollü şekilde yapılır.

## 4.3 Enfeksiyon modu

-   Yakalanan kaçak, yakalama olayı sunucuda doğrulandıktan sonra
    avcı/ebe rolüne geçirilir.
-   Rol değişikliği tüm ilgili istemcilere tek bir olay olarak
    yayınlanır.
-   Aynı oyuncunun birden fazla kez yakalanması engellenir.
-   Enfeksiyon modu oda bazında açılıp kapatılabilir.

## 4.4 İzleyici modu

-   Elenen oyuncu izleyici olur.
-   İzleyicinin konum yayınlaması varsayılan olarak durdurulur.
-   İzleyici, oyun ayarlarının izin verdiği oyuncu konumlarını
    görebilir.
-   İzleyici yakalama veya oyun durumunu değiştiren komut gönderemez.
-   İzleyici sohbeti ve emoji paneli yerine metin/ikon tabanlı tepkileri
    kullanabilir. Proje genelinde emoji kullanılmayacaktır.

## 4.5 Oyun durumu makinesi

Sunucu tarafında açık ve doğrulanabilir durumlar kullanılmalıdır:

`CREATED → LOBBY → COUNTDOWN → HIDING → ACTIVE → FINISHED`

Ek durumlar:

-   `PAUSED`
-   `CANCELLED`
-   `ABORTED`

Durum geçişleri yalnızca oyun motoru tarafından yapılır. Geçersiz
geçişler reddedilir. Her geçişin zamanı, işlemi başlatan kullanıcı ve
nedeni kaydedilir.

## 4.6 Oyun bitiş koşulları

Yönetici aşağıdaki koşulları ayrı ayrı etkinleştirebilir:

-   Oyun süresinin dolması
-   Tüm kaçakların yakalanması
-   Son kaçak oyuncunun kazanması
-   Takım hedefinin tamamlanması
-   Güvenli bölge dışına çıkma nedeniyle elenme
-   Oda sahibinin oyunu bitirmesi
-   Yöneticinin oyunu sonlandırması

Birden fazla bitiş koşulu açıksa sunucu öncelik sırasını belirlemeli ve
aynı anda gelen olaylarda tek bir sonuç üretmelidir.

------------------------------------------------------------------------

# 5. Yönetim Paneli: Tam Sistem Kontrolü

Yönetim paneli ayrı bir ürün kalitesinde geliştirilecektir. Sadece
birkaç ayar formundan oluşmamalı; sistemin tamamının kontrol edildiği
profesyonel bir operasyon merkezi olmalıdır.

## 5.1 Panel navigasyonu

Masaüstünde sol kenar çubuğu, mobilde alt navigasyon ve açılır menü
kullanılmalıdır.

Ana bölümler:

1.  Genel Bakış
2.  Canlı Oyunlar
3.  Harita ve Oyun Alanları
4.  Oyun Modları
5.  Oyun Kuralları
6.  Oyuncular
7.  Odalar ve Davetler
8.  Bildirimler
9.  Analitik ve Raporlar
10. Güvenlik ve Moderasyon
11. Sistem Sağlığı
12. Yönetici ve Yetkiler
13. Genel Ayarlar
14. Denetim Kayıtları

## 5.2 Genel bakış ekranı

Özet kartları:

-   Toplam kullanıcı
-   Çevrimiçi oyuncu
-   Aktif oda
-   Devam eden oyun
-   Son 24 saat oyun sayısı
-   Tamamlanan oyun oranı
-   Ortalama oyun süresi
-   WebSocket bağlantı sayısı
-   Sunucu gecikmesi
-   Hata ve uyarı sayısı

Kartların tümü gerçek API verisiyle beslenmelidir. Sahte istatistik veya
üretim ortamında sabit demo sayıları kullanılmamalıdır.

## 5.3 Canlı oyunlar

-   Aktif oyunların tablo ve harita görünümü
-   Oda kodu, oyun modu, oyuncu sayısı ve durum
-   Başlangıç zamanı ve geçen süre
-   Oyun alanı
-   Takım/rol dağılımı
-   Bağlantısı kopan oyuncular
-   Son olaylar ve yakalama geçmişi
-   Oyunu duraklat, devam ettir, sonlandır
-   Oyuncuyu izleyiciye al veya odadan çıkar
-   Odaya yönetici notu ekle

Yönetici oyuncuların hassas koordinatlarına eriştiğinde bu erişim ayrıca
denetim kaydına yazılmalıdır. Operasyon ekranında mümkün olduğunca
yaklaşık/azaltılmış veri gösterilmeli; tam koordinat erişimi ayrı izin
gerektirmelidir.

## 5.4 Harita ve oyun alanı yönetimi

Harita yönetimi temel bir modüldür.

Yönetici harita üzerinde:

-   Oyun alanı poligonu çizebilir.
-   Dairesel alan belirleyebilir.
-   Alanı sürükleyerek taşıyabilir.
-   Köşe noktalarını düzenleyebilir.
-   Alanı isimlendirebilir ve açıklama ekleyebilir.
-   Alanı aktif/pasif yapabilir.
-   Bir alanı belirli oyun modlarına atayabilir.
-   Yasak bölge (no-go zone) oluşturabilir.
-   Güvenli bölge ve checkpoint tanımlayabilir.
-   Başlangıç/yeniden doğma noktaları belirleyebilir.
-   Alanın minimum ve maksimum oyuncu sayısını tanımlayabilir.
-   Alanın kullanım zaman aralığını ayarlayabilir.

Alan doğrulama kuralları:

-   Geçersiz veya kendini kesen poligonlar reddedilir.
-   Alanın minimum büyüklüğü ve maksimum büyüklüğü yönetici tarafından
    belirlenir.
-   Oyun başlatılırken tüm oyuncuların başlangıç konumu izin verilen
    alanla karşılaştırılır.
-   GPS doğruluğu belirlenen eşikten kötüyse oyuncu başlangıç
    doğrulamasında uyarılır.
-   Yasak bölgeler oyun alanıyla çakışma kontrolünden geçirilir.
-   Alan dışında kalan konumlar için oda kuralına göre uyarı, oyun dışı
    bırakma veya yönetici müdahalesi uygulanır.

Harita katmanları:

-   Oyun alanı sınırı
-   Yasak bölgeler
-   Güvenli bölge
-   Checkpoint'ler
-   Başlangıç noktaları
-   Aktif oyuncular
-   Ebe/avcı konumları
-   Geçici sinyaller
-   Son olay işaretleri

Harita üzerinde gösterilen her katman açılıp kapatılabilir olmalıdır.

## 5.5 Oyun ayarları merkezi

Yönetici tüm oyun parametrelerini panelden değiştirebilmelidir.

### Genel ayarlar

  Ayar                   Açıklama
  ---------------------- ----------------------------------
  Varsayılan oyun modu   Tekli veya takımlı
  Minimum oyuncu         Oyun başlatma alt sınırı
  Maksimum oyuncu        Oda kapasitesi
  Oyun süresi            Dakika cinsinden
  Hazırlık süresi        Oyun öncesi lobi geri sayımı
  Saklanma süresi        Ebe bekleme süresi
  Ebe sayısı             Sabit veya oyuncu sayısına bağlı
  Otomatik takım         Açık/kapalı
  Takım dengesi          Takım başına oyuncu oranı
  İzleyici modu          Açık/kapalı
  Enfeksiyon             Açık/kapalı
  Yeniden katılma        Açık/kapalı ve süre sınırı

### Yakalama ayarları

-   Yakalama mesafesi
-   Otomatik yakalama mesafesi
-   Otomatik yakalama için gerekli bekleme süresi
-   GPS doğruluk üst sınırı
-   Yakalama için gerekli konum güncelliği
-   Yakalama denemeleri arasında bekleme süresi
-   Aynı oyuncuya eşzamanlı yakalama kilidi
-   Yakalama onayının ebe tarafından yapılması veya otomatik olması
-   Yanlış yakalama itirazı ve yönetici incelemesi

**Önemli güvenlik kuralı:** Kullanıcının verdiği tek bir GPS noktası
yakalama için yeterli kabul edilmemelidir. Sunucu konumun güncelliğini,
doğruluk değerini, hız/ivme tutarlılığını, oda üyeliğini ve rolü
doğrulamalıdır. GPS tek başına fiziksel olarak yakalanmayı kanıtlayamaz;
yakalama kararı oyun tasarımına göre sunucu tarafından doğrulanan bir
oyun eylemidir.

### Konum paylaşımı ayarları

-   Konum gönderim hedef aralığı
-   Minimum hareket mesafesi
-   GPS doğruluk eşiği
-   Konum zaman aşımı
-   Konum geçmişi saklama süresi
-   Takım içi konum görünürlüğü
-   Ebe görünürlüğü
-   İzleyici görünürlüğü
-   Sinyal konum hassasiyeti
-   Oyun sonrasında konum silme politikası

İstemci 2-3 saniyede bir konum göndermeyi deneyebilir; fakat gerçek
gönderim sıklığı cihaz, tarayıcı, pil ve ağ durumuna göre değişir.
Sunucu hız sınırlaması uygulamalı, gereksiz tekrarları birleştirmeli ve
eski konumları canlı konum gibi göstermemelidir.

### Sinyal/Ping ayarları

-   Ping özelliği açık/kapalı
-   Oyuncu başına bekleme süresi
-   Oyun başına toplam ping sınırı
-   Sinyal görünürlük süresi
-   Tam konum veya yaklaşık alan
-   Yaklaşık alan yarıçapı
-   Hızlı mesaj şablonları
-   Serbest metin uzunluğu
-   Kötüye kullanım/mesaj spam limiti

Varsayılan gizlilik seçeneği yaklaşık konum olmalıdır. Tam konum sinyali
yalnızca oda kuralları açıkça izin veriyorsa kullanılmalıdır.

### Safe Zone ayarları

-   Safe Zone etkinleştirme
-   Başlama zamanı veya oyunun son yüzdesi
-   İlk yarıçap
-   Son yarıçap
-   Daralma aralığı
-   Daralma animasyon süresi
-   Alan dışında kalma toleransı
-   Uyarı süresi
-   Alan dışında kalma cezası
-   Alan dışı konumun avcıya açılma davranışı

### Checkpoint ayarları

-   Checkpoint etkinleştirme
-   Aynı anda aktif checkpoint sayısı
-   Aktivasyon aralığı
-   Checkpoint yarıçapı
-   Checkpoint aktif kalma süresi
-   Checkpoint'e ulaşma ödülü veya oyun etkisi
-   Aynı checkpoint'in tekrar kullanım sınırı

### Ses ve titreşim

-   Yakalama bildirimi sesi
-   Haptik geri bildirim
-   Oyun başlangıç/bitiş sesi
-   Ses seviyesi
-   Oyuncu tarafından sessize alma
-   Sistem düzeyinde kapatma

Ses ve titreşim tarayıcı/Telegram izinlerine bağlı olabilir. Bunlar
temel oyun işlevi için zorunlu olmamalıdır.

## 5.6 Ayar profilleri ve sürümleme

Yönetici farklı oyun ayarı profilleri oluşturabilir:

-   Hızlı Oyun
-   Klasik Saklambaç
-   Uzun Oyun
-   Takımlı Mücadele
-   Enfeksiyon
-   Test Profili

Her profil sürümlenmelidir. Bir oyunun hangi ayar sürümüyle oynandığı
geçmişten incelenebilmelidir. Ayar değişiklikleri için önce/sonra
değerleri ve değişikliği yapan yönetici kaydedilmelidir.

## 5.7 Kullanıcı ve moderasyon yönetimi

-   Telegram kullanıcı ID'si ve görünen ad
-   Hesap durumu
-   İlk katılım tarihi
-   Son aktif zamanı
-   Oyun geçmişi
-   Uyarı ve uzaklaştırma kayıtları
-   Geçici/süresiz engelleme
-   Engeli kaldırma
-   Oyunlardan çıkarma
-   Şikayetleri inceleme
-   Kullanıcı verisi dışa aktarma/silme talebi iş akışı

Yönetici ekranlarında bot token, Telegram initData hash anahtarı veya
diğer gizli bilgiler hiçbir zaman gösterilmemelidir.

------------------------------------------------------------------------

# 6. Oyuncu Mini App: Mobil Uygulama Deneyimi

## 6.1 Tasarım dili

Görsel yaklaşım:

-   Premium, modern, yüksek kontrastlı koyu arayüz
-   Harita ana odak
-   Sade ve kontrollü vurgu renkleri
-   Tutarlı boşluk, tipografi ve köşe yarıçapları
-   Az metin, anlaşılır durum etiketleri
-   Tek elle kullanılabilen alt aksiyonlar
-   Ekran çentiği ve güvenli alanlara uyum
-   Yüklenme, boş, hata, çevrimdışı ve izin durumları için tamamlanmış
    ekranlar

Emoji kesinlikle kullanılmayacaktır. Tüm ikonlar SVG tabanlı olmalıdır.
İkonların anlamı metin veya erişilebilir etiketle desteklenmelidir.

## 6.2 Uygulama ekranları

### A. Açılış ve doğrulama

-   Telegram Mini App SDK başlatılır.
-   `initData` sunucuya gönderilir.
-   Sunucu HMAC doğrulaması yapar.
-   Kullanıcı profili ve oturum bilgisi alınır.
-   Gerekli değilse konum izni açılışta istenmez; oyuncu oyuna
    katılacağı zaman açıklanır.

### B. Ana ekran

-   Profil ve hesap durumu
-   Oyun oluştur
-   Davet koduyla katıl
-   Aktif davetler
-   Son oyunlar
-   Yardım ve kurallar

### C. Oda lobisi

-   Oda adı ve kısa kod
-   Oyun alanı önizlemesi
-   Oyun modu
-   Oyuncu listesi
-   Hazır/bekliyor durumu
-   Takım seçimi
-   Oda kuralları özeti
-   Davet bağlantısı kopyalama/paylaşma
-   Oda sahibi için oyun başlatma kontrolü

### D. Oyun öncesi izin ekranı

Konum izni istenmeden önce kısa ve anlaşılır açıklama gösterilir:

-   Konumun yalnızca aktif oyun sırasında kullanılacağı
-   Hangi rollerin konumu görebileceği
-   Konumun ne zaman durdurulacağı
-   Konum doğruluğunun oyun deneyimine etkisi

Konum izni reddedilirse kullanıcıya yeniden deneme ve oyundan ayrılma
seçenekleri gösterilir.

### E. Canlı oyun haritası

Harita ekranı uygulamanın ana ekranıdır.

Üst bölüm:

-   Oyun durumu
-   Geri sayım veya kalan süre
-   Bağlantı göstergesi
-   GPS doğruluğu/durum göstergesi

Orta bölüm:

-   Leaflet haritası
-   Oyun alanı sınırı
-   Güvenli bölge
-   Checkpoint'ler
-   Yetkiye göre filtrelenmiş oyuncu işaretçileri
-   Geçici ping alanları

Alt bölüm:

-   Rol ve takım bilgisi
-   Ana oyun aksiyonu
-   Sinyal gönder
-   Oyuncu listesi
-   Sohbet/olay akışı

Harita kontrolleri parmakla rahat kullanılmalı; kritik butonlar harita
üzerinde küçük ve zor erişilir biçimde yerleştirilmemelidir.

### F. Oyuncu listesi çekmecesi

Alt çekmece sürüklenerek açılıp kapanır. Sekmeler:

-   Tümü
-   Takımım
-   Yakalananlar
-   Olaylar

Her oyuncu satırında:

-   Özel oyuncu ikonu
-   Oyuncu adı
-   Rol ve takım
-   Durum etiketi
-   Son konum güncelleme zamanı (yetki varsa)
-   Bağlantı durumu

Canlı mesafe yalnızca oyun kuralı izin veriyorsa gösterilir. Oyuncunun
hassas koordinatı liste API'sine gereksiz yere eklenmez.

### G. Yakalama bildirimi

Yakalama olayı sunucudan geldiğinde:

-   Üst bildirim bandı gösterilir.
-   Olay akışına kayıt eklenir.
-   Telegram HapticFeedback destekleniyorsa titreşim tetiklenir.
-   Ses açıksa kısa ses çalınır.
-   Kalan kaçak sayısı sunucudan gelen güncel veriyle yenilenir.

Aynı olay birden fazla kez gelirse istemci `event_id` ile tekrar
bildirimi engeller.

### H. İzleyici ekranı

-   İzleyici rol etiketi
-   Görmesine izin verilen oyuncu işaretçileri
-   Canlı oyun süresi
-   Olay akışı
-   Metin/ikon tabanlı tepkiler
-   Oyuna müdahale eden aksiyonların kapatılması

### I. Sonuç ekranı

-   Kazanan oyuncu veya takım
-   Oyun süresi
-   Yakalanan oyuncu sayısı
-   Kişisel performans
-   Oyun olay özeti
-   Tekrar oyna
-   Yeni oda oluştur
-   Ana ekrana dön

------------------------------------------------------------------------

# 7. Harita, Oyuncu İşaretçileri ve Konum Görselleştirme

## 7.1 Harita teknolojisi

İlk sürümde Leaflet.js ve OpenStreetMap uyumlu bir karo sağlayıcısı
kullanılabilir. Koyu tema için CartoDB Dark Matter veya lisans/servis
koşulları doğrulanmış başka bir sağlayıcı seçilebilir.

Harita sağlayıcısının kullanım koşulları, kota, atıf gereksinimi ve
üretim trafiği sınırları incelenmelidir. Ücretsiz karo sunucularına
yüksek trafikli üretim yükü bindirilmemelidir.

## 7.2 Oyuncu işaretçisi tasarımı

Her oyuncu için kararlı bir `marker_variant` atanır. İşaretçi türü
oyuncu oturumu boyunca değişmez; renk ve şekil kombinasyonu rolü
belirtir.

Örnek görsel sistem:

  Oyuncu türü            Görsel yaklaşım
  ---------------------- --------------------------------------
  Ebe                    Kırmızı dış halka, hedef biçimli SVG
  Avcı takım arkadaşı    Kırmızı kalkan biçimli SVG
  Kaçak takım arkadaşı   Yeşil yön/konum biçimli SVG
  Rakip kaçak            Yetki yoksa gösterilmez
  İzleyici               Nötr gri gözlem simgesi
  Geçici ping            Darbeli halka ve süre göstergesi
  Checkpoint             Geometrik hedef simgesi

Aynı takım içindeki oyuncular birbirinden farklı görünmelidir. Bunun
için her oyuncuya farklı bir numaralı/şekilli SVG varyantı atanabilir.
Renk körlüğü erişilebilirliği için şekil ve kısa kod desteği zorunludur.

İşaretçilerde:

-   Oyuncu adı kısa biçimde gösterilebilir.
-   Seçildiğinde detay kartı açılır.
-   Konum güncelliği görsel olarak belirtilir.
-   Eski konum soluk gösterilir ve "güncel değil" etiketi taşır.
-   Harita hareketinde işaretçi güncellemeleri animasyonla yumuşatılır.
-   Çok oyunculu yoğun alanlarda marker clustering veya görünür alan
    optimizasyonu kullanılır.

## 7.3 Konum görünürlüğü matrisi

Sunucu her WebSocket mesajı öncesinde rol, takım, oyun durumu ve oda
ayarını kontrol eder.

  İzleyen                Ebe/Avcı   Kendi takımındaki kaçak   Rakip kaçak
  ---------- -------------------- ------------------------- -------------
  Ebe/Avcı                   Evet        Oyun kuralına göre         Hayır
  Kaçak        Oyun kuralına göre                      Evet         Hayır
  İzleyici             Ayara göre                Ayara göre    Ayara göre
  Yönetici            Ayrı izinle               Ayrı izinle   Ayrı izinle

İlk sürümün güvenli varsayılanı, kaçakların konumlarının avcılara
gönderilmemesidir. Ping ve safe-zone gibi açıkça tanımlanmış oyun
olayları, yalnızca ayarın izin verdiği yaklaşık bilgiyi paylaşabilir.

## 7.4 Konum verisi sözleşmesi

Örnek istemci konum mesajı:

``` json
{
  "type": "location:update",
  "lat": 39.9255,
  "lng": 32.8663,
  "accuracy": 12.4,
  "heading": 90,
  "speed": 1.2,
  "client_timestamp": 1790000000000
}
```

Sunucu kendi alım zamanını ekler. İstemcinin zaman damgası tek başına
güvenilir kabul edilmez. Enlem/boylam aralığı, doğruluk, hız, sıklık ve
oda üyeliği doğrulanır.

------------------------------------------------------------------------

# 8. Gerçek Zamanlı Konum ve WebSocket Mimarisi

## 8.1 Temel akış

1.  Mini App, Telegram doğrulamasından sonra kısa ömürlü uygulama erişim
    token'ı alır.
2.  WebSocket bağlantısı bu token ile açılır.
3.  Sunucu oyuncunun oda üyeliğini ve rolünü doğrular.
4.  İstemci geolocation izni verilmişse konum güncellemesi gönderir.
5.  Sunucu konumu doğrular ve oyun motoruna aktarır.
6.  Oyun motoru gerekli olayları üretir.
7.  Yayın katmanı her alıcı için görünürlük filtresi uygular.
8.  İstemciler yalnızca izinli olayları alır.

## 8.2 Örnek olay türleri

İstemci → Sunucu:

-   `room:join`
-   `room:leave`
-   `player:ready`
-   `player:team_select`
-   `location:update`
-   `game:catch_attempt`
-   `game:ping`
-   `chat:send`
-   `game:pause_request`

Sunucu → İstemci:

-   `room:state`
-   `player:joined`
-   `player:left`
-   `player:role_changed`
-   `player:location`
-   `game:countdown`
-   `game:started`
-   `game:paused`
-   `game:resumed`
-   `game:caught`
-   `game:safe_zone_updated`
-   `game:checkpoint_updated`
-   `game:finished`
-   `system:warning`
-   `system:error`

Tüm olaylarda `event_id`, `room_id`, `server_timestamp` ve gerektiğinde
`sequence` bulunmalıdır. Tekrar gönderilen olaylar idempotent
işlenmelidir.

## 8.3 Performans yaklaşımı

-   WebSocket mesajları küçük tutulur.
-   Gereksiz JSON alanları gönderilmez.
-   Konumlar yalnızca değişiklik veya belirlenmiş aralıkta yayınlanır.
-   Sunucu her oyuncu için alıcı bazlı filtre uygular.
-   Harita marker güncellemeleri toplu işlenir.
-   İstemci görünür olmayan arayüz bileşenlerini gereksiz yere yeniden
    çizmez.
-   Oda bazlı yayın kanalları kullanılır.
-   Çoklu sunucu aşamasında Redis Pub/Sub veya Redis Streams gibi bir
    dağıtım katmanı eklenir.
-   Oyun durumu ve kritik olaylar kalıcı veritabanına yazılır; anlık
    konum için uygun TTL/cache yaklaşımı kullanılır.

Tarayıcı arka plana alındığında GPS ve WebSocket sıklığı düşebilir. Bu
nedenle sistem, 2-3 saniyelik güncellemeyi garanti olarak sunmamalı;
gerçek güncelleme aralığını ve son görülme zamanını göstermelidir.

------------------------------------------------------------------------

# 9. GPS, Wake Lock ve Mobil Tarayıcı Sınırlamaları

## 9.1 GPS

`navigator.geolocation.watchPosition` kullanılabilir:

-   `enableHighAccuracy: true`
-   Uygun `maximumAge`
-   Makul `timeout`
-   Başarısızlık ve izin reddi yönetimi

Konum izni HTTPS gerektirir. Kullanıcı izni reddederse uygulama konum
verisi üretmeye çalışmayı sürdürmemelidir.

## 9.2 Screen Wake Lock

`navigator.wakeLock.request("screen")` destekleniyorsa oyun sırasında
ekranın kapanmasını azaltmak için kullanılır. Sayfa görünürlüğü
değiştiğinde kilit yeniden talep edilebilir.

Wake Lock tüm cihazlarda garanti değildir. Pil tüketimi ve işletim
sistemi kısıtları nedeniyle kullanıcıya bu özelliğin destek durumunu
göstermek gerekir.

## 9.3 Arka plan davranışı

Telegram Mini App ve mobil tarayıcılar arka plan konum takibini garanti
etmez. Uygulama arka plana geçtiğinde:

-   Bağlantı durumu güncellenir.
-   Son konumun yaşı hesaplanır.
-   Eski konum canlı gibi gösterilmez.
-   Kullanıcı geri döndüğünde bağlantı yeniden kurulur.
-   Sunucu yeniden bağlantıda oda durumunun güncel snapshot'ını
    gönderir.

Uygulama, işletim sistemi kısıtlarını aşabileceğini iddia etmemelidir.

------------------------------------------------------------------------

# 10. Yakalama, Mesafe ve Safe Zone Motoru

## 10.1 Haversine

Sunucu iki koordinat arasındaki yaklaşık yüzey mesafesini Haversine
formülüyle hesaplar. Hesaplama yalnızca sunucuda yapılır.

Yakalama koşulları:

-   Oyuncular aynı aktif odada olmalı.
-   Ebe/avcı rolü geçerli olmalı.
-   Hedef oyuncu yakalanabilir durumda olmalı.
-   Her iki konum da yeterince güncel olmalı.
-   GPS doğruluğu belirlenen sınırda olmalı.
-   Mesafe yakalama eşiğinin içinde olmalı.
-   Aynı hedef için eşzamanlı yakalama kilidi alınmalı.

## 10.2 Yakalama akışı

1.  Ebe hedef oyuncuyu seçer.
2.  İstemci `game:catch_attempt` gönderir.
3.  Sunucu rol, mesafe, konum güncelliği ve oyun durumunu kontrol eder.
4.  Geçerliyse yakalama işlemi atomik olarak kaydedilir.
5.  Oyuncu durumu değiştirilir.
6.  İlgili odadaki tüm oyunculara `game:caught` olayı yayınlanır.
7.  İstemciler banner, ses ve titreşim geri bildirimi verir.

İstemcinin "YAKALA" butonunu aktif göstermesi yalnızca kolaylık içindir;
sunucu kontrolü olmadan yakalama gerçekleşmez.

## 10.3 Safe Zone

-   Safe Zone geometrisi sunucu tarafından hesaplanır.
-   İstemcilere yalnızca güncel bölge parametreleri yayınlanır.
-   Oyuncunun alan içinde olup olmadığı sunucuda kontrol edilir.
-   Alan dışı kalma toleransı ve uyarı süresi yönetici tarafından
    belirlenir.
-   Alan dışı oyuncunun konumunun avcıya açılması ayrı bir gizlilik
    kuralıdır ve varsayılan olarak kapalı tutulmalıdır.
-   Safe Zone daralması oyun zamanına bağlı, deterministik olmalıdır.

------------------------------------------------------------------------

# 11. Telegram Bot

Bot, Telegram grubundaki oyun akışının başlangıç noktasıdır.

## 11.1 Komutlar

-   `/start` --- Botu başlatır ve Mini App bağlantısını sunar.
-   `/zipekur` --- Yeni oyun odası oluşturma akışını başlatır.
-   `/durum` --- Mevcut odanın durumunu gösterir.
-   `/katil` --- Davet kodu/bağlantısıyla katılım.
-   `/kurallar` --- Oda kurallarını gösterir.
-   `/yardim` --- Yardım metnini gösterir.

Komut isimleri ve açıklamaları BotFather üzerinden kaydedilmelidir.
Komutlar yetkiye göre doğrulanmalıdır.

## 11.2 Grup mesajları

Bot şu olaylarda gruba bilgilendirme gönderebilir:

-   Oda kuruldu
-   Oyun başlamak üzere
-   Oyun başladı
-   Önemli yakalama
-   Oyun bitti
-   Oda iptal edildi

Bildirim yoğunluğu yönetici ayarından kontrol edilebilir. Her konum
güncellemesi Telegram grubuna mesaj olarak gönderilmemelidir.

## 11.3 Mini App açılışı

Bot, Telegram Web App butonu veya uygun Mini App bağlantısı ile
uygulamayı açar. Telegram `initData` istemciden alınır ve sunucuda
doğrulanır. Bot token hiçbir zaman frontend'e gönderilmez.

------------------------------------------------------------------------

# 12. Güvenlik, Gizlilik ve Hile Önleme

## 12.1 Telegram doğrulaması

-   `initData` sunucu tarafında Telegram'ın tanımladığı HMAC-SHA256
    doğrulama yöntemiyle kontrol edilir.
-   `hash` alanı doğrulama girdisinden doğru şekilde ayrılır.
-   Data-check-string sıralaması Telegram dokümantasyonuna uygun
    oluşturulur.
-   `auth_date` için maksimum yaş sınırı uygulanır.
-   Doğrulama başarılı olduktan sonra kısa ömürlü uygulama token'ı
    verilir.
-   İstemcinin gönderdiği `user_id` tek başına kimlik kanıtı değildir.

## 12.2 API ve WebSocket güvenliği

-   HTTPS/WSS zorunludur.
-   Her mesajda oda üyeliği ve rol kontrolü yapılır.
-   Oda kodları tahmin edilmesi zor olmalıdır.
-   Rate limit uygulanır.
-   Mesaj boyutu ve koordinat aralıkları doğrulanır.
-   Origin ve Telegram Mini App alan adı kontrol edilir.
-   Yetkisiz olay türleri reddedilir.
-   WebSocket bağlantı sayısı ve yeniden bağlanma sıklığı
    sınırlandırılır.

## 12.3 Konum gizliliği

Konum verisi hassas kişisel veridir. Ürün yayına alınmadan önce KVKK
kapsamında hukuki değerlendirme, aydınlatma metni, açık rıza/uygun
hukuki sebep, veri işleme amacı ve saklama süresi netleştirilmelidir.

-   Konum paylaşımı yalnızca gerekli oyun süresince yapılır.
-   Oyun bitince canlı yayın durdurulur.
-   Ham konum geçmişi varsayılan olarak tutulmaz veya kısa süreli
    tutulur.
-   Yönetici erişimi rol ve denetim kaydıyla sınırlandırılır.
-   Kullanıcıya konum paylaşımının ne zaman aktif olduğu açıkça
    gösterilir.
-   Kullanıcı oyundan ayrıldığında konum yayını kesilir.
-   Hassas koordinatlar loglara yazılmaz.
-   Veri silme ve erişim talepleri için süreç bulunur.

## 12.4 Hile önleme sınırları

GPS sahteciliğini tamamen engellemek mümkün değildir. Sistem şüpheli
davranışları işaretleyebilir:

-   Gerçekçi olmayan hız sıçramaları
-   İmkânsız koordinat değişimleri
-   Sürekli aynı koordinat
-   Tutarsız zaman damgaları
-   Aşırı düşük veya değişken doğruluk
-   Tekrarlanan mesaj/spam
-   Yetkisiz rol veya oda işlemleri

Şüpheli hareket otomatik ceza yerine öncelikle risk puanı ve yönetici
incelemesi oluşturmalıdır. Yanlış pozitifler dikkate alınmalıdır.

------------------------------------------------------------------------

# 13. Önerilen Teknik Mimari

## 13.1 Teknoloji kararı

İlk sürüm için Python tabanlı tek servis yaklaşımı önerilir:

-   Python 3.12+
-   FastAPI
-   WebSocket
-   aiogram v3
-   PostgreSQL
-   Redis
-   SQLAlchemy 2
-   Alembic
-   Pydantic
-   Leaflet.js
-   TypeScript (önerilir) veya modüler JavaScript
-   Vite
-   CSS değişkenleri ve responsive tasarım
-   Docker Compose (yerel geliştirme)

Node.js alternatifi de mümkündür; ancak aynı projede iki backend yığını
birden kullanılmamalıdır. Tek teknoloji kararı verilerek ortak tipler ve
testler buna göre kurulmalıdır.

## 13.2 Servis bileşenleri

-   **API:** REST uç noktaları, doğrulama, yönetim işlemleri
-   **Realtime Gateway:** WebSocket bağlantıları ve olay dağıtımı
-   **Game Engine:** Oyun durum makinesi ve oyun kuralları
-   **Bot Worker:** Telegram bot güncellemeleri ve bildirimleri
-   **Scheduler:** Geri sayım, safe zone, süre bitişi ve zamanlanmış
    işler
-   **Persistence:** PostgreSQL
-   **Ephemeral State:** Redis
-   **Frontend:** Oyuncu Mini App ve yönetim paneli

İlk sürümde tek deploy edilebilir uygulama içinde modüler bileşenler
kullanılabilir. Trafik büyüdüğünde realtime ve bot süreçleri ayrı
worker'lara ayrılabilir.

## 13.3 Önerilen proje yapısı

``` text
zipe-game/
├── README.md
├── .env.example
├── requirements.txt
├── pyproject.toml
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── backend/
│   ├── main.py
│   ├── config.py
│   ├── auth/
│   │   ├── telegram.py
│   │   └── tokens.py
│   ├── api/
│   │   ├── routes/
│   │   │   ├── rooms.py
│   │   │   ├── games.py
│   │   │   ├── players.py
│   │   │   ├── areas.py
│   │   │   ├── admin.py
│   │   │   └── analytics.py
│   │   └── dependencies.py
│   ├── realtime/
│   │   ├── websocket.py
│   │   ├── events.py
│   │   ├── permissions.py
│   │   └── broadcaster.py
│   ├── game/
│   │   ├── engine.py
│   │   ├── state_machine.py
│   │   ├── config.py
│   │   ├── capture.py
│   │   ├── safe_zone.py
│   │   ├── checkpoints.py
│   │   ├── geo.py
│   │   └── visibility.py
│   ├── bot/
│   │   ├── main.py
│   │   ├── handlers.py
│   │   └── keyboards.py
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── workers/
│   └── tests/
├── webapp/
│   ├── index.html
│   ├── src/
│   │   ├── app.ts
│   │   ├── api/
│   │   ├── map/
│   │   ├── components/
│   │   ├── screens/
│   │   ├── state/
│   │   ├── realtime/
│   │   ├── styles/
│   │   └── utils/
│   └── public/
│       └── icons/
├── admin/
│   ├── index.html
│   └── src/
│       ├── app.ts
│       ├── screens/
│       ├── components/
│       ├── map-editor/
│       ├── api/
│       ├── auth/
│       └── styles/
├── migrations/
└── docs/
    ├── architecture.md
    ├── api-events.md
    ├── security.md
    └── deployment.md
```

------------------------------------------------------------------------

# 14. Veri Modelleri

En az aşağıdaki modeller bulunmalıdır:

## User

-   `id`
-   `telegram_id` (unique)
-   `username`
-   `display_name`
-   `status`
-   `created_at`
-   `last_seen_at`

## Room

-   `id`
-   `code`
-   `owner_user_id`
-   `area_id`
-   `status`
-   `created_at`
-   `expires_at`

## RoomPlayer

-   `room_id`
-   `user_id`
-   `role`
-   `team`
-   `player_status`
-   `marker_variant`
-   `joined_at`
-   `ready_at`
-   `caught_at`
-   `caught_by`

## Game

-   `id`
-   `room_id`
-   `config_snapshot`
-   `config_version`
-   `status`
-   `started_at`
-   `finished_at`
-   `winner`

## GameConfig

-   `id`
-   `name`
-   `version`
-   `settings_json`
-   `is_default`
-   `created_by`
-   `created_at`

## GameArea

-   `id`
-   `name`
-   `geometry`
-   `area_type`
-   `is_active`
-   `allowed_modes`
-   `created_by`

## PlayerLocation

-   `user_id`
-   `room_id`
-   `lat`
-   `lng`
-   `accuracy`
-   `heading`
-   `speed`
-   `received_at`
-   `expires_at`

Canlı konum tablosu/önbelleği TTL ile temizlenmelidir. Ham koordinat
geçmişi ayrıca gerekçelendirilmeden kalıcı tabloda tutulmamalıdır.

## GameEvent

-   `id`
-   `room_id`
-   `game_id`
-   `event_type`
-   `actor_user_id`
-   `target_user_id`
-   `payload`
-   `created_at`

## AdminAuditLog

-   `id`
-   `admin_user_id`
-   `action`
-   `resource_type`
-   `resource_id`
-   `before_value`
-   `after_value`
-   `ip_hash_or_metadata`
-   `created_at`

------------------------------------------------------------------------

# 15. Yönetim Paneli UX Gereksinimleri

## 15.1 Masaüstü düzeni

-   Sol sabit navigasyon
-   Üst arama ve yönetici profili alanı
-   İçerik çalışma alanı
-   Geniş tablolar ve filtreler
-   Harita editörü için geniş ekran düzeni
-   Kritik işlemlerde onay penceresi

## 15.2 Mobil düzen

-   Alt navigasyon veya açılır menü
-   Kart tabanlı özetler
-   Tam ekran harita editörü
-   Alt çekmecede alan/katman özellikleri
-   Büyük dokunma hedefleri
-   Yatay taşma olmaması
-   Tablo yerine mobil kart listeleri
-   Kritik aksiyonlarda sabit alt buton alanı

## 15.3 Form davranışı

-   Ayarlar gruplara ayrılmalı.
-   Her alanın kısa açıklaması bulunmalı.
-   Sayısal alanlarda min/max doğrulaması olmalı.
-   Değişiklikler kaydedilmeden önce özetlenmeli.
-   Kaydetme başarısı sunucu yanıtından sonra gösterilmeli.
-   Kaydetme sırasında tekrar gönderim engellenmeli.
-   Varsayılana dön ve değişiklikleri geri al seçenekleri olmalı.
-   Aktif oyuna etki edecek değişikliklerde etki alanı açıkça
    belirtilmeli.

## 15.4 Tehlikeli işlemler

Oyun sonlandırma, kullanıcı engelleme, alan silme ve sistem ayarı
değiştirme gibi işlemler:

-   Açık onay ister.
-   İşlem nedenini isteyebilir.
-   Denetim kaydına yazılır.
-   Gerekli rollerde ikinci doğrulama isteyebilir.

------------------------------------------------------------------------

# 16. Test ve Simülasyon Modu

`DEBUG_MODE` yalnızca geliştirme/test ortamında etkinleştirilebilir.
Üretim ortamında etkinleştirilmesi yapılandırma doğrulamasıyla
engellenmelidir.

## 16.1 Mock GPS

-   Haritaya tıklayarak sanal konum gönderme
-   Birden fazla test oyuncusu oluşturma
-   Test oyuncularını farklı rollerle çalıştırma
-   Konum rotası oynatma
-   Hız ve doğruluk değerlerini değiştirme
-   GPS bağlantısını kesme simülasyonu
-   Gecikme ve paket kaybı simülasyonu
-   Safe Zone ve checkpoint testleri

Mock GPS mesajları üretim API'sinden ayrı bir doğrulama yoluyla kabul
edilmelidir. Üretim kullanıcıları sahte konum gönderememelidir.

## 16.2 Simülasyon senaryoları

1.  İki oyunculu klasik oyun
2.  Çok oyunculu tekli oyun
3.  Enfeksiyon açık oyun
4.  Takımlı oyun
5.  Yakalama sınırı testi
6.  Safe Zone daralması
7.  Checkpoint aktivasyonu
8.  WebSocket kopması ve yeniden bağlanma
9.  Telegram initData geçersizliği
10. Yetkisiz konum isteği
11. Eski konumla yakalama denemesi
12. Aynı hedefe eşzamanlı yakalama
13. Yönetici oyunu duraklatma ve bitirme
14. Mobil ekran arka plana alındığında davranış

## 16.3 Test katmanları

-   Birim testleri: Haversine, durum makinesi, görünürlük, ayar
    doğrulama
-   Entegrasyon testleri: API, PostgreSQL, Redis, WebSocket
-   Yetki testleri: Her rol için izin/ret senaryoları
-   Uçtan uca testler: Telegram Mini App akışı ve yönetim paneli
-   Yük testleri: Eşzamanlı oda ve konum güncelleme yükü
-   Mobil testler: iOS Safari, Android Chrome ve Telegram iç tarayıcısı

------------------------------------------------------------------------

# 17. Performans ve Kalite Hedefleri

Bu hedefler ölçülmeli ve test raporlarıyla doğrulanmalıdır; yalnızca
pazarlama vaadi olarak yazılmamalıdır.

-   Harita ilk açılışında gereksiz büyük paket yüklenmemeli.
-   Oyuncu Mini App kodu ve yönetim paneli ayrı paketlenmeli.
-   Harita marker'ları yalnızca gerekli değişikliklerde güncellenmeli.
-   WebSocket yeniden bağlanması kontrollü backoff kullanmalı.
-   Sunucu alıcı bazlı görünürlük filtresini her yayında uygulamalı.
-   Oda başına oyuncu limiti yapılandırılabilir olmalı.
-   API ve WebSocket için rate limit bulunmalı.
-   Kritik oyun olayları kalıcı olarak kaydedilmeli.
-   Hata izleme ve yapılandırılmış loglama bulunmalı.
-   Uygulama düşük bağlantı kalitesinde anlaşılır durum göstermeli.

Ölçülecek metrikler:

-   API p50/p95 yanıt süresi
-   WebSocket olay gecikmesi
-   Konum güncelleme gecikmesi
-   Aktif bağlantı sayısı
-   Oda başına oyuncu sayısı
-   Yeniden bağlanma oranı
-   GPS doğruluk dağılımı
-   İstemci hata oranı
-   Sunucu CPU/RAM kullanımı
-   Redis ve veritabanı gecikmesi

------------------------------------------------------------------------

# 18. Ortam Değişkenleri

`.env.example` en az aşağıdaki değişkenleri içermelidir:

``` env
APP_ENV=development
DEBUG_MODE=true
APP_SECRET_KEY=replace_me
APP_BASE_URL=https://example.test

TELEGRAM_BOT_TOKEN=replace_me
TELEGRAM_BOT_USERNAME=replace_me
TELEGRAM_WEBAPP_URL=https://example.test

DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/zipe
REDIS_URL=redis://localhost:6379/0

ACCESS_TOKEN_SECRET=replace_me
ACCESS_TOKEN_EXPIRE_MINUTES=15

LOCATION_TTL_SECONDS=30
LOCATION_MAX_ACCURACY_METERS=80
LOCATION_MIN_INTERVAL_SECONDS=2

LOG_LEVEL=INFO
```

Gerçek sırlar `.env` dosyasında tutulmalı, Git deposuna eklenmemelidir.
Üretimde secret manager veya platformun güvenli secret mekanizması
tercih edilmelidir.

------------------------------------------------------------------------

# 19. Yerel Kurulum ve Yayına Alma

## 19.1 Geliştirme ortamı

1.  Python ve Node.js LTS kurulumu yapılır.
2.  PostgreSQL ve Redis başlatılır.
3.  Sanal Python ortamı oluşturulur.
4.  `requirements.txt` yüklenir.
5.  Frontend bağımlılıkları yüklenir.
6.  `.env.example` kopyalanarak `.env` oluşturulur.
7.  Veritabanı migration'ları çalıştırılır.
8.  Bot token ve Mini App URL ayarlanır.
9.  HTTPS tüneli açılır.
10. Telegram Mini App URL'si BotFather üzerinden tanımlanır.
11. Bot, API, frontend ve worker süreçleri başlatılır.

## 19.2 HTTPS ve Telegram

Geolocation ve Wake Lock gibi tarayıcı özellikleri güvenli bağlam
gerektirir. Yerel geliştirmede ngrok veya Cloudflare Tunnel gibi HTTPS
tüneli kullanılabilir. Üretimde geçerli TLS sertifikası ve güvenli alan
adı zorunludur.

## 19.3 Üretim

-   Reverse proxy
-   HTTPS
-   Uygulama worker'ları
-   PostgreSQL yedekleme
-   Redis erişim koruması
-   Log rotasyonu
-   İzleme ve alarm
-   Migration dağıtım planı
-   Secret yönetimi
-   Hata izleme
-   Geri alma (rollback) prosedürü

------------------------------------------------------------------------

# 20. API Taslakları

REST API örnekleri:

  Method   Endpoint                         Amaç
  -------- -------------------------------- -----------------------------
  POST     `/api/auth/telegram`             Telegram initData doğrulama
  GET      `/api/me`                        Kullanıcı bilgisi
  POST     `/api/rooms`                     Oda oluşturma
  POST     `/api/rooms/{id}/join`           Odaya katılma
  GET      `/api/rooms/{id}`                Oda snapshot
  POST     `/api/rooms/{id}/ready`          Hazır durumu
  POST     `/api/games/{id}/start`          Oyunu başlatma
  POST     `/api/games/{id}/pause`          Oyunu duraklatma
  POST     `/api/games/{id}/resume`         Oyunu sürdürme
  POST     `/api/games/{id}/finish`         Oyunu bitirme
  GET      `/api/areas`                     Kullanılabilir alanlar
  GET      `/api/admin/dashboard`           Yönetim özeti
  GET      `/api/admin/games`               Canlı oyun listesi
  PUT      `/api/admin/game-configs/{id}`   Oyun ayarı güncelleme
  POST     `/api/admin/areas`               Oyun alanı oluşturma
  PUT      `/api/admin/areas/{id}`          Oyun alanı güncelleme
  GET      `/api/admin/audit-logs`          Denetim kayıtları

API uç noktaları OpenAPI şemasıyla belgelenmelidir. Yönetim uç noktaları
ayrı yetki kontrolü ve denetim kaydı gerektirir.

------------------------------------------------------------------------

# 21. Kabul Kriterleri

Proje aşağıdaki koşulların tümü sağlanmadan tamamlanmış sayılmaz:

## Ürün ve arayüz

-   [ ] Hiçbir ekranda emoji bulunmuyor.
-   [ ] Tüm ikonlar tutarlı SVG ikon setinden geliyor.
-   [ ] Oyuncu Mini App tam ekran uygulama hissi veriyor.
-   [ ] Yönetim paneli masaüstü ve mobilde kullanılabiliyor.
-   [ ] Harita alanı ve oyuncu işaretçileri anlaşılır.
-   [ ] Her oyuncu farklı ve tutarlı bir işaretçi varyantıyla ayırt
    edilebiliyor.
-   [ ] Yüklenme, boş, hata ve çevrimdışı durumları tasarlanmış.

## Oyun

-   [ ] Tekli ve takımlı mod çalışıyor.
-   [ ] Enfeksiyon ve izleyici seçenekleri çalışıyor.
-   [ ] Saklanma geri sayımı sunucu saatine göre ilerliyor.
-   [ ] Yakalama sunucuda doğrulanıyor.
-   [ ] Safe Zone ve checkpoint kuralları sunucuda işleniyor.
-   [ ] Oyun olayları tüm yetkili istemcilere tutarlı biçimde ulaşıyor.

## Güvenlik

-   [ ] Telegram initData doğrulaması sunucuda yapılıyor.
-   [ ] Gizli koordinatlar yetkisiz istemcilere gönderilmiyor.
-   [ ] Yönetim API'leri RBAC ile korunuyor.
-   [ ] Kritik işlemler denetim kaydına yazılıyor.
-   [ ] Üretimde Mock GPS kapalı.
-   [ ] Konum saklama ve silme politikası uygulanıyor.

## Yönetim

-   [ ] Yönetici tüm oyun parametrelerini değiştirebiliyor.
-   [ ] Yönetici harita alanı oluşturup düzenleyebiliyor.
-   [ ] Yönetici aktif oyunları izleyip duraklatabiliyor ve
    sonlandırabiliyor.
-   [ ] Ayar profilleri ve sürüm geçmişi bulunuyor.
-   [ ] Aktif oyuna uygulanacak değişikliklerde açık onay var.

## Kalite

-   [ ] Birim, entegrasyon ve yetki testleri geçiyor.
-   [ ] WebSocket yeniden bağlanma akışı test edilmiş.
-   [ ] Mobil Telegram WebView üzerinde test edilmiş.
-   [ ] Yük testi raporu hazırlanmış.
-   [ ] Kurulum ve dağıtım belgeleri tamamlanmış.

------------------------------------------------------------------------

# 22. Geliştirme Aşamaları

## Faz 1 --- Temel altyapı

-   Repo ve proje yapısı
-   Telegram doğrulaması
-   Kullanıcı ve oda modelleri
-   Bot komutları
-   Mini App açılışı
-   Yönetici giriş ve RBAC

## Faz 2 --- Mobil uygulama ve harita

-   Mobil UI tasarım sistemi
-   Oda lobisi
-   Leaflet harita
-   Oyun alanı gösterimi
-   Özel oyuncu işaretçileri
-   GPS ve WebSocket

## Faz 3 --- Oyun motoru

-   Oyun durum makinesi
-   Tekli mod
-   Takımlı mod
-   Enfeksiyon
-   Yakalama
-   İzleyici
-   Ping
-   Safe Zone
-   Checkpoint

## Faz 4 --- Yönetim paneli

-   Genel bakış
-   Canlı oyunlar
-   Harita alanı editörü
-   Oyun ayar merkezi
-   Kullanıcı/moderasyon
-   Analitik
-   Denetim kayıtları

## Faz 5 --- Test, güvenlik ve optimizasyon

-   Mock GPS
-   Yetki ve veri sızıntısı testleri
-   Mobil cihaz testleri
-   Yük testleri
-   Performans optimizasyonu
-   KVKK ve gizlilik kontrolleri
-   Üretim dağıtımı

Her faz sonunda çalışan, test edilebilir bir sürüm teslim edilmelidir.
Sadece statik tasarım veya sahte verilerle çalışan ekranlar tamamlanmış
özellik sayılmaz.

------------------------------------------------------------------------

# 23. Geliştirici İçin Nihai Uygulama Talimatı

Zipe Game'i üretim kalitesine uygun, modüler, test edilebilir ve güvenli
bir ürün olarak geliştir.

Önce veri modellerini, oyun durum makinesini, Telegram doğrulamasını ve
sunucu tarafı görünürlük kurallarını kur. Ardından gerçek API ve
WebSocket akışlarına bağlı oyuncu Mini App'i ve yönetim panelini
geliştir. Arayüzlerde sahte veri yalnızca açıkça etkinleştirilmiş
geliştirme modunda kullanılabilir.

**Kesin tasarım ve ürün kısıtları:**

-   Hiçbir yerde emoji kullanma.
-   Emoji yerine SVG ikon kullan.
-   Oyuncu uygulamasını mobil uygulama kalitesinde tasarla.
-   Yönetim panelini ayrı ve tam yetkili bir ürün olarak geliştir.
-   Yöneticiye oyun kurallarının tamamı üzerinde kontrollü yönetim
    imkânı ver.
-   Oyun alanlarını harita üzerinden çizilebilir ve düzenlenebilir yap.
-   Oyuncu konumlarını sunucuda filtrele; gizli koordinatları istemciye
    asla gönderme.
-   Oyun kararlarını istemciye bırakma.
-   Telegram ve mobil tarayıcı kısıtlarını dürüstçe ele al.
-   Hata, bağlantı kopması, GPS izni ve düşük doğruluk durumlarını
    eksiksiz tasarla.
-   Gerçek zamanlı performansı ölç ve test et.
-   Üretim ortamında güvenli varsayılanları kullan.
-   Kod, kurulum, test ve dağıtım belgelerini birlikte teslim et.

**Başarı ölçütü:** Oyuncunun Telegram içinde açtığında bağımsız bir
mobil uygulama kullanıyormuş gibi hissettiği; yöneticinin oyun
alanlarını, oyun modlarını, kuralları, odaları, oyuncuları ve sistem
davranışını tek bir profesyonel panelden yönetebildiği; konum gizliliği
ve gerçek zamanlı oyun tutarlılığı sunucu tarafında güvence altına
alınmış çalışan bir Zipe Game platformu.
