"""SubWink, 2026-12-14. SPDX-License-Identifier: GPL-3.0-only"""
from collections import OrderedDict


class CaptionCache:
    """Session-local LRU owned exclusively by the translation worker."""

    def __init__(self, capacity=512):
        self.capacity = capacity
        self._items = OrderedDict()

    def translate(self, source, target, mode, text, get_model, cancel=None):
        # Match CaptionModel's whitespace handling. Preserve case, numbers
        # and punctuation even though the OCR jitter filter is more permissive.
        line = " ".join(text.split())
        key = (source, target, mode, line)
        if key in self._items:
            self._items.move_to_end(key)
            return self._items[key], "cache"
        result, provider = get_model(source, target).translate(text, mode, cancel=cancel)
        # CaptionModel raises on rejected translations. Don't retain long
        # passages or blanks, even if a future engine returns them.
        if (self.capacity > 0 and line and len(line) <= 512 and
                result.strip() and len(result) <= 1024 and result.strip() != line):
            self._items[key] = result
            if len(self._items) > self.capacity:
                self._items.popitem(last=False)
        return result, provider
