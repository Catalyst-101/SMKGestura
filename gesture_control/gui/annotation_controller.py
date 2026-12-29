"""Qt owner for one annotation session, including while the main window is hidden."""

import ctypes
import sys
import time
from copy import deepcopy

import numpy as np
from PySide6.QtCore import QAbstractNativeEventFilter, QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

from ..annotation import POSES, available
from ..filters import OneEuroFilter
from . import theme
from .annotation_settings import instructions, preferences
from .ink import Drawing
from .screen_tools import FLAGS, Canvas
from .widgets import button


class WindowsShortcut(QAbstractNativeEventFilter):
    """Reserve a single chord without recording ordinary keystrokes."""

    ident = 0x534D

    def __init__(self, key, fn):
        super().__init__()
        self.fn = fn
        self.api = ctypes.WinDLL("user32")
        flags = 0x4000 | 2 | (1 if "<alt>" in key else 4)
        vk = ord(key[-1].upper())
        if key == "<esc>":
            self.ident += 1
            flags, vk = 0x4000, 0x1B
        if not self.api.RegisterHotKey(None, self.ident, flags, vk):
            raise OSError("Shortcut already registered")
        QApplication.instance().installNativeEventFilter(self)

    def nativeEventFilter(self, kind, message):
        from ctypes.wintypes import MSG

        if bytes(kind) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = MSG.from_address(int(message))
            if msg.message == 0x312 and msg.wParam == self.ident:
                QTimer.singleShot(0, self.fn)
                return True, 0
        return False, 0

    def stop(self):
        QApplication.instance().removeNativeEventFilter(self)
        self.api.UnregisterHotKey(None, self.ident)


class AnnotationController(QObject):
    requested = Signal()
    emergency = Signal()

    def __init__(self, window, state, controller):
        super().__init__(window)
        self.window = window
        self.state = state
        self.c = controller
        self.input = controller.ink
        self.canvas = None
        self.documents = {}
        self.listener = None
        self.emergency_down = False
        self.user32 = ctypes.WinDLL("user32") if sys.platform == "win32" else None
        self.key = None
        self.last = 0
        self.busy = False
        self.capturing = False
        self.toast = QLabel(None, FLAGS)
        self.toast.setAttribute(Qt.WA_ShowWithoutActivating)
        self.toast.setWindowFlag(Qt.WindowTransparentForInput)
        self.toast.setMargin(10)
        self.toast.setStyleSheet("background:#171717;color:#B8F34B;border-radius:6px;font-weight:600")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)
        self.btn = button("Annotate", self.toggle)
        self.config = button("", self.settings, icon_name="settings")
        self.config.setToolTip("Annotation settings")
        self.config.setAccessibleName("Annotation settings")
        window.dashboard.header.addWidget(self.btn)
        window.dashboard.header.addWidget(self.config)
        self.requested.connect(self.toggle)
        self.emergency.connect(self.interrupt)
        state.changed.connect(self.sync)
        theme.bind_theme(self, self.retheme)
        self.sync()

    @property
    def cfg(self):
        return self.state.profile.annotation

    @property
    def paused(self):
        e = self.c.engine
        return bool(e and (getattr(getattr(e, "mapper", None), "paused", False) or e.toggle_pause.is_set()))

    def sync(self):
        if self.cfg.pose and not available(self.state.profile, self.cfg.pose):
            self.cfg.pose = next((k for k in POSES if available(self.state.profile, k)), "")
            self.window.gestures.refresh()
        self.btn.setToolTip(instructions(self.state.profile))
        if self.canvas and self.canvas.cfg is not self.cfg:
            self.close(True)
        if self.key and self.key != self.cfg.shortcut:
            self.listen()

    def retheme(self, *_):
        if self.canvas:
            self.canvas.bar.redraw()

    def listen(self):
        if self.listener:
            self.listener.stop()
        self.key = self.cfg.shortcut
        try:
            if self.user32:
                self.listener = WindowsShortcut(self.key, self.toggle)
                return
            from pynput.keyboard import GlobalHotKeys

            keys = {"<ctrl>+<alt>+g": self.emergency.emit}
            if self.key != self.state.profile.wheel.shortcut:
                keys[self.key] = self.requested.emit
            self.listener = GlobalHotKeys(keys)
            self.listener.start()
        except Exception:
            self.listener = None
            self.btn.setToolTip("Shortcut unavailable. Use Annotate or the configured hand gesture.")
            self.window.dashboard.add_activity(
                "Annotation shortcut unavailable. Choose a different shortcut in Settings."
            )

    def settings(self):
        if self.canvas:
            self.close()
        preferences(self.window, self.state)

    def exit_ink(self):
        self.input.set(False)

    def interrupt(self):
        self.input.set(False)
        if self.canvas:
            self.canvas.bar.reset_fingers()
            self.canvas.cancel()
            modal = QApplication.activeModalWidget()
            if modal and self.canvas.bar.isAncestorOf(modal) and hasattr(modal, "reject"):
                modal.reject()
            if not self.busy and not modal:
                self.close(True)

    def notify(self, text, screen):
        self.toast.setText(text)
        self.toast.adjustSize()
        a = screen.availableGeometry()
        self.toast.move(a.center().x() - self.toast.width() // 2, a.center().y() + a.height() // 3)
        self.toast.show()
        QTimer.singleShot(1550, self.toast.hide)

    def toggle(self):
        if (
            getattr(self.c, "strings_active", False)
            or getattr(self.c.engine, "instrument", False)
            or self.busy
            or self.capturing
            or QApplication.activeModalWidget()
        ):
            return
        if self.canvas:
            self.close()
            return
        if self.paused or self.c.status in (self.c.STARTING, self.c.STOPPING) or self.c.is_active and self.c.practice:
            self.notify("Stop rehearsal or resume tracking first", self.window.screen())
            return
        self.input.set(True)
        if self.c.engine and hasattr(self.c.engine, "router"):
            self.c.engine.router.cancel()
        self.open()

    def open(self):
        screen = (
            next((s for s in QApplication.screens() if s.name() == self.cfg.monitor), None)
            or QApplication.screenAt(QCursor.pos())
            or QApplication.primaryScreen()
        )
        doc = self.documents.setdefault(screen.name(), Drawing())
        self.original = deepcopy(self.cfg)
        self.canvas = Canvas(self, screen, doc)
        self.canvas.show_tools()
        self.reset()
        self.btn.setText("Exit ink")
        self.window.status_text.setText("Annotation active")
        self.notify(
            "Annotation   /   "
            + self.cfg.tool
            + "    ·    "
            + (
                "Aim with a V, join fingers to click · Pinch to draw"
                if self.c.is_active
                else "Mouse input · start tracking for hands"
            ),
            screen,
        )

    def close(self, force=False):
        self.input.set(False)
        canvas, self.canvas = self.canvas, None
        if not canvas:
            return
        doc = canvas.doc
        canvas.finish_edit()
        canvas.close()
        self.btn.setText("Annotate")
        self.window.status_text.setText(
            "Annotation off · Open your palm to resume" if self.c.is_active else "Idle · camera offline"
        )
        if not force:
            self.busy = True
            try:
                clear = self.cfg.close == "Clear"
                if self.cfg.close == "Ask" and doc.items:
                    clear = (
                        QMessageBox.question(
                            self.window,
                            "Close annotation",
                            "Discard this display’s ink? Choose No to keep it until you quit.",
                            QMessageBox.Yes | QMessageBox.No,
                            QMessageBox.No,
                        )
                        == QMessageBox.Yes
                    )
                if clear:
                    doc.__init__()
                self.notify(
                    "Annotation off   /   " + ("Ink cleared" if clear else "Ink kept for this session"),
                    self.window.screen(),
                )
            finally:
                self.busy = False
        if canvas.cfg is self.cfg and self.cfg != self.original:
            self.state.save()

    def shutdown(self):
        self.timer.stop()
        self.close(True)
        self.toast.close()
        self.toast.deleteLater()
        if self.listener:
            self.listener.stop()
            self.listener = None

    def reset(self):
        self.epoch = self.input.epoch
        self.armed = False
        self.count = 0
        self.down = False
        self.filter = OneEuroFilter(1 + (90 - self.cfg.smoothing) * 0.09, 8, 1)
        if self.canvas:
            self.canvas.cancel()

    def tick(self):
        if self.user32 and self.key and (self.canvas or self.input.active):
            down = all(self.user32.GetAsyncKeyState(k) & 0x8000 for k in (17, 18, 71))
            if down and not self.emergency_down:
                self.emergency_down = True
                self.interrupt()
                return
            self.emergency_down = down
        else:
            self.emergency_down = False
        if self.busy:
            return
        if self.paused or self.c.status == self.c.STOPPING or (self.c.is_active and self.c.practice):
            if self.canvas or self.input.active:
                self.interrupt()
            return
        if self.capturing:
            return
        if QApplication.activeModalWidget():
            if self.canvas and self.armed:
                self.reset()
            if not self.canvas:
                self.input.set(False)
            return
        if self.input.active and getattr(self.c, "strings_active", False):
            self.input.set(False)
            return
        if self.input.active and not self.canvas:
            self.open()
        if not self.canvas:
            return
        if self.canvas.display not in QApplication.screens():
            self.close(True)
            return
        if not self.input.active:
            self.close()
            return
        if not self.c.is_active:
            return
        if self.epoch != self.input.epoch:
            self.reset()
        sample = self.input.sample
        if not sample or time.monotonic() - sample[0] > 0.3:
            if self.armed or self.down:
                self.reset()
            return
        t, point, pinch, gap = sample
        if self.last == t:
            return
        if t - self.last > 0.25:
            self.reset()
        self.last = t
        x, y = np.clip((self.filter(np.array(point), t) - 0.5) * self.cfg.reach / 100 + 0.5, 0, 1)
        pos = QPointF(x * (self.canvas.width() - 1), y * (self.canvas.height() - 1))
        self.count = self.count + 1 if pinch else 0
        if not pinch:
            self.armed = True
        edge = self.armed and not self.down and self.count >= 2
        self.down = bool(pinch and (self.down or edge))
        self.busy = True
        try:
            self.canvas.aim(pos, self.down, edge, t, gap)
        finally:
            self.busy = False
