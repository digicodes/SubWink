# SPDX-License-Identifier: GPL-3.0-only
import os, tempfile, unittest, time
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from unittest.mock import Mock, patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from providers import Session, repair
from subtitle_tools import Roller, garble
from main import MainWindow, CaptureRegion, OcrWorker, TranslationWorker

class Engines(unittest.TestCase):
    def test_echo(self):
        self.assertEqual(repair("F Flynn R Rider?"),"Flynn Rider?")
        self.assertEqual(repair("A Apple I Imagine R. Rider"),"A Apple I Imagine R. Rider")
    def test_garble(self):
        self.assertGreater(garble('rnl vvvvt rrrr'),garble("Where is my satchel?"))
    def test_roll(self):
        r=Roller()
        r.feed("One two three four",1)
        self.assertEqual(r.feed("three four five six.",2),[("five six.",True)])
        self.assertEqual(r.feed("five six seven eight",3),[])
        self.assertEqual(r.tick(3.5),[("seven eight",True)])
    def test_google(self):
        send=Mock(return_value=[[['Merhaba '],['Z X Q 0 Q!']]])
        a=Session('google','Flynn Rider',transport=send)
        self.assertEqual(a.run("Hello Flynn Rider!",'en','tr',None)[0],"Merhaba Flynn Rider!")
        self.assertEqual(send.call_args.args[1],{'q':'Hello ZXQ0Q!'})
        self.assertEqual(a.run("Hello Flynn Rider!",'en','tr',None)[1],"cache")
        self.assertEqual(send.call_count,1)
    def test_deepl(self):
        send=Mock(return_value={'translations':[{'text':'Kimi?'}]})
        a=Session('deepl',secret='test:fx',transport=send)
        for i in range(5):
            a.accept(str(i),'...')
        for i in range(2):
            a.run('Who?','en','tr',None)
            a.accept('Who?','Kimi?')
        self.assertEqual(send.call_count,2)
        url,body,headers=send.call_args.args
        self.assertEqual(body['context'],'2\n3\n4\nWho?')
        self.assertTrue(url.startswith('https://api-free.deepl.com/'))
        self.assertNotIn('test:fx',url)
    def test_local_ai(self):
        msg={'message':{'content':'Kapıyı aç.'}}
        for name,data in [('ollama',msg),('studio',{'choices':[msg]})]:
            send=Mock(return_value=data)
            a=Session(name,model='local',transport=send)
            a.accept('Come in!', 'İçeri gel!')
            self.assertEqual(a.run('Open the door.','en','tr',None)[0],'Kapıyı aç.')
            url,body=send.call_args.args
            self.assertTrue(url.startswith('http://127.0.0.1:'))
            self.assertEqual(body['messages'][-2]['content'],'İçeri gel!')
    def test_offline(self):
        send=Mock()
        a=Session('argos','Blondie=Sarışın',transport=send)
        self.assertEqual(a.run('Blondie!','en','tr',None)[0],'Sarışın!')
        with self.assertRaises(ValueError):
            a.run('Wait, Blondie!','en','tr',lambda line:('Bekle!', 'fake'))
        send.assert_not_called()
    def test_error(self):
        send=Mock(return_value=[])
        a=Session('google',transport=send)
        for _ in range(2):
            with self.assertRaises(ValueError):
                a.run('bad','en','tr',None)
        self.assertEqual(send.call_count,2)

class Panel(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        cfg=QSettings(d.name+'/prefs.ini',QSettings.Format.IniFormat)
        with patch('main.preferences',return_value=cfg),patch('main.desktop.win',False):
            self.w=MainWindow()
        self.addCleanup(self.w.close)
        self.w.region=CaptureRegion(0,0,500,120)
    def test_late(self):
        w=self.w
        w.current=w.busy=(1,time.monotonic()-4,'old','test')
        w.done('old','tr','eski','test')
        self.assertEqual(w.overlay.label.text(),'')
        self.assertFalse(w.router.history)
    def test_revalidated(self):
        w=self.w
        started=time.monotonic()-3
        w.ocr_worker=Mock(interval=.08,confirmed=(started,time.monotonic()))
        w.current=w.busy=(1,started,'current','test')
        w.done('current','tr','güncel','test')
        w.ocr_worker=None
        self.assertEqual(w.overlay.label.text(),'güncel')
    def test_replaced(self):
        w=self.w
        w.busy=(1,time.monotonic(),'first','test')
        w.current=(1,time.monotonic(),'next','test')
        w.done('first','tr','ilk','test')
        self.assertNotEqual(w.overlay.label.text(),'ilk')
        self.assertFalse(w.router.history)
    def test_raw_and_online(self):
        w=self.w
        self.assertEqual(w.engine.currentData(),'argos')
        def sample(worker):
            worker.text_detected.emit('Where is my bag?',time.monotonic(),'test')
            worker.halt.wait(2)
        for code,expected in [('raw','Where is my bag?'),('google','Çantam nerede?')]:
            with patch.object(TranslationWorker,'_model') as model, patch.object(OcrWorker,'run',sample),patch('providers.Transport.__call__',return_value=[[['Çantam nerede?']]]) as send:
                w.engine.setCurrentIndex(w.engine.findData(code))
                w.start.click()
                for _ in range(100):
                    QTest.qWait(10)
                    if w.overlay.label.text()==expected: break
                self.assertEqual(w.overlay.label.text(),expected)
                self.assertEqual(send.call_count,int(code=='google'))
                model.assert_not_called()
                w.stop()
                for _ in range(50):
                    QTest.qWait(10)
                    if not w.running(): break
    def test_keys(self):
        w=self.w
        w.api.setText('SECRET_TEST')
        w.save_config()
        self.assertTrue(all('SECRET_TEST' not in str(w.cfg.value(k)) for k in w.cfg.allKeys()))
    def test_clear_if_next_ocr_stalls(self):
        w=self.w
        worker=OcrWorker(w.region,.08,'motion','en',False)
        w.ocr_worker=worker
        worker.missing.connect(w.check_gap)
        try:
            w.overlay.set_text("Önceki satır")
            now=time.monotonic()
            w.current=w.busy=(1,now,'previous','test')
            worker.confirmed=(now-.2,now-.1)
            worker.missing.emit(now)
            QTest.qWait(260)
            self.assertEqual(w.overlay.label.text(),'')
            self.assertTrue(worker.recheck.is_set())
            w.done('previous','tr','geç cevap','test')
            self.assertEqual(w.overlay.label.text(),'')
        finally:
            w.ocr_worker=None
    def test_brief_flash(self):
        w=self.w
        worker=OcrWorker(w.region,.08,'motion','en',False)
        w.ocr_worker=worker
        worker.missing.connect(w.check_gap)
        try:
            w.overlay.set_text("Güncel")
            now=time.monotonic()
            worker.missing.emit(now)
            worker.confirmed=(now-.2,now+.08)
            QTest.qWait(260)
            self.assertEqual(w.overlay.label.text(),"Güncel")
        finally:
            w.ocr_worker=None

    def test_replay_bypasses_stale_work(self):
        w=self.w
        worker=OcrWorker(w.region,.08,'motion','en',False)
        worker.text_detected.connect(w.submit)
        w.ocr_worker=worker
        try:
            w.src.setCurrentIndex(w.src.findData('en'))
            w.display_cache['Hello!']='Merhaba!'
            stale=w.line_cancel
            w.current=w.busy=(2,time.monotonic(),'old','test')
            worker.text_detected.emit('Hello!',time.monotonic(),'test')
            self.assertTrue(stale.is_set())
            self.assertEqual(w.overlay.label.text(),'Merhaba!')
            w.done('old','tr','Eski','test')
            self.assertEqual(w.overlay.label.text(),'Merhaba!')
            self.assertIsNone(w.pending)
        finally:
            w.ocr_worker=None
