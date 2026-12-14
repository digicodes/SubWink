import asyncio
import re
from difflib import SequenceMatcher
import cv2
import numpy as np
from motion import (MotionReader, yellow_strokes, covers_strokes, read_color,
                    without_corner_marks, outlined_line, mostly_white)
from vision import SubtitleReader, key, caption_boxes


class WindowsReader:
    def __init__(self, language):
        self.engine = None
        self.loop = None
        try:
            from winrt.windows.media.ocr import OcrEngine
            from winrt.windows.globalization import Language

            self.engine = (
                OcrEngine.try_create_from_user_profile_languages()
                if language == "auto"
                else OcrEngine.try_create_from_language(Language(language))
            )
            if self.engine:
                self.loop = asyncio.new_event_loop()
        except Exception:
            self.engine = None

    async def recognize(self, image):
        from winrt.windows.graphics.imaging import (
            SoftwareBitmap,
            BitmapPixelFormat,
            BitmapAlphaMode,
        )
        from winrt.windows.storage.streams import DataWriter

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        writer = DataWriter()
        writer.write_bytes(gray.tobytes())
        bitmap = SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(),
            BitmapPixelFormat.GRAY8,
            gray.shape[1],
            gray.shape[0],
            BitmapAlphaMode.IGNORE,
        )
        try:
            result = await self.engine.recognize_async(bitmap)
            return " ".join(line.text for line in result.lines)
        finally:
            bitmap.close()
            writer.close()

    def read(self, image):
        if not self.engine:
            return ""
        try:
            return self.loop.run_until_complete(self.recognize(image))
        except Exception:
            self.engine = None
            return ""


def quality(items):
    if not items:
        return 0
    lengths = np.array([len(key(t)) for _, t, _ in items])
    if not lengths.sum():
        return 0
    return float(np.average([float(c) for _, _, c in items], weights=lengths))


def jitter(a, b):
    x, y = key(a), key(b)
    if min(len(x), len(y)) < 18 or re.findall(r"\d+", x) != re.findall(r"\d+", y):
        return False
    return SequenceMatcher(None, x, y, autojunk=False).ratio() >= 0.94


class Adaptive:
    def __init__(self, engine, mode, language, dual):
        self.mode = mode
        self.reader = SubtitleReader(engine, "general" if mode == "motion" else mode)
        self.motion = MotionReader(self.reader) if mode == "motion" else None
        self.extra = WindowsReader(language) if dual else None
        self.mask = None
        self.bright = None
        self.cached = None
        self.reused = 0
        self.name = "RapidOCR"
        self.exact_frame = None
        self.exact_result = None
        self.exact_hits = 0

    def read(self, frame, join):
        # Compare every byte, including punctuation and coloured glyphs.
        # Capture recycles its buffer, so retain a separate owned copy.
        previous = self.exact_frame
        same_size = previous is not None and previous.shape == frame.shape
        if (same_size and self.exact_result is not None and self.exact_hits < 10
                and cv2.norm(previous, frame, cv2.NORM_INF) == 0):
            self.exact_hits += 1
            return self.exact_result
        if self.exact_hits >= 10:
            self.reused = 5
            self.reader.equal_frames = 8
            if self.motion:
                self.motion.previous.clear()
        self.exact_hits = 0
        if same_size:
            np.copyto(previous,frame)
        else:
            self.exact_frame = frame.copy()
        # Black transitions contain no glyphs. Never apply a contrast
        # threshold here: even a subtle change must be recognised.
        if self.motion and frame.size and not frame[0,0,0]:
            black = cv2.norm(frame,cv2.NORM_INF) == 0
            if black:
                self.cached = None
                self.exact_result = ("",0)
                return self.exact_result
        result = self._scan(frame,join)
        self.exact_result = result if result[0] and result[1] >= .87 else None
        return result

    def _scan(self, frame, join):
        if self.motion:
            items = self.motion.read(frame)
            evidence = yellow_strokes(frame)
            width = frame.shape[1]
            normal = None
            if evidence is not None and not items and mostly_white(frame, evidence):
                normal = self.reader.read(frame)
                if quality(normal) >= .88 and len(key(join(normal))) >= 3:
                    items = normal
                    width = self.reader.output_width
                    evidence = None
            if not covers_strokes(items, evidence):
                direct = outlined_line(frame, self.reader, evidence) if not items else None
                color = None if direct else read_color(self.reader.engine, evidence)
                if direct:
                    items = direct
                elif color:
                    items = color
                    width = round(width * min(2.2, 1600 / width, 640 / frame.shape[0]))
                elif items and len(key(join(items))) < 4:
                    items = None
            if not items:
                items = normal if normal is not None else self.reader.read(frame)
                width = self.reader.output_width
            cleaned = without_corner_marks(items, width)
            if items and not cleaned:
                self.cached = None
                return "", 0
            items = cleaned
        else:
            # Compare bright glyph edges separately when action moves behind text.
            if self.mode != "general":
                bright = cv2.inRange(frame, (180, 178, 176), (255, 255, 255))
                bright = cv2.morphologyEx(
                    bright, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)
                )
                if (
                    self.cached
                    and self.bright is not None
                    and self.bright.shape == bright.shape
                    and self.mode != "general"
                    and self.reused < 2
                ):
                    strokes = cv2.countNonZero(bright)
                    if (
                        0.014 * bright.size < strokes < 0.35 * bright.size
                        and cv2.countNonZero(cv2.absdiff(bright, self.bright))
                        < 0.02 * strokes
                    ):
                        self.reused += 1
                        return self.cached
                self.bright = bright
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            mask = cv2.Canny(gray, 65, 145)
            if (
                self.cached
                and self.mask is not None
                and self.mask.shape == mask.shape
                and self.reused < 5
            ):
                ink = cv2.countNonZero(mask)
                if (
                    ink > 80
                    and cv2.countNonZero(cv2.absdiff(mask, self.mask)) < 0.018 * ink
                ):
                    self.reused += 1
                    return self.cached
            self.reused = 0
            self.mask = mask
            items = self.reader.read(frame)
        filtered = False
        if items and self.mode != "general":
            selected = caption_boxes(items)
            filtered = len(selected) != len(items)
            items = selected
        text, score = join(items), quality(items)
        self.name = "RapidOCR · " + self.mode
        if not filtered and self.extra and self.extra.engine and (score < 0.82 or not text):
            other = self.extra.read(frame).strip()
            if key(other) and (
                not key(text)
                or score < 0.61
                or (
                    len(key(other)) >= 0.8 * len(key(text))
                    and SequenceMatcher(None, key(other), key(text)).ratio() > 0.65
                )
            ):
                text, score = other, 0.79
                self.name = "Windows OCR"
        if self.extra and not self.extra.engine:
            self.name += " · WinOCR —"
        self.cached = (text, score) if text and score >= 0.78 else None
        return text, score


class CaptionTracker:
    """Compare full subtitles, suppress transient OCR noise and handle fades."""

    def __init__(self, interval):
        self.interval = interval
        self.last = self.candidate = ""
        self.last_score = self.seen = 0.0
        self.misses = 0
        self.partial_since = None

    def update(self, text, score, now):
        # None means no change. An empty string explicitly clears the overlay.
        line = " ".join(text.split())
        if line!=self.candidate:
            self.partial_since=None
        if not key(line) or not 0.5 <= score <= 1:
            self.candidate = ""
            self.misses += 1
            if self.last and now - self.seen >= 0.22:
                self.last = ""
                self.last_score = 0
                return ""
            return None

        self.misses = 0
        line = re.sub(r" +([,.?!:;])", r"\1", line.replace("’", "'"))
        def signature(value):
            return re.sub(r"(?<!\d)[,.:;…]+(?!\d)|\s+", "", value.casefold())
        if line == self.last or (len(key(line)) >= 8 and
                                 signature(line) == signature(self.last)):
            self.candidate = ""
            self.last_score = score
            self.seen = now
            return None

        needs_check = score < .75
        if self.last:
            # Confirm a cropped edge or single-frame spelling wobble, even
            # when OCR is confident. Preserve changing digits and questions.
            a, b = key(line), key(self.last)
            same_digits = re.findall(r"\d+", a) == re.findall(r"\d+", b)
            shorter = len(a)<len(b) and (b.startswith(a) or b.endswith(a))
            close = a != b and (jitter(line, self.last) or
                (8 <= min(len(a),len(b)) < 18 and
                 SequenceMatcher(None,a,b).ratio() >= .88))
            if same_digits and shorter and len(a)<.65*len(b) and line[-1] not in ".!?…。！？":
                if self.partial_since is None:
                    self.partial_since=now
                if now-self.partial_since < .24:
                    self.candidate=line
                    return None
            # A bad frame often inserts a capital I for lower-case l.
            if (same_digits and score+.08<self.last_score and
                    re.search(r"[a-z]{2,}[A-Z]",line) and
                    not re.search(r"[a-z]{2,}[A-Z]",self.last) and
                    SequenceMatcher(None,a,b).ratio()>=.85 and now-self.seen<.5):
                self.candidate=line
                return None
            if same_digits and (close or (shorter and line[-1] not in ".!?…。！？")):
                needs_check = True
        # A long, unfinished line often precedes the second row by one
        # capture. Confirm it at live rates without delaying short commands.
        if self.interval <= .16 and len(line) >= 12:
            if score < .88 or (len(line) >= 22 and line[-1] not in ".!?…。！？"
                               and not (line.endswith(",") and score >= .96)):
                needs_check = True
        # Confirm the same reading despite minor spacing or comma jitter.
        # Keep punctuation that changes meaning, digits and letters distinct.
        if (needs_check and len(key(line)) >= 10 and self.candidate and
                signature(line) == signature(self.candidate)):
            needs_check = False
        if needs_check and line != self.candidate:
            self.candidate = line
            if self.last and now - self.seen >= max(0.6, self.interval * 2):
                self.last = ""
                self.last_score = 0
                return ""
            return None
        self.last, self.last_score, self.seen = line, score, now
        self.candidate = ""
        return line
