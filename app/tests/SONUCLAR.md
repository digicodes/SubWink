# SubWink 1.2.0b1 · Hareketli altyazı deneyi

**Kapsam** — 14 Aralık 2026. Linux, Python 3.12, OpenCV 4.14.0, Tesseract 5.5.0 İngilizce. Konu yalnızca görüntü hazırlama ve OCR okumasıdır. Oyun görüntüsü, Windows OCR, RapidOCR, hazır çeviri modeli veya rakip uygulama karşılaştırması değildir.

| Yazı tipi ve mod | Tam eşleşme | Tüm OCR çağrıları | Tam görüntü okumaları | Medyan ms | %95 dilimi ms |
|---|---:|---:|---:|---:|---:|
| Sans Bold · 1.1.2 Hassas | 3/44 | 120 | 88 | 481 | 646 |
| Sans Bold · 1.2 Hareketli | 44/44 | 43 | 3 | 98 | 180 |
| Serif · 1.1.2 Hassas | 2/44 | 105 | 88 | 427 | 586 |
| Serif · 1.2 Hareketli | 36/44 | 56 | 9 | 96 | 338 |

**Yorum** — İki sette aynı 8 sahne, kısa İngilizce satırlar, farklı arka planlar ve iki farklı font kullanıldı. Her sette 3 boş kare dahil 44 kare bulunur. Noktalama veya boşluk hatası da başarısızlık sayılır. Kareler bağımsız örnekler değildir. İlk set filtreleri ayarlamak için kullanıldı. İkinci seti gördükten sonra düşük güvenli satırlara ek filtre eklendi. Bu bir geliştirme testidir. Serif yazıda yanıp sönen arka planlar hâlâ zorlayıcıdır.

Eski sürümün tam kareyi RapidOCR ile algılama yolu bu deneyde Tesseract PSM 6 ile taklit edildi. Tesseract aynı kalabalık görüntülerde özellikle zayıf kaldı. Tek satır okumalarında PSM 7 kullanıldı. Her çağrı ayrı bir işlem başlattığından çağrı sayısı süreye doğrudan yansır. Gerçek uygulamada motor bellekte kalır. Buradaki oranlar Windows performansına veya gerçek oyun doğruluğuna genellenemez. Süreler OCR aşamasını ölçer, satır onayı ve çeviri kapsam dışındadır.

## Tekrarlama

Uygulamanın app klasöründe Python ortamı etkin olmalıdır. Birim testleri Tesseract gerektirmez.

```sh
python -m unittest discover -s tests
```

İsteğe bağlı deneyde Tesseract, eng ve Liberation yazı tipleri gerekir. Aşağıdaki komutlar Linux içindir. Test yazı tipinin yolunu kendi sistemine göre ayarla. Kayıtlı OCR tercihlerini değiştirmez.

```sh
SUBWINK_FONT=/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf SUBWINK_SEED=150 python tests/benchmark_ocr.py motion
SUBWINK_FONT=/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf SUBWINK_SEED=270 python tests/benchmark_ocr.py motion
```

Aynı sürümde Hassas için motion yerine fine kullan. 1.1.2 referansında satır birleştirme işlevi main.py içindeki OcrWorker._join_ocr_lines idi. Yeni sürümde vision.join_ocr_lines işlevine taşındı ve farklı konumlardaki yinelenen sözcükler korundu.

## Windows kontrolü

Bir kayıt üzerinde aynı çözünürlük ve bölgeyle, aynı dil çifti ve modelle önce Hassas, sonra Hareketli modunu dene. İki deneme arasında uygulamadan çıkıp yeniden açarak çeviri önbelleğini sıfırla. Modelin yüklenmesini bekle. Rakam ve noktalama değişimi, iki satırdan yalnızca birinin değişmesi, kaybolan altyazı, kısa diyalog ve yanlış algılanan arayüz metinlerini kontrol et. Panelde görünen süreye ek olarak kaçırılan satırları da say.
