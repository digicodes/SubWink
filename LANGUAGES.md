# SubWink 1.2.0b3 · Language checks

14 December 2026 · Linux CPU · Windows OCR disabled

## Screen reading / Ekran okuma

Five synthetic captions per language. White 36 px text, dark background, 960 × 96 pixels, Motion mode. Comparison ignores case, spaces and punctuation. Letters, accents and digits must match. These are source reading results only. They do not score translations.

| Source / Kaynak | Matching lines / Eşleşen satır |
|---|---:|
| English | 5/5 |
| 中文 | 5/5 |
| Italiano | 4/5 |
| Deutsch | 3/5 |
| Français | 3/5 |
| Español | 3/5 |
| Português | 2/5 |
| Türkçe | 1/5 |
| Русский | 0/5 |
| 日本語 | 0/5 |
| 한국어 | 0/5 |
| العربية | 0/5 |

Türkçe satırındaki 1/5, Türkçe altyazının ekrandan okunmasıyla ilgilidir. İngilizceden Türkçeye çeviri kalitesini ölçmez. Harflerdeki aksan kayıpları da hata sayıldı. Windows OCR bu denemeye dahil edilmedi.

## Translation / Çeviri

Five short prompts per direction, covering a negative command, a bag, a train departure, a request for help and a short instruction. We tested clean text separately from OCR with 22 downloaded Argos models using SubWink's CTranslate2 CPU path and Auto settings. For pairs without English, the test passed the English output to a second model. This simulates a two-step translation. It does not exercise the full Argos route selector, secondary standard fallback, Windows UI or cloud providers.

Examples worth checking when testing your language

- English to Turkish shortened “The train leaves at 8.” to “Tren 8.”
- Turkish to English lost the negative instruction in “Kapıyı açma.”
- Japanese through English to Turkish turned a wait instruction into “Bize Ulaşın”.

Her dil yönünde beş temiz cümle denendi. İngilizce içermeyen yönlerde iki model art arda çalıştırıldı. Yanlış ara çeviri hedef dile de geçebilir. Bu küçük örneklerden genel başarı oranı çıkarılamaz.

[OCR outputs](ocr-results.csv) · [Model outputs](translation-results.csv)
