"""Windows integration. No game memory access or injected code."""
import ctypes as ct
from ctypes import wintypes as wt
import sys
from PySide6.QtCore import QAbstractNativeEventFilter, QTimer

win = sys.platform == 'win32'
if win:
    user = ct.windll.user32


def exclude(widget):
    return bool(win and sys.getwindowsversion().build >= 19041 and
                user.SetWindowDisplayAffinity(wt.HWND(int(widget.winId())), 0x11))


from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout, QPushButton


class CaptureKey(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.binding = None
        self.setMinimumWidth(345)
        layout = QVBoxLayout(self)
        self.message = QLabel(parent.t("Yeni tuşa veya tuş birleşimine bas.", "Press a key or key combination."))
        layout.addWidget(self.message)
        remove = QPushButton(parent.t("Kısayolu kaldır", "Unassign"))
        remove.clicked.connect(self.accept)
        cancel = QPushButton(parent.t("İptal", "Cancel"))
        cancel.clicked.connect(self.reject)
        for button in (remove, cancel):
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            layout.addWidget(button)

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            return
        vk = event.nativeVirtualKey()
        if vk in (16,17,18,91,92,160,161,162,163,164,165) or not 1 <= vk <= 254:
            return
        flags = event.modifiers()
        mods = sum(bit for flag,bit in (
            (Qt.KeyboardModifier.ControlModifier,2),
            (Qt.KeyboardModifier.ShiftModifier,4),
            (Qt.KeyboardModifier.AltModifier,1),
            (Qt.KeyboardModifier.MetaModifier,8)) if flags & flag)
        if vk == 27 and not mods:
            self.reject()
            return
        name = QKeySequence(event.keyCombination()).toString(QKeySequence.SequenceFormat.NativeText)
        self.binding = [mods, int(vk), name or f'VK {vk}']
        self.accept()


class Shortcuts(QAbstractNativeEventFilter):
    def __init__(self, app, bindings):
        super().__init__()
        self.actions = bindings
        self.live = {}
        app.installNativeEventFilter(self)
        app.aboutToQuit.connect(self.close)

    def install(self, keys):
        self.close()
        failed = []
        for number, name in enumerate(self.actions, 3101):
            spec = keys[name]
            if not spec:
                continue
            mods,vk,_ = spec
            if win and user.RegisterHotKey(None,number,0x4000 | mods,vk):
                self.live[number] = name
            else:
                failed.append(name)
        return failed

    def nativeEventFilter(self, event, message):
        if win and bytes(event).startswith(b'windows'):
            msg = wt.MSG.from_address(int(message))
            if msg.message == 0x312 and msg.wParam in self.live:
                QTimer.singleShot(0, self.actions[self.live[msg.wParam]])
                return True, 0
        return False, 0

    def close(self):
        for number in self.live:
            user.UnregisterHotKey(None, number)
        self.live.clear()
