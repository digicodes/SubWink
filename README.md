# SubWink

**Translate subtitles directly from your screen.** Select a region in a game, video or desktop app. SubWink reads the visible text and shows a translation in a floating window, even when there is no subtitle file.

[**Download Windows beta · x64**](https://github.com/digicodes/SubWink/releases/tag/v1.2.0b3) · [Türkçe](#türkçe-başlangıç) · [Roadmap](ROADMAP.md) · [Report a problem](https://github.com/digicodes/SubWink/issues/new/choose)

![SubWink overlay replay showing three English captions translated into Turkish](docs/overlay.gif)

*The overlay replays [saved examples](translation-results.csv) at a fixed pace. Live timing depends on the hardware and engine.*

## When to use it

- **Embedded subtitles** — read text rendered inside the picture. SubWink needs visible text and does not listen to audio.
- **Offline viewing** — install the required Argos models first. Screen reading and local translation can then run without an internet connection.
- **Language learning** — position the translation above the original line to keep both visible. Try OCR mode to check a word that looks wrong.

## Getting started

Windows 10 or 11, 64-bit. The Windows ZIP contains a launcher. Dependencies and models take additional disk space.

1. Download **SubWink-1.2.0b3-Win64.zip** from the release and extract the entire archive into a writable folder.
2. Run **SubWink.exe**. Keep Start.bat and the app folder beside it. First use requires internet access for Python dependencies and translation models. The launcher supports Python 3.10–3.12.
3. Select the source and target languages. For a first test, try English to Turkish with Motion, 80 ms and Auto.
4. Select both subtitle lines, leaving out logos and playback controls. Press **Start**. Move the translation window away from the source text.

To run from source, extract the source archive and launch **Start.bat**. See [launcher build instructions](launcher/README.md) to rebuild the executable.

<details>
<summary>View the English translation panel and Turkish settings</summary>

<img src="docs/en.png" width="45%" alt="SubWink translation controls in English"> <img src="docs/tr.png" width="45%" alt="SubWink Türkçe ayarlar paneli">

*Captured from the beta using Qt on Linux in offscreen mode. Windows styling may vary.*

</details>

## Languages and limitations

The interface is available in English and Turkish. The language menus offer English, Turkish, German, French, Spanish, Italian, Portuguese, Russian, Japanese, Korean, Chinese and Arabic. Model availability depends on the language pair and provider.

English to Turkish was the focus of live testing and has additional text corrections. Other pairs are experimental. In our small [language check](LANGUAGES.md), RapidOCR often lost accents and struggled with Cyrillic, Japanese, Korean and Arabic source text. Even a clear-looking result can change a number or reverse the meaning of a sentence. Fast dialogue, overlapping graphics and fading text can cause delays, missed lines, untranslated words or stray letters and numbers. If something goes wrong, try OCR mode to check the source text before translation.

### Help check your language

The published sample contains [60 OCR cases](ocr-results.csv) and [660 text translation outputs](translation-results.csv) across 132 directions. Each direction has just five examples. These counts describe test coverage. They cannot establish accuracy.

For example, the English line “The train leaves at 8.” produced “Tren 8.” in one Turkish test. A reviewer can flag the missing departure verb without guessing whether OCR was involved, because that test used clean text. [Share a correction](https://github.com/digicodes/SubWink/issues/new/choose) with the language pair, model, original and suggested wording.

## Privacy

Screen images are processed locally. The default Argos translator works offline once the required models are installed. Selecting Google Translate or DeepL sends recognized text to that provider. DeepL can also receive recent dialogue. The Google integration uses an unofficial endpoint. Local AI options require a running local server.

## Türkçe başlangıç

Windows paketini tamamen çıkarıp **SubWink.exe** dosyasını aç. İlk kurulum için internet gerekir. **Settings → Appearance → Panel language → Türkçe** yoluyla arayüzü değiştirebilirsin. İngilizce → Türkçe, Hareketli, 80 ms ve Otomatik ile başla. Altyazının iki satırını da seçip Başlat'a bas.

Canlı denemeler ağırlıklı olarak İngilizceden Türkçeye yapıldı. Diğer dil çiftleri deneyseldir. [Dil testinde](LANGUAGES.md) özellikle Rusça, Japonca, Korece ve Arapça kaynak metinlerde okuma hataları gördük. Bazı kelimeler çevrilmeden kalabilir veya görüntüdeki şekiller harf ve rakam olarak okunabilir. Sorun bildirirken dil çiftini, motoru ve örnek repliği belirt. Özel bilgilerini paylaşma.

## Development

Start with the [roadmap](ROADMAP.md) or [test instructions](docs/TESTING.md). For a potential security issue, follow the [private reporting instructions](SECURITY.md). Please remove personal information from examples.

## License and credits

SubWink is distributed under [GPL-3.0-only](LICENSE). See the [MIT notices](app/NOTICE-MIT.txt), [adaptations and credits](app/NOTICE.txt), [external dependencies](app/DEPENDENCIES.md) and [project identity](BRAND.md). Contributions are welcome under the [contribution guidelines](app/CONTRIBUTING.md).

If you find SubWink useful, you can [support DigiCodes](https://buymeacoffee.com/digicodes).
