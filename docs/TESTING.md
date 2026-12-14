# Testing SubWink

## Offline unit suite

From the repository root on Linux with Python 3.12 and the Qt platform libraries installed, run the following in a fresh virtual environment.

```bash
python -m pip install -r docs/test-requirements.txt
cd app
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```

The [workflow](../.github/workflows/tests.yml) runs this command on pushes to main and pull requests. The lightweight test environment omits model downloads. For normal application use see the [Windows instructions](../README.md#getting-started).

On 14 December 2026, the 1.2.0b3 source archive passed 84 tests locally on Linux with Python 3.12. The suite exercises caption handling, overlay layout, caching and provider behavior with simulated inputs. It cannot establish live Windows performance or model accuracy.

## Windows smoke test

1. Extract the complete release in a writable folder. Record the Windows build, display scaling, provider and model status.
2. Before pressing Start, verify no subtitle is translated. Select a region containing two caption lines and keep the overlay outside it.
3. Show “Where is my bag?”, a blank interval and “Wait here!” in sequence. Check the OCR text first, then repeat in translation mode. Note any skipped, stale or duplicated text.
4. Test a valid code such as “Platform L45” alongside a line with no digits. Confirm digits are preserved only where expected.
5. Resize the overlay for a long sentence. Check the bottom line at 100% and 150% display scaling. Stop during translation and watch for late updates.
6. Record failures with sanitized examples and the exact settings. Distinguish setup time from warm subtitle latency.

[Quick guide in Turkish](../TEST-TR.md) · [Language methodology](../LANGUAGES.md)
