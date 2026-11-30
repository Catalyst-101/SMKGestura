"""Reusable SMKGestura UI components adhering to the Cyber Lime Design System."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from gesture_control.gui import icons, theme


class Toggle(QCheckBox):
    """Cyber Lime on/off switch with clear focus and disabled states."""

    _W, _H = 40, 22

    def __init__(self, checked: bool = False, tooltip: str = "") -> None:
        super().__init__()
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        if tooltip:
            self.setToolTip(tooltip)

    def sizeHint(self) -> QSize:
        return QSize(self._W, self._H)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        track = QColor(theme.ACCENT if on else theme.BORDER)
        if not self.isEnabled():
            track.setAlpha(110)
        p.setPen(QPen(QColor(theme.ACCENT_HOVER if self.hasFocus() else theme.BORDER), 1))
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0.5, 0.5, self._W - 1, self._H - 1), (self._H - 1) / 2, (self._H - 1) / 2)

        p.setPen(Qt.NoPen)
        thumb_color = QColor(theme.BUTTON_TEXT if on else theme.MUTED)
        if not self.isEnabled():
            thumb_color.setAlpha(140)
        p.setBrush(thumb_color)
        d = self._H - 6
        x = self._W - d - 3 if on else 3
        p.drawEllipse(QRectF(x, 3, d, d))


def label(text: str = "", name: str | None = None, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(wrap)
    if wrap:
        widget.setMinimumWidth(0)
    widget.setTextFormat(Qt.PlainText)
    return widget


def button(text: str, handler=None, name: str | None = None, icon_name: str | None = None) -> QPushButton:
    widget = QPushButton(text)
    widget.setCursor(Qt.PointingHandCursor)
    if name:
        widget.setObjectName(name)
    if icon_name:
        color = theme.BUTTON_TEXT if name in ("primary", "startButton") else theme.TEXT_SECONDARY
        widget.setIcon(icons.line_icon(icon_name, 15, color))
        widget.setIconSize(QSize(15, 15))
    if handler is not None:
        widget.clicked.connect(lambda _checked=False: handler())
    return widget


def primary_button(text: str, handler=None, icon_name: str | None = None) -> QPushButton:
    return button(text, handler, "primary", icon_name=icon_name)


def secondary_button(text: str, handler=None, icon_name: str | None = None) -> QPushButton:
    return button(text, handler, None, icon_name=icon_name)


def danger_button(text: str, handler=None, icon_name: str | None = None) -> QPushButton:
    return button(text, handler, "danger", icon_name=icon_name)


def icon_button(icon_name: str, tooltip: str, handler=None, object_name: str | None = None) -> QPushButton:
    widget = QPushButton()
    widget.setCursor(Qt.PointingHandCursor)
    widget.setToolTip(tooltip)
    if object_name:
        widget.setObjectName(object_name)
    widget.setIcon(icons.line_icon(icon_name, 16, theme.TEXT_SECONDARY))
    widget.setIconSize(QSize(16, 16))
    if handler is not None:
        widget.clicked.connect(lambda _checked=False: handler())
    return widget


def card(secondary: bool = False) -> QFrame:
    frame = QFrame()
    frame.setObjectName("cardSecondary" if secondary else "card")
    return frame


class StatusBadge(QFrame):
    """Status indicator combining icon + text so status is never conveyed by color alone."""

    def __init__(self, text: str = "", tone: str = "neutral", icon_name: str | None = None) -> None:
        super().__init__()
        self.setObjectName("badge")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 3, 8, 3)
        layout.setSpacing(5)
        self._icon = QLabel()
        self._icon.setVisible(False)
        self._text = label(text, "statusLabel")
        layout.addWidget(self._icon)
        layout.addWidget(self._text)
        self._tone = tone
        self._icon_name = icon_name
        theme.bind_theme(self, self._on_theme_changed)
        self.set_status(text, tone, icon_name)

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh()

    def set_status(self, text: str, tone: str = "neutral", icon_name: str | None = None) -> None:
        self._tone = tone
        self._icon_name = icon_name
        self._text.setText(text)
        self.setProperty("tone", tone)
        self.style().polish(self)
        self._refresh()

    def _refresh(self) -> None:
        tone_colors = {
            "accent": theme.ACCENT_TEXT,
            "success": theme.SUCCESS_TEXT,
            "warning": theme.WARNING_TEXT,
            "error": theme.ERROR_TEXT,
            "info": theme.INFO_TEXT,
        }
        fg = tone_colors.get(self._tone, theme.TEXT_SECONDARY)
        self._text.setStyleSheet(f"color: {fg}; font-size: {theme.TYPE_STATUS}px; font-weight: 600; background: transparent;")
        if self._icon_name:
            self._icon.setPixmap(icons.icon_pixmap(self._icon_name, 12, fg))
            self._icon.setVisible(True)
        else:
            self._icon.setVisible(False)


class SectionHeader(QWidget):
    """Consistent section heading with optional subtitle and trailing action."""

    def __init__(self, title: str, subtitle: str = "", trailing: QWidget | None = None) -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(label(title, "section"))
        if subtitle:
            text.addWidget(label(subtitle, "muted", wrap=True))
        row.addLayout(text, 1)
        if trailing is not None:
            row.addWidget(trailing, alignment=Qt.AlignVCenter)


class EmptyState(QFrame):
    """Clean empty state with icon, explanation, and optional primary action."""

    def __init__(
        self,
        title: str,
        description: str,
        icon_name: str = "apps",
        action_text: str = "",
        on_action=None,
    ) -> None:
        super().__init__()
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 28, 24, 28)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignCenter)

        self._icon_name = icon_name
        self._icon = QLabel()
        self._icon.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._icon)
        title_lbl = label(title, "componentTitle")
        title_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_lbl)
        desc_lbl = label(description, "muted", wrap=True)
        desc_lbl.setAlignment(Qt.AlignCenter)
        desc_lbl.setMaximumWidth(420)
        layout.addWidget(desc_lbl)
        if action_text and on_action is not None:
            layout.addSpacing(4)
            layout.addWidget(primary_button(action_text, on_action), alignment=Qt.AlignCenter)
        theme.bind_theme(self, self._on_theme_changed)
        self._refresh_icon()

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh_icon()

    def _refresh_icon(self) -> None:
        self._icon.setPixmap(icons.icon_pixmap(self._icon_name, 28, theme.MUTED))


class LoadingState(QFrame):
    """Compact indeterminate loading indicator."""

    def __init__(self, message: str = "Initializing...") -> None:
        super().__init__()
        self.setObjectName("cardSecondary")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        self.label = label(message, "subtitle")
        layout.addWidget(self.label)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        layout.addWidget(self.bar)


class Banner(QFrame):
    """Inline notification / feedback banner with optional action (such as Undo)."""

    _TONE_OBJ = {
        "info": "bannerInfo",
        "warning": "bannerWarning",
        "success": "bannerSuccess",
        "error": "bannerError",
    }

    def __init__(self, message: str = "", tone: str = "info", action_text: str = "", on_action=None) -> None:
        super().__init__()
        self.setObjectName(self._TONE_OBJ.get(tone, "bannerInfo"))
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(10)
        self._icon = QLabel()
        row.addWidget(self._icon)
        self.message_label = label(message, wrap=True)
        row.addWidget(self.message_label, 1)
        self.action_btn = button(action_text, on_action) if action_text and on_action else None
        if self.action_btn is not None:
            row.addWidget(self.action_btn)
        self.dismiss_btn = button("Dismiss", self.hide)
        row.addWidget(self.dismiss_btn)
        self._tone = tone
        theme.bind_theme(self, self._on_theme_changed)
        self._refresh()

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh()

    def set_banner(self, message: str, tone: str = "info") -> None:
        self._tone = tone
        self.setObjectName(self._TONE_OBJ.get(tone, "bannerInfo"))
        self.style().polish(self)
        self.message_label.setText(message)
        self._refresh()
        self.show()

    def _refresh(self) -> None:
        icon_map = {"warning": "warning", "error": "warning", "success": "check", "info": "about"}
        color_map = {
            "warning": theme.WARNING_TEXT,
            "error": theme.ERROR_TEXT,
            "success": theme.SUCCESS_TEXT,
            "info": theme.INFO_TEXT,
        }
        self._icon.setPixmap(icons.icon_pixmap(icon_map.get(self._tone, "about"), 16, color_map.get(self._tone)))


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            widget = item.widget()
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


class _ResponsiveScrollArea(QScrollArea):
    """Keeps inner page content matched to viewport width so wrapped text never overflows horizontally."""

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        widget = self.widget()
        if widget is not None:
            widget.setMaximumWidth(self.viewport().width())


class Page(QWidget):
    """A scrolling page with consistent Swiss-grid spacing and page header."""

    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = _ResponsiveScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        content = QWidget()
        content.setObjectName("page")
        scroll.setWidget(content)
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(theme.SPACE_7, theme.SPACE_5, theme.SPACE_7, theme.SPACE_6)
        self.body.setSpacing(theme.SPACE_3)

        self.header = QHBoxLayout()
        self.header.setSpacing(theme.SPACE_3)
        text = QVBoxLayout()
        text.setSpacing(4)
        self.page_title_label = label(title, "title")
        text.addWidget(self.page_title_label)
        self.page_subtitle_label = label(subtitle, "subtitle", wrap=True) if subtitle else None
        if self.page_subtitle_label is not None:
            text.addWidget(self.page_subtitle_label)
        self.header.addLayout(text, 1)
        self.body.addLayout(self.header)


def bgr_to_pixmap(image) -> QPixmap:
    height, width = image.shape[:2]
    qimage = QImage(image.data, width, height, 3 * width, QImage.Format_BGR888)
    return QPixmap.fromImage(qimage)


def run_dialog(dialog) -> int:
    """Show a dialog until it closes, then free it. Its Python attributes can still be read."""
    result = dialog.exec()
    dialog.deleteLater()
    return result


# Functions preserved for unit-test monkeypatching.
def confirm(parent, title: str, text: str) -> bool:
    box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.Yes | QMessageBox.Cancel, parent)
    box.setDefaultButton(QMessageBox.Cancel)
    return box.exec() == QMessageBox.Yes


def notify(parent, title: str, text: str) -> None:
    QMessageBox(QMessageBox.Information, title, text, QMessageBox.Ok, parent).exec()


def show_error(parent, title: str, text: str) -> None:
    QMessageBox(QMessageBox.Warning, title, text, QMessageBox.Ok, parent).exec()
