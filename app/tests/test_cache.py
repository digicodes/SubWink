# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock
from caption_cache import CaptionCache


class TestCache(unittest.TestCase):
    def setUp(self):
        self.cache = CaptionCache()
        self.model = Mock()
        self.model.return_value.translate.return_value = ("Bekle.", "CTranslate2")

    def run_line(self, text, src="en", dst="tr", mode="auto"):
        return self.cache.translate(src, dst, mode, text, self.model)

    def test_repeat(self):
        self.run_line("Wait here.")
        self.model.return_value.translate.return_value = ("Gel.", "Argos")
        self.run_line("Come.")
        self.assertEqual(self.run_line(" Wait\n here. "), ("Bekle.", "cache"))
        self.assertEqual(self.model.call_count, 2)

    def test_isolation(self):
        for text in ("Wait 1", "Wait 2", "Wait 2?", "wait 2"):
            self.run_line(text)
        self.run_line("Wait 1", src="de")
        self.run_line("Wait 1", dst="fr")
        self.run_line("Wait 1", mode="quality")
        self.assertEqual(self.model.call_count, 7)

    def test_failure(self):
        self.model.return_value.translate.side_effect = [ValueError(), ("", "Argos"), ("Wait", "Argos"), ("Bekle", "Argos")]
        with self.assertRaises(ValueError):
            self.run_line("Wait")
        for _ in range(3):
            self.run_line("Wait")
        self.assertEqual(self.run_line("Wait"), ("Bekle", "cache"))

    def test_capacity(self):
        for i in range(512):
            self.run_line(str(i))
        self.assertEqual(self.run_line("0")[1], "cache")
        self.run_line("512")
        self.assertEqual(self.run_line("0")[1], "cache")
        self.assertNotEqual(self.run_line("1")[1], "cache")

    def test_new_session(self):
        self.run_line("Wait")
        self.cache = CaptionCache()
        self.assertNotEqual(self.run_line("Wait")[1], "cache")

    def test_large(self):
        for _ in range(2):
            self.run_line("a"*513)
        self.model.return_value.translate.return_value = ("x"*1025, "Argos")
        for _ in range(2):
            self.run_line("Wait")
        self.assertEqual(self.model.call_count, 4)
