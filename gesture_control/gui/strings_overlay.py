"""Air Strings on the current display. No camera images or desktop captures."""

import math
import sys
import time
from collections import deque
from dataclasses import replace

from PySide6.QtCore import QEasingCurve, QObject, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..annotation import POSES, finger_gap
from ..custom_gestures import READY_POSES
from ..recognizer import HAND_CONNECTIONS
from ..string_audio import Output
from ..strings import MAX_STRINGS, Instrument
from . import theme
from .annotation_controller import WindowsShortcut
from .ink_toolbar import FLAGS, FloatingBar, Tile
from .widgets import Toggle, button, label

COLORS = ("#B8F34B", "#3B82F6")


class Stage(QWidget):
    def __init__(self, page, screen):
        super().__init__(None, FLAGS)
        self.setScreen(screen)
        self.display = screen
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setGeometry(screen.geometry())
        screen.geometryChanged.connect(self.fit)
        screen.availableGeometryChanged.connect(self.fit)
        self.page = page
        self.body = page.body
        self.audio = page.audio
        self.hands = (None, None)
        self.bones = page.state.profile.strings.bones
        self.drag = None
        self.paints = deque(maxlen=45)
        self.bar = StringBar(self)
        self.fit()
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.setAccessibleName("Instrument. Drag to create, move across strings to play, click a string to erase.")

    def fit(self, *_):
        self.setGeometry(self.display.geometry())
        self.body.aspect = self.width() / max(1, self.height())
        self.bar.center()
        self.drag = None
        self.body.reset()

    def bounds(self):
        return QRectF(self.rect())

    def closeEvent(self, event):
        self.bar.close()
        self.bar.deleteLater()
        if self.page.stage is self:
            self.page.close()
        super().closeEvent(event)

    def mouse(self, event):
        rect = self.bounds()
        p = event.position() - rect.topLeft()
        return max(0, min(1, p.x() / rect.width())), max(0, min(1, p.y() / rect.height()))

    def mousePressEvent(self, event):
        if self.page.paused() or event.button() != Qt.LeftButton or not self.bounds().contains(event.position()):
            return
        b = self.body
        pt = self.mouse(event)
        if b.mode == "Create":
            b.reset()
            self.drag = pt
        elif b.mode == "Erase":
            b.erase(pt)
        self.update()

    def mouseMoveEvent(self, event):
        if self.page.paused():
            return
        pt = self.mouse(event)
        if self.drag:
            self.body.preview(self.drag, pt, time.monotonic())
        elif self.body.mode == "Play" and self.bounds().contains(event.position()):
            self.body.finger((-1, 8), pt, time.monotonic())
        self.update()

    def mouseReleaseEvent(self, event):
        if self.drag and not self.page.paused():
            self.body.preview(self.drag, self.mouse(event), time.monotonic())
            self.body.commit()
            self.update()
        self.drag = None

    def paintEvent(self, event):
        now = time.monotonic()
        self.paints.append(now)
        stage = self.bounds()
        b = self.body
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # Like the ink overlay, use minimum nonzero alpha for Windows hit testing.
        # Fully transparent pixels would pass clicks to the application below.
        if sys.platform == "win32":
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        ink = QColor("#F5F5F5")

        def pos(pt):
            return stage.topLeft() + QPointF(pt[0] * stage.width(), pt[1] * stage.height())

        p.setClipRect(stage)
        for s in b.strings + ([b.draft] if b.draft else []):
            a, z = pos(s.start), pos(s.end)
            delta = z - a
            width = max(1, math.hypot(delta.x(), delta.y()))
            normal = QPointF(-delta.y() / width, delta.x() / width)
            draft = s is b.draft
            strength = s.strength * math.exp(-4.5 * (now - s.last))
            path = QPainterPath(a)
            if strength > 0.006:
                for n in range(1, 57):
                    x = n / 56
                    path.lineTo(a + delta * x + normal * (24 * s.vibration(now, x)))
            else:
                path.lineTo(z)
            p.setBrush(Qt.NoBrush)
            if strength > 0.02:
                glow = QColor(theme.ACCENT)
                glow.setAlpha(int(100 * strength))
                p.setPen(QPen(glow, 10))
                p.drawPath(path)
            line = QColor("#FF755E" if draft and b.invalid else theme.ACCENT if draft or strength > 0.05 else ink)
            if not draft and not strength > 0.05:
                line.setAlpha((155, 190, 220)[s.color])
            p.setPen(QPen(QColor(18, 18, 18, 205), 5, Qt.DashLine if draft else Qt.SolidLine))
            p.drawPath(path)
            p.setPen(QPen(line, 2.4, Qt.DashLine if draft else Qt.SolidLine))
            p.drawPath(path)
            p.setBrush(line)
            p.setPen(QPen(QColor("#171717"), 1))
            for point in (a, z):
                p.drawEllipse(point, 5, 5)
            at = a + delta * 0.5
            text = (
                ("Limit reached" if len(b.strings) >= MAX_STRINGS else "Too short") if draft and b.invalid else s.name
            )
            size = p.fontMetrics().horizontalAdvance(text) + 16
            box = QRectF(
                max(stage.left(), min(at.x() - size / 2, stage.right() - size)), max(stage.top(), at.y() - 34), size, 23
            )
            p.fillRect(
                box,
                QColor(theme.ACCENT if draft or s.uid in self.audio.active else "#171717"),
            )
            p.setPen(QColor("#171717") if draft or s.uid in self.audio.active else ink)
            p.drawText(box, Qt.AlignCenter, text)
        for role, h in enumerate(self.hands):
            if h is None:
                continue
            tint = QColor(COLORS[role])
            if self.bones:
                p.setBrush(tint)
                p.setPen(QPen(tint, 1.8))
                for i, j in HAND_CONNECTIONS:
                    p.drawLine(pos(b.screen(h.image[i, :2])), pos(b.screen(h.image[j, :2])))
                for pt in h.image:
                    p.drawEllipse(pos(b.screen(pt[:2])), 2, 2)
            pinch = b.pinches[role]
            if pinch.pos and b.mode != "Play":
                center = pos(pinch.pos)
                p.setPen(QPen(QColor("#171717"), 4))
                p.setBrush(tint if pinch.closed else Qt.NoBrush)
                p.drawEllipse(center, 14, 14)
                p.setPen(QPen(tint, 2))
                p.drawEllipse(center, 14, 14)
        for (role, _), point in b.tips.items():
            p.setPen(QPen(QColor("#171717"), 2))
            p.setBrush(QColor(COLORS[role]))
            p.drawEllipse(pos(point), 6, 6)

        if self.page.aim_point is not None:
            p.setBrush(QColor(theme.ACCENT))
            p.setPen(QPen(QColor("#171717"), 2))
            p.drawEllipse(self.page.aim_point, 7, 7)
        if self.page.state.profile.strings.diagnostics and len(self.paints) > 1:
            fps = (len(self.paints) - 1) / max(0.001, self.paints[-1] - self.paints[0])
            text = f"{fps:.0f} FPS   ·   {len(self.audio.active)} voices   ·   {self.audio.underruns} underruns   ·   {getattr(self.page.c.engine, 'rates', '')}"
            box = QRectF(
                12, self.height() - 42, min(self.width() - 24, p.fontMetrics().horizontalAdvance(text) + 24), 30
            )
            p.fillRect(box, QColor("#171717"))
            p.setPen(ink)
            p.drawText(box, Qt.AlignCenter, text)
        p.end()


class Volume(QSlider):
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setValue(round(100 * event.position().x() / max(1, self.width() - 1)))
        super().mousePressEvent(event)


class StringBar(FloatingBar):
    def __init__(self, stage):
        super().__init__(stage)
        self.page = stage.page
        self.unit = min(46, max(32, (self.area.width() - 162) // 8))
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(3)

        def add(name, fn, tip):
            tile = Tile(self, name, fn, tip=tip)
            tile.setCursor(Qt.PointingHandCursor)
            row.addWidget(tile)
            return tile

        self.tools = {}
        for key, icon, tip in (
            ("Create", "Create strings", "Create strings · pinch with both hands or drag"),
            ("Play", "Play strings", "Play strings · cross a string with a fingertip or mouse"),
            ("Erase", "Eraser", "Eraser · pinch near a string or click it"),
        ):
            self.tools[key] = add(icon, lambda k=key: self.page.mode(k), tip)
        self.sep(row)
        self.undo = add("Undo", lambda: self.page.edit("Undo"), "Undo")
        self.redo = add("Redo", lambda: self.page.edit("Redo"), "Redo")
        self.clear = add("Clear", lambda: self.page.edit("Clear"), "Clear all strings · Undo restores them")
        self.sep(row)
        self.mute = add("Sound", self.toggle_mute, "Mute")
        self.volume = Volume(Qt.Horizontal)
        self.volume.setAccessibleName("Volume")
        self.volume.setFixedSize(max(64, min(112, self.area.width() // 8)), self.unit)
        self.volume.setRange(0, 100)
        self.volume.setValue(round(self.page.audio.volume * 100))
        self.volume.valueChanged.connect(self.level)
        self.volume.setStyleSheet(f"""
            QSlider::groove:horizontal {{height: 5px; border-radius: 2px; background: {theme.BORDER};}}
            QSlider::sub-page:horizontal {{background: {theme.ACCENT}; border-radius: 2px;}}
            QSlider::handle:horizontal {{background: {theme.ACCENT}; width: 15px; margin:-6px 0; border:1px solid #485636; border-radius:8px;}}
        """)
        row.addWidget(self.volume)
        self.level(self.volume.value())
        self.sep(row)
        self.exit = add("Exit", self.page.close, "Close Air Strings · Esc")
        self.mark = QFrame(self)
        self.mark.setStyleSheet(f"background:{theme.ACCENT_TEXT};border-radius:1px")
        self.mark.setFixedSize(20, 2)
        self.motion = QPropertyAnimation(self.mark, b"pos", self)
        self.motion.setDuration(135)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.selected = None
        self.center()
        self.refresh()

    def center(self):
        self.area = self.canvas.display.availableGeometry()
        self.adjustSize()
        self.place(QPoint(self.area.center().x() - self.width() // 2, self.area.top() + 14))

    def level(self, v):
        self.page.audio.volume = v / 100
        self.volume.setToolTip(f"Volume · {v}%")

    def toggle_mute(self):
        self.page.audio.mute = not self.page.audio.mute
        self.refresh()

    def refresh(self):
        b = self.page.body
        self.undo.setEnabled(bool(b.undo_stack))
        self.redo.setEnabled(bool(b.redo_stack))
        self.clear.setEnabled(bool(b.strings))
        muted = self.page.audio.mute
        if self.mute.name != ("Muted" if muted else "Sound"):
            self.mute.name = "Muted" if muted else "Sound"
            self.mute.setToolTip("Unmute" if muted else "Mute")
            self.mute.setAccessibleName(self.mute.toolTip())
            self.mute.update()
        if self.selected == b.mode:
            return
        for tool, widget in self.tools.items():
            widget.active = tool == b.mode
            widget.update()
        self.layout().activate()
        at = QPoint(self.tools[b.mode].geometry().center().x() - 10, self.height() - 5)
        if self.selected:
            self.motion.stop()
            self.motion.setStartValue(self.mark.pos())
            self.motion.setEndValue(at)
            self.motion.start()
        else:
            self.mark.move(at)
        self.selected = b.mode


def preferences(parent, state):
    profile = state.profile
    cfg = replace(profile.strings)
    d = QDialog(parent)
    d.setWindowTitle("Air Strings")
    d.setMinimumWidth(440)
    layout = QVBoxLayout(d)
    layout.addWidget(label("Air Strings", "title"))
    layout.addWidget(
        label(
            "Start tracking in Workspace. Hold the same gesture to open or close the instrument. Release between holds. Esc closes it at any time.",
            "muted",
            wrap=True,
        )
    )
    form = QFormLayout()
    form.setVerticalSpacing(12)
    layout.addLayout(form)
    pose = QComboBox()
    pose.addItem("Button only", "")
    for key in POSES:
        if replace(cfg, gesture=key).binding(profile):
            pose.addItem(READY_POSES[key].name, key)
    for custom in profile.custom:
        if custom.enabled:
            pose.addItem("Custom · " + custom.name, custom.id)
    pose.setCurrentIndex(max(0, pose.findData(cfg.gesture)))
    form.addRow("Open and close", pose)
    hint = label("", "muted", wrap=True)
    form.addRow(hint)
    hold = QSpinBox()
    hold.setRange(500, 3500)
    hold.setSingleStep(100)
    hold.setSuffix(" ms")
    hold.setValue(cfg.hold)
    form.addRow("Hold duration", hold)

    def update():
        key = pose.currentData()
        hold.setEnabled(bool(key))
        if key in READY_POSES:
            hint.setText(READY_POSES[key].how + ".")
        elif key:
            hint.setText(
                "Air Strings replaces this gesture’s usual actions while assigned. Choose Button only to restore them."
            )
        else:
            hint.setText("Open from Workspace or the tray. To add a custom pose, create it in Gesture Lab first.")

    pose.currentIndexChanged.connect(update)
    update()
    for key, title in (
        ("multi", "Play with all fingertips"),
        ("bones", "Show hand landmarks"),
        ("diagnostics", "Show performance details"),
    ):
        switch = Toggle(getattr(cfg, key), title)
        switch.setAccessibleName(title)
        switch.toggled.connect(lambda value, k=key: setattr(cfg, k, value))
        form.addRow(title, switch)
    damping = QSpinBox()
    damping.setRange(0, 100)
    damping.setValue(cfg.damping)
    damping.setSuffix("%")
    form.addRow("String damping", damping)
    controls = QHBoxLayout()
    controls.addStretch()
    controls.addWidget(button("Cancel", d.reject))
    controls.addWidget(button("Save", d.accept, "primary"))
    layout.addLayout(controls)
    if d.exec() == QDialog.Accepted:
        cfg.gesture = pose.currentData()
        cfg.hold = hold.value()
        cfg.damping = damping.value()
        profile.strings = cfg
        state.save()


class StringsController(QObject):
    """Qt owns both overlay windows, the engine owns the latest landmark pair."""

    escaped = Signal()

    def __init__(self, window, state, controller):
        super().__init__(window)
        self.window = window
        self.c = controller
        self.state = state
        self.stage = None
        self.listener = None
        self.audio = Output()
        self.body = Instrument(self.pluck)
        self.body.reach = 1.20
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.escaped.connect(self.close)
        self.btn = button("Air Strings", self.toggle, icon_name="strings")
        self.btn.setToolTip("Open the desktop instrument · Configure gestures in Settings")
        window.dashboard.header.addWidget(self.btn)
        controller.state_changed.connect(self.sync)

    def toggle(self):
        if self.stage:
            self.close()
        else:
            self.open()

    def listen(self):
        try:
            if sys.platform == "win32":
                self.listener = WindowsShortcut("<esc>", self.close)
                return
        except OSError:
            pass
        try:
            from pynput.keyboard import GlobalHotKeys

            self.listener = GlobalHotKeys({"<esc>": self.escaped.emit})
            self.listener.start()
        except Exception:
            self.listener = None
            self.window.annotation.notify("Esc unavailable · use Close on the toolbar", self.stage.display)

    def paused(self):
        e = self.c.engine
        return bool(e and (e.mapper.paused or e.toggle_pause.is_set()))

    def open(self):
        c = self.c
        e = c.engine
        ink = self.window.annotation
        if self.stage:
            return
        if (
            c.ink.active
            or ink.canvas
            or ink.busy
            or ink.capturing
            or QApplication.activeModalWidget()
            or self.paused()
            or c.status in (c.STARTING, c.STOPPING)
            or (c.is_active and (c.silent or c.purpose or e is None or e.inhibit or e.sampler is not None))
        ):
            if e and e.instrument:
                e.instrument = False
            if not QApplication.activeModalWidget():
                ink.notify("Close annotation or testing and resume tracking first", self.window.screen())
            return
        c.strings_active = True
        if e:
            e.instrument = True
            e.router.cancel()
        cfg = self.state.profile.strings
        self.body.multi = cfg.multi
        self.audio.damping = cfg.damping / 100
        self.audio.status = "Audio off"
        self.audio_warning = False
        self.tracked = c.is_active
        self.source = getattr(e, "source_id", None)
        self.stage = Stage(self, QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen())
        self.reset()
        self.btn.setText("Close strings")
        # Move an active Workspace (including its preview) out of the way.
        # Never raise SMKGestura when the instrument was opened over another app.
        self.minimized = self.window.isActiveWindow() and not self.window.isMinimized()
        if self.minimized:
            self.window.showMinimized()
        self.window._sync_mini_view()
        self.window.feedback.hide()
        self.window.dial.hide()
        self.stage.show()
        self.stage.bar.show()
        self.stage.bar.raise_()
        self.listen()
        self.timer.start(16)
        self.window.status_text.setText("Air Strings · Esc to close")
        self.window.annotation.notify(
            "Air Strings   /   "
            + ("Aim with a V, join fingers to click · Pinch both hands to create" if c.is_active else "Mouse control")
            + "   ·   Esc to close",
            self.stage.display,
        )

    def close(self):
        stage, self.stage = self.stage, None
        if not stage:
            return
        self.timer.stop()
        self.audio.stop()
        self.body.reset()
        if self.listener:
            self.listener.stop()
            self.listener = None
        stage.close()
        self.btn.setText("Air Strings")
        self.c.strings_active = False
        e = self.c.engine
        if e:
            e.instrument = False
            e.instrument_frame = None
        if self.minimized and self.window.isVisible() and self.window.isMinimized():
            self.window.setWindowState(self.window.windowState() & ~Qt.WindowMinimized)
        self.window._on_state(self.c.status)

    def sync(self, *_):
        e = self.c.engine
        if self.stage:
            if (
                self.c.status == self.c.STOPPING
                or (self.tracked and self.c.status == self.c.STOPPED)
                or self.paused()
                or (self.c.is_active and (self.c.purpose or self.c.silent))
                or (e and not e.instrument)
            ):
                self.close()
        elif e and self.c.status == self.c.RUNNING and getattr(e, "instrument", False):
            self.open()

    def edit(self, op):
        if op == "Clear":
            if self.body.strings:
                self.body.change([])
        else:
            self.body.history(op == "Redo")
        self.stage.drag = None
        self.audio.stop()
        self.stage.bar.refresh()
        self.stage.update()

    def mode(self, name):
        self.body.mode = name
        self.body.reset()
        self.stage.drag = None
        if name == "Play" and not self.audio.mute:
            self.audio.start()
        self.stage.bar.refresh()
        self.stage.update()

    def pluck(self, uid, hz, strength):
        if self.stage and not self.paused() and not self.audio.mute and self.audio.volume:
            self.audio.start()
            self.audio.play(uid, hz, strength)

    def reset(self):
        self.latest = None
        self.previous_voices = frozenset()
        self.stage.update()
        self.aim_point = None
        self.stage.drag = None
        self.stage.hands = (None, None)
        self.body.reset()
        self.body.last_sample = None
        self.body.rearm = True
        self.stage.bar.reset_fingers()

    def toolbar_input(self, t, hands):
        if self.body.draft:
            return False
        bar = self.stage.bar
        points = []
        for hand in hands:
            gap = finger_gap(hand)
            if gap is None:
                points.append(None)
                continue
            x, y = self.body.screen(hand.image[8, :2])
            pos = self.stage.mapToGlobal(
                QPoint(round(x * (self.stage.width() - 1)), round(y * (self.stage.height() - 1)))
            )
            points.append((pos, gap))
        captured = self.aim_point is not None
        at = bar.point_tools(t, points)
        if at is None:
            self.aim_point = None
            if captured:
                self.body.reset()
                self.body.rearm = True
            return captured
        if self.stage:
            self.aim_point = QPointF(self.stage.mapFromGlobal(at))
            self.body.reset()
        return True

    def tick(self):
        self.sync()
        if not self.stage:
            return
        if self.stage.display not in QApplication.screens():
            self.close()
            return
        e = self.c.engine
        now = time.monotonic()
        if self.c.is_active:
            self.tracked = True
        item = e.instrument_frame if e and e.instrument else None
        source = getattr(e, "source_id", None)
        if self.source != source:
            self.source = source
            self.reset()
        if item and item[0] != self.latest and 0 <= now - item[0] < 0.25:
            t, a, b = item
            self.latest = t
            self.stage.hands = (a, b)
            self.stage.update()
            if not self.stage.drag and not self.toolbar_input(t, (a, b)):
                self.body.frame(t, (a, b))
        elif self.latest and (not item or now - self.latest > 0.25):
            self.reset()
            self.audio.stop()
        if self.stage:
            self.stage.bar.refresh()
            if self.audio.status.startswith("No audio") and not getattr(self, "audio_warning", False):
                self.audio_warning = True
                self.window.annotation.notify(self.audio.status, self.stage.display)
            # The desktop-sized layer can stay idle between input samples.
            if (
                now - self.body.last_note < 1.3
                or self.previous_voices != self.audio.active
                or self.state.profile.strings.diagnostics
            ):
                self.previous_voices = self.audio.active
                self.stage.update()
