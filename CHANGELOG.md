# Changelog

## [Yayınlanmadı]

### Güvenlik
- **AI asistanı riskli işlemlerden önce onay istiyor**: asistan `exec_command`, `write_file`, `power`, `kill_process`, `playbook_run`, güvenlik duvarı kuralı ekleme ile servis/Docker/cron/ayar/Windows komutu gibi değiştiren işlemleri artık sohbet ekranında "Onayla / Reddet" kartı gösterip onay gelmeden çalıştırmıyor (2 dk içinde cevap gelmezse işlem iptal). Bir web sayfasından gelen talimatla (prompt injection) komut çalıştırılmasını da engeller. **Ayarlar > Yapay Zeka Asistan > "Riskli işlemlerden önce onay iste"** ile kapatılabilir; varsayılan açık. Asistan bu ayarı kendisi kapatmaya çalışırsa da onay istenir.
- Asistanın ayar aracı SMTP şifresi, Telegram bot token'ı, API anahtarı gibi gizli değerleri modele açık metin veriyordu; artık `***` olarak maskeleniyor, kullanıcı/şifre kayıtları hiç gösterilmiyor. Aynı araç `_password_hash`, `users`, `paired_devices` ve `ollama.require_confirmation` alanlarını onay verilse bile değiştiremiyor.
- Kurulum sihirbazı boş şifreyi sessizce `pcmanager` yapıyordu. Artık boş veya 6 karakterden kısa şifre reddediliyor (diğer kullanıcı şifreleriyle aynı kural).
- Zip arşivi oluştururken sembolik bağlantılar takip ediliyordu; seçilen dizindeki bir bağlantı arşive dizin dışındaki dosyaları koyabiliyordu. Bağlantılar artık atlanıyor, boş dizinler korunuyor.

### Düzeltmeler
- **Playbook paket adımı apt dışında çalışmıyordu**: `pacman -y install` / `zypper -y install` geçersiz komutlar. Her paket yöneticisi (apt, dnf, yum, pacman, zypper, Termux pkg) kendi sözdizimiyle çağrılıyor; bilinmeyen işlem artık sessizce "install" olmuyor, `-` ile başlayan veya kabuk karakteri içeren paket adları reddediliyor.
- Dosya yükleme tüm dosyayı belleğe okuyordu (büyük dosyada telefon/küçük cihazda bellek tükeniyordu). Artık 1 MB'lık parçalarla geçici dosyaya yazılıp tamamlanınca yerine taşınıyor; yarıda kalan yükleme var olan dosyayı bozmuyor.
- Dosya aramada 200 sonuç sınırı yalnızca dizin sonunda kontrol ediliyordu, sonuç sayısı sınırı aşabiliyordu. Artık tam sınırda duruyor.

## [2.2.1] — 2026-10-22

Gerçek cihazda (Termux + Tailscale) bulunan oturum/yetkilendirme hataları ve bunların komşu sorunları.

### Düzeltmeler
- **Oturum süresi dolunca arayüz giriş ekranına dönmüyordu, "Çıkış" butonu da çalışmıyordu**: `setSession(null)` her çağrıda `TypeError` fırlatıyordu (parametre varsayılanı `= {}` yalnızca `undefined` içindir, `null` için destructuring çöker). Sonuç: süresi dolmuş/iptal edilmiş token tarayıcıda kalıyor, her istek 401, her WebSocket 403 alıyor ve sonsuza dek yeniden deniyordu. Artık oturum temizlenip giriş ekranına, "Oturum süresi doldu" uyarısıyla dönülüyor; eşzamanlı onlarca 401 tek yönlendirmeye indirgeniyor. Çıkış, sunucu cevap vermese bile yerel oturumu temizliyor.
- **2FA'lı hesaplar arayüzden giriş yapamıyordu**: istemci her 401'i "oturum süresi doldu" sayıp `totp_required` / `totp_invalid` mesajlarını yutuyordu. Artık yalnızca oturum token'ı taşıyan isteklerdeki 401 oturum bitişi sayılıyor; giriş ve eşleştirme gibi oturumsuz uç noktalar kendi hata mesajını gösteriyor.
- **Arayüzden SSH bağlantısı kuramıyordu**: `wsUrl` her yola `?token=` ekliyordu; `/api/terminal?host=x` yolu `...?host=x?token=...` oluyor ve hedef bulunamıyordu.
- WebSocket reddedilince tarayıcı yalnızca "1006" görüp nedenini bilemiyordu. Sunucu artık bağlantıyı kabul edip **4401** (oturum geçersiz) veya **4403** (yetki yok) koduyla kapatıyor; istemci 4401'de giriş ekranına dönüyor, 4403'te yeniden denemeyi bırakıyor, eski sunuculardaki 1006 için oturumu bir kez sınıyor. Terminal, sistem, pentest, playbook ve Docker WebSocket'leri tek bir yetkilendirme yardımcısını kullanıyor.
- Dosya yükleme ve AI sohbeti Authorization başlığını elle kuruyor ve 401'i işlemiyordu; yükleme hataları sessizce yutuluyordu. AI asistanı "modeli bellekten at" isteğini hiç yetkilendirmeden gönderiyordu (hep 401). Hepsi ortak `authFetch` üzerinden gidiyor.
- Kurulum sihirbazı ve mobil eşleştirme sonrası eski kullanıcının rol kaydı kalabiliyordu.
- Termux kurucu, CI arayüzü henüz yayınlamadan çalıştırılırsa **aynı sürüm numaralı eski (hatalı) arayüzü** sessizce kuruyordu. Artık arayüzün derlendiği commit'i karşılaştırıyor; eşleşmezse bekliyor, 64-bit cihazlarda yerelde derliyor, olmazsa net bir uyarı veriyor.
- Service worker API isteklerine karışmıyor (401/403'ler olduğu gibi uygulamaya ulaşıyor); çevrimdışı yedek yanıtı boş dönmüyor.

### Güvenlik
- **Kurulum sihirbazı tamamlanmadan giriş kapalı**: önceden, yeni kurulmuş ve ağa açık bir cihazda herkesin bildiği varsayılan şifreyle (`pcmanager`) giriş yapılıp terminale erişilebiliyordu. Artık sihirbaz bitmeden `/api/auth/login` 403 (`setup_required`) dönüyor ve arayüz sihirbaza yönlendiriyor. Şifresini `PCMANAGER_PASSWORD`/`PCMANAGER_PASSWORD_HASH` ortam değişkeniyle veren kurulumlar etkilenmez.
- **Token'lar sunucu loglarından maskeleniyor**: WebSocket ve iframe istekleri tarayıcı başlık gönderemediği için token'ı URL'de taşıyor; uvicorn bu URL'leri olduğu gibi loga yazıyordu (log/ekran görüntüsü paylaşılınca oturum sızıyordu). Tüm log kayıtlarında `?token=...` artık `?token=***`.
- Giriş oran sınırı (IP, kullanıcı adı) çiftine göre ve ayrıca IP başına (kullanıcı adı püskürtmesine karşı) uygulanıyor; tek bir saldırgan başka bir kullanıcıyı kilitleyemiyor. Yerel bir ters vekilin (`tailscale serve` gibi) `X-Forwarded-For` başlığı yalnızca loopback'ten gelirse dikkate alınıyor. Eski kayıtlar bellekte birikmiyor.
- `.jwt_secret` dosyası `0600` izniyle ve atomik oluşturuluyor (eski kurulumlarda izni sıkılaştırılıyor); yazılamazsa uyarı veriliyor.
- Kullanıcı başına en fazla 20 web oturumu; fazlası en az kullanılandan başlayarak düşüyor.
- İzleyici rolü yönetici sayfalarına adres çubuğundan girince boş sayfa yerine ana sayfaya dönüyor; açık oturumun rolü sayfa yüklenirken sunucudan senkronlanıyor.

### Değişiklikler
- **Oturumlar artık kayan süreli**: 24 saat boşta kalınca biter (kullandıkça uzar), açıldığı andan en fazla 30 gün sonra mutlaka biter. Eskiden sabit 8 saatti ve telefonda açık duran panelden atılıyordu. `PCMANAGER_SESSION_HOURS` ve `PCMANAGER_SESSION_MAX_DAYS` ile ayarlanır. API token'ları sabit süreli kalır.

### Testler
- İstemci auth çekirdeği için ilk testler (`npm test`, ek bağımlılık yok, 15 test); eski kodda bu hataların dördünü de yakaladıkları doğrulandı. Backend testleri 155'ten 172'ye çıktı. CI artık istemci testlerini de çalıştırıyor.

## [2.2.0] — 2026-10-21

### Güvenlik
- **Kimlik doğrulamasız dosya okuma açığı kapatıldı**: SPA fallback route'u `%2F` ile kodlanmış `..` parçalarını süzmüyordu; `GET /..%2F..%2Fbackend%2F.jwt_secret` gibi bir istek oturumsuz olarak `config.json`, JWT imza anahtarı ve sunucu root çalışıyorsa sistemdeki herhangi bir dosyayı döndürüyordu. Ağa açık kurulumların `.jwt_secret` dosyasını yenilemesi önerilir.
- **Playbook uç noktaları korumasızdı**: Oturumsuz biri playbook oluşturup sunucuda komut çalıştırabiliyordu; artık tüm playbook HTTP uç noktaları ve websocket'i kimlik doğrulaması istiyor.
- `/api/proxy/page` artık oturum gerektiriyor (açık proxy / SSRF).
- `GET /api/settings` şifre hash'ini döndürmüyor; `PUT /api/settings` ile kullanıcı listesi ezilemiyor.
- Dosya yöneticisinde `rename` ve `upload` ile başka dizine yazma (`../`) engellendi.
- Docker ve systemd'ye giden container/image/birim adları doğrulanıyor; `-` ile başlayan değerler bayrak olarak geçemiyor.
- Girişte IP başına kaba kuvvet koruması.
- Tüm OpenAPI yollarını kimlik doğrulamasız çağırıp korumasız uç nokta arayan kapsama testi eklendi.

### Yeni
- **Kullanıcılar & Güvenlik**: Çoklu kullanıcı, yönetici/izleyici (salt-okunur) rolleri, sunucu tarafı oturumlar (çıkış, diğer oturumları kapatma, rol değişikliğinin anında uygulanması), TOTP ile iki adımlı doğrulama, uzun ömürlü API token'ları.
- **Metrik Geçmişi**: 10 saniyede bir örneklenen, 7 gün saklanan CPU/RAM/swap/disk/yük/ağ/disk G-Ç/sıcaklık geçmişi; senkron crosshair'li grafikler ve tablo görünümü; Prometheus çıktısı (`/api/metrics/prometheus`).
- **Alarm Kuralları**: Süre ("X sn boyunca"), tekrar aralığı ve "Düzeldi" bildirimiyle çalışan kural motoru; servis, süreç ve HTTP erişilebilirlik kuralları. Eski kontrolcü eşik aşıldıkça her 30 sn'de bildirim gönderiyordu.
- **Yedekler**: Zamanlanmış `.tar.gz` görevleri, saklama sayısı, hariç tutma, arşiv içeriği, indirme ve güvenli geri yükleme.
- **Docker**: Canlı log akışı, konteyner içi terminal (exec), imaj indirme/silme, prune, compose yeniden başlatma ve güncelleme.
- **Sunucular**: Diğer PC Manager kurulumlarını tek panelden izleme; kayıtlı hedeflere terminalden SSH.
- **Terminal oturum kayıtları**: Terminal ve konteyner oturumlarının çıktısı kaydedilir ve oynatılabilir.
- **Dosyalar**: CodeMirror tabanlı kod editörü (Ctrl+S, çakışma koruması), çoklu seçim ile kopyala/taşı/arşivle/sil, arşivleri yerinde açma.
- **Wake-on-LAN** ve **systemd zamanlayıcıları**.
- **Genel Bakış özelleştirme**: Bölümleri sıralama ve gizleme.
- **Termux (Android) kurulumu**: `install-termux.sh` ile telefonda, root gerektirmeden çalıştırma. Root varsa güç yönetimi (kapat/yeniden başlat) de etkinleşir; `su` ile otomatik denenir, yoksa anlaşılır bir "kullanılamıyor" hatası döner. Port `PCMANAGER_HOST`/`PCMANAGER_PORT` ile ayarlanabilir. Termux:Boot ile telefon açılışında otomatik başlatma.
- Yeni metinlerin İngilizce çevirileri.

### Düzeltmeler (Termux / Android — gerçek cihaz testlerinde bulundu)
- **Kurulum `psutil` adımında çöküyordu**: psutil'in PyPI kaynak paketi Android'i bilerek reddediyor ("platform android is not supported"). Artık Termux'un hazır `python-psutil` paketi kullanılıyor.
- **Kurulum `cryptography` adımında çöküyordu**: PyPI'de bu projenin hiçbir native bağımlılığı için Android tekerleği yok; pip `cryptography` için Rust (maturin + ~300 crate) indirip derlemeye çalışıyor ve bağlantı koptuğunda yarıda kalıyordu. Aynı sorun `pydantic-core` (FastAPI) ve `primp` (web araması) için de çıkacaktı. Çözüm:
  - cryptography, bcrypt, lxml de Termux'un hazır paketlerinden geliyor; pip yalnızca saf Python tekerlekleri kuruyor (`--only-binary=:all:`), telefonda hiçbir şey derlenmiyor.
  - Termux'ta Pydantic v1 (saf Python) + FastAPI 0.125.0 kullanılıyor; kod iki Pydantic sürümüyle de test ediliyor.
  - Web araması (`ddgs`) ve mDNS (`zeroconf`) Termux kurulumundan çıkarıldı; uygulama bunlar olmadan sorunsuz açılıyor.
- **Root'suz Android'de ana sayfa, ağ, sistem bilgisi, diskler ve Prometheus 500 veriyordu; metrik örnekleyici hiç veri toplamıyordu**: Android 8+ `/proc/stat`'ı, Android 10+ `/proc/net/*`'ı uygulamalara kapatıyor. Yeni `android_compat` katmanı yalnızca Android'de devreye giriyor; önce gerçek psutil'i deniyor (root'lu cihazda gerçek veri gelir), izin hatasında CLOCK_BOOTTIME, `/sys/class/thermal`, `/sys/class/net`, cpufreq gibi okunabilir kaynaklara düşüyor.
- **32-bit ARM telefonlarda arayüz derlenemezdi** (tailwind/lightningcss'in Android-armv7 sürümü yok): arayüz artık CI tarafından derlenip `frontend-dist` dalına yayınlanıyor, kurulum hazır hâlini indiriyor; 64-bit cihazlarda da kurulum dakikalarca kısalıyor.
- Terminal ve AI asistanı `$SHELL` yoksa `/bin/bash`'e düşüyordu (Android'de yok); artık PATH'teki bash/sh bulunuyor. Debug kontrol noktaları `/tmp` yerine sistemin geçici dizinine yazılıyor. systemd olmayan sistemlerde zamanlayıcı listesi 500 yerine boş dönüyor.
- Kurulum, kısmi güncellemenin yol açtığı kütüphane uyumsuzluklarını (ör. "CANNOT LINK EXECUTABLE curl") önlemek için önce `full-upgrade` yapıyor; önceki yarım kurulumları temizliyor; bitmeden önce uygulamanın gerçekten yüklenebildiğini doğruluyor.

### İyileştirmeler
- Sayfalar lazy-load ediliyor; ana JS bundle 785 kB'tan 326 kB'a indi (gzip: 216 kB → 99 kB).
- FastAPI `on_event` yerine `lifespan`; arka plan işleri artık yalnızca sunucu başlarken çalışıyor, mDNS kaydı açılışı bloke etmiyor.
- PTY süreçleri `os.fork` yerine `Popen` + `setsid -c` ile başlatılıyor (çok thread'li süreçte fork güvenli değil).
- `xterm.css` hiç yüklenmiyordu; eklendi.
- Bilinmeyen `/api/*` yolları HTML yerine JSON 404 döndürüyor.
- GitHub Actions CI: Python 3.11/3.12/3.13 backend testleri, frontend build, Termux uyumluluğu (Termux paket setiyle testler + her pip paketinin Android arm64/armv7'ye derlemesiz kurulabildiğinin kontrolü + Android kısıtlama simülasyonu) ve hazır arayüzün yayınlanması.
- Backend test sayısı 48'den 155'e çıktı.

## [2.1.0] — 2026-08-28

- **Yeni Afet İzleme Türleri**: Deprem İzleme'nin yanına aynı derinlikte üç yeni sayfa eklendi — **Orman Yangını** (NASA FIRMS uydu verisi), **Sel/Taşkın** (Open-Meteo Flood API, nehir debisi tabanlı deneysel risk hesaplaması) ve **Aşırı Hava** (MGM meteoroloji uyarıları). Her biri kendi harita + istatistik + liste görünümüne, masaüstü/mobil ayrı düzenine ve arka planda periyodik kontrol edip Telegram'a uyarı gönderen izleyicisine sahip.
- **MGM Entegrasyonu Gerçek Uç Noktaya Göre Yazıldı**: MGM'nin resmi bir açık API'si olmadığı için, meteouyari haritasının kullandığı gayri-resmi servis (`servis.mgm.gov.tr`) canlı olarak analiz edildi — doğru `Origin`/`Referer` başlıkları ve gerçek JSON şeması (uyarı başına `towns`/`weather`/`text` alanlarının `{sarı, turuncu, kırmızı}` alt-yapısı) koda işlendi. MGM'nin sayısal ilçe kimlikleri (`towns`), plaka koduna dayalı bir formülle (`9 + plaka kodu + sıra no`) doğrudan il ismine çevriliyor. MGM'ye erişilemezse veya şeması beklenmedik şekilde değişirse sistem otomatik olarak Open-Meteo tahmin verisinden türetilen kendi eşik tabanlı uyarısına düşüyor, hiçbir zaman hata vermiyor.
- **Yeni Ayarlar**: Ayarlar sayfasına NASA FIRMS API anahtarı girişi, yangın mesafe eşiği, sel debi persentili ve hava durumu uyarısı için il filtresi eklendi.
- **VERSION Dosyası Düzeltmesi**: `VERSION` dosyası bir önceki sürümde (Mobil UX 2.0.0 dönüşümü) güncellenmemiş kalmıştı; `package.json` ve `CHANGELOG.md` ile senkronize edildi.

## [2.0.0] — 2026-08-02

- 📱 **Tam Mobil Deneyim (Mobile UX & UI Transformation)**: Mobil port baştan aşağı yenilendi. Glassmorphism cam katmanlar, dinamik mikro-animasyonlar ve safe-area inset (çentik / alt çubuk) desteği eklendi.
- 🪄 **Yüzen Cam Alt Tab Bar & Yaylı Dokunma Efekti**: Telefonda (`<768px`) alt tarafta yüzen, `backdrop-filter` cam görünümlü navigation bar eklendi. Dokunulan tüm kart ve butonlarda yaylı (`scale: 0.96`) dokunma geri bildirimi aktifleşti.
- 📜 **Slide-up Bottom Sheet (Çekmece Menü)**: "Daha Fazla" ve mobil detay sayfaları için iOS/Android native tarzı alttan yukarı kayan yumuşak animasyonlu Bottom Sheet çekmecesi eklendi.
- 💻 **Terminal Mobil Hızlı Tuşlar Barı**: Mobil klavyenin üstünde dokunmatik olarak tek tıkla `Ctrl+C`, `Tab`, `▲ Üst`, `▼ Alt`, `ls -la`, `clear` ve `htop` gönderebilen kaydırılabilir hızlı tuş çubuğu eklendi.
- 📁 **Dosya Yöneticisi Mobil Eylem Sayfası**: Mobil cihazlarda dosyalara dokunulduğunda doğrudan İndir, Yeniden Adlandır ve Sil seçeneklerini sunan mobil eylem paneli entegre edildi.
- 🌐 **WebSocket & WebView Çökme Koruması**: Android WebView üzerinde `crypto.randomUUID` uyumsuzluğu için safe fallback eklendi; `capacitor.config.ts` cleartext http scheme yapılandırılarak Android WebSocket Mixed Content hataları tamamen çözüldü.

## [1.9.0] — 2026-08-01

- **Telefon İçin Yeniden Tasarlanan Arayüz**: Uygulama artık masaüstüyle aynı görünmüyor. `Layout.jsx`'e telefon genişliklerinde (≤767px) beliren, native app'lerdeki gibi alt sabit bir tab bar eklendi (Ana Sayfa, Terminal, Dosyalar, Ayarlar, Daha Fazla — mevcut menü "Daha Fazla" altında kalıyor).
- **Dokunmatik Bug Düzeltmesi**: Dosyalar sayfasındaki yeniden adlandır/sil butonları sadece mouse hover'da görünüyordu, dokunmatik ekranda tamamen erişilemezdi — artık her zaman görünür.
- **Process'ler Sayfası Telefon Görünümü**: 7 kolonlu tablo yerine telefonda dikey kart listesine dönüşüyor (yatay kaydırma gerekmiyor).
- **Ayarlar Sayfası Responsive**: `SettingRow` bileşeni dar ekranda etiketi üstte, girdi alanını altta tam genişlikte gösterecek şekilde düzenlendi; sabit genişlikli input'lara taşma koruması eklendi.
- Paylaşılan bir `useIsMobile()` hook'u eklendi (`frontend/src/hooks/`), gelecekteki mobil-özel sayfa uyarlamaları için.

## [1.8.1] — 2026-08-01

- **Android'de Cleartext HTTP Düzeltmesi**: Gerçek cihazda eşleştirme denendiğinde "Cleartext HTTP traffic ... not permitted" hatası alınıyordu — Android 9+ varsayılan olarak şifrelenmemiş HTTP trafiğini engelliyor. PC Manager backend'i bilerek TLS'siz çalıştığı için (Tailscale zaten kendi şifrelemesini sağlıyor), `AndroidManifest.xml`'e bir network security config eklenerek cleartext trafiğe izin verildi.

## [1.8.0] — 2026-08-01

- **Android Uygulaması (Capacitor)**: `frontend/` kod tabanı Capacitor ile native bir Android kabuğuna sarıldı (`frontend/android/`). Uygulama, Ayarlar → Mobil Cihazlar'daki QR kodu tarayarak (veya IP/port/kod elle girerek) eşleşiyor ve Tailscale üzerinden eve uzaktan bağlanıyor.
- **Paylaşılan Ağ Katmanı Sunucu-Farkında Oldu**: `api.js`'e `getServerBase`/`setServerBase`/`wsUrl` eklendi; Dashboard, Terminal, Temperature, PenTest ve Playbooks sayfalarındaki birbirinden bağımsız WebSocket URL kurma kodları tek bir merkezi helper'a taşındı (Playbooks'taki eksik `wss:`/token desteği de bu sırada düzeldi).
- **Auth'suz İstek Düzeltmeleri**: `I18nContext`, `Files` ve `OllamaChat`'taki `api.js`'i atlayan çıplak `fetch()` çağrıları düzeltildi — dil ayarı isteklerine artık Authorization header'ı da ekleniyor.

## [1.7.0] — 2026-08-01

- **Mobil Cihaz Eşleştirme Arayüzü**: Ayarlar sayfasına "Mobil Cihazlar" sekmesi eklendi — artık QR kod üretme, eşleştirilmiş cihazları listeleme ve tek tıkla yetki kaldırma admin panelinden yapılabiliyor (önceden sadece API üzerinden mümkündü).
- **Mobil Token Süresi Düzeltildi**: Eşleştirilen mobil cihazların token'ı artık gerçekten uzun ömürlü (10 yıl) — önceden dokümantasyon böyle iddia etse de kodda admin oturumuyla aynı 8 saatlik süreyi kullanıyordu. Cihaz yetkisi kaldırıldığında token yine anında geçersiz oluyor.
- **Eşleştirme Kodu Üretimi Güvenlik Sıkılaştırması**: `GET /api/pairing/qr` artık admin oturumu gerektiriyor; böylece ağdaki (yarın Tailscale tailnet'indeki) kimse admin bilerek bir cihaz eşleştirmeye başlamadan aktif bir eşleştirme kodu göremiyor.
- **Tailscale IP Tespiti İyileştirildi**: Eşleştirme ekranındaki Tailscale IP'si artık `tailscale0` arayüzünden isim bazlı okunuyor (önceki `100.x` ile başlayan ilk IP sezgisi yerine); `install.sh` artık kurulum sırasında Tailscale kuruluysa IP'sini gerçekten tespit edip systemd servisine `TAILSCALE_IP` olarak ekliyor.

## [1.6.0] — 2026-08-01

- **Mobil Deprem İzleme Arayüzü**: Deprem Monitoring sayfasına özel, sekmeli (tabbed) mobil layout eklendi; sayfa genel olarak mobil uyumlu hale getirildi.
- **AI Arama Düzeltmeleri**: Ollama agent tool'larında varsayılan model ve arama motoru sayfa parametresi tip uyuşmazlığı giderildi.
- **Bağımlılık Düzeltmesi**: Eksik `beautifulsoup4` bağımlılığı `requirements.txt`'e eklendi.
- **OSINT Kaldırıldı**: Artan bakım yükü nedeniyle OSINT araçları (Holehe, H8Mail, Maigret, WhatsMyName, Amass, Subfinder, DNSTwist, PhoneInfoga, ExifTool, Sherlock, theHarvester) ve kullanılmayan `/api/pentest/osint-scan` uç noktası kaldırıldı. Pentest sayfası artık ağ/web/parola/izleme araçlarına odaklanıyor.
- **Ölü Kod Temizliği**: v1.4.1'de araç listesinden çıkarılmış ama unutulmuş `socialscan`/`whatbreach` preset ve parser artıkları silindi.

## [1.5.0] — 2026-07-15

- **Sismik Harita API Entegrasyonu**: Deprem izleme sistemi, Evrim Ağacı'nın geliştirdiği Sismik Harita API'sine (`sismikharita.com`) entegre edildi. AFAD ve Kandilli verileri birincil sismik veri sağlayıcısı olarak Sismik Harita üzerinden toplanacak, eski sistemler yedek olarak korunacak şekilde backend güncellendi.
- **Yenilenen Deprem İzleme Arayüzü**: Deprem sayfası tamamen yeniden tasarlanarak üst istatistik barı, dinamik filtreleme paneli (kaynak seçici, minimum büyüklük slider'ı, tsunami uyarısı filtreleme), karanlık harita katmanı ve zenginleştirilmiş deprem bilgi kartları (hisseden sayısı, pager alert, tsunami bildirimleri, kaynak karşılaştırma tablosu) eklendi.
- **Özel Teşekkür**: Bu harika deprem veri platformunu ve API hizmetini biz geliştiricilerle paylaşan **Evrim Ağacı** ekibine ve **Çağrı Mert Bakırcı**'ya yürekten teşekkür ederiz! Bilimi ve teknolojiyi herkes için erişilebilir kılma çabalarınız çok kıymetli.

## [1.4.2] — 2026-07-02

- **Mobil Cihaz Eşleştirme Sistemi (Pairing)**: Companion mobil uygulamanın PC Manager backend'i ile kolay el sıkışması için `/api/pairing` API uçları eklendi.
- **mDNS (ZeroConf) Otomatik Keşif**: Mobil uygulamanın yerel ağda PC Manager servisini otomatik bulabilmesi için backend tarafında ZeroConf mDNS yayını başlatıldı.
- **Mobil Yetki & Revoke Yönetimi**: Eşleşen cihazlara 10 yıllık özel JWT token'ları üretilip `config.json` üzerinde kayıt altında tutulması ve istenildiğinde admin paneli üzerinden anında yetkisinin geri alınabilmesi (revoke) sağlandı.

## [1.4.1] — 2026-07-02

- **Pentest Araçları Temizliği**: PC Manager üzerinde kararlı çalışmayan veya işlevini yitirmiş araçlar (Metasploit, IG Check, SocialScan, WhatBreach) kaldırıldı.
- **Otomatik Kurulum Scripti Geliştirmesi**: `install.sh` içerisine kullanıcıların istedikleri pentest ve OSINT araçlarını seçerek (hepsi, seçmeli veya hiçbiri) kurabilmesini sağlayan etkileşimli bir menü eklendi.

## [1.4.0] — 2026-07-02

- **Premium Tasarım Sistemi (Arayüz Yenilemesi)**: Arayüz tamamen modernize edildi; cam efekti (glassmorphism), dinamik animasyonlar ve yeni HSL renk paleti (`--accent` vb.) entegre edildi.
- **Canlı Gösterge ve Grafik Bileşenleri**: `CircleGauge` (dairesel SVG göstergeleri) ve `Sparkline` (HTML5 Canvas tabanlı canlı CPU/RAM grafik çizgileri) bileşenleri ile canlı sistem izleme ekranı geliştirildi.
- **Sayfa Arayüz Güncellemeleri**: Dashboard, Updates, Settings, Chat ve diğer tüm sayfalar yeni bileşenleri kullanacak şekilde görsel olarak optimize edildi.

## [1.3.0] — 2026-06-19

- **Çoklu Dağıtım Desteği**: install.sh artık Arch/Debian/Fedora/openSUSE ve türevlerini otomatik algılar, pacman/apt/dnf/zypper ile kurulum yapar.
- **i18n / Çoklu Dil Desteği**: Türkçe + İngilizce tam çeviri. Tüm frontend sayfaları `t()` fonksiyonu ile dönüştürüldü. Ayarlar > Genel'den dil seçimi.
- **Podman + Docker Compose Desteği**: Podman otomatik algılama, docker-compose projelerini listeleme/başlatma/durdurma/log görüntüleme. Konteyner CPU/RAM istatistikleri.
- **nftables/iptables Firewall**: UFW'ye ek olarak native Linux firewall yönetimi. Tablo/chain listeleme, kural ekleme/silme, flush.
- **Playbook Motoru**: Ansible benzeri otomasyon sistemi. JSON tabanlı playbook'lar (komut/service/paket/dosya/bekleme/webhook adımları). CRUD + canlı WebSocket çalıştırma. AI asistan üzerinden de yönetilebilir.
- **AI Agent Araçları**: firewal native, playbook, docker compose için yeni tool'lar eklendi.
- **install.sh İyileştirmeleri**: `hostname -I` yerine `ip -4 addr` ile taşınabilir IP tespiti. Python/nodejs eksiklerinde otomatik kurulum.

## [1.2.0] — 2026-05-27

- **9 Yeni AI Agent Aracı**: Docker yönetimi, Güvenlik Duvarı (UFW), Hız Testi, Windows/WSL, Güç yönetimi, Güncellemeler, Cron, Ayarlar, Bildirimler — AI asistan artık 25+ aracı kullanabilir.
- **Windows/WSL**: tools.py'ye windows tool'u eklendi (servisler, processler, diskler, komut çalıştırma).
- **Firewall Tool**: UFW durumu sorgulama, aç/kapa, kural ekleme/silme.
- **Hız Testi Tool**: Speedtest başlatma ve sonuç sorgulama.
- **Güç Tool**: Shutdown/reboot.
- **Güncelleme Tool**: apt/pacman güncelleme kontrolü ve yükseltme.
- **Cron Tool**: Cron job listeleme, ekleme, silme.
- **Ayarlar Tool**: PC Manager config okuma ve güncelleme.

## [1.1.0] — 2026-05-27

- **Sıcaklık İzleme**: GPU (nvidia-smi), CPU sensör sıcaklıkları, sistem yükü. Yeni dashboard olarak `Temperature.jsx`.
- **Yenilenen Dashboard**: Canlı CPU/RAM geçmişi grafiği, sıcaklık kartları, sistem yükü göstergeleri.
- **Speedtest**: Internet hız testi (speedtest-cli), canlı ilerleme, geçmiş kaydı. 3 faz: hazırlık/indirme/yükleme.
- **Güvenlik Duvarı Yönetimi**: UFW durum/kural görüntüleme, aç/kapa/yeniden yükle/sıfırla, kural ekleme/silme.
- **Router Düzeltmesi**: 26 endpoint'ten 10'una eksik auth eklendi (speedtest, firewall, temperature dahil).
- **Speedtest Tool**: AI agent için speedtest tool'u eklendi.

## [1.0.7] — 2026-05-26

- **Windows/WSL Entegrasyonu**: Servisler, processler, diskler, ağ, sistem bilgisi, event log ve komut çalıştırma. Settings'ten aç/kapa.
- **PWA Desteği**: manifest.json, service worker (cache-first), SVG ikonlar (192/512). Mobilde "Ana Ekrana Ekle" çalışır.
- **Tema Sistemi**: Dark/light mode, ThemeContext ile localStorage'da kalıcı, tüm sayfalarda CSS variables.
- **UI Tamamen Yenilendi**: Glassmorphism kartlar, gradient vurgular, fade-in/scale animasyonlar, modern scrollbar, özel input/button stilleri.
- **Arama Motoru Yeniden Yazıldı**: Zengin sonuç kartları (favicon, domain, snippet), DuckDuckGo favicon CDN, pagination, autocomplete.
- **İç Sayfa Tarayıcı (Proxy)**: `/api/proxy/page` endpoint'i — auth gerektirmez, `<base>` tag rewrite ile same-origin iframe, XML/JSON/JS dahil tüm içerik türleri desteklenir.
- **Reader Mode**: Backend BeautifulSoup ile metin çıkarma, frontend'de sade okuma görünümü.
- **Statik Dosya Düzeltmesi**: main.py catch-all route'da dosya varlık kontrolü — 404 yerine SPA fallback.
- **Güvenlik**: `/api/proxy/page` artık public (iframe auth header göndermediği için).

## [1.0.6] — 2026-05-16

- **AFAD fallback düzeltmesi**: AFAD API'nin hem `{ "data": [...] }` hem de direkt `[...]` cevap formatları desteklenir.
- **Deprem regression testleri**: AFAD liste formatı ve Kandilli boşken AFAD fallback davranışı test kapsamına alındı.

## [1.0.5] — 2026-05-15

- **Bildirim Motoru**: CPU/RAM/Disk eşik değerleri arka planda her 30sn kontrol edilir, aşılınca Telegram/E-posta/Webhook ile bildirim gönderilir.
- **E-posta Bildirimi**: SMTP desteği (TLS, Gmail/Outlook uyumlu). Ayarlar > E-posta.
- **Webhook Bildirimi**: Discord/Slack/Teams için generic HTTP POST. Ayarlar > Webhook.
- **Telegram Bildirimi**: Bildirim kanalı olarak kullanılabilir (varsayılan: açık). Ayarlar > Bildirimler.
- **Alarm Geçmişi**: Tüm bildirimler kaydedilir, Settings > Bildirimler > Alarm Geçmişi'nden görüntülenir ve temizlenir.
- **Deprem Telegram**: Artık tüm depremler (M2+, 300km içi) batch halinde gönderilir, duplicate korumalı.
- **WebSocket Reconnection**: Dashboard/Terminal/PenTest WS bağlantıları kopunca otomatik yeniden bağlanır.
- **JWT Secret Kalıcılığı**: Secret `.jwt_secret` dosyasına yazılır, restart'ta token'lar geçersiz olmaz.
- **Login Refresh Döngüsü Düzeltildi**: 3 farklı 401 kaynağı temizlendi, api.js 401 handler'ı login sayfasında refresh yapmaz.
- **WebSocket Auth Blokajı Düzeltildi**: Router-level auth WebSocket'leri blokluyordu, HTTP endpoint'lere tek tek auth eklendi.

## [1.0.4] — 2026-05-15

- **Auth güçlendirme**: SHA-256 → bcrypt şifre hashing. Eski hash'ler login'de otomatik bcrypt'e yükseltilir.
- **Auth açıkları kapatıldı**: settings, telegram, system, terminal, pentest, ollama, debug, search_engine, debug_agent endpoint'lerine auth eklendi.
- **Genel auth**: 10 endpoint artık token gerektiriyor.

## [1.0.3] — 2026-05-14

- **Kritik bug duzeltmeleri**: chat.py _clean_output UnboundLocalError, shutdown/reboot calismama, deprem DIKKAT seviyesi hep true donme, ollama off-by-one loop, settings shallow copy corruption, cron substring matching
- **Async performans**: execute_tool artik event loop'u bloklamiyor (run_in_executor)
- **Frontend**: Debug link full page reload yerine SPA nav, map marker key fix, parseInt NaN fix, DepremAlert interval leak fix, bold markdown her yerde calisiyor
- **Zaman asimlari**: web_search 8sn, web_fetch 8sn

## [1.0.2] — 2026-05-14

- **Duzenlenen Acil Durum Banner**: PC modunda sidebar padding sorunu cozuldu.
- **Ollama Agent kararlilik**: Tool hatalari icin ikinci try/except kalkani, internet yokken kirilma yerine hata mesaji gosterir.
- **web_search/web_fetch zaman asimi**: Timeout 15sn → 8sn dusuruldu.
- **Sistem Prompt guncellendi**: Tool hatalarinda kullaniciyi bilgilendirme talimati eklendi.

## [1.0.1] — 2026-05-14

- **Telegram Bildirimleri**: KRITIK/YUKSEK depremlerde telefona aninda uyari. Ayarlar → Telegram'dan bot token ve chat ID girilir.
- **Deprem Haritasi**: Leaflet ile interaktif harita, buyukluk/risk bazli markerlar, popup detay.
- **Acil Durum Modu**: Depremde asistan hayatta kalma moduna gecer, kirmizi overlay + banner.
- **web_fetch tool**: Agent'in sayfa icerigini okumasi icin yeni tool.
- **Duzenlenen Mobil Sidebar**: Leaflet harita uzerinde menu acilinca overlay dogru calisiyor.
- **Settings API**: Eksik config anahtarlari otomatik tamamlaniyor.

## [1.0.0] — 2026-05-14

İlk sürüm. PC Manager — Sistem yönetimi ve OSINT platformu.

### Eklenenler

- **Pc_Search_Engine**: Web (DuckDuckGo), yerel dosya ve sistem arama — tamamen özgün arama motoru
- **Sistem Yönetimi**: CPU, RAM, disk, uptime takibi
- **Dosya Yönetimi**: Web üzerinden dosya gezintisi, yükleme, indirme
- **Güç Yönetimi**: Shutdown, reboot, sleep
- **Terminal**: Web tabanlı tam terminal (xterm.js)
- **Süreç Yönetimi**: Listeleme, sonlandırma (SIGTERM/SIGKILL)
- **Ağ İzleme**: Bağlantılar, port kullanımı, bant genişliği
- **Disk Takibi**: Partition kullanımı, mount noktaları
- **Güncellemeler**: pacman güncelleme yönetimi
- **Log Görüntüleyici**: journalctl ile sistem logları
- **Servis Yönetimi**: systemd start/stop/restart/enable/disable
- **Docker**: Container ve image yönetimi
- **Cron**: Cron job görüntüleme ve düzenleme
- **Ollama Sohbet**: Yerel AI asistanı (tool calling destekli)
- **Deprem İzleme**: Kandilli + AFAD verisi ile canlı deprem takibi, sesli uyarı, risk analizi
- **OSINT**: 11 araç ile email/kullanıcı adı/domain/telefon sorgulama (unified scanner)
- **Pentest**: 20+ güvenlik aracı (Nmap, SQLMap, Hydra, John, Gobuster, vb.)
- **Kimlik Doğrulama**: JWT tabanlı giriş sistemi
- **Kurulum Sihirbazı**: İlk açılışta site adı, yönetici adı ve şifre belirleme ekranı
- **Özelleştirilebilir Şifre**: `PCMANAGER_PASSWORD` ortam değişkeni ile kurulum öncesi şifre belirleme
- **Tailscale Desteği**: install.sh otomatik Tailscale IP tespiti ve servise ekleme
- **API**: `GET /api/setup` ve `POST /api/setup` ile kurulum yönetimi
- **Sürüm**: `GET /api/version` endpoint'i, VERSION dosyası

### Düzeltmeler

- AFAD API URL'si güncellendi (eski domain 302 redirect veriyordu)
- Deprem tool'u HTTP self-reference yerine direkt fonksiyon çağrısı yapıyor
- Zaman dilimi (timezone) sorunu giderildi (Kandilli UTC+3, AFAD UTC)
- Ollama system prompt'a deprem tool'u eklendi
- Frontend hataları sessizce yutmak yerine gösteriyor
- Kişisel kullanıcı adı (`doruk`) koddan kaldırıldı, yerine generic `kullanici` kullanıldı
- README'ye hata uyarısı banner'ı eklendi
- Deprem uyarı yoklama aralığı 15sn → 30sn düşürüldü

### Teknik

- Backend: Python 3 + FastAPI + Uvicorn
- Frontend: React 19 + Vite + Tailwind CSS
- Auth: JWT (python-jose), SHA-256 password hash
- Deployment: systemd servisi, curl ile tek komut kurulum
- Auth: Şifre `config.json`, ortam değişkeni veya varsayılan olarak okunur

---

Sürüm notları: [GitHub Releases](https://github.com/Dorukefty112/pc-manager/releases)
