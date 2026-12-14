# SubWink

*Translation in a blink.*

SubWink reads subtitles in a selected screen area and displays the translation in a floating window. Use it with videos, games and desktop apps on Windows 10 or 11 (x64).

**[Download the Windows beta](https://github.com/digicodes/SubWink/releases/tag/v1.2.0b3)** · [Report a problem](https://github.com/digicodes/SubWink/issues) · [Support DigiCodes](https://buymeacoffee.com/digicodes)

## Getting started

1. Download **SubWink-1.2.0b3-Win64.zip** from the release and extract the entire archive into a writable folder.
2. Run **SubWink.exe**. Keep Start.bat and the app folder beside it. First use requires internet access for Python dependencies and translation models. The launcher supports Python 3.10–3.12.
3. Select the source and target languages. For a first test, try English to Turkish with Motion, 80 ms and Auto.
4. Select both subtitle lines, leaving out logos and playback controls. Press **Start**. Move the translation window away from the source text.

To run from source, extract the source archive and launch **Start.bat**. See [launcher build instructions](launcher/README.md) to rebuild the executable.

## Languages and limitations

The interface is available in English and Turkish. The language menus offer English, Turkish, German, French, Spanish, Italian, Portuguese, Russian, Japanese, Korean, Chinese and Arabic. Model availability depends on the language pair and provider.

English to Turkish was the focus of live testing and has additional text corrections. Other pairs are experimental. In our small [language check](LANGUAGES.md), RapidOCR often lost accents and struggled with Cyrillic, Japanese, Korean and Arabic source text. Even a clear-looking result can change a number or reverse the meaning of a sentence. Fast dialogue, overlapping graphics and fading text can cause delays, missed lines, untranslated words or stray letters and numbers. If something goes wrong, try OCR mode to check the source text before translation.

## Privacy

Screen images are processed locally. The default Argos translator works offline once the required models are installed. Selecting Google Translate or DeepL sends recognized text to that provider. DeepL can also receive recent dialogue. The Google integration uses an unofficial endpoint. Local AI options require a running local server.

## Türkçe başlangıç

Windows paketini tamamen çıkarıp **SubWink.exe** dosyasını aç. İlk kurulum için internet gerekir. **Settings → Appearance → Panel language → Türkçe** yoluyla arayüzü değiştirebilirsin. İngilizce → Türkçe, Hareketli, 80 ms ve Otomatik ile başla. Altyazının iki satırını da seçip Başlat'a bas.

Canlı denemeler ağırlıklı olarak İngilizceden Türkçeye yapıldı. Diğer dil çiftleri deneyseldir. [Dil testinde](LANGUAGES.md) özellikle Rusça, Japonca, Korece ve Arapça kaynak metinlerde okuma hataları gördük. Bazı kelimeler çevrilmeden kalabilir veya görüntüdeki şekiller harf ve rakam olarak okunabilir. Sorun bildirirken dil çiftini, motoru ve örnek repliği belirt. Özel bilgilerini paylaşma.

## License and credits

SubWink is distributed under [GPL-3.0-only](LICENSE). See the [MIT notices](app/NOTICE-MIT.txt), [adaptations and credits](app/NOTICE.txt), [external dependencies](app/DEPENDENCIES.md) and [project identity](BRAND.md). Contributions are welcome under the [contribution guidelines](app/CONTRIBUTING.md).
