# SubWink 1.2.0b3
 
**Beta 3 performans yaması** — Aynı görüntünün sonucu en fazla 10 tarama boyunca yeniden kullanılır. Hareketli modunda tamamen siyah kareler OCR işlemine gönderilmez. Önceki sürümün dil ve hız ayarları korunur.

*Translation in a blink.*

Windows 10/11 • Python 3.10–3.12 • Türkçe / English

Run **SubWink.exe** after extracting the Windows ZIP. This launcher sets up a Python environment on first use. **Start.bat** also starts the source edition and shows diagnostic output. Keep **Start.bat** next to the **app** folder. The interface starts in English. Switch to Turkish in **Settings → Appearance → Panel language → Türkçe**. The change takes effect immediately without changing the subtitle languages. Select the subtitle region manually and press **Start**. Edit global hotkeys in **Settings → Shortcuts**.

## Beta 3 · Test notları

- Eski kopyaları kapat. Alan seçildiğinde pencere beklemede kalır. Başlat veya başlatma kısayolu ilk model yüklemesini ve taramayı tetikler. İlk sonuç bu nedenle gecikebilir. Durdur bekleyen satırları siler. Başlamış model işlemleri arka planda bitebilir, sonuçları ekrana gelmez.
- İngilizce → Türkçe, Hareketli ve 80 ms ile başla. Soldan sağa uzanan bir veya iki altyazı satırını seç. Büyük alanlarda program en olası metin grubunu seçer. Birden fazla bağımsız metni birlikte okumak için Genel modunu seç.
- Aynı satırdaki kısa süreli değişiklikler ve yarım cümleler için ek kare gerekebilir. Kısa ve belirgin satırlar doğrudan çevrilebilir. İngilizce kalıntı saptanırsa yeniden çeviri denenir. Tüm denemeler başarısız olursa o satır boş kalabilir.
- Eski ve yeni sürümü aynı videoyla ayrı ayrı dene. Özellikle çift sonuçları, değişen sayıları, renkli kelimeleri ve uzun altyazıların son satırını kontrol et. Windows ekran kaydında çeviri penceresi gizlenebilir.

## Beta 2 · Altyazıyı pencereye sığdırma / Auto-fit

Yazı boyutu artık tercih edilen üst sınırdır. Metin uzadığında otomatik küçülür, kısaldığında eski boyutuna döner. 10 pikselde bile sığmayan metin üç noktayla biter. Pencereyi genişletince kalan metin yeniden görünür. Bu ayar taranan görüntünün boyutunu değiştirmez.

Long captions shrink to fit. If an ellipsis appears at the minimum size, enlarge the overlay to reveal the rest.

## 1.2 beta · Motion / Hareketli

**Türkçe** — Ayarlar → Görüntü ve hız bölümünde **Hareketli** seç. Yeni profilde bu mod varsayılandır. Önceki ayarlar korunur. Altyazıyı ve çevresinde küçük bir boşluğu seç. Mini harita, puan ve konuşmacı simgelerini mümkünse seçim dışında bırak. Başlangıç için Canlı (80 ms) ve Otomatik çeviriyi dene. Kaynak dili biliyorsan elle seç.

- Koyu konturlu açık renkli veya açık konturlu koyu yazılar için geliştirildi. Önce satırları ayırır. Güven düşükse daha güçlü bir filtreyi, ardından genel algılayıcıyı dener. Windows OCR desteği isteğe bağlıdır.
- Küçük değişiklikler yeni bir okuma başlatabilir. Aynı konumda aynı piksellere sahip satırların okumaları en fazla 10 tarama boyunca tekrar kullanılır. Görüntüler diske yazılmaz.
- Paneldeki ms değeri, kabul edilen son karenin yakalanmasından çevirinin arayüze ulaşmasına kadar geçen süredir. Önceki onay kareleri, ekran yenilemesi ve ilk model kurulumu dahil değildir. Fareyi durum yazısının üzerine getirerek son OCR ve çeviri bilgisini görebilirsin.
- Dekoratif, ince, silik veya büyük puntolu yazılarda satır eksikse Hassas veya Genel moduna dön. Hızlı parlama ve kararma sırasında hatalı sonuçlar mümkündür. İşlemci yükü yüksekse 150 ms seç. Tarama aralığı bir gecikme garantisi değildir.
- Mikrofonu veya oyun sesini kullanmaz. Yalnızca ekrandaki metinleri çevirir.

**English** — In Settings → Detection and speed, select **Motion** for outlined captions against moving scenery. Existing profiles retain their mode. Keep the selected area tight with a little padding. Hover over the status for engine details. The timing starts on the accepted frame and ends when the translation arrives at the panel. Try Fine or General if text is incomplete.

## Başlangıç

1. Eski sürümü kapat. Sistem tepsisinde çalışıyorsa **Çıkış** seç. ZIP’i boş bir klasöre çıkar. **Start.bat** ile **app** klasörü yan yana olmalı. İlk çalıştırmada Python ortamı app klasöründe hazırlanır.
2. Windows paketinde **SubWink.exe** dosyasını çalıştır. Kaynak paketinde **Start.bat** kullan. İlk kurulumda Python 3.12, bileşenler ve dil modeli için internet gerekebilir. Python kurulum yöneticisi veya winget yoksa Python 3.12 x64 kur. İsteğe bağlı Windows OCR bileşenleri yüklenemezse RapidOCR çalışır.
3. Türkçe arayüz için **Settings → Appearance → Panel language → Türkçe** seç. Kaynak ve hedef dili seç. **Altyazı alanını seç** düğmesine bas ve birincil ekranda yazıyı çevreleyen tek bir dikdörtgen çiz. Esc ile vazgeçebilirsin. Aynı düğmeyle alanı yeniden seçebilirsin.
4. **Başlat** ile panel görev çubuğuna küçülür. Paneli geri açmak için görev çubuğundaki simgeye tıkla. Taramayı **Durdur** düğmesiyle durdurabilirsin. X uygulamayı kapatır.
5. **Çeviri Penceresi** işaretliyken sonuç görünür. Yazıyı sürükleyerek taşı. Mor yüze basıp çerçeveyi bir kenarından çekerek boyutlandır. **Kilitle** fare tıklamalarını alttaki pencereye geçirir.

## Ayarlar

Yazı boyutu ve opaklık Görünüm bölümündedir. Hassas modu küçük veya süslü yazılar içindir. Beyaz / sarı modu açık renkli altyazılarda daha hızlı olabilir. Genel modu koyu veya farklı renkteki yazılar için kullan. 80 ms bir tarama hedefidir. Gerçek gecikme donanıma ve seçilen bölgeye bağlıdır. Yük altında yalnızca en yeni bekleyen satır çevrilir.

### Kısayollar

İşlemin yanındaki düğmeye tıkla ve yeni tuşa veya tuş birleşimine bas. Örneğin F8 veya Ctrl+Shift+G kullanabilirsin. Tek tuş atamaları başka uygulamalar açıkken de çalışır. Esc değişiklikten vazgeçer. **Kısayolu kaldır** yalnızca o işlemin atamasını siler. **Sıfırla** tüm varsayılanları geri getirir. Windows'un ayırdığı veya başka programların kullandığı tuşlar atanamayabilir.

| İşlem | Varsayılan |
|---|---|
| Başlat / Durdur | Ctrl + Alt + G |
| Altyazı alanını seç | Ctrl + Alt + R |
| Çeviri Penceresi göster / gizle | Ctrl + Alt + H |
| Kilitle / Kilidi aç | Ctrl + Alt + L |

Atamalar hemen kaydedilir. Panel dili anında değişir ve sonraki açılışta korunur. Altyazı alanı her açılışta elle seçilir.

## Çeviri önbelleği / Translation cache

Önbellek otomatik çalışır. Aynı kaynak ve hedef dilde, aynı modda tekrar görülen kısa satırlar **Önbellekten** durumuyla gösterilir. Kontrol için İngilizce → Türkçe seçip “Open the door.”, “Wait here.” ve tekrar “Open the door.” satırlarını sırayla göster. Her birinin çevrilmesini bekle. OCR farklı bir metin okursa sonuç yeniden hesaplanır.

Argos önbelleği 512 kısa metinle sınırlıdır. Ek motor önbelleği her Başlat komutunda sıfırlanır ve en fazla 256 sonuç içerir. Bağlam kullanan motorlarda geçmiş de anahtara dahildir.

## Veriler

Görüntüler cihazda işlenir. Google seçildiğinde okunan metin, DeepL seçildiğinde ayrıca önceki dört kaynak replik ilgili servise gönderilebilir. Ollama ve LM Studio için yalnızca yerel modelleri kullanın. Sunucu ayarlarından ve varsa dış yönlendirmelerden kullanıcı sorumludur. İsim sözlüğü ve model adı cihazın kullanıcı ayarlarında saklanır. API anahtarı ayarlara yazılmaz. Açılışta Argos seçilir.

## License and provenance

The combined SubWink release is licensed under [GNU GPL version 3 only](LICENSE) (GPL-3.0-only), without warranty to the extent permitted by law. You may use, study, modify, redistribute and sell copies under the applicable terms.

The earlier EkranCeviri work retains its [MIT notice](NOTICE-MIT.txt). See [dated changes](NOTICE.txt) and the [project identity guide](../BRAND.md). Dependencies and language models have their own terms. From the release root, run `python app/main.py --license` to read the notices and license.

[Support independent development](https://buymeacoffee.com/digicodes) if you find the project useful. Contributions are optional and grant no extra software rights.
