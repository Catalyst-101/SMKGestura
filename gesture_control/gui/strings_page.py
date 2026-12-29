"""Native instrument stage. Tracking is owned by the shared engine."""

import math
import time
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QMenu,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from ..recognizer import HAND_CONNECTIONS
from ..string_audio import Output
from ..strings import MAX_STRINGS, Instrument
from . import theme
from .widgets import bgr_to_pixmap, button, label

COLORS = ("#B8F34B", "#3B82F6")


class Stage(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.body = page.body
        self.audio = page.audio
        self.hands = (None, None)
        self.frame = None
        self.camera = False
        self.bones = False
        self.drag = None
        self.paints = deque(maxlen=45)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(340, 215)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.setAccessibleName("Instrument. Drag to create, move across strings to play, click a string to erase.")

    def bounds(self):
        w, h = self.width(), self.height()
        width = min(w, h * self.body.aspect)
        height = width / self.body.aspect
        return QRectF((w - width) / 2, (h - height) / 2, width, height)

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

    def mouseMoveEvent(self, event):
        if self.page.paused():
            return
        pt = self.mouse(event)
        if self.drag:
            self.body.preview(self.drag, pt, time.monotonic())
        elif self.body.mode == "Play" and self.bounds().contains(event.position()):
            self.body.finger((-1, 8), pt, time.monotonic())

    def mouseReleaseEvent(self, event):
        if self.drag and not self.page.paused():
            self.body.preview(self.drag, self.mouse(event), time.monotonic())
            self.body.commit()
        self.drag = None

    def paintEvent(self, event):
        now = time.monotonic()
        self.paints.append(now)
        stage = self.bounds()
        b = self.body
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.BG))
        p.fillRect(stage, QColor(theme.CARD))
        video = self.camera and self.frame is not None
        if video:
            p.drawPixmap(stage.toRect(), self.frame)
            p.fillRect(stage, QColor(0, 0, 0, 90))
        ink = QColor("#F5F5F5" if video else theme.TEXT)

        def pos(pt):
            return stage.topLeft() + QPointF(pt[0] * stage.width(), pt[1] * stage.height())

        p.setClipRect(stage)
        guide = QColor(ink)
        guide.setAlpha(34)
        p.setPen(QPen(guide, 1))
        for x in range(1, 16):
            for y in range(1, 9):
                p.drawPoint(pos((x / 16, y / 9)))
        if not b.strings and not b.draft and not any(self.hands):
            self.empty(p, stage, ink)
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
            if draft or strength > 0.05:
                p.setPen(QPen(QColor("#273225"), 4))
                p.drawPath(path)
            p.setPen(QPen(line, 2.4, Qt.DashLine if draft else Qt.SolidLine))
            p.drawPath(path)
            p.setBrush(line)
            p.setPen(QPen(QColor(theme.TEXT if not video else "#222222"), 1))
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
                QColor(
                    theme.ACCENT if draft or s.uid in self.audio.active else "#171717" if video else theme.SURFACE_2
                ),
            )
            p.setPen(QColor("#171717") if draft or s.uid in self.audio.active else ink)
            p.drawText(box, Qt.AlignCenter, text)
        for role, h in enumerate(self.hands):
            if not h:
                continue
            tint = QColor(COLORS[role])
            if self.bones:
                p.setPen(QPen(tint, 1.8))
                for i, j in HAND_CONNECTIONS:
                    p.drawLine(pos(h.image[i]), pos(h.image[j]))
                for pt in h.image:
                    p.drawEllipse(pos(pt), 2, 2)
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
        if self.page.paused():
            p.fillRect(stage, QColor(0, 0, 0, 140))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(stage, Qt.AlignCenter, "Paused · Ctrl+Alt+G to resume")
        p.end()

    def empty(self, p, rect, ink):
        mid = rect.center()
        p.save()
        p.translate(mid)
        lengths = [(-98, 56), (-65, 96), (-84, 38)]
        for i, (left, right) in enumerate(lengths):
            p.setPen(QPen(QColor(theme.MUTED), 1.5))
            y = -46 + 18 * i
            p.drawLine(left, y, right, y)
            for end, color in [(left, COLORS[0]), (right, COLORS[1])]:
                p.setBrush(QColor(color))
                p.drawEllipse(QPointF(end, y), 4, 4)
        p.setPen(ink)
        font = p.font()
        font.setPixelSize(16)
        font.setWeight(font.Weight.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(-250, 15, 500, 27), Qt.AlignCenter, "Pinch with both hands to make a string")
        font.setPixelSize(13)
        font.setWeight(font.Weight.Normal)
        p.setFont(font)
        p.drawText(QRectF(-250, 44, 500, 21), Qt.AlignCenter, "Move apart, then let go. Or drag with your mouse.")
        p.restore()


class StringsPage(QWidget):
    def __init__(self, c):
        super().__init__()
        self.c = c
        self.audio = Output()
        self.body = Instrument(self.pluck)
        self.stage = Stage(self)
        self.previous_pause = False
        self.latest = None
        self.full = False
        self.active = False
        self.setObjectName("page")
        col = QVBoxLayout(self)
        col.setContentsMargins(16, 12, 16, 12)
        col.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(label("Air Strings", "title"))
        self.status = label("", "muted")
        header.addWidget(self.status)
        header.addStretch()
        self.start = button("Start camera", self.camera, "primary")
        self.pause = button("Pause", c.toggle_pause)
        self.screen_button = button("Fullscreen", self.fullscreen)
        menu = QMenu(self)
        self.diagnostics = False
        for text, target, key in [
            ("Camera background", self.stage, "camera"),
            ("Hand landmarks", self.stage, "bones"),
            ("Multiple fingertips", self.body, "multi"),
            ("Diagnostics", self, "diagnostics"),
        ]:
            a = menu.addAction(text)
            a.setCheckable(True)
            a.toggled.connect(lambda v, x=target, k=key: self.option(x, k, v))
        damping = QWidget()
        row = QHBoxLayout(damping)
        row.addWidget(label("Damping"))
        decay = QSlider(Qt.Horizontal)
        decay.setAccessibleName("String damping")
        decay.setRange(0, 100)
        decay.setValue(round(100 * self.audio.damping))
        decay.valueChanged.connect(lambda v: setattr(self.audio, "damping", v / 100))
        row.addWidget(decay)
        entry = QWidgetAction(menu)
        entry.setDefaultWidget(damping)
        menu.addAction(entry)
        options = button("Options")
        options.setMenu(menu)
        for w in (self.start, self.pause, options, self.screen_button):
            header.addWidget(w)
        col.addLayout(header)
        col.addWidget(self.stage, 1)
        self.help = label("", "muted", wrap=True)
        col.addWidget(self.help)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(4)
        self.group = QButtonGroup(self)
        for name in ("Create", "Play", "Erase"):
            b = button(name, lambda n=name: self.mode(n), "appNavTab")
            self.group.addButton(b)
            b.setCheckable(True)
            b.setChecked(name == "Create")
            toolbar.addWidget(b)
        toolbar.addStretch()
        self.undo = button("Undo", lambda: self.edit("Undo"))
        self.redo = button("Redo", lambda: self.edit("Redo"))
        self.clear = button("Clear", lambda: self.edit("Clear"))
        for w in [self.undo, self.redo, self.clear]:
            toolbar.addWidget(w)
        toolbar.addStretch()
        self.mute = button("Mute", self.toggle_mute)
        toolbar.addWidget(self.mute)
        volume = QSlider(Qt.Horizontal)
        volume.setAccessibleName("Master volume")
        volume.setRange(0, 100)
        volume.setValue(55)
        volume.setFixedWidth(96)
        volume.valueChanged.connect(lambda v: setattr(self.audio, "volume", v / 100))
        toolbar.addWidget(volume)
        col.addLayout(toolbar)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        for name, callback in [
            ("Ctrl+Z", self.undo.click),
            ("Ctrl+Y", self.redo.click),
            ("Esc", self.escape),
            ("F11", self.fullscreen),
        ]:
            shortcut = QShortcut(name, self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(callback)
        self.mode("Create")

    def option(self, target, key, v):
        setattr(target, key, v)
        if key == "diagnostics" and not v:
            self.help.setText(self.guide)
        if key == "multi":
            self.body.contacts.clear()
        if key == "camera" and not v:
            self.stage.frame = None

    def escape(self):
        if self.full:
            self.fullscreen()
        else:
            self.body.reset()
            self.stage.drag = None

    def fullscreen(self):
        w = self.window()
        if not self.full:
            self.old_state = w.windowState()
        self.full = not self.full
        for bar in (w.top_bar, w.nav_bar):
            bar.setVisible(not self.full)
        self.screen_button.setText("Exit full" if self.full else "Fullscreen")
        if self.full:
            w.showFullScreen()
        else:
            w.setWindowState(self.old_state)

    def edit(self, op):
        self.stage.drag = None
        if op == "Clear":
            if self.body.strings:
                self.body.change([])
        else:
            self.body.history(op == "Redo")
        self.audio.stop()

    def mode(self, name):
        self.body.mode = name
        self.stage.drag = None
        self.body.reset()
        if name == "Play" and not self.paused() and not self.audio.mute:
            self.audio.start()
        self.guide = {
            "Create": "Pinch with both hands or drag. Release to set the note. Longer strings play lower notes.",
            "Play": "Cross a string with your index finger or mouse. Move faster for a brighter, louder note.",
            "Erase": "Pinch near a string or click it to remove it. Undo restores it.",
        }[name]
        self.help.setText(self.guide)

    def toggle_mute(self):
        self.audio.mute = not self.audio.mute
        self.mute.setText("Unmute" if self.audio.mute else "Mute")

    def pluck(self, uid, hz, strength):
        if not self.paused() and self.active:
            if self.audio.mute or not self.audio.volume:
                return
            self.audio.start()
            self.audio.play(uid, hz, strength)

    def paused(self):
        e = self.c.engine
        return bool(e and (e.mapper.paused or e.toggle_pause.is_set()))

    def camera(self):
        if self.c.is_active:
            self.c.stop()
            self.silence()
        elif self.c.status == self.c.STOPPED:
            self.c.start(purpose="strings")

    def showEvent(self, event):
        self.active = True
        self.c.strings_active = True
        self.c.ink.set(False)
        e = self.c.engine
        if e and not self.c.purpose and not self.c.silent:
            e.instrument = True
            e.router.cancel()
        self.stage.paints.clear()
        self.timer.start(16)
        self.tick()

    def silence(self):
        self.audio.stop()
        self.body.reset()
        self.body.last_sample = None
        self.body.rearm = True
        self.stage.drag = None
        self.stage.hands = (None, None)
        self.stage.frame = None
        self.latest = None

    def leave(self):
        self.active = False
        self.timer.stop()
        self.silence()
        if self.full:
            self.fullscreen()
        self.c.strings_active = False
        if self.c.purpose == "strings":
            self.c.stop()
        elif self.c.engine and getattr(self.c.engine, "instrument", False):
            self.c.engine.instrument = False

    def hideEvent(self, event):
        # Minimize/tray and native fullscreen changes can also hide the page.
        # Only a page change should give live desktop control back.
        if self.isHidden():
            self.leave()
        else:
            self.timer.stop()
            self.silence()
        super().hideEvent(event)

    def tick(self):
        e = self.c.engine
        running = self.c.status == self.c.RUNNING
        self.start.setText("Stop tracking" if self.c.is_active else "Start tracking")
        self.start.setEnabled(self.c.is_active or self.c.status == self.c.STOPPED)
        self.pause.setEnabled(running)
        paused = self.paused()
        self.pause.setText("Resume" if paused else "Pause")
        if paused and not self.previous_pause:
            self.silence()
        self.previous_pause = paused
        now = time.monotonic()
        item = e.instrument_frame if running and e and getattr(e, "instrument", False) and not paused else None
        source = getattr(e, "source_id", None)
        if source != getattr(self, "source", None):
            self.source = source
            self.silence()
        if item and item[0] != self.latest and 0 <= now - item[0] < 0.25:
            t, a, b, img = item
            self.latest = t
            self.stage.hands = (a, b)
            aspect = img.shape[1] / img.shape[0]
            if abs(aspect - self.body.aspect) > 0.01:
                self.body.reset()
                self.body.rearm = True
                self.stage.drag = None
            self.body.aspect = aspect
            if not self.stage.drag:
                self.body.frame(t, (a, b))
            if self.stage.camera:
                self.stage.frame = bgr_to_pixmap(img)
        elif self.latest and (not item or now - self.latest > 0.25):
            self.silence()
        body = self.body
        self.undo.setEnabled(bool(body.undo_stack))
        self.redo.setEnabled(bool(body.redo_stack))
        self.clear.setEnabled(bool(body.strings))
        state = (
            "Mouse"
            if not running
            else "Stop test first"
            if self.c.purpose and self.c.purpose != "strings"
            else "Waiting"
            if not self.latest
            else "Open both hands"
            if self.body.mode == "Create" and self.body.rearm and all(self.stage.hands)
            else f"{sum(h is not None for h in self.stage.hands)} hands"
        )
        self.status.setText(
            f"{state}   /   {len(body.strings)} of 24   /   "
            + (body.note if now - body.last_note < 1 else self.audio.status)
        )
        if self.diagnostics and len(self.stage.paints) > 1:
            pts = self.stage.paints
            self.help.setText(
                f"Stage {(len(pts) - 1) / max(0.001, pts[-1] - pts[0]):.0f} FPS · {self.audio.underruns} underruns · {len(self.audio.active)} voices   "
                + getattr(e, "rates", "")
            )
        self.stage.update()
