# SPDX-License-Identifier: GPL-3.0-only
import unittest
import threading
from unittest.mock import Mock
from types import SimpleNamespace
import numpy as np
from local_engine import CaptionModel
from motion import yellow_strokes, mostly_white
from recognition import CaptionTracker


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.m = CaptionModel.__new__(CaptionModel)
        self.m.source, self.m.target = 'en', 'tr'
        self.m.standard = Mock()
        self.m.fast = Mock()
        self.m._infer = Mock()

    def test_cancel_before_retry(self):
        cancel = threading.Event()
        def slow(text,beam):
            cancel.set()
            return text
        self.m._infer.side_effect = slow
        with self.assertRaises(InterruptedError):
            self.m.translate("Try again", "auto", cancel)
        self.assertEqual(self.m._infer.call_count,1)
        self.assertIsNotNone(self.m.fast)
        self.m.standard.translate.assert_not_called()

    def test_batch_retry(self):
        self.m._infer.return_value = "Go now! Wait here."
        self.m.pkg = SimpleNamespace(tokenizer=SimpleNamespace(
            encode=str.split, decode=' '.join), target_prefix='tr')
        self.m.fast.translate_batch.return_value = [
            SimpleNamespace(hypotheses=[['tr','Git!']]),
            SimpleNamespace(hypotheses=[['tr','Burada','bekle.']])]
        self.assertEqual(self.m.translate("Go now! Wait here.","auto")[0],
                         "Git! Burada bekle.")
        self.m._infer.assert_called_once_with("Go now! Wait here.",1)
        self.m.fast.translate_batch.assert_called_once()
        self.m.standard.translate.assert_not_called()

    def test_quality_preserved(self):
        self.m._infer.return_value="Sabah oldu."
        self.m.translate("It is morning.", "quality")
        self.m._infer.assert_called_once_with("It is morning.",4)

    def test_yellow_specular_highlight(self):
        f=np.zeros((100,500,3),np.uint8)
        f[10:17,30:38]=(0,230,255)
        self.assertFalse(mostly_white(f,yellow_strokes(f)))
        for x in range(50,450,10):
            f[35:66,x:x+5]=255
        self.assertTrue(mostly_white(f,yellow_strokes(f)))

    def test_clear_comma(self):
        t=CaptionTracker(.08)
        line="I wanted to tell you something,"
        self.assertEqual(t.update(line,.98,0),line)
        self.assertIsNone(CaptionTracker(.08).update(line,.73,0))
