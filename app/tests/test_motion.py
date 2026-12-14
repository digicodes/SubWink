# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock
import cv2
import numpy as np
from recognition import Adaptive, CaptionTracker
from motion import MotionReader
from vision import join_ocr_lines


def frame(lines=("Go now!",), bg=30, dark=False):
    m = np.full((106, 410, 3), bg, dtype=np.uint8)
    # Keep antialiasing independent of the background in this reuse test.
    for i, line in enumerate(lines):
        for value, width in ((255 if dark else 0, 6), (0 if dark else 255, 2)):
            cv2.putText(
                m,
                line,
                (35, 35 + 45 * i),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (value,) * 3,
                width,
                cv2.LINE_8,
            )
    return m


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.model = Mock()
        self.model._recognize.return_value = ("Test", 0.98)
        self.reader = MotionReader(self.model)

    def test_reuse_and_refresh(self):
        self.assertTrue(self.reader.read(frame()))
        for i in range(10):
            moved = frame()
            moved[:, 200:] = 40 + i
            self.reader.read(moved)
            self.assertEqual(self.reader.hits, 1)
        self.reader.read(frame())
        self.assertEqual(self.model._recognize.call_count, 2)

    def test_one_line_changed(self):
        self.assertEqual(len(self.reader.read(frame(("Go now!", "Time 12")))), 2)
        self.reader.read(frame(("Go now!", "Time 13")))
        self.assertEqual(self.reader.hits, 1)
        self.assertEqual(self.model._recognize.call_count, 3)

    def test_light_background(self):
        self.assertTrue(self.reader.read(frame(bg=230, dark=True)))

    def test_blank_resets(self):
        self.reader.read(frame())
        self.assertIsNone(self.reader.read(frame(())))
        self.reader.read(frame())
        self.assertEqual(self.reader.hits, 0)

    def test_fallback(self):
        def engine(img, use_cls=False, use_det=True):
            if not use_det:
                return [("No", 0.45)], None
            return [([(0, 0), (75, 0), (75, 25), (0, 25)], "Full", 0.92)], None

        a = Adaptive(engine, "motion", "en", False)
        self.assertEqual(a.read(frame(), join_ocr_lines)[0], "Full")

    def test_repeat_words_and_order(self):
        item = lambda x, y, t: ([(x, y), (x + 10, y + 12)], t, 0.97)
        self.assertEqual(
            join_ocr_lines([item(15, 0, "go"), item(1, 25, "now"), item(0, 1, "go")]),
            "go go now",
        )

    def test_tiny(self):
        for w, h in [(1, 1), (96, 2), (2, 100), (23, 36)]:
            self.assertIsNone(self.reader.read(np.zeros((h, w, 3), np.uint8)))


class StabilityTests(unittest.TestCase):
    def setUp(self):
        self.tracker = CaptionTracker(0.08)

    def test_immediate(self):
        for i, text in enumerate(["Time 30", "Time 31", "Go!", "Go?", "Go.", "GO."]):
            self.assertEqual(self.tracker.update(text, 0.97, i * 0.08), text)

    def test_noise(self):
        self.assertIsNone(self.tracker.update("noise", 0.29, 0))
        self.assertIsNone(self.tracker.update("Hello", 0.64, 0.08))
        self.assertEqual(self.tracker.update("Hello", 0.65, 0.16), "Hello")
        self.assertIsNone(self.tracker.update("Hello", 0.99, 0.24))

    def test_dropouts(self):
        self.tracker.update("Here", 0.99, 0)
        self.assertIsNone(self.tracker.update("", 0, 0.12))
        self.assertIsNone(self.tracker.update("Here", 0.99, 0.2))
        self.assertEqual(self.tracker.update("", 0, 0.61), "")
        self.assertIsNone(self.tracker.update("", 0, 0.7))

    def test_fade_out(self):
        self.tracker.update("Follow me", 0.98, 0)
        self.assertIsNone(self.tracker.update("Follow", 0.82, 0.1))
        self.assertEqual(self.tracker.update("Follow", 0.82, 0.2), "Follow")

class ExactFrameTests(unittest.TestCase):
    def setUp(self):
        self.reader=Adaptive(Mock(),"motion","en",False)
        self.reader._scan=Mock(return_value=("Wait 1!",.98))
        self.image=frame(("Wait 1!",))

    def read(self):
        return self.reader.read(self.image,join_ocr_lines)

    def test_mutable_capture(self):
        self.read()
        self.read()
        self.assertEqual(self.reader._scan.call_count,1)
        for line in ("Wait 2!", "Wait 2?"):
            self.image[:]=frame((line,))
            self.reader._scan.return_value=(line,.99)
            self.assertEqual(self.read()[0],line)
        self.image[10,10,2]+=1
        self.read()
        self.assertEqual(self.reader._scan.call_count,4)

    def test_periodic_refresh(self):
        for _ in range(12):
            self.read()
        self.assertEqual(self.reader._scan.call_count,2)

    def test_low_score(self):
        self.reader._scan.return_value=("Walt",.58)
        self.read()
        self.read()
        self.assertEqual(self.reader._scan.call_count,2)

    def test_black(self):
        self.image.fill(0)
        self.assertEqual(self.read()[0],"")
        self.reader._scan.assert_not_called()
        self.image[0,0,1]=1
        self.read()
        self.reader._scan.assert_called_once()

    def test_capture_channels(self):
        src=np.random.default_rng(8).integers(0,256,(130,440,4),dtype=np.uint8)
        dst=np.empty_like(src[:,:,:3],order='C')
        out=cv2.cvtColor(src,cv2.COLOR_BGRA2BGR,dst=dst)
        self.assertTrue(np.array_equal(out,src[:,:,:3]))
        self.assertIs(out,dst)
