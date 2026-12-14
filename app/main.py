from __future__ import annotations

import sys

# Modified 2026-12-14 by DigiCodes for the GPL-3.0-only edition.
# The original code retains the MIT notice in NOTICE-MIT.txt.
if __name__ == "__main__" and sys.argv[1:] == ["--license"]:
    from pathlib import Path
    folder = Path(__file__).resolve().parent
    for document in ("NOTICE.txt", "NOTICE-MIT.txt", "LICENSE"):
        print((folder / document).read_text(encoding="utf-8"))
    raise SystemExit(0)

import json
import desktop
from providers import Session, repair
from subtitle_tools import Roller, garble
from PySide6.QtWidgets import QLineEdit, QPlainTextEdit
from caption_cache import CaptionCache
from recognition import Adaptive, CaptionTracker
from PySide6.QtCore import QSettings
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QTabWidget, QFrame, QGridLayout, QCheckBox, QSpinBox,
    QScrollArea, QSlider)
import threading
import time
import os
from collections import deque, OrderedDict
from dataclasses import dataclass

import numpy as np
from vision import join_ocr_lines

os.environ.setdefault("ARGOS_CHUNK_TYPE", "MINISBD")


from local_engine import CaptionModel
from overlay import SubtitleOverlay
from PySide6.QtCore import QTimer, QObject, QPoint, QRect, Qt, QThread, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QRubberBand,
    QVBoxLayout,
    QWidget,
)
APP_NAME = "SubWink"
VERSION = "1.2.0b3"


def preferences():
    settings = QSettings(APP_NAME, "Desktop")
    if not settings.contains("migrated"):
        previous = QSettings("EkranCeviri", "Desktop")
        for name in ("src", "dst", "mode", "rate", "speed", "dual", "font",
                     "alpha", "overlay", "shortcutsV1"):
            if previous.contains(name) and not settings.contains(name):
                settings.setValue(name, previous.value(name))
        settings.setValue("migrated", True)
        settings.sync()
    return settings


LANGUAGES = [
    ("Türkçe", "tr"),
    ("English", "en"),
    ("Deutsch", "de"),
    ("Français", "fr"),
    ("Español", "es"),
    ("Italiano", "it"),
    ("Português", "pt"),
    ("Русский", "ru"),
    ("日本語", "ja"),
    ("한국어", "ko"),
    ("中文", "zh-CN"),
    ("العربية", "ar"),
]


@dataclass
class CaptureRegion:
    left: int
    top: int
    width: int
    height: int

    def as_dict(self) -> dict[str, int]:
        return {
            "left": self.left,
            "top": self.top,
            "width": self.width,
            "height": self.height,
        }


class RegionPicker(QWidget):
    region_selected = Signal(object)
    cancelled = Signal()

    def __init__(self, screen_geometry: QRect) -> None:
        super().__init__(None)
        self.setGeometry(screen_geometry)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.origin = QPoint()
        self.rubber_band = QRubberBand(QRubberBand.Shape.Rectangle, self)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 90))
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(
            24,
            42,
            getattr(self,"hint","Altyazı alanını fareyle seç. Vazgeçmek için Esc tuşuna bas."),
        )

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            self.close()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        self.origin = event.position().toPoint()
        self.rubber_band.setGeometry(QRect(self.origin, self.origin))
        self.rubber_band.show()

    def mouseMoveEvent(self, event) -> None:
        self.rubber_band.setGeometry(
            QRect(self.origin, event.position().toPoint()).normalized()
        )

    def mouseReleaseEvent(self, _event) -> None:
        selected = self.rubber_band.geometry().normalized()
        if selected.width() < 80 or selected.height() < 24:
            self.cancelled.emit()
            self.close()
            return
        global_rect = QRect(self.geometry().topLeft() + selected.topLeft(), selected.size())
        self.region_selected.emit(
            CaptureRegion(
                round(global_rect.x() * self.devicePixelRatioF()),
                round(global_rect.y() * self.devicePixelRatioF()),
                round(global_rect.width() * self.devicePixelRatioF()),
                round(global_rect.height() * self.devicePixelRatioF()),
            )
        )
        self.close()


class OcrWorker(QThread):
    text_detected = Signal(str, float, str)
    missing = Signal(float)
    failed = Signal(str)

    def __init__(self, region, interval, mode, language, dual):
        super().__init__()
        self.region,self.interval,self.mode=region,interval,mode
        self.language,self.dual=language,dual
        self.raw_mode = False
        self.scroll = False
        self.confirmed = None
        self.halt = threading.Event()
        self.recheck = threading.Event()

    def stop(self):
        self.halt.set()

    def run(self):
        try:
            import cv2
            from mss import mss
            import onnxruntime as ort
            if hasattr(ort,"disable_telemetry_events"):
                ort.disable_telemetry_events()
            from rapidocr_onnxruntime import RapidOCR
            if self.halt.is_set():
                return
            try:
                # Do not enlarge a thin subtitle strip to 736 pixels in height.
                engine = RapidOCR(det_limit_type="max" if self.mode == "motion" else "min", intra_op_num_threads=3,
                                  inter_op_num_threads=1)
            except (TypeError,ValueError,KeyError):
                engine = RapidOCR()
            with mss() as capture:
                reader=Adaptive(engine,self.mode,self.language,self.dual)
                tracker = CaptionTracker(self.interval)
                roller = Roller() if self.scroll else None
                bounds = self.region.as_dict()
                img = None
                while not self.halt.is_set():
                    started = time.monotonic()
                    img=cv2.cvtColor(np.asarray(capture.grab(bounds)), cv2.COLOR_BGRA2BGR, dst=img)
                    text,score=reader.read(img,join_ocr_lines)
                    now = time.monotonic()
                    if not self.raw_mode and self.language in ('en','auto'):
                        text = repair(text)
                        noise = garble(text)
                        if noise > .15 and len(text.split()) >= 3:
                            score = min(score, .45 if noise >= .6 else .7)
                    if self.recheck.is_set():
                        self.recheck.clear()
                        tracker=CaptionTracker(self.interval)
                        if roller:
                            roller.reset()
                    change = tracker.update(text, score, now)
                    if tracker.misses==1 and tracker.last and not self.raw_mode:
                        self.missing.emit(now)
                    if self.raw_mode and text.strip() and text != getattr(self,'_raw_previous',None):
                        change = text
                    if self.raw_mode:
                        if text.strip():
                            self._raw_previous=text
                        elif getattr(self,'_raw_previous',None):
                            self._raw_previous=None
                            change=''
                    if change is not None:
                        self.confirmed = (started, now) if change else None
                    elif self.confirmed and not tracker.misses and not tracker.candidate:
                        self.confirmed = (self.confirmed[0], now)
                    if roller:
                        if change == '':
                            roller.reset()
                        else:
                            chunks = roller.feed(change,now) if change else roller.tick(now)
                            change = chunks[-1][0] if chunks else None
                    if change is not None and not self.halt.is_set():
                        self.text_detected.emit(change, started, reader.name)
                    interval = self.interval
                    if tracker.misses > 6:
                        interval = max(interval, .105 if self.mode == 'motion' else .18)
                    self.halt.wait(max(.001,interval-(time.monotonic()-started)))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if 'reader' in locals() and reader.extra and reader.extra.loop:
                reader.extra.loop.close()


class TranslationWorker(QObject):
    translated = Signal(str, str, str, str)
    failed = Signal(str, str, str)
    status = Signal(str)
    prepared = Signal(str, str, bool, str)

    def __init__(self) -> None:
        super().__init__()
        self._available_packages = None
        self._translation_routes = {}
        self._captions = CaptionCache()
        self.en=False

    @staticmethod
    def _argos_code(code: str) -> str:
        return {
            "zh-cn": "zh",
            "zh-tw": "zh",
            "pt-br": "pt",
            "en-us": "en",
            "en-gb": "en",
        }.get(code.lower(), code)

    @staticmethod
    def _language_name(code: str) -> str:
        for name, language_code in LANGUAGES:
            if language_code == code:
                return name
        return code

    @staticmethod
    def _find_model_route(source: str, target: str, packages):
        edges = {}
        for item in packages:
            edges.setdefault(item.from_code, {})[(item.from_code, item.to_code)] = item
        queue = deque([(source, [])])
        visited = {source}
        while queue:
            current, route = queue.popleft()
            if current == target:
                return route
            for pair, package_info in edges.get(current, {}).items():
                next_code = pair[1]
                if next_code not in visited:
                    visited.add(next_code)
                    queue.append((next_code, route + [package_info]))
        return None

    def _ensure_model(self, source: str, target: str):
        import argostranslate.package as argos_package
        import argostranslate.translate as argos_translate
        installed_languages = {
            language.code for language in argos_translate.get_installed_languages()
        }
        if source in installed_languages and target in installed_languages:
            try:
                translation = argos_translate.get_translation_from_codes(source, target)
                if translation is not None:
                    return translation
            except AttributeError:
                pass

        # Prefer packages already on disk. Fetching Argos' package catalogue
        # before checking local routes adds an avoidable network wait to the
        # first subtitle, even when the needed offline model is installed.
        installed = argos_package.get_installed_packages()
        route = self._find_model_route(source, target, installed)
        if route is not None:
            translation = argos_translate.get_translation_from_codes(source, target)
            if translation is not None:
                return translation

        if self._available_packages is None:
            self.status.emit("Model index…" if self.en else "Model listesi alınıyor…")
            self._available_packages = argos_package.get_available_packages()

        installed_pairs = {(pkg.from_code, pkg.to_code) for pkg in installed}
        route = self._find_model_route(
            source, target, installed + self._available_packages
        )
        if route is None:
            raise RuntimeError(
                f"{self._language_name(source)} → {self._language_name(target)}" +
                (" · Offline model unavailable." if self.en else " için çevrimdışı model bulunamadı.")
            )

        for model in route:
            pair = (model.from_code, model.to_code)
            if pair in installed_pairs:
                continue
            self.status.emit(
                ("Downloading " if self.en else "Model indiriliyor · ") +
                f"{self._language_name(model.from_code)} → {self._language_name(model.to_code)}…"
            )
            package_path = model.download()
            if package_path is None:
                raise RuntimeError("Model download failed. Check your internet connection." if self.en else "Dil modeli indirilemedi. İnternet bağlantısını kontrol et.")
            argos_package.install_from_path(package_path)
            installed_pairs.add(pair)

        installed_languages = {
            language.code for language in argos_translate.get_installed_languages()
        }
        if source not in installed_languages or target not in installed_languages:
            raise RuntimeError("The selected languages could not be installed." if self.en else "İndirilen model kaynak veya hedef dili kurmadı.")
        translation = argos_translate.get_translation_from_codes(source, target)
        if translation is None:
            raise RuntimeError("No translation route is available for this model." if self.en else "İndirilen model için çeviri yolu oluşturulamadı.")
        return translation

    def _model(self, source, target):
        pair = (source, target)
        if pair not in self._translation_routes:
            model = CaptionModel(source, target, self._ensure_model(source, target))
            if len(self._translation_routes) >= 2:
                self._translation_routes.pop(next(iter(self._translation_routes)))
            self._translation_routes[pair] = model
        return self._translation_routes[pair]

    @Slot(str, str)
    def prepare_model(self, source: str, target: str) -> None:
        source, target = self._argos_code(source), self._argos_code(target)
        try:
            if source == target:
                raise ValueError("Select different languages")
            self._model(source, target)
            self.prepared.emit(source, target, True, "")
        except Exception as exc:
            self.prepared.emit(source, target, False, str(exc))

    @Slot(object)
    def translate(self, job):
        text,target,source_choice,mode,cancel,router = job
        started = time.monotonic()
        try:
            if cancel.is_set():
                self.failed.emit(text,target,"")
                return
            source = source_choice
            if source == "auto":
                from langdetect import detect
                source = detect(text)
            source = self._argos_code(source)
            dest = self._argos_code(target)
            if source == dest:
                raise ValueError("Select a different source language." if self.en else "Kaynak ve hedef aynı görünüyor. Kaynak dilini elle seç.")
            if cancel.is_set():
                self.failed.emit(text,target,"")
                return
            result,provider = router.run(text,source,dest,
                lambda line: self._captions.translate(source,dest,mode,line,self._model,cancel))
            elapsed = round((time.monotonic()-started)*1000)
            self.translated.emit(text, target, result, f"{provider} {elapsed} ms")
        except Exception as exc:
            message = str(exc)
            if message == "unchanged_translation":
                message = ("Translation repeated the source. Check the selected region." if self.en
                           else "Çeviri kaynak metni tekrarladı. Seçili alanı kontrol et.")
            self.failed.emit(text, target, message)


class MainWindow(QMainWindow):
    translate_requested = Signal(object)
    prepare_requested = Signal(str,str)

    def __init__(self):
        super().__init__()
        self.cfg=preferences()
        self.en=self.cfg.value('panelLanguage','en')!='tr'
        self.setWindowTitle(f'{APP_NAME} {VERSION}')
        self.resize(490,min(540,QGuiApplication.primaryScreen().availableGeometry().height()-50))
        self.overlay=SubtitleOverlay()
        self.overlay.move(60,85)
        if self.cfg.contains('overlay'):
            self.overlay.restoreGeometry(self.cfg.value('overlay'))
        self.region=None
        self.ocr_worker=None
        self.session=0
        self.display_cache=OrderedDict()
        self.visible_layer=True
        self.scheduled=False
        self.cancel=threading.Event()
        self.current=self.pending=self.busy=None
        self.line_cancel=threading.Event()
        self.last_prep=None
        self.router=Session("argos")
        self.picker=None
        self.build()
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.overlay.set_text(self.t("Beklemede · Başlat’a bas","Idle · Press Start"))
        self.overlay.resize_button.setToolTip(self.t("Boyutlandırmak için tıkla","Click to resize"))
        self.overlay.show()
        self.overlay.protected=desktop.exclude(self.overlay)
        self.model_thread=QThread(self)
        self.translator=TranslationWorker()
        self.translator.en=self.en
        self.translator.moveToThread(self.model_thread)
        self.translate_requested.connect(self.translator.translate)
        self.prepare_requested.connect(self.translator.prepare_model)
        self.translator.translated.connect(self.done)
        self.translator.failed.connect(self.error)
        self.translator.prepared.connect(self.prepared)
        self.translator.status.connect(self.model_status)
        self.model_thread.finished.connect(self.translator.deleteLater)
        self.model_thread.start()
        self.keys=desktop.Shortcuts(QApplication.instance(), {
            'G':self.toggle, 'R':self.pick,
            'H':self.toggle_layer, 'L':lambda:self.lock.toggle()})
        self.bindings=self.defaults()
        try:
            saved=json.loads(self.cfg.value('shortcutsV1','{}'))
            for action in self.bindings:
                spec=saved.get(action,self.bindings[action])
                if spec is None or (isinstance(spec,list) and len(spec)==3 and
                    type(spec[0]) is int and 0<=spec[0]<16 and type(spec[1]) is int and
                    0<spec[1]<255 and isinstance(spec[2],str)):
                    self.bindings[action]=spec
        except (TypeError, ValueError, AttributeError):
            pass
        self.apply_keys(self.bindings)

    def defaults(self):
        return {code:[3,ord(code),'Ctrl+Alt+'+code] for code in self.action_names}

    def edit_key(self,code):
        self.keys.close()
        dialog=desktop.CaptureKey(self,self.action_names[code])
        proposal=self.bindings.copy()
        if dialog.exec():
            proposal[code]=dialog.binding
        dialog.deleteLater()
        self.apply_keys(proposal)

    def apply_keys(self,proposal):
        seen={}
        problem=''
        for name,spec in proposal.items():
            if spec:
                combo=tuple(spec[:2])
                if combo in seen:
                    problem=self.t('Aynı tuş iki işlemde kullanılamaz. ','Duplicate shortcut. ')+spec[2]
                    break
                seen[combo]=name
        if not problem:
            failed=self.keys.install(proposal)
            if failed and proposal!=self.bindings:
                changed=[name for name in failed if proposal[name]!=self.bindings[name]]
                if changed:
                    problem=self.t('Tuş kullanılamıyor. ','Shortcut unavailable. ')+proposal[changed[0]][2]
        if problem:
            failed=self.keys.install(self.bindings)
        else:
            self.bindings=proposal
            self.cfg.setValue('shortcutsV1',json.dumps(proposal))
            self.cfg.sync()
        for code,button in self.key_buttons.items():
            spec=self.bindings[code]
            button.setText(spec[2] if spec else self.t('Ata','Assign'))
        if failed:
            problem+=' '+self.t('Etkin değil · ','Inactive · ')+', '.join(self.action_names[n] for n in failed)
        self.key_note.setText(problem or self.t('Atamak için tuşa tıkla. Esc ile vazgeç.','Click to assign. Esc cancels.'))
        self.key_note.setStyleSheet('color:#a43455;' if problem else '')

    def t(self,tr,en):
        return en if self.en else tr

    def build(self):
        t=self.t
        self.controls={}
        self.overlay.resize_button.setAccessibleName(t("Çeviri penceresini boyutlandır","Resize translation window"))
        self.overlay.resize_button.setToolTip(t("Boyutlandırmak için tıkla","Click to resize"))
        root=QWidget()
        self.setCentralWidget(root)
        outer=QVBoxLayout(root)
        outer.setContentsMargins(18,15,18,14)
        outer.setSpacing(10)
        def label(text,role=''):
            w=QLabel(text)
            w.setObjectName(role)
            w.setWordWrap(True)
            w.setTextFormat(Qt.TextFormat.PlainText)
            return w
        def row(parent,*widgets):
            line=QHBoxLayout()
            line.setSpacing(8)
            for w in widgets:
                if w is None:
                    line.addStretch()
                else:
                    line.addWidget(w)
            parent.addLayout(line)
        def button(title,action,role=''):
            b=QPushButton(title)
            b.setObjectName(role)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked=False:action())
            return b
        def combo(name,options,default):
            c=QComboBox()
            for title,value in options:
                c.addItem(title,value)
            idx=c.findData(self.cfg.value(name,default))
            c.setCurrentIndex(idx if idx>=0 else max(0,c.findData(default)))
            c.view().setMouseTracking(True)
            c.view().viewport().setMouseTracking(True)
            self.controls[name]=c
            return c
        def check(name,text,default=False):
            c=QCheckBox(text)
            c.setChecked(self.cfg.value(name,default,type=bool))
            self.controls[name]=c
            return c
        def card(layout):
            frame=QFrame()
            frame.setObjectName('card')
            layout.addWidget(frame)
            content=QVBoxLayout(frame)
            content.setContentsMargins(15,13,15,13)
            content.setSpacing(9)
            return content
        logo=QPixmap(72,72)
        logo.fill(Qt.GlobalColor.transparent)
        painter=QPainter(logo)
        self.overlay.resize_button.brand_icon.render(painter)
        painter.end()
        QApplication.setWindowIcon(QIcon(logo))
        self.setWindowIcon(QIcon(logo))
        icon=QLabel()
        icon.setPixmap(logo.scaled(45,45,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        self.state=label(t('Hazır','Ready'),'pill')
        wordmark = QLabel("<span style='color:#29233e'>Sub</span><span style='color:#7346cf'>Wink</span>")
        wordmark.setObjectName("title")
        row(outer,icon,wordmark,label(VERSION,'muted'),None,self.state)
        self.tabs=QTabWidget()
        outer.addWidget(self.tabs,1)
        def tab(title):
            area=QScrollArea()
            area.setWidgetResizable(True)
            page=QWidget()
            area.setWidget(page)
            self.tabs.addTab(area,title)
            layout=QVBoxLayout(page)
            layout.setContentsMargins(2,12,5,4)
            layout.setSpacing(10)
            return layout
        home=tab(t('Çeviri','Translate'))
        opt=tab(t('Ayarlar','Settings'))
        c=card(home)
        self.src=combo('src',[(t('Otomatik','Detect'),'auto')]+LANGUAGES,'en')
        self.dst=combo('dst',LANGUAGES,'tr')
        grid=QGridLayout()
        c.addLayout(grid)
        grid.setColumnStretch(0,1)
        grid.setColumnStretch(2,1)
        for col,caption,widget in [(0,t('Kaynak dil','From'),self.src),(2,t('Çeviri dili','To'),self.dst)]:
            grid.addWidget(label(caption,'muted'),0,col)
            grid.addWidget(widget,1,col)
        grid.addWidget(button('⇄',self.swap),1,1)
        self.engine=QComboBox()
        for name,code in [(t("Çevrimdışı","Offline")+" · Argos","argos"),
                          ("Google Translate · "+t("çevrimiçi","online"),"google"),
                          ("DeepL · API","deepl"),("Ollama · localhost","ollama"),
                          ("LM Studio · localhost","studio"),("OCR · "+t("Ham metin","Raw text"),"raw")]:
            self.engine.addItem(name,code)
        row(c,label(t("Motor","Engine")),self.engine)
        self.api=QLineEdit()
        self.api.setEchoMode(QLineEdit.EchoMode.Password)
        self.api.setPlaceholderText("DeepL API key")
        self.model_name=QLineEdit(self.cfg.value('localModel',''))
        self.model_name.setPlaceholderText(t('Kurulu yerel model adı','Installed local model ID'))
        self.hint=label('','muted')
        for widget in (self.api,self.model_name,self.hint):
            c.addWidget(widget)
        def show_engine():
            value=self.engine.currentData()
            self.api.setVisible(value=='deepl')
            self.model_name.setVisible(value in ('ollama','studio'))
            self.speed.setEnabled(value=='argos' and not self.running())
            self.hint.setText({
                'google':t('Metin Google’a gider. Anahtarsız, gayriresmî ve sınırlanabilir.','Text goes to Google. Unofficial, may be rate limited.'),
                'deepl':t('Metin ve önceki 4 satır DeepL’e gider. API ücretli olabilir.','Text and up to 4 previous lines go to DeepL. Charges may apply.'),
                'argos':t('İlk model indirmesi internet gerektirebilir.','First model download may need internet.'),
                'raw':t('Çevirisiz OCR testi','Inspect recognized text before translation.')
            }.get(value,t('Yerel sunucuyu ve modeli başlat. Son 4 replik bağlama eklenir.','Start the local server and model. Includes up to 4 lines of history.')))
        self.show_engine=show_engine
        self.engine.currentIndexChanged.connect(show_engine)
        c=card(home)
        self.area=label(t('Henüz alan seçilmedi','No area selected'),'muted')
        self.select=button(t('Altyazı alanını seç','Select subtitles'),self.pick)
        c.addWidget(self.select)
        c.addWidget(self.area)
        c=card(home)
        self.layer_btn=check('window',t('Çeviri Penceresi','Translation Window'),True)
        self.layer_btn.setChecked(self.visible_layer)
        self.layer_btn.toggled.connect(self.set_layer)
        self.lock=check('locked',t('Kilitle','Lock'))
        self.lock.setChecked(self.overlay.locked)
        row(c,self.layer_btn,None,self.lock)
        home.addStretch()
        c=card(opt)
        c.addWidget(label(t('Görüntü ve hız','Detection and speed'),'heading'))
        self.mode=combo('mode',[(t('Hareketli','Motion'),'motion'),(t('Hassas','Fine'),'fine'),(t('Beyaz / sarı','Bright'),'auto'),(t('Genel','General'),'general')],'motion')
        self.mode.setToolTip(t('Hareketli mod, koyu veya açık konturlu altyazılar için uygundur. Satırlar eksikse Hassas modunu dene.', 'Motion works best with outlined captions. Try Fine if lines are missing.'))
        self.rate=combo('rate',[(t('Canlı','Live')+' · 80 ms','80'),('150 ms','150'),('300 ms','300'),('600 ms','600')],'80')
        self.speed=combo('speed',[(t('Otomatik','Auto'),'auto'),('Turbo','turbo'),(t('Dengeli','Balanced'),'balanced'),(t('Kalite','Quality'),'quality')],'auto')
        row(c,self.mode,self.rate)
        row(c,label(t('Çeviri modu','Translation mode')),None,self.speed)
        show_engine()
        self.dual=check('dual',t('Düşük güvende Windows OCR kullan','Use Windows OCR for uncertain text'),True)
        c.addWidget(self.dual)
        self.scroll=check('rolling',t('Kayan altyazı (canlı yayın)','Scrolling captions (streams)'))
        c.addWidget(self.scroll)
        c.addWidget(label(t('İsimler ve terimler · satır başına bir tane','Names and terms · one per line')))
        self.terms=QPlainTextEdit()
        self.terms.setPlainText(self.cfg.value('terms',''))
        self.terms.setPlaceholderText('Flynn Rider\nBlondie=Sarışın')
        self.terms.setMaximumHeight(95)
        c.addWidget(self.terms)
        c=card(opt)
        c.addWidget(label(t('Görünüm','Appearance'),'heading'))
        self.fontsize=QSpinBox()
        self.fontsize.setRange(12,48)
        self.fontsize.setSuffix(' px')
        self.fontsize.setValue(self.cfg.value('font',24,type=int))
        self.overlay.set_font_size(self.fontsize.value())
        self.fontsize.valueChanged.connect(self.overlay.set_font_size)
        row(c,label(t('Yazı boyutu','Font size')),None,self.fontsize)
        self.alpha=QSlider(Qt.Orientation.Horizontal)
        self.alpha.setRange(35,100)
        self.alpha.setValue(self.cfg.value('alpha',100,type=int))
        self.alpha.valueChanged.connect(lambda v:self.overlay.setWindowOpacity(v/100))
        self.overlay.setWindowOpacity(self.alpha.value()/100)
        percent=label(f'{self.alpha.value()}%','muted')
        self.alpha.valueChanged.connect(lambda v:percent.setText(f'{v}%'))
        row(c,label(t('Opaklık','Opacity')),self.alpha,percent)
        self.ui_lang=combo('panelLanguage',[('English','en'),('Türkçe','tr')],'en')
        row(c,label(t('Panel dili','Panel language')),None,self.ui_lang)
        self.ui_lang.currentIndexChanged.connect(self.change_panel_language)
        c=card(opt)
        row(c,label(t('Kısayollar','Shortcuts'),'heading'),None,
            button(t('Sıfırla','Reset'),lambda:self.apply_keys(self.defaults())))
        self.key_note=label('','muted')
        c.addWidget(self.key_note)
        self.action_names={
           'G':t('Başlat / Durdur','Start / Stop'),
           'R':t('Altyazı alanını seç','Select area'),
           'H':t('Çeviri Penceresi · Göster / Gizle','Show / Hide translation window'),
           'L':t('Kilitle / Kilidi aç','Lock / Unlock')}
        self.key_buttons={}
        for code,title in self.action_names.items():
            b=button('',lambda name=code:self.edit_key(name))
            b.setMinimumWidth(135)
            self.key_buttons[code]=b
            row(c,label(title),None,b)
        opt.addStretch()
        about=tab(t("Hakkında","About"))
        info=card(about)
        row(info,label("SubWink  ·  "+VERSION,"heading"),None,label("DigiCodes","eyebrow"))
        info.addWidget(label(t("OCR yereldir. Google ve DeepL seçilirse metin ilgili servise gönderilir.",
                               "OCR runs locally. Google and DeepL receive text when selected.")))
        info.addWidget(label(t("GPL-3.0-only  ·  Garanti verilmez. Önceki MIT bildirimleri korunur.",
                               "GPL-3.0-only  ·  No warranty. Earlier MIT notices are preserved."),"muted"))
        self.licenses_button=button(t("Lisanslar ve bildirimler","Licenses and notices"),self.show_licenses)
        info.addWidget(self.licenses_button)
        row(info,button("GitHub",lambda:self.visit("https://github.com/digicodes/SubWink")),
            button(t("Gönüllü destek","Support DigiCodes"),lambda:self.visit("https://buymeacoffee.com/digicodes")))
        about.addStretch()
        self.status=label(t('Hazır','Ready'),'muted')
        self.status.setMaximumHeight(48)
        outer.addWidget(self.status)
        self.start=button(t('Başlat','Start'),self.toggle,'primary')
        outer.addWidget(self.start)
        self.fixed=[self.engine,self.api,self.model_name,self.terms,self.scroll,self.ui_lang,self.src,self.dst,self.mode,self.rate,self.dual,self.speed,self.select]
        for combo in (self.src,self.dst):
            combo.currentIndexChanged.connect(self.languages)
        self.lock.toggled.connect(self.overlay.lock)
        self.setStyleSheet(STYLE)

    def visit(self,url):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        if not QDesktopServices.openUrl(QUrl(url)):
            self.status.setText(url)

    def show_licenses(self):
        from pathlib import Path
        from PySide6.QtWidgets import QDialog,QPlainTextEdit,QDialogButtonBox
        dlg=QDialog(self)
        dlg.setWindowTitle(self.t("Lisanslar ve bildirimler","Licenses and notices"))
        dlg.resize(680,460)
        layout=QVBoxLayout(dlg)
        tabs=QTabWidget()
        layout.addWidget(tabs)
        for filename,title in (("NOTICE.txt","SubWink"),("LICENSE","GPLv3"),("NOTICE-MIT.txt","MIT"),
                               ("DEPENDENCIES.md",self.t("Bileşenler","Components"))):
            box=QPlainTextEdit()
            box.setReadOnly(True)
            try:
                box.setPlainText(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
            except (OSError,UnicodeError):
                box.setPlainText(self.t("Dosya okunamadı. ","Could not read ")+filename)
            tabs.addTab(box,title)
        close=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dlg.reject)
        layout.addWidget(close)
        dlg.exec()

    def change_panel_language(self, _index):
        english = self.ui_lang.currentData() == "en"
        if english == self.en:
            return
        self.save_config()
        self.en = self.translator.en = english
        self.build()
        self.tabs.setCurrentIndex(1)
        self.apply_keys(self.bindings)
        if self.region:
            self.area.setText(f"{self.region.width} × {self.region.height} px")
        if self.running():
            for item in self.fixed:
                item.setEnabled(False)
            self.start.setText(self.t("Durdur","Stop"))
            self.state.setText(self.t("●  Canlı","●  Live"))
            self.status.setText(self.t("Çeviri etkin","Translating"))
        else:
            self.overlay.set_text(self.t("Beklemede · Başlat’a bas","Idle · Press Start"))

    def open_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def save_config(self):
        for name,control in self.controls.items():
            if name not in ('locked','window'):
                self.cfg.setValue(name,control.currentData() if isinstance(control,QComboBox) else control.isChecked())
        self.cfg.setValue('terms',self.terms.toPlainText())
        self.cfg.setValue('localModel',self.model_name.text())
        self.cfg.setValue('font',self.fontsize.value())
        self.cfg.setValue('alpha',self.alpha.value())
        self.cfg.setValue('overlay',self.overlay.saveGeometry())
        self.cfg.sync()

    def pair(self):
        return self.src.currentData(),self.dst.currentData()

    def swap(self):
        a,b=self.pair()
        if a=='auto' or self.running():
            return
        self.src.blockSignals(True)
        self.src.setCurrentIndex(self.src.findData(b))
        self.src.blockSignals(False)
        self.dst.setCurrentIndex(self.dst.findData(a))

    def languages(self):
        self.current=self.pending=None
        self.overlay.set_text(self.t("Beklemede · Başlat’a bas","Idle · Press Start"))

    def prepare(self):
        a,b=self.pair()
        if a==b:
            self.status.setText(self.t('İki farklı dil seç.','Select different languages.'))
        elif self.engine.currentData()=='argos' and a!='auto' and self.last_prep!=(a,b):
            self.last_prep=(a,b)
            self.status.setText(self.t('Dil modeli hazırlanıyor…','Preparing language model…'))
            self.prepare_requested.emit(a,b)

    @Slot(str)
    def model_status(self,message):
        if not self.cancel.is_set() and (self.running() or self.scheduled):
            self.status.setText(message)

    def prepared(self,a,b,ok,why):
        if self.cancel.is_set():
            self.last_prep=None
            return
        if not ok:
            self.last_prep=None
            self.status.setText(why[:180])
        elif not self.running():
            self.status.setText(self.t("Çeviriye hazır","Ready to translate"))

    def running(self):
        return self.ocr_worker is not None

    def pick(self):
        if self.running() or self.scheduled or self.picker:
            return
        self.showMinimized()
        self.overlay.hide()
        self.picker=RegionPicker(QGuiApplication.primaryScreen().geometry())
        if self.en:
            self.picker.hint='Drag to select subtitles. Esc cancels.'
        self.picker.region_selected.connect(self.finish_pick)
        self.picker.cancelled.connect(self.finish_pick)
        self.picker.show()
        self.picker.activateWindow()

    def finish_pick(self,region=None):
        self.picker=None
        if region:
            self.region=region
            self.area.setText(f'{region.width} × {region.height} px')
            self.status.setText(self.t('Alan seçildi. Başlat’a bas.','Area selected. Press Start.'))
        self.open_panel()
        if self.visible_layer:
            self.overlay.show()

    def toggle(self):
        if self.running() or self.scheduled:
            self.stop()
        else:
            self.begin()

    def begin(self):
        if self.running() or self.scheduled or self.picker:
            return
        engine=self.engine.currentData()
        if engine=='deepl' and not self.api.text().strip():
            self.status.setText(self.t('DeepL API anahtarı gir.','Enter a DeepL key.'))
            return
        if engine in ('ollama','studio') and not self.model_name.text().strip():
            self.status.setText(self.t('Yerel model adını gir.','Enter a local model ID.'))
            return
        if engine!='raw' and self.src.currentData()==self.dst.currentData():
            self.prepare()
            return
        if not self.region:
            self.tabs.setCurrentIndex(0)
            self.status.setText(self.t('Önce altyazı alanını seç.','Select a subtitle area first.'))
            self.open_panel()
            return
        self.save_config()
        self.router=Session(engine,self.terms.toPlainText(),self.model_name.text(),
                            self.api.text() if engine=='deepl' else '')
        self.display_cache.clear()
        self.session+=1
        self.current=self.pending=None
        self.overlay.set_text('')
        self.cancel=threading.Event()
        self.scheduled=True
        if engine=='argos':
            self.prepare()
        for item in self.fixed:
            item.setEnabled(False)
        self.showMinimized()
        QTimer.singleShot(120,lambda n=self.session: self.capture() if n==self.session else None)

    def capture(self):
        if not self.scheduled:
            return
        self.scheduled=False
        worker=OcrWorker(self.region,float(self.rate.currentData())/1000,self.mode.currentData(),
                         self.src.currentData(),self.dual.isChecked())
        worker.raw_mode=self.router.engine=='raw'
        worker.scroll=self.scroll.isChecked() and not worker.raw_mode
        self.ocr_worker=worker
        worker.text_detected.connect(self.submit)
        worker.missing.connect(self.check_gap)
        worker.failed.connect(self.ocr_error)
        worker.finished.connect(self.stopped)
        for item in self.fixed:
            item.setEnabled(False)
        self.state.setText(self.t('●  Canlı','●  Live'))
        self.start.setText(self.t('Durdur','Stop'))
        self.status.setText(self.t('Altyazı bekleniyor…','Waiting for subtitles…'))
        if self.visible_layer:
            self.overlay.show()
            self.overlay.protected=desktop.exclude(self.overlay)
        worker.start()

    def stop(self):
        self.line_cancel.set()
        self.cancel.set()
        self.scheduled=False
        self.status.setText(self.t("Durduruldu","Stopped"))
        self.router=Session("argos")
        self.display_cache.clear()
        self.session+=1
        self.current=self.pending=None
        self.overlay.set_text(self.t("Beklemede · Başlat’a bas","Idle · Press Start"))
        if self.running():
            self.ocr_worker.stop()
        else:
            for item in self.fixed:
                item.setEnabled(True)
            self.show_engine()
        if self.visible_layer:
            self.overlay.show()
        self.open_panel()

    def ocr_error(self,message):
        self.open_panel()
        self.status.setText('OCR · '+message[:190])

    def stopped(self):
        worker=self.ocr_worker
        if not worker:
            return
        self.ocr_worker=None
        self.router=Session("argos")
        self.line_cancel.set()
        self.cancel.set()
        self.current=self.pending=None
        self.overlay.set_text(self.t("Beklemede · Başlat’a bas","Idle · Press Start"))
        worker.deleteLater()
        for control in self.fixed:
            control.setEnabled(True)
        self.show_engine()
        self.start.setText(self.t('Başlat','Start'))
        self.state.setText(self.t('Hazır','Ready'))
        if worker.halt.is_set():
            self.status.setText(self.t("Durduruldu","Stopped"))

    @Slot(float)
    def check_gap(self,when):
        # Clear on the GUI thread even when the next OCR scan takes seconds.
        worker=self.sender()
        if worker is not self.ocr_worker or not worker:
            return
        remaining=max(0,round((when+.20-time.monotonic())*1000))
        QTimer.singleShot(remaining,lambda:self.clear_gap(worker,when))

    def clear_gap(self,worker,when):
        if worker is not self.ocr_worker or self.cancel.is_set():
            return
        if worker.confirmed and worker.confirmed[1]>=when:
            return
        self.line_cancel.set()
        self.current=self.pending=None
        self.overlay.set_text('')
        worker.recheck.set()

    @Slot(str,float,str)
    def submit(self,text,started,reader):
        worker=self.sender()
        if worker is None or worker is not self.ocr_worker or worker.halt.is_set():
            return
        self.line_cancel.set()
        self.line_cancel=threading.Event()
        self.current=self.pending=None
        if not text:
            self.overlay.set_text('')
            return
        if self.visible_layer and not self.overlay.protected and text == self.overlay.label.text():
            return
        self.overlay.set_text('')
        if self.router.engine=='raw':
            self.overlay.set_text(text)
            self.status.setText(f"{reader} · {round((time.monotonic()-started)*1000)} ms")
            return
        a,b=self.pair()
        elapsed = round((time.monotonic()-started)*1000)
        reader = f"{reader} · OCR {elapsed} ms"
        # Local translations already displayed this session need not wait
        # for an obsolete model call still finishing on the worker.
        if self.router.engine == "argos" and a != "auto" and text in self.display_cache:
            result = self.display_cache[text]
            self.display_cache.move_to_end(text)
            self.overlay.set_text(result)
            self.router.accept(text,result)
            self.status.setToolTip(reader)
            self.status.setText(self.t("Önbellekten","Cached")+f" · {elapsed} ms")
            return
        self.submitted_at=time.monotonic()
        self.current=(self.session,started,text,reader)
        self.pending=(self.current,(text,b,a,self.speed.currentData(),self.line_cancel,self.router))
        self.status.setText(self.t('Çevriliyor…','Translating…'))

        self.dispatch()

    def expire(self,token):
        if self.current==token:
            self.current=self.pending=None
            self.status.setText(self.t('Geç kalan sonuç atlandı','Skipped late translation'))
            self.overlay.set_text('')

    def dispatch(self):
        if self.busy is None and self.pending:
            token,job=self.pending
            if time.monotonic()-token[1] > 1.8:
                seen=getattr(self.ocr_worker,'confirmed',None)
                if not seen or seen[0]!=token[1] or time.monotonic()-seen[1] > 1:
                    self.expire(token)
                    return
            self.queue_ms=round((time.monotonic()-self.submitted_at)*1000)
            self.busy=token
            self.pending=None
            self.translate_requested.emit(job)

    def done(self,source,target,result,provider):
        if self.current==self.busy and self.current and not self.cancel.is_set():
            elapsed = round((time.monotonic() - self.current[1])*1000)
            worker=self.ocr_worker
            seen=getattr(worker,'confirmed',None)
            fresh=(seen and seen[0]==self.current[1] and
                   time.monotonic()-seen[1]<=max(.35,worker.interval*1.5))
            replaced=seen and seen[0]!=self.current[1] and not worker.scroll
            if replaced or (elapsed>1800 and not fresh):
                self.expire(self.current)
                self.busy=None
                self.dispatch()
                return
            if self.router.engine == "argos" and result and len(source) <= 512:
                self.display_cache[source] = result
                if len(self.display_cache) > 128:
                    self.display_cache.popitem(last=False)
            self.router.accept(source,result)
            reader = self.current[3]
            self.current=None
            if result != self.overlay.label.text():
                self.overlay.set_text(result)
            queue = getattr(self,"queue_ms",0)
            self.status.setToolTip(f"{reader} · {self.t('Kuyruk','Queue')} {queue} ms · {provider}")
            label = (self.t('Önbellekten','Cached') if provider.startswith('cache ')
                     else self.t('Çeviri hazır','Translation ready'))
            self.status.setText(f"{label} · {elapsed} ms")
        self.busy=None
        self.dispatch()

    def error(self,source,target,message):
        if self.current==self.busy and self.current and not self.cancel.is_set():
            self.current=None
            self.status.setText(message[:150])
            self.overlay.set_text('')
        self.busy=None
        self.dispatch()

    def toggle_layer(self):
        self.layer_btn.toggle()

    def set_layer(self,visible):
        self.visible_layer=visible
        self.overlay.setVisible(visible)
        if visible:
            self.overlay.protected=desktop.exclude(self.overlay)
            if not self.overlay.label.text() and not self.running():
                self.overlay.set_text(self.t('Beklemede · Başlat’a bas','Idle · Press Start'))

    def closeEvent(self,event):
        event.accept()
        self.line_cancel.set()
        self.cancel.set()
        self.current=self.pending=None
        self.keys.close()
        self.scheduled=False
        self.save_config()
        if self.running():
            self.ocr_worker.stop()
            self.ocr_worker.wait()
        self.model_thread.quit()
        self.model_thread.wait()
        self.overlay.close()
        QTimer.singleShot(0,QApplication.quit)


STYLE = """
QWidget {font: 10pt 'Segoe UI';color:#25233e;}
QMainWindow, QMainWindow > QWidget, QScrollArea, QScrollArea > QWidget > QWidget {background:#f6f6fc;}
QScrollArea, QTabWidget::pane {border:0;}
QFrame#card {background:white;border:1px solid #e5e3f2;border-radius:16px;}
QLabel {background:transparent;border:none;}
QLabel#title {font-size:22px;font-weight:700;letter-spacing:-.5px;}
QLabel#muted {color:#706e85;font-size:12px;}
QLabel#heading {font-size:15px;font-weight:600;}
QLabel#result {font-size:18px;font-weight:600;color:#49318b;}
QLabel#pill {background:#e0f5eb;color:#19614b;border-radius:11px;padding:5px 12px;font-weight:600;}
QLabel#eyebrow {font-size:11px;letter-spacing:1px;color:#745bbc;font-weight:700;}
QTabBar::tab {padding:9px 13px;color:#716b87;border-bottom:2px solid #e6e3f1;}
QTabBar::tab:selected {color:#6540cf;border-bottom:3px solid #7653d9;font-weight:600;}
QPushButton,QComboBox,QSpinBox {background:#fff;border:1px solid #dcd8eb;border-radius:10px;padding:8px;}
QPushButton {color:#543e90;background:#f0ebff;border:1px solid #e5ddfb;font-weight:600;padding:9px 12px;}
QPushButton:hover,QComboBox:hover {background:#e6deff;border-color:#ab96f4;}
QPushButton#primary {background:#6b47d5;color:white;padding:12px 25px;border:none;font-size:15px;}
QPushButton#primary:hover {background:#5832bd;}
QPushButton:disabled,QComboBox:disabled {color:#9894a8;background:#f4f3f8;}
QComboBox QAbstractItemView {background:white;color:#322552;selection-background-color:#e8dfff;selection-color:#382366;}
QAbstractItemView::item {padding:7px;}
QAbstractItemView::item:hover {background:#efeaff;}
QCheckBox {spacing:8px;padding:4px;}
QSlider::groove:horizontal {height:5px;background:#e5dcff;border-radius:2px;}
QSlider::handle:horizontal {width:14px;margin:-5px 0;background:#7151db;border-radius:7px;}
"""

if __name__=='__main__':
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SubWink.Desktop")
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(False)
    from PySide6.QtCore import QLockFile, QStandardPaths
    from PySide6.QtWidgets import QMessageBox
    lock = QLockFile(os.path.join(QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.TempLocation), "DigiCodes.SubWink.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, APP_NAME, "SubWink zaten açık veya kilit dosyasına erişilemiyor.\nSubWink is already running or the lock is unavailable.")
        sys.exit(0)
    app.aboutToQuit.connect(lock.unlock)
    window=MainWindow()
    window.show()
    sys.exit(app.exec())
