"""SubWink overlay. DigiCodes, 2026-12-14. GPL-3.0-only."""
from math import ceil
from typing import Optional
from PySide6.QtCore import QByteArray, QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import (QColor, QCursor, QFont, QPainter, QTextLayout,
                           QTextOption)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QGraphicsDropShadowEffect, QPushButton,
                               QWidget, QVBoxLayout)
import desktop


class Caption(QWidget):
    """Measure and draw the same wrapped glyph runs in logical pixels."""

    def __init__(self):
        super().__init__()
        self._text = "Çeviri burada görünecek"
        self.preferred = 24
        self._signature = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def text(self):
        return self._text

    def setText(self, text):
        self._text = text
        self.update()

    def _wrap(self, text, size, width, height):
        font = QFont("Segoe UI")
        font.setWeight(QFont.Weight.DemiBold)
        font.setPixelSize(size)
        layout = QTextLayout(text, font, self)
        opt = QTextOption()
        opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        opt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.setTextOption(opt)
        layout.setCacheEnabled(True)
        layout.beginLayout()
        y = 0
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line.setPosition(QPointF(0, y))
            y += ceil(line.height())
            if y > height or line.naturalTextWidth() > width + 0.01:
                layout.endLayout()
                return None
        layout.endLayout()
        return layout, y

    def fit(self):
        signature = (self.width(), self.height(), self.preferred, self._text,
                     self.devicePixelRatioF(), self.logicalDpiY())
        if signature == self._signature:
            return
        self._signature = signature
        text = self._text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\u2028")
        width, height = max(1, self.width()-6), max(1, self.height()-4)
        self.truncated = False
        self.fitted = self.preferred
        result = self._wrap(text, self.preferred, width, height)
        if result is None:
            low, high = 10, self.preferred-1
            while low <= high:
                size = (low+high)//2
                attempt = self._wrap(text, size, width, height)
                if attempt is None:
                    high = size-1
                else:
                    self.fitted, result = size, attempt
                    low = size+1
        if result is None:
            # Never paint a partial baseline, even for a page of text in a
            # tiny frame. Retain the original so widening restores it.
            self.truncated = True
            self.fitted = 10
            low, high = 0, len(text)
            while low <= high:
                end = (low + high)//2
                attempt = self._wrap(text[:end].rstrip()+'…', 10, width, height)
                if attempt is None:
                    high = end-1
                else:
                    result = attempt
                    low = end+1
        self.lines, self.used_height = result or (None, 0)

    def paintEvent(self, event):
        if not self._text:
            return
        self.fit()
        if self.lines:
            with QPainter(self) as painter:
                painter.setPen(QColor('white'))
                self.lines.draw(painter, QPointF(3, (self.height()-self.used_height)//2))


class ResizeButton(QPushButton):
    """Keep a comfortable click target around the small painted disc."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(28, 28)
        self.setAccessibleName("Çeviri penceresini boyutlandır")
        self.setToolTip("Boyutlandırmak için tıkla")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.icons = []
        for top, bottom in (("#f6ecff", "#cbb2fb"), ("#ffffff", "#eadbff"), ("#dac2ff", "#b99af4")):
            svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28" width="28" height="28">
              <defs><linearGradient id="lilac" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/>
              </linearGradient></defs>
              <circle cx="14" cy="15" r="11.5" fill="#392354" opacity=".28"/>
              <circle cx="14" cy="14" r="11" fill="url(#lilac)" stroke="#fffaff" stroke-width="1"/>
              <g stroke="#54357b" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round">
                <path d="M8 11.5 L5.6 14 8 16.5 M20 11.5 L22.4 14 20 16.5"/>
                <path d="M11.5 12v1 M16.5 12v1 M12 16 Q14 18.6 16 16"/>
              </g>
              <g fill="#ef87ae"><ellipse cx="10" cy="15.5" rx="1.1" ry=".8"/><ellipse cx="18" cy="15.5" rx="1.1" ry=".8"/></g>
            </svg>'''
            wink = svg.replace("M16.5 12v1", "M15.6 12.9 Q16.7 11.5 17.8 12.9")
            if not self.icons:
                self.brand_icon = QSvgRenderer(QByteArray(wink.encode()), self)
            else:
                svg = wink
            self.icons.append(QSvgRenderer(QByteArray(svg.encode()), self))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        index = 2 if self.isDown() else int(self.underMouse())
        self.icons[index].render(painter)
        painter.end()


class SubtitleOverlay(QWidget):
    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.locked = False
        self.setMinimumSize(220, 72)
        self.resize(560, 130)
        self._drag_offset: Optional[QPoint] = None
        self._resizing = False
        self._resize_mode = False
        self._resize_edges = (False, False, False, False)
        self._resize_start_geometry: Optional[QRect] = None
        self._resize_start_pointer: Optional[QPoint] = None
        self.font_size = 24
        self.setMouseTracking(True)

        self.label = Caption()
        shadow = QGraphicsDropShadowEffect(self.label)
        shadow.setBlurRadius(9)
        shadow.setOffset(1, 2)
        shadow.setColor(QColor(0, 0, 0, 255))
        self.label.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.addWidget(self.label)

        self.resize_button = ResizeButton(self)
        self.resize_button.clicked.connect(self._toggle_resize_mode)
        self.resize_button.hide()
        self.hover_timer = QTimer(self)
        self.hover_timer.timeout.connect(self._sync_hover)
        self.hover_timer.start(60)
        self._update_font()

    def _sync_hover(self):
        inside = self.isVisible() and self.rect().contains(self.mapFromGlobal(QCursor.pos()))
        visible = inside and not self.locked and not self._resize_mode and self._drag_offset is None
        if self.resize_button.isVisible() != visible:
            self.resize_button.setVisible(visible)
            if visible:
                self.resize_button.raise_()

    def lock(self, value):
        self.locked = value
        self._resize_mode = self._resizing = False
        self._drag_offset = None
        self.resize_button.hide()
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, value)
        if visible:
            self.show()
        self.protected = desktop.exclude(self)
        self.update()

    def set_text(self, text: str) -> None:
        self.label.setText(text)
        self.update()

    def _update_font(self) -> None:
        self.label.preferred = self.font_size
        self.label.update()

    def set_font_size(self, size: int) -> None:
        self.font_size = max(12, min(48, int(size)))
        self._update_font()

    def _edges_at(self, point: QPoint) -> tuple[bool, bool, bool, bool]:
        margin = 11
        return (
            point.x() <= margin,
            point.x() >= self.width() - margin,
            point.y() <= margin,
            point.y() >= self.height() - margin,
        )

    @staticmethod
    def _cursor_for_edges(edges: tuple[bool, bool, bool, bool]) -> Qt.CursorShape:
        left, right, top, bottom = edges
        if (left and top) or (right and bottom):
            return Qt.CursorShape.SizeFDiagCursor
        if (right and top) or (left and bottom):
            return Qt.CursorShape.SizeBDiagCursor
        if left or right:
            return Qt.CursorShape.SizeHorCursor
        return Qt.CursorShape.SizeVerCursor

    def resizeEvent(self, event) -> None:
        self._update_font()
        self.resize_button.move(self.width() - self.resize_button.width() - 7, 7)
        super().resizeEvent(event)

    def enterEvent(self, event) -> None:
        if not self.locked and not self._resize_mode:
            self.resize_button.show()
            self.resize_button.raise_()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        pointer_inside = self.rect().contains(self.mapFromGlobal(QCursor.pos()))
        if not self._resizing and not pointer_inside:
            self.resize_button.hide()
            if not self._resize_mode:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        super().leaveEvent(event)

    def _toggle_resize_mode(self) -> None:
        self._resize_mode = not self._resize_mode
        self.resize_button.hide()
        self.update()
        self.setCursor(
            Qt.CursorShape.SizeAllCursor
            if self._resize_mode
            else Qt.CursorShape.ArrowCursor
        )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._resize_mode:
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor(0, 0, 0, 2))
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QColor(96, 165, 250, 210))
            painter.drawRoundedRect(self.rect().adjusted(1, 1, -2, -2), 8, 8)
            painter.setBrush(QColor(37, 99, 235, 190))
            for x, y in (
                (4, 4), (self.width() // 2 - 4, 4), (self.width() - 12, 4),
                (4, self.height() // 2 - 4), (self.width() - 12, self.height() // 2 - 4),
                (4, self.height() - 12), (self.width() // 2 - 4, self.height() - 12),
                (self.width() - 12, self.height() - 12),
            ):
                painter.drawRoundedRect(QRect(x, y, 8, 8), 2, 2)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        point = event.position().toPoint()
        self._resize_edges = self._edges_at(point) if self._resize_mode else (False, False, False, False)
        self._resizing = self._resize_mode and any(self._resize_edges)
        if self._resizing:
            self._resize_start_geometry = self.geometry()
            self._resize_start_pointer = event.globalPosition().toPoint()
            self.setCursor(self._cursor_for_edges(self._resize_edges))
        elif self._resize_mode:
            self._resize_mode = False
            self.update()
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if self.rect().contains(self.mapFromGlobal(QCursor.pos())):
                self.resize_button.show()
                self.resize_button.raise_()
        else:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self._resizing:
            if self._resize_start_geometry is None or self._resize_start_pointer is None:
                return
            left, right, top, bottom = self._resize_edges
            delta = event.globalPosition().toPoint() - self._resize_start_pointer
            rect = QRect(self._resize_start_geometry)
            if left:
                rect.setLeft(min(rect.left() + delta.x(), rect.right() - self.minimumWidth() + 1))
            elif right:
                rect.setRight(max(rect.right() + delta.x(), rect.left() + self.minimumWidth() - 1))
            if top:
                rect.setTop(min(rect.top() + delta.y(), rect.bottom() - self.minimumHeight() + 1))
            elif bottom:
                rect.setBottom(max(rect.bottom() + delta.y(), rect.top() + self.minimumHeight() - 1))
            self.setGeometry(rect)
        elif self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        elif self._resize_mode:
            edges = self._edges_at(event.position().toPoint())
            self.setCursor(self._cursor_for_edges(edges) if any(edges) else Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseReleaseEvent(self, _event) -> None:
        was_resizing = self._resizing
        self._drag_offset = None
        self._resizing = False
        self._resize_start_geometry = None
        self._resize_start_pointer = None
        if was_resizing:
            self._resize_mode = False
            self.update()
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if self.rect().contains(self.mapFromGlobal(QCursor.pos())):
                self.resize_button.show()
                self.resize_button.raise_()

