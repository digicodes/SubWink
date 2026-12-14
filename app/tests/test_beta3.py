# SPDX-License-Identifier: GPL-3.0-only
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import tempfile
import unittest
from unittest.mock import Mock,patch
import numpy as np
import cv2
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from main import MainWindow, CaptureRegion, TranslationWorker, OcrWorker
from local_engine import CaptionModel
from motion import MotionReader
from recognition import CaptionTracker, Adaptive
from vision import caption_boxes, join_ocr_lines

def item(x,y,w,h,text):
    return ([(x,y),(x+w,y+h)],text,.96)

class Selection(unittest.TestCase):
    def test_hud(self):
        a=item(0,0,60,18,'Score 10')
        b=item(100,160,260,32,'Where are we')
        c=item(170,202,120,32,'going?')
        self.assertEqual(join_ocr_lines(caption_boxes([a,b,c,b])),'Where are we going?')
    def test_grid(self):
        grid=[item(i*280,j*45,100,26,t) for i,t in enumerate(['abc','xyz','def']) for j in range(2)]
        self.assertFalse(caption_boxes(grid))
        a=Adaptive(lambda *args,**kw:(grid,None),'general','en',False)
        self.assertEqual(len(a.read(np.zeros((300,800,3),np.uint8),join_ocr_lines)[0].split()),6)
    def test_colors(self):
        for col in [(255,215,0),(0,145,255)]:
            m=np.full((86,410,3),35,np.uint8)
            for x,color in [(20,(255,255,255)),(66,col)]:
                for fg,width in [((0,0,0),6),(color,2)]:
                    cv2.putText(m,'Go',(x,42),0,.8,fg,width)
            reader=Mock()
            reader._recognize.return_value=('Go Go',.98)
            result=MotionReader(reader).read(m)
            self.assertGreater(result[0][0][1][0],90)
    def test_jitter(self):
        t=CaptionTracker(.08)
        s="Where did you go?"
        self.assertEqual(t.update(s,.98,0),s)
        for i,v in enumerate(["Where did you go ?", "Where did you", "Where did you qo?",s.upper()]):
            self.assertIsNone(t.update(v,.98,.08*(i+1)))
        self.assertEqual(t.update("Where did you go 2?",.98,.45),"Where did you go 2?")
    def test_incoming_second_row(self):
        t=CaptionTracker(.08)
        first="Please take a look at the"
        full=first+" next page."
        self.assertIsNone(t.update(first,.98,0))
        self.assertEqual(t.update(full,.98,.08),full)
        self.assertIsNone(t.update(first,.99,.16))
        self.assertIsNone(t.update(full,.98,.24))

    def test_real_edit(self):
        t=CaptionTracker(.08)
        t.update("Get the ball",.98,0)
        self.assertIsNone(t.update("Get the bell",.98,.1))
        self.assertEqual(t.update("Get the bell",.98,.2),"Get the bell")

class Language(unittest.TestCase):
    def setUp(self):
        self.m=CaptionModel.__new__(CaptionModel)
        self.m.source,self.m.target='en','tr'
        self.m.fast,self.m.standard=Mock(),Mock()
    def test_mixed(self):
        self.m._infer=Mock(side_effect=['Arkadaşım waiting burada.', 'Arkadaşım burada bekliyor.'])
        self.assertEqual(self.m.translate('My friend is waiting here')[0],'Arkadaşım burada bekliyor.')
    def test_name(self):
        self.assertTrue(self.m._acceptable('Where is Light Yagami?', 'Light Yagami nerede?'))
    def test_split(self):
        self.m._infer=Mock(return_value='Watch şimdi. Learn sonra.')
        self.m.standard.translate.side_effect=['Şimdi izle.', 'Sonra öğren.']
        self.assertEqual(self.m.translate('Watch now. Learn later.')[0],'Şimdi izle. Sonra öğren.')
    def test_reject(self):
        self.m._infer=Mock(return_value='You burada.')
        self.m.standard.translate.return_value='You burada.'
        with self.assertRaises(ValueError):
            self.m.translate('You are here.')

class Sessions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        cfg=QSettings(d.name+'/test.ini',QSettings.Format.IniFormat)
        with patch('main.preferences',return_value=cfg),patch('main.desktop.win',False):
            self.w=MainWindow()
        self.addCleanup(self.w.close)
    def test_idle(self):
        w=self.w
        with patch.object(TranslationWorker,'_model') as model,patch.object(OcrWorker,'start') as start:
            w.languages()
            w.finish_pick(CaptureRegion(0,0,300,120))
            QTest.qWait(155)
            model.assert_not_called()
            start.assert_not_called()
            self.assertFalse(w.running())
            self.assertIsNone(w.last_prep)
    def test_cancel(self):
        w=self.w
        w.region=CaptureRegion(0,0,300,120)
        with patch.object(TranslationWorker,'_model') as model,patch.object(OcrWorker,'start') as start:
            w.begin()
            w.stop()
            QTest.qWait(155)
            start.assert_not_called()
            model.return_value.translate.assert_not_called()
    def test_old_result(self):
        w=self.w
        w.current=w.busy=(1,0,'hello','reader')
        w.stop()
        w.done('hello','tr','eski sonuç','fake')
        self.assertNotIn('eski',w.overlay.label.text())
        self.assertIsNone(w.busy)
    def test_pipeline(self):
        import time
        w=self.w
        w.region=CaptureRegion(0,0,300,120)
        def sample(worker):
            t=CaptionTracker(.08)
            for line in ('Stay right here.', 'Stay right here', 'Stay right', 'Stay right here.'):
                now=time.monotonic()
                v=t.update(line,.98,now)
                if v is not None:
                    worker.text_detected.emit(v,now,'sample')
            worker.halt.wait(3)
        with patch.object(TranslationWorker,'_model') as model,patch.object(OcrWorker,'run',sample):
            model.return_value.translate.return_value=('Burada kal.', 'sample')
            w.start.click()
            for _ in range(100):
                QTest.qWait(15)
                if w.overlay.label.text()=='Burada kal.':
                    break
            self.assertEqual(w.overlay.label.text(),'Burada kal.')
            self.assertEqual(model.return_value.translate.call_count,1)
            w.start.click()
            for _ in range(50):
                QTest.qWait(10)
                if not w.running():
                    break
            self.assertFalse(w.running())
            self.assertNotIn('Burada kal.',w.overlay.label.text())
