"""Subtitle preprocessing. All frames stay in memory on the local machine."""
import cv2
import numpy as np


def key(text):
    return ''.join(c for c in text.casefold() if c.isalnum())


class SubtitleReader:
    def __init__(self, engine, mode):
        self.engine = engine
        self.mode = mode
        self.previous = None
        self.last_mask = None
        self.cached = None
        self.equal_frames = 0
        self.clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 4))

    def read(self, frame):
        # Skip only identical frames. A single changed word must trigger OCR.
        if (self.cached and self.equal_frames < 8 and
                np.array_equal(frame, self.previous)):
            self.equal_frames += 1
            return self.cached
        self.equal_frames = 0
        self.previous = frame.copy()
        h, w = frame.shape[:2]
        fine = self.mode == 'fine'
        scale = min(2.0 if fine else 1.35, (1800 if fine else 1240) / w)
        if h > 240 and not fine:
            scale = min(scale, 1.0)
        if abs(scale - 1) > .05:
            frame = cv2.resize(frame, None, fx=scale, fy=scale,
                               interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
        self.output_width = frame.shape[1]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if fine:
            isolated = self._isolate(frame)
            if isolated is not None:
                rows = self._rows(isolated, isolated, detailed=True)
                if rows:
                    self.cached = rows
                    return rows
        if self.mode != 'general':
            # Bright neutral and yellow strokes, including anti-aliased edges.
            white = cv2.inRange(frame, (174, 174, 174), (255, 255, 255))
            yellow = cv2.inRange(frame, (0, 160, 180), (145, 255, 255))
            mask = cv2.bitwise_or(white, yellow)
            # Reject moving highlights only if the bulk of the strokes persist.
            # A new caption must be readable without waiting for another frame.
            old, self.last_mask = self.last_mask, mask
            count = cv2.countNonZero(mask)
            if old is not None and old.shape == mask.shape and count:
                stable = cv2.bitwise_and(mask, old)
                overlap = cv2.countNonZero(stable) / max(count, cv2.countNonZero(old))
                if .76 < overlap < .995:
                    nearby = cv2.dilate(stable, np.ones((3, 3), np.uint8))
                    # Keep larger new components (e.g. an appended word).
                    added = cv2.bitwise_and(mask, cv2.bitwise_not(nearby))
                    if np.max(np.count_nonzero(added, axis=0)) < max(5, mask.shape[0]//24):
                        mask = cv2.bitwise_and(mask, nearby)
            if .001 < cv2.countNonZero(mask) / mask.size < .22:
                quick = self._rows(mask, gray)
                if quick:
                    self.cached = quick
                    return quick
        # General detector covers colored, dark, tilted and poorly separated text.
        enhanced = self.clahe.apply(gray)
        sharp = cv2.addWeighted(enhanced, 1.55, cv2.GaussianBlur(enhanced, (0, 0), 1.2), -.55, 0)
        result, _ = self.engine(cv2.cvtColor(sharp, cv2.COLOR_GRAY2BGR), use_cls=False)
        if fine and (not result or min(float(x[2]) for x in result) < .78):
            other, _ = self.engine(frame, use_cls=False)
            def quality(items):
                return sum(len(key(t)) * float(s)**2 for _, t, s in items or [])
            if quality(other) > quality(result):
                result = other
        self.cached = result
        return result

    @staticmethod
    def _isolate(frame):
        # Search for a well separated bright minority (e.g. pink on purple).
        # Otsu by itself can split a background gradient into two large fields.
        best, score = None, 0
        for channel in cv2.split(frame):
            cutoff, mask = cv2.threshold(channel, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            fraction = cv2.countNonZero(mask) / mask.size
            if not .008 < fraction < .38:
                continue
            bright, spread = cv2.meanStdDev(channel, mask=mask)
            dark, noise = cv2.meanStdDev(channel, mask=cv2.bitwise_not(mask))
            contrast = float(bright[0,0] - dark[0,0])
            separation = contrast / (8 + float(spread[0,0] + noise[0,0]))
            if contrast >= 38 and separation > max(1.55, score):
                best, score = mask, separation
        if best is None:
            return None
        n, labels, stats, _ = cv2.connectedComponentsWithStats(best)
        height = best.shape[0]
        keep = ((stats[:, cv2.CC_STAT_AREA] >= 6) &
                (stats[:, cv2.CC_STAT_HEIGHT] < .93 * height))
        keep[0] = False
        if np.count_nonzero(keep) < 4:
            return None
        return keep[labels].astype(np.uint8) * 255

    def _recognize(self, crop):
        # Bound recognition work by glyph height, even on 4K captures.
        h, w = crop.shape
        crop = cv2.resize(crop, (max(1, round(w * 48/h)), 48),
                          interpolation=cv2.INTER_AREA if h > 48 else cv2.INTER_CUBIC)
        crop = cv2.copyMakeBorder(crop, 6,6,8,8, cv2.BORDER_CONSTANT, value=0)
        rec, _ = self.engine(cv2.cvtColor(255-crop, cv2.COLOR_GRAY2BGR),
                             use_det=False, use_cls=False)
        text, confidence = rec[0][:2]
        if not isinstance(text, str) or not key(text):
            raise ValueError("Empty reading")
        return text.strip(), float(confidence)

    def _rows(self, mask, gray, detailed=False):
        # Use text recognition alone for clear horizontal rows. Fall back to
        # detection when the background also produces plausible strokes.
        h, w = mask.shape
        bands = (np.count_nonzero(mask, axis=1) >= max(3, w // 170)).astype('uint8')
        bands = cv2.morphologyEx(bands[:, None], cv2.MORPH_CLOSE, np.ones((5, 1), 'uint8'))
        bounds = np.flatnonzero(np.diff(np.r_[0, bands.ravel(), 0])).reshape(-1, 2)
        rows = [(a,b) for a,b in bounds if b-a >= 10]
        if not 1 <= len(rows) <= 4:
            return None
        result = []
        for a,b in rows:
            height = b-a
            cols = np.flatnonzero(np.count_nonzero(mask[a:b], axis=0) >= max(1, height//14))
            if not len(cols) or np.max(np.diff(cols), initial=0) > height*1.6:
                return None
            x, y = int(cols[0]), int(cols[-1])+1
            if not 1.1 < (y-x)/height < 34 or not .07 < np.mean(mask[a:b,x:y])/255 < .68:
                return None
            # Preserve grey edge detail on thin glyphs.
            crop = gray[a:b,x:y].copy()
            crop[mask[a:b,x:y] == 0] = 0
            try:
                text, conf = self._recognize(crop)
                if detailed and (y-x)/height > 10:
                    # On long lines also read shorter groups split at broad
                    # spaces. A missing group should not win on confidence alone.
                    gaps = np.flatnonzero(np.diff(cols) > max(4, height*.28))
                    if len(gaps):
                        split = min(gaps, key=lambda i: abs(cols[i] - (x+y)/2))
                        mid = int((cols[split] + cols[split+1])//2)-x
                        if .23 < mid / (y-x) < .77:
                            first, left = self._recognize(crop[:, :mid])
                            last, right = self._recognize(crop[:, mid:])
                            combined = first + ' ' + last
                            confidence = (left+right)/2
                            if (min(left,right) >= .80 and
                                    (confidence > conf or
                                     (confidence >= conf-.06 and len(key(combined)) > len(key(text))))):
                                text, conf = combined, confidence
                if conf < .89:
                    return None
            except (ValueError, TypeError, IndexError, AttributeError, cv2.error):
                return None
            result.append(([(x,a),(y,a),(y,b),(x,b)], text, float(conf)))
        return result


def join_ocr_lines(result) -> str:
    if not result:
        return ""
    detections = []
    for item in result:
        try:
            box, text, score = item
            if float(score) < 0.40:
                continue
            xs = [float(point[0]) for point in box]
            ys = [float(point[1]) for point in box]
            cleaned_text = str(text).strip()
            if not cleaned_text:
                continue
            detections.append(
                (
                    (min(ys) + max(ys)) / 2,
                    min(xs),
                    max(ys) - min(ys),
                    cleaned_text,
                )
            )
        except (TypeError, ValueError, IndexError):
            continue

    if not detections:
        return ""

    # OCR often returns separate word boxes. Sorting only by their top edge
    # scrambles words because letter shapes have different heights. Group
    # boxes by vertical center first, then read each row from left to right.
    heights = sorted(max(1.0, item[2]) for item in detections)
    median_height = heights[len(heights) // 2]
    row_tolerance = max(8.0, median_height * 0.60)
    rows = []
    for center_y, left_x, _height, text in sorted(detections):
        matching_row = next(
            (
                row
                for row in rows
                if abs(center_y - row[0]) <= row_tolerance
            ),
            None,
        )
        if matching_row is None:
            rows.append([center_y, 1, [(left_x, text)]])
        else:
            row_count = matching_row[1]
            matching_row[0] = (
                matching_row[0] * row_count + center_y
            ) / (row_count + 1)
            matching_row[1] += 1
            matching_row[2].append((left_x, text))
    rows.sort(key=lambda row: row[0])
    cleaned = []
    for _center_y, _row_count, words in rows:
        words.sort(key=lambda word: word[0])
        for _left_x, text in words:
            cleaned.append(text)
    return " ".join(cleaned).strip()



def caption_boxes(items):
    """Remove overlapping duplicates, split columns and select a dialogue block."""
    boxes = []
    for item in sorted(items or [], key=lambda i: float(i[2]), reverse=True):
        pts, text, conf = item
        if float(conf) < .48 or not key(text):
            continue
        xs, ys = zip(*pts)
        x, y, r, b = map(float, (min(xs), min(ys), max(xs), max(ys)))
        if r <= x or b <= y:
            continue
        if any(key(text) == key(other[1]) and
               max(0, min(r,R)-max(x,X))*max(0,min(b,B)-max(y,Y))
               >= .68*min((r-x)*(b-y),(R-X)*(B-Y))
               for X,Y,R,B,other in boxes):
            continue
        boxes.append((x,y,r,b,item))
    if len(boxes) < 2:
        return [v[4] for v in boxes]
    bands = []
    for box in sorted(boxes, key=lambda v: v[1]+v[3]):
        x,y,r,b,_ = box
        if not bands or y >= bands[-1][0][3]-.22*(b-y):
            bands.append([])
        bands[-1].append(box)
    blocks = []
    columns = 0
    for band in bands:
        band.sort(key=lambda v:v[0])
        groups = []
        for x,y,r,b,item in band:
            if not groups or x-groups[-1][2] > 2.4*max(b-y,groups[-1][3]-groups[-1][1]):
                groups.append([x,y,r,b,[item]])
            else:
                g=groups[-1]
                g[1:4]=min(g[1],y),max(g[2],r),max(g[3],b)
                g[4].append(item)
        if len(groups)>=3:
            columns+=1
            continue
        for x,y,r,b,items_in_row in groups:
            for block in reversed(blocks):
                X,Y,R,B,content=block
                h=max(B-Y,b-y)
                if (.55*h <= min(B-Y,b-y) and -.25*h <= y-B <= (2.6*h if h <= 32 and len(boxes)==2 and abs((r+x)-(R+X))<6*h else 1.15*h)
                        and (min(r,R)>max(x,X) or abs((r+x)-(R+X))<3*h)
                        and len(content)<4):
                    block[:4]=x,y,r,b
                    content.append(items_in_row)
                    break
            else:
                blocks.append([x,y,r,b,[items_in_row]])
    if not blocks or (columns and len(bands)<=columns+1):
        return []
    def rank(block):
        x,y,r,b,content=block
        length=sum(len(key(i[1]))*float(i[2]) for row in content for i in row)
        return (min(length,120)**.7 * (b-y)**.65 * (1+.2*len(content)), b)
    chosen=max(blocks,key=rank)
    if columns and sum(len(key(i[1])) for row in chosen[4] for i in row)<12:
        return []
    return [i for row in chosen[4] for i in row]
