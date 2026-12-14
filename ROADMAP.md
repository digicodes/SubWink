# SubWink roadmap

This is a working plan for the Windows beta. Priorities may change with reproducible reports. No release dates are committed.

## Next · caption reliability

| Problem | How to investigate | What would count as progress |
| --- | --- | --- |
| Old subtitles linger or late translations overwrite a new line | Replay a short line, blank frames and a new line while delaying the first translation. | The previous line clears and its delayed result never replaces the current caption. |
| Extra letters appear in names and numbers | Compare [OCR samples](ocr-results.csv) with isolated examples of doubled initials and fading text. | Remove stray characters while preserving valid initials, times and codes such as L45. |
| Translation loses meaning | Start with the negative command and time examples in [language checks](LANGUAGES.md). Compare raw OCR with clean input. | Preserve negation and times on reviewed examples. Record remaining model errors by language pair. |
| A subtitle clips in a short window | Repeat the [overlay tests](app/tests/test_overlay.py) with two and three lines at different Windows display scales. | Every visible line fits. Overflow is indicated without a half-drawn final line. |

## Then · measure and simplify

- Measure median and 95th percentile time from the first readable frame to the displayed translation. Separate cold starts, cache hits and new text. Record hardware, language, engine and missed lines alongside timing.
- Measure the download, installed dependencies and language models separately on a clean Windows setup. Check the smallest working installation before changing packages.
- Invite speakers to review small, reusable caption sets. Start with scripts where the current OCR check lost characters.

## Exploring · spoken dialogue

Investigate optional local speech recognition for scenes without subtitles. First measure CPU cost and delay, and design explicit audio controls. The current beta reads screen text only.

[Report a reproducible example](https://github.com/digicodes/SubWink/issues/new/choose) · [Contributing](app/CONTRIBUTING.md)
