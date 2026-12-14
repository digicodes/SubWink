"""Motion-adaptive caption extraction. DigiCodes 2026-12-14, GPL-3.0-only."""

import cv2
import numpy as np
from vision import key

_KERNEL = np.ones((3, 3), np.uint8)


_OPEN = np.ones((9,9),np.uint8)
_ERODE = np.ones((5,5),np.uint8)


def _ink(gray):
    # Top-hat contrast suppresses broad highlights before component filtering.
    base = cv2.morphologyEx(gray, cv2.MORPH_OPEN, _OPEN)
    delta = cv2.subtract(gray, base)
    mask = cv2.inRange(delta, 76, 255)
    cv2.bitwise_and(mask, cv2.inRange(gray,138,255), dst=mask)
    cv2.bitwise_and(mask, cv2.inRange(cv2.erode(gray,_ERODE),0,70),dst=mask)
    if cv2.countNonZero(mask) < 12:
        return None
    # The outline and its local average only depend on a two-pixel halo.
    # Keep the output in original coordinates for the line recognizer.
    x,y,w,h = cv2.boundingRect(mask)
    full = mask
    height = gray.shape[0]
    area_slice = np.s_[max(0,y-3):y+h+3,max(0,x-3):x+w+3]
    mask,gray = mask[area_slice],gray[area_slice]
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n > 4500:
        return None
    _, _, w, h, area = stats.T
    good = (area >= 2) & (h <= min(110, height)) & (w < h * 6 + 8)
    good[0] = False
    # Check contrast along the outline, not absolute screen brightness.
    rim = cv2.subtract(cv2.dilate(mask, _KERNEL), mask)
    nearby = cv2.blur(rim, (3, 3))
    shade = cv2.blur(cv2.bitwise_and(gray, rim), (3, 3))
    edge = (nearby > 0) & (mask != 0)
    ids = labels[edge]
    if not len(ids):
        return None
    means = (
        np.bincount(ids, weights=shade[edge], minlength=n)
        * 255
        / np.maximum(1, np.bincount(ids, weights=nearby[edge], minlength=n))
    )
    good &= means < 72
    body = good & (h >= 7) & (area >= 9)
    if body.sum() < 2:
        return None
    full[area_slice] = (good.astype("uint8") * 255)[labels]
    return full


def rows(gray):
    mask = _ink(gray)
    if mask is None:
        return []
    votes = cv2.reduce(mask, 1, cv2.REDUCE_SUM, dtype=cv2.CV_32S).ravel()
    active = (votes >= 2 * 255).astype(np.uint8)
    bands = cv2.morphologyEx(
        active[:, None], cv2.MORPH_CLOSE, np.ones((3, 1), np.uint8)
    )
    bounds = np.flatnonzero(np.diff(np.r_[0, bands.ravel(), 0])).reshape(-1, 2)
    result = []
    for a, b in bounds:
        if b - a < 7:
            continue
        a, b = max(0, int(a) - 1), min(gray.shape[0], int(b) + 1)
        h = b - a
        cols = np.flatnonzero(mask[a:b].any(axis=0))
        groups = np.split(cols, np.flatnonzero(np.diff(cols) > h * 1.45) + 1)
        spans = [g for g in groups if g.size >= h * 0.53]
        if len(spans) != 1:
            return []
        start, end = int(spans[0][0]), int(spans[0][-1]) + 1
        region = mask[a:b, start:end]
        if not (
            0.55 <= region.shape[1] / h <= 35
            and 0.065 < cv2.mean(region)[0] / 255 < 0.72
        ):
            return []
        # The signature includes punctuation and individual digits.
        crop = cv2.bitwise_and(gray[a:b, start:end], region)
        result.append((start, a, end, b, crop))
    return result if 1 <= len(result) <= 4 else []


class MotionReader:
    def __init__(self, reader):
        self.reader = reader
        self.previous = {}
        self.hits = 0

    def read(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # Bring saturated cyan/orange emphasis up to the white baseline
        # before outline detection so mixed-colour rows stay together.
        cyan = cv2.inRange(frame, (155,150,0), (255,255,145))
        orange = cv2.inRange(frame, (0,95,190), (145,230,255))
        accent = cv2.bitwise_or(cyan,orange)
        if 0 < cv2.countNonZero(accent) < .18*gray.size:
            cv2.max(gray, cv2.bitwise_and(cv2.max(frame[:,:,0],frame[:,:,2]),accent), dst=gray)
        old, self.previous = self.previous, {}
        self.hits = 0
        boxes = rows(gray)
        if not boxes:
            boxes = rows(cv2.bitwise_not(gray))
        if not boxes:
            return None
        found = []
        for x, a, y, b, crop in boxes:
            sig = (x, a, y, b, crop.tobytes())
            record = old.get(sig)
            if record and record[2] < 10:
                text, conf, age = record
                self.hits += 1
                age += 1
            else:
                try:
                    text, conf = self.reader._recognize(crop)
                except (ValueError, IndexError, TypeError, cv2.error):
                    return None
                if not key(text) or not 0.87 <= conf <= 1:
                    # Only spend a second pass on ambiguous outlines.
                    cutoff = 0.76 * float(np.percentile(crop[crop > 0], 90))
                    if not np.any((crop > 0) & (crop < cutoff)):
                        return None
                    strong = crop.copy()
                    strong[strong < cutoff] = 0
                    try:
                        text, conf = self.reader._recognize(strong)
                    except (ValueError, IndexError, TypeError, cv2.error):
                        return None
                    if not key(text) or not 0.90 <= conf <= 1:
                        return None
                age = 0
            self.previous[sig] = (text, conf, age)
            found.append(([(x, a), (y, a), (y, b), (x, b)], text, conf))
        return found


def yellow_strokes(frame):
    """Detect bright yellow glyphs even if the outline is brown or translucent."""
    blue, green, red = cv2.split(frame)
    light = cv2.min(green, red)
    saturation = cv2.subtract(light, blue)
    contrast = cv2.subtract(light, cv2.erode(light, _OPEN))
    stroke = (cv2.inRange(saturation, 32, 255) & cv2.inRange(light, 154, 255)
              & cv2.inRange(contrast, 40, 255))
    votes = cv2.reduce(stroke, 1, cv2.REDUCE_SUM, dtype=cv2.CV_32S).ravel()
    if np.count_nonzero(votes >= 6*255) < 4:
        return None
    return stroke, light, blue


def mostly_white(frame, evidence):
    """Prefer normal OCR when only a few isolated warm highlights are yellow."""
    yellow, _, blue = evidence
    cool = cv2.min(blue, frame[:,:,1])
    white = (cv2.inRange(cool, 188, 255) &
             cv2.inRange(cv2.subtract(cool, cv2.erode(cool, _OPEN)), 40, 255))
    if cv2.countNonZero(white) < 8 * cv2.countNonZero(yellow):
        return False
    peak = lambda mask: cv2.reduce(mask, 1, cv2.REDUCE_SUM, dtype=cv2.CV_32S).max()
    return peak(white) > 5 * peak(yellow)


def covers_strokes(items, evidence):
    if evidence is None:
        return True
    if not items:
        return False
    remaining = evidence[0].copy()
    for box, text, _ in items:
        xs, ys = zip(*box)
        remaining[max(0,min(ys)-3):max(ys)+3, max(0,min(xs)-3):max(xs)+3] = 0
    return cv2.countNonZero(remaining) < 20


def read_color(engine, evidence):
    # Preserve antialiasing. Brighten yellow over a warm moving background.
    stroke, light, blue = evidence
    h, w = light.shape
    enhanced = cv2.addWeighted(light, 1.5, blue, -.5, 0)
    scale = min(2.2, 1600 / w, 640 / h)
    image = cv2.resize(enhanced, None, fx=scale, fy=scale,
                       interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    result, _ = engine(cv2.cvtColor(image, cv2.COLOR_GRAY2BGR), use_cls=False)
    boxes = []
    matched = False
    for pts, text, score in result or []:
        xs, ys = zip(*pts)
        x, y = max(0,int(min(xs)/scale)), max(0,int(min(ys)/scale))
        end, bottom = int(max(xs)/scale)+1, int(max(ys)/scale)+1
        ink = stroke[y:bottom, x:end]
        if ink.size and cv2.countNonZero(ink) >= max(6,.022*ink.size) and score >= .75:
            matched = True
        boxes.append((pts, text, score))
    return boxes if matched else None


def without_corner_marks(items, width):
    # A short isolated fragment at the extreme edge can be a cropped watermark.
    # Keep words when they are part of a longer subtitle extending to that edge.
    if width < 320:
        return items
    kept = []
    for entry in items or []:
        pts, text, _ = entry
        xs, ys = zip(*pts)
        left, right = min(xs), max(xs)
        edge = left > .84*width or right < .16*width
        if edge and len(key(text)) <= 8 and (len(key(text)) <= 1 or text.isupper()):
            height = max(ys)-min(ys)
            for other, _, _ in items:
                ox, oy = zip(*other)
                if (min(ox) < .84*width and max(ox) > .16*width and
                        abs(sum(oy)/len(oy)-sum(ys)/len(ys)) < .6*height and
                        max(min(ox)-right, left-max(ox)) < 1.6*height):
                    break
            else:
                continue
        kept.append(entry)
    return kept


def outlined_line(frame, reader, evidence):
    """Find a single dark glyph outline around yellow ink, even over a ticker."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    rim = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((7,7), np.uint8))
    rim = cv2.inRange(rim, 70, 255) & cv2.inRange(gray, 0, 135)
    green = frame[:,:,1]
    yellow = (cv2.inRange(cv2.subtract(green, evidence[2]), 30, 255)
              & cv2.inRange(green, 160, 255))
    # Strip horizontal graphic rules before grouping letter outlines.
    rules = cv2.morphologyEx(yellow, cv2.MORPH_OPEN, np.ones((1,25),np.uint8))
    ink = cv2.subtract(yellow, rules)
    rim &= cv2.dilate(ink, _ERODE)
    mask = cv2.morphologyEx(rim, cv2.MORPH_CLOSE, np.ones((3,16),np.uint8))
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    spans = [cv2.boundingRect(c) for c in contours]
    rows_found = [(x,y,w,h) for x,y,w,h in spans if h >= 6 and w > 2*h]
    if len(rows_found) != 1:
        return None
    x,y,w,h = rows_found[0]
    if not 4*h < w < 35*h:
        return None
    # Do not accept a fragment when a second line or detached word is present.
    if any(W > h and H >= .45*h and X != x and abs(Y-y) < 3*h
           for X,Y,W,H in spans):
        return None
    crop = gray[max(0,y-2):y+h+2,max(0,x-3):x+w+3]
    try:
        text, score = reader._recognize(crop)
    except (ValueError, IndexError, TypeError, cv2.error):
        return None
    if score < .94 or len(key(text)) < w/(1.6*h):
        return None
    return [([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],text,score)]
