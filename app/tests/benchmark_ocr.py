"""Run from the app directory. Uses a local TrueType font and synthetic test inputs."""

import sys, time, os, statistics
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from PIL import Image, ImageFont, ImageDraw
import cv2, numpy as np
from recognition import Adaptive
import subprocess

cv2.setNumThreads(2)


def engine(img, use_det=True, use_cls=False):
    raw = cv2.imencode(".png", img)[1].tobytes()
    r = subprocess.run(
        [
            "tesseract",
            "stdin",
            "stdout",
            "-l",
            "eng",
            "--psm",
            "6" if use_det else "7",
            "tsv",
        ],
        input=raw,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        env=dict(os.environ, OMP_THREAD_LIMIT="1"),
    )
    items = []
    for row in r.stdout.decode().splitlines()[1:]:
        fields = row.split("\t", 11)
        if len(fields) != 12 or fields[0] != "5" or not fields[11].strip():
            continue
        x, y, w, h = map(int, fields[6:10])
        items.append(
            (
                [(x, y), (x + w, y), (x + w, y + h), (x, y + h)],
                fields[11],
                float(fields[10]) / 100,
            )
        )
    if use_det:
        return items, None
    return [
        (" ".join(x[1] for x in items), sum(x[2] for x in items) / max(1, len(items)))
    ], None


from vision import join_ocr_lines

fontfile = os.environ.get(
    "SUBWINK_FONT", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
)


class Meter:
    def __init__(self):
        self.calls = self.det = 0

    def __call__(self, *a, **kw):
        self.calls += 1
        self.det += int(kw.get("use_det", True))
        return engine(*a, **kw)


def samples():
    rng = np.random.default_rng(int(os.environ.get("SUBWINK_SEED", 270)))
    for name, lines, color, size in [
        ("pan", ["Open the door."] * 8, "white", 27),
        (
            "timer",
            ["Wait for 30 seconds."] * 3 + ["Wait for 31 seconds."] * 3,
            "yellow",
            24,
        ),
        (
            "small",
            ["Follow me!", "Follow me!", "Go!", "Go!", "No!", "No!"],
            "white",
            17,
        ),
        (
            "pair",
            ["Stay here.\nWait for me."] * 3 + ["Stay here.\nWait for him."] * 3,
            "white",
            23,
        ),
        ("flash", ["Watch out!"] * 4 + [""] * 3, "white", 26),
        ("color", ["Take cover!"] * 3, "#63f0ff", 25),
        ("dark", ["Come back."] * 3, "black", 25),
        (
            "scene",
            [
                "We have to leave.",
                "We have to leave!",
                "We have to leave?",
                "Run!",
                "Stop!",
            ],
            "white",
            24,
        ),
    ]:
        w, h = 800, 112
        bg = cv2.resize(
            rng.integers(0, 256, (10, 90, 3), dtype=np.uint8),
            (w + 300, h),
            interpolation=cv2.INTER_CUBIC,
        )
        for i, text in enumerate(lines):
            frame = bg[:, i * 26 : i * 26 + w].copy()
            if name == "flash":
                frame = cv2.add(frame, (i % 2) * 75)
            if name == "dark":
                frame = cv2.add(frame, 130)
            if name == "pan":
                cv2.circle(frame, (70 + i * 21, 52), 22, (252, 252, 252), -1)
            pic = Image.fromarray(frame)
            if text:
                ImageDraw.Draw(pic).multiline_text(
                    (400, 56),
                    text,
                    font=ImageFont.truetype(fontfile, size),
                    fill=color,
                    stroke_width=2,
                    stroke_fill="white" if color == "black" else "black",
                    anchor="mm",
                    align="center",
                    spacing=6,
                )
            yield name, text.replace("\n", " "), cv2.cvtColor(
                np.array(pic), cv2.COLOR_RGB2BGR
            )


def run(mode):
    meter = Meter()
    prev = None
    report = []
    for name, expected, img in samples():
        if name != prev:
            reader = Adaptive(meter, mode, "en", False)
            prev = name
        t = time.perf_counter()
        result, confidence = reader.read(img, join_ocr_lines)
        ms = (time.perf_counter() - t) * 1000
        report.append((name, expected, result, round(confidence, 3), round(ms, 2)))
        print(*report[-1], flush=True)
    a = [r[-1] for r in report]
    print(
        "Summary",
        mode,
        len(a),
        sum(r[1] == r[2] for r in report),
        "exact, calls",
        meter.calls,
        "det",
        meter.det,
        "median",
        statistics.median(a),
        "p95",
        np.percentile(a, 95),
        "mean",
        statistics.mean(a),
    )


if __name__ == "__main__":
    engine(next(samples())[2], use_cls=False)
    run(sys.argv[1])
