# SPDX-License-Identifier: GPL-3.0-only
import os
import unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from overlay import SubtitleOverlay

SAMPLE = ("WATCH LEARN TEST, alt başlıklarla ilgili bilginizi, bir kişiye sunduğunuzda "
          "size ne zaman gönderirsiniz? Bir Tren, en son derece yeteneklerimi "
          "kınayan bir kurs. Bu sadece tüm köpekler annecikler değil.")


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = SubtitleOverlay()
        self.w.show()
        self.addCleanup(self.w.close)

    def check(self, width, height, size, text, overflow=False):
        self.w.resize(width,height)
        self.w.set_font_size(size)
        self.w.set_text(text)
        self.app.processEvents()
        self.w.grab()
        c=self.w.label
        self.assertEqual(c.text(),text)
        self.assertEqual(c.truncated,overflow)
        self.assertTrue(c.lines)
        self.assertLessEqual(c.used_height,c.height()-4)
        self.assertLessEqual(c.fitted,size)
        for idx in range(c.lines.lineCount()):
            line=c.lines.lineAt(idx)
            self.assertLessEqual(line.y()+line.height(),c.height()-4)
            self.assertLessEqual(line.naturalTextWidth(),c.width()-5.9)
        if not overflow:
            self.assertEqual(c.lines.text(),text.replace('\n','\u2028'))
        return c.fitted

    def test_three_lines(self):
        for width,height in [(1540,220),(1024,145),(768,110),(560,130)]:
            self.check(width,height,48,SAMPLE)

    def test_restore(self):
        self.assertLess(self.check(560,130,48,SAMPLE),48)
        self.assertEqual(self.check(560,130,48,'Şimdi!'),48)

    def test_manual_breaks(self):
        self.check(500,95,42,'Üç satır\nİkinci satır\nÇağrı, güç, yaş, p, g, y')
        self.assertEqual(self.w.label.lines.lineCount(),3)

    def test_long_word(self):
        self.check(500,110,30,'öğreniyorum'*10)

    def test_extreme(self):
        self.check(220,72,48,SAMPLE*3,True)
        self.assertTrue(self.w.label.lines.text().endswith('…'))
        self.check(1250,240,24,SAMPLE*3)
