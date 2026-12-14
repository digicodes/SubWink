# SPDX-License-Identifier: MIT
# Copyright (c) 2026 bnsware. See NOTICE.txt.
# Adapted by DigiCodes 2026-12-14 from SubLens sublens/textproc.py and pipeline.py.
import re, difflib
_VOWELS = set("aeiouyàáâäãåæèéêëìíîïòóôöõøœùúûüıi̇")
_CONS_RUN = re.compile(r"[^\W\d_aeiouyàáâäãåæèéêëìíîïòóôöõøœùúûüı]{4,}")
_LATIN = re.compile(r"^[a-zà-öø-ÿçğışñßłńśźżčřšžđœæ]+$")
_DIGRAPHS = ("th", "ch", "sh", "ph", "gh", "ck", "sch")   # "months", "strength", "Schmidt"


def _noisy_run(run: str) -> bool:
    return len(run) >= 5 or not any(d in run for d in _DIGRAPHS)


def garble(text: str) -> float:
    """Share of Latin-script words that look like OCR noise (0 = clean, 1 = all noise).

    A half-faded subtitle reads as "Vücyrocyerrılzdcı ikramları" or "değil rnl?":
    no vowel at all, four consonants in a row, or case flipping inside a word.
    Other scripts aren't judged (returns 0).
    """
    words = [w.strip(".,!?;:\"'()-…“”’‘") for w in text.split()]
    latin = [w for w in words if len(w) >= 3 and _LATIN.match(w.lower())]
    if not latin:
        return 0.0
    bad = 0
    for w in latin:
        if w.isupper():                 # acronyms, shouted lines
            continue
        lw = w.lower()
        if (not any(c in _VOWELS for c in lw)
                or any(_noisy_run(m.group()) for m in _CONS_RUN.finditer(lw))
                or any(c.isupper() for c in w[1:])):
            bad += 1
    return bad / len(latin)


def text_score(text: str) -> float:
    """How much this looks like real language (used to pick the best OCR setting)."""
    score = 0.0
    for tok in text.split():
        t = tok.strip(".,!?;:\"'()-…")
        if not t:
            continue
        letters = sum(c.isalpha() for c in t)
        if letters == len(t) and len(t) >= 2:
            score += len(t)
            # mixed case in the middle of a word ("hElLo") is typical OCR garbage
            if any(c.isupper() for c in t[1:]) and not t.isupper():
                score -= len(t) * 0.7
        elif letters >= len(t) * 0.6:
            score += len(t) * 0.3
        else:
            score -= 2
    return score


# -----------------------------------------------------------------------------
#  Glossary
# -----------------------------------------------------------------------------

def parse_glossary(text: str) -> list[tuple[str, str]]:
    """Each line is 'source=target' or just 'source' (keep as-is). '#' starts a comment."""
    out = []
    for raw in (text or "").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if "=" in line:
            src, tgt = (p.strip() for p in line.split("=", 1))
        else:
            src = tgt = line
        if src:
            out.append((src, tgt or src))
    out.sort(key=lambda kv: -len(kv[0]))
    return out


def protect_terms(text: str, glossary: list[tuple[str, str]]) -> tuple[str, dict[str, str]]:
    """Replace glossary terms with numbered tokens that MT engines leave alone."""
    placeholders: dict[str, str] = {}
    out = text
    for i, (src, tgt) in enumerate(glossary):
        pattern = re.compile(rf"(?i)(?<!\w){re.escape(src)}(?!\w)")
        if pattern.search(out):
            token = f"ZXQ{i}Q"
            out = pattern.sub(token, out)
            placeholders[token] = tgt
    return out, placeholders


def restore_terms(text: str, placeholders: dict[str, str]) -> str:
    for token, tgt in placeholders.items():
        # engines sometimes change case or add spaces inside the token
        idx = token[3:-1]
        text = re.sub(rf"(?i)Z\s*X\s*Q\s*{idx}\s*Q", lambda _m, t=tgt: t, text)
    return text


def glossary_terms_in(text: str, glossary: list[tuple[str, str]]) -> list[tuple[str, str]]:
    low = text.lower()
    return [(s, t) for s, t in glossary if s.lower() in low]
ROLL_FLUSH_AFTER = 0.45  # s without new words before an unfinished scrolling sentence is sent
ROLL_MAX_WORDS = 30     # ...or once it gets this long
_SENT_END = re.compile(r"[.!?…。！？]['\"”’)\]]*$")
def _fold(word: str) -> str:
    w = word.lower().replace("ı", "i").replace("i̇", "i")
    return re.sub(r"[\W_]+", "", w)


class Roller:
    """Turns settled screens into translation units. Pure logic - unit tested.

    Game subtitles replace each other, so each new screen is sent whole. Live
    captions (YouTube, streams, some games) scroll instead: every screen repeats
    the tail of the previous one. Those are followed as one word stream, only
    the new words are kept, and they go out a sentence at a time - otherwise the
    engine re-translates the same line two or three times and falls behind.
    feed()/tick()/flush() return [(text, is_scroll_chunk), ...].
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.words: list[str] = []
        self.sent = 0           # words[:sent] have been handed to the translator
        self.screen = 0         # index in words where the current screen starts
        self.rolling = False
        self.last_add = 0.0

    def _align(self, new: list[str]):
        """(screen_start, first_new_index, partial_fix) or None if `new` is unrelated."""
        base = max(0, len(self.words) - 60)
        old = [_fold(w) for w in self.words[base:]]
        cur = [_fold(w) for w in new]
        blocks = [b for b in difflib.SequenceMatcher(None, old, cur, autojunk=False)
                  .get_matching_blocks() if b.size]
        if sum(b.size for b in blocks) < min(2, len(cur)):
            return None
        tail = [b for b in blocks if b.a + b.size >= len(old) - 1]
        if not tail:
            return None
        a, b, size = tail[-1]
        # the last old word didn't match: it was half-typed or misread at the edge
        stale_last = a + size == len(old) - 1 and b + size < len(cur)
        return base + blocks[0].a - blocks[0].b, b + size, stale_last

    def feed(self, text: str, now: float) -> list[tuple[str, bool]]:
        new = text.split()
        if not new:
            return []
        al = self._align(new) if self.words else None
        if al is None:
            out = self.flush()
            self.words, self.sent, self.screen = new, len(new), 0
            self.rolling, self.last_add = False, now
            return out + [(text, False)]
        screen, nxt, stale_last = al
        if screen > self.screen:
            self.rolling = True     # the top of the previous screen scrolled away
        self.screen = max(self.screen, screen)
        changed = False
        if stale_last and len(self.words) - 1 >= self.sent:
            self.words.pop()        # "çı" -> "çıkmıyordu": the new read replaces it
            changed = True
        if nxt < len(new):
            self.words.extend(new[nxt:])
            changed = True
        if changed:
            self.last_add = now
        if not self.rolling:
            # still one subtitle growing in place: send it whole, as before
            if changed:
                self.sent = len(self.words)
                return [(text, False)]
            return []
        out = self._emit()
        self._trim()
        return out

    def _emit(self) -> list[tuple[str, bool]]:
        pend = self.words[self.sent:]
        end = max((i for i, w in enumerate(pend) if _SENT_END.search(w)), default=-1)
        if end < 0 and len(pend) >= ROLL_MAX_WORDS:
            end = len(pend) - 1
        if end < 0:
            return []
        self.sent += end + 1
        return [(" ".join(pend[:end + 1]), True)]

    def tick(self, now: float) -> list[tuple[str, bool]]:
        if self.rolling and self.sent < len(self.words) and now - self.last_add >= ROLL_FLUSH_AFTER:
            return self.flush()
        return []

    def flush(self) -> list[tuple[str, bool]]:
        if self.sent >= len(self.words):
            return []
        chunk = " ".join(self.words[self.sent:])
        self.sent = len(self.words)
        return [(chunk, True)]

    def _trim(self):
        drop = min(self.sent, self.screen) - 60
        if drop > 0:
            del self.words[:drop]
            self.sent -= drop
            self.screen -= drop

