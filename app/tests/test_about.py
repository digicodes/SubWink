# SPDX-License-Identifier: GPL-3.0-only
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import tempfile, unittest
from unittest.mock import patch
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QPushButton
from main import MainWindow

class About(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        cfg=QSettings(d.name+'/prefs.ini',QSettings.Format.IniFormat)
        with patch('main.preferences',return_value=cfg),patch('main.desktop.win',False):
            self.w=MainWindow()
        self.addCleanup(self.w.close)
    def test_notices(self):
        w=self.w
        self.assertEqual(w.tabs.tabText(2),'About')
        w.ui_lang.setCurrentIndex(w.ui_lang.findData('tr'))
        self.assertEqual(w.tabs.tabText(2),'Hakkında')
        w.tabs.setCurrentIndex(2)
        results=[]
        def inspect():
            d=self.app.activeModalWidget()
            for box in d.findChildren(QPlainTextEdit):
                if box.isReadOnly():
                    results.append(box.toPlainText())
            d.reject()
        QTimer.singleShot(20,inspect)
        w.licenses_button.click()
        self.assertEqual(len(results),4)
        for phrase in ['EkranCeviri contributors','GNU GENERAL PUBLIC LICENSE','RapidOCR','DigiCodes']:
            self.assertIn(phrase,' '.join(results))
        self.assertFalse(w.running())
    def test_links(self):
        with patch.object(self.w,'visit') as visit:
            for b in self.w.tabs.widget(2).findChildren(QPushButton):
                if b.text() in ('GitHub','Support DigiCodes'):
                    b.click()
            self.assertEqual({c.args[0] for c in visit.call_args_list},
               {'https://buymeacoffee.com/digicodes','https://github.com/digicodes/SubWink'})
