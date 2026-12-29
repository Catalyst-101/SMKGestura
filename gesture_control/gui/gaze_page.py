"""Gaze preferences and an explicit, in-memory, dry-run evaluation workspace."""

import math
import time
from collections import deque

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..gaze import CHECK, GRID, LIMITS, MODES, Dwell, fit, metrics, predict, settings
from . import theme
from .widgets import Page, Toggle, bgr_to_pixmap, button, label


def line(*widgets):
    layout = QHBoxLayout()
    for w in widgets:
        if w is None:
            layout.addStretch()
        else:
            layout.addWidget(w)
    return layout


def ring(p, point, progress, r=24):
    p.setPen(QPen(QColor("#171717"), 6))
    p.drawEllipse(point, r, r)
    p.setPen(QPen(QColor("#f5f5f5"), 2))
    p.drawEllipse(point, r, r)
    p.setPen(QPen(QColor("#b8f34b"), 5))
    p.drawArc(QRectF(point.x() - r, point.y() - r, r * 2, r * 2), 1440, -int(5760 * progress))


class GazePage(Page):
    def __init__(self, state, c):
        super().__init__(
            "Eye Gaze (Testing)",
            "Choose a mode while stopped. Calibrate on this display, then practise before live control.",
        )
        self.state, self.c = state, c
        self.o = settings(state.profile.gaze)
        self.comparison = {}
        self.run = button("Start tracking", self.toggle, "primary")
        self.pause = button("Pause / resume", c.toggle_pause)
        self.header.addWidget(self.pause)
        self.header.addWidget(self.run)
        self.options = []
        self.group = QButtonGroup(self)
        modes = QHBoxLayout()
        modes.setSpacing(4)
        for name in MODES:
            b = button(name, lambda name=name: self.save("mode", name), "appNavTab")
            b.setCheckable(True)
            b.setChecked(name == self.o["mode"])
            self.group.addButton(b)
            self.options.append(b)
            modes.addWidget(b)
        self.body.addLayout(modes)
        self.info = label("", "muted", wrap=True)
        self.body.addWidget(self.info)
        self.preview = QLabel("Camera off")
        self.preview.setStyleSheet("background:#171717;color:#f5f5f5")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(270, 192)
        self.preview.setMaximumHeight(265)
        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        panel = QHBoxLayout()
        panel.addWidget(self.preview, 5)
        tools = QVBoxLayout()
        self.live = label("Stopped", "rowTitle", wrap=True)
        self.cal = label("", "muted", wrap=True)
        tools.addWidget(self.live)
        tools.addWidget(self.cal)
        self.calibrate = button("Start calibration", lambda: self.test("Calibrate"))
        self.validate = button("Validate calibration", lambda: self.test("Validate"))
        tools.addLayout(line(self.calibrate, self.validate))
        self.kind = QComboBox()
        self.kind.addItems(["Accuracy", "Dwell", "Hybrid", "Hand"])
        self.start = button("Start Testing", lambda: self.test(self.kind.currentText()), "primary")
        tools.addLayout(line(self.kind, self.start))
        self.options.extend([self.calibrate, self.validate, self.start, self.kind])
        self.safety = label("", "muted", wrap=True)
        tools.addWidget(self.safety)
        panel.addLayout(tools, 6)
        self.body.addLayout(panel)
        self.summary = label("", "muted", wrap=True)
        self.body.addWidget(self.summary)
        self.rows = []
        self.widgets = {}
        for modes, items in [
            ("12", [("indicator", "Gaze indicator"), ("smoothing", "Smoothing %"), ("sensitivity", "Sensitivity %")]),
            (
                "12",
                [
                    ("fixation", "Fixation Lock"),
                    ("fix_strength", "Stability %"),
                    ("smart", "Smart Cursor for Eye Gaze"),
                ],
            ),
            (
                "12",
                [
                    ("pull", "Pull %"),
                    ("attraction", "Distance px"),
                    ("highlight", "Highlight"),
                    ("lock_strength", "Target lock %"),
                ],
            ),
            ("2", [("assist", "Jump once on point"), ("pinch", "Direct look + pinch")]),
            ("1", [("dwell", "Dwell click"), ("delay", "Hold ms"), ("radius", "Radius px")]),
            ("1", [("blink", "Long blink click"), ("closure", "Closed ms"), ("cooldown", "Cooldown ms")]),
            ("1", [("scroll", "Edge scrolling"), ("zone", "Zone %"), ("speed", "Ticks/s"), ("wait", "Delay ms")]),
        ]:
            box = QWidget()
            layout = QHBoxLayout(box)
            layout.setContentsMargins(0, 4, 0, 4)
            for key, title in items:
                text = label(title)
                layout.addWidget(text)
                if key in LIMITS:
                    w = QSpinBox()
                    w.setRange(*LIMITS[key])
                    w.setValue(self.o[key])
                    w.setSingleStep(50 if key in ("delay", "wait", "closure", "cooldown") else 1)
                    signal = w.valueChanged
                else:
                    w = Toggle(self.o[key], title)
                    signal = w.toggled
                self.widgets[key] = w
                w.setAccessibleName(title)
                text.setBuddy(w)
                signal.connect(lambda v, key=key: self.save(key, v))
                layout.addWidget(w)
                layout.addStretch()
            self.options.append(box)
            self.body.addWidget(box)
            self.rows.append((modes, box))
        reset = button("Reset gaze controls", self.defaults)
        self.options.append(reset)
        self.body.addLayout(line(reset, None))
        self.advanced = QWidget()
        advanced = QVBoxLayout(self.advanced)
        self.stats = label("", "muted", wrap=True)
        detail = Toggle(self.o["detail"])
        detail.setAccessibleName("Eye landmarks and raw gaze")
        detail.toggled.connect(lambda v: self.save("detail", v))
        advanced.addLayout(
            line(
                label("Eye landmarks and raw gaze"),
                detail,
                None,
                button("Reset calibration", lambda: self.clear(False)),
                button("Delete calibration data", lambda: self.clear(True)),
            )
        )
        advanced.addWidget(self.stats)
        self.options.append(self.advanced)
        self.body.addLayout(
            line(
                button("Diagnostics and calibration data", lambda: self.advanced.setVisible(self.advanced.isHidden())),
                None,
            )
        )
        self.body.addWidget(self.advanced)
        self.advanced.hide()
        self.body.addStretch()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        c.frame_ready.connect(self.frame)
        c.state_changed.connect(self.refresh)
        state.changed.connect(self.refresh)
        self.refresh()

    def showEvent(self, event):
        self.refresh()
        self.timer.start(90)

    def hideEvent(self, event):
        self.timer.stop()

    def defaults(self):
        options = settings({})
        for key, w in self.widgets.items():
            w.blockSignals(True)
            (w.setChecked if isinstance(w, Toggle) else w.setValue)(options[key])
            w.blockSignals(False)
            self.o[key] = options[key]
        self.save("mode", self.o["mode"])

    def save(self, key, value):
        if key == "calibration" and value.get("key"):
            previous = [self.o["calibration"], *self.o["maps"]]
            self.o["maps"] = [c for c in previous if c and c.get("key") != value["key"]][:16]
        self.o[key] = value
        self.state.profile.gaze = self.o.copy()
        self.state.save()

    def clear(self, delete):
        if (
            QMessageBox.question(
                self,
                "Calibration",
                "Delete all saved gaze mappings on this device?"
                if delete
                else "Disable this mapping until recalibration?",
            )
            == QMessageBox.Yes
        ):
            if delete:
                self.o["maps"] = []
            if delete or self.selected_map:
                self.save("calibration", {} if delete else dict(self.selected_map, reset=True))
            self.summary.clear()

    def toggle(self):
        if self.c.is_active:
            self.c.stop()
        else:
            self.c.start(practice=self.state.profile.general.practice_mode)

    def refresh(self, *_):
        active = self.c.is_active
        p = self.state.profile
        for w in self.options:
            w.setDisabled(active)
        self.run.setText(
            "Stop tracking" if active else "Start practice" if p.general.practice_mode else "Start tracking"
        )
        self.pause.setEnabled(self.c.status == self.c.RUNNING)
        if not p.general.gaze_enabled:
            self.o["mode"] = MODES[0]
            self.group.buttons()[0].setChecked(True)
        mode = MODES.index(self.o["mode"])
        for modes, w in self.rows:
            w.setVisible(str(mode) in modes)
        self.info.setText(
            [
                "Point to move and pinch to select. Face tracking stays off.",
                "Look to move. Click and scroll are opt-in. Scroll by holding the middle of the top or bottom edge.",
                "Look, hold a point, then steer with your hand. Pinch to select. Open your palm to release.",
            ][mode]
        )
        cal = next(
            (
                m
                for m in [self.o["calibration"], *self.o["maps"]]
                if len(m.get("key", [])) >= 12
                and m["key"][6:8] == [p.features.source, p.general.camera_index]
                and (
                    p.features.source != "Phone Camera"
                    or (
                        m["key"][-1] == self.c.phone.lens and m["key"][8:10] == [p.features.mirror, p.features.rotation]
                    )
                )
            ),
            {},
        )
        self.selected_map = cal
        ready = bool(cal and not cal.get("reset"))
        self.calibrate.setText("Recalibrate" if ready else "Start calibration")
        self.validate.setEnabled(ready and not active)
        self.cal.setText(
            f"{p.features.source} · {p.general.camera_index}   /   "
            + (f"Saved mapping {cal.get('date', '')}\n{cal.get('report', '')}" if ready else "No active mapping")
        )
        self.safety.setText(
            (
                "Practice · no desktop actions"
                if (self.c.practice if active else p.general.practice_mode)
                else "Live control · Ctrl+Alt+G pauses input"
            )
            + " · Tests always simulate"
        )
        if not active:
            self.live.setText("Stopped")
            self.preview.setText("Camera off")
            self.stats.setText("Start tracking for camera, hand and face rates.")

    def frame(self, img):
        if self.isVisible() and img is not None and self.c.is_active:
            self.preview.setPixmap(
                bgr_to_pixmap(img).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def tick(self):
        e = self.c.engine
        if not e or not hasattr(e, "gaze"):
            return
        g = e.gaze
        s = g.sample if g else None
        self.live.setText(
            "Paused" if e.mapper.paused else (s.reason + "  " + (g.status or "") if s else e.controls.status)
        )
        self.stats.setText(
            (
                "Hands detected · "
                if e.latest and e.latest[1] is not None
                else "No hand · "
                if not g or not g.eye
                else "Hand detector off · "
            )
            + e.rates
            + " · "
            + self.o["mode"]
            + (f" · Raw {tuple(map(round, s.raw))} → filtered {tuple(map(round, s.pos))}" if s and s.pos else "")
        )

    def test(self, kind):
        if self.c.is_active:
            return
        if kind not in ("Calibrate", "Hand") and not self.validate.isEnabled():
            return QMessageBox.information(self, "Eye Gaze", "Calibrate this camera and screen first.")
        if not self.state.profile.permissions.get("camera"):
            return QMessageBox.warning(self, "Camera", "Enable Camera in Permissions first.")
        if kind in ("Hand", "Hybrid") and (
            not self.state.profile.permissions.get("mouse")
            or not all(self.state.profile.bindings[k].enabled for k in ("pointer_mode", "click"))
        ):
            return QMessageBox.warning(self, "Practice", "Enable Mouse, Pointer and Click to test hand input.")
        d = Trial(self, kind)
        d.setScreen(self.window().screen())
        d.setWindowState(Qt.WindowFullScreen)
        d.exec()
        d.deleteLater()
        self.refresh()


class Trial(QDialog):
    def __init__(self, page, kind):
        super().__init__(page, Qt.Dialog | Qt.FramelessWindowHint)
        self.page = page
        self.c = page.c
        self.kind = kind
        self.phase = kind
        self.targets = GRID if kind == "Calibrate" else CHECK
        self.i = 0
        self.ready = self.finished_test = False
        self.rows = []
        self.errors = []
        self.dispersions = []
        self.measured = 0
        self.pairs = []
        self.collect = deque(maxlen=12)
        self.total = self.valid = self.gaps = self.count = 0
        self.last = 0
        self.lost = False
        self.dwell = Dwell()
        self.times = []
        self.misses = self.incorrect = 0
        self.pos = None
        self.progress = 0
        self.heat = np.zeros((100, 160), np.float32)
        self.image = None
        self.overlay = False
        self.mapping = page.o["calibration"]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(25)
        self.note = "Sit comfortably with both eyes visible. Keep your head still.\n" + (
            "Follow each dot with your eyes. Hold until the ring fills."
            if kind in ("Calibrate", "Validate", "Accuracy")
            else "Look steadily at each target until it fills."
            if kind == "Dwell"
            else "Point, steer, pinch and release. Open your palm between targets."
        )
        self.bar = QWidget(self)
        layout = QHBoxLayout(self.bar)
        for name, fn in [
            ("Show / hide heatmap", self.toggle),
            ("Reset heatmap", self.clear),
            ("Export image", self.export),
            ("Done", self.accept),
        ]:
            layout.addWidget(button(name, fn))
        self.bar.hide()
        self.setFocusPolicy(Qt.StrongFocus)

    def done(self, result):
        self.timer.stop()
        if self.c.purpose == "gaze:" + self.kind and self.c.is_active:
            self.c.stop()
        super().done(result)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            return self.reject()
        if self.finished_test:
            return super().keyPressEvent(e)
        if e.key() == Qt.Key_R and self.ready:
            self.retry()
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and not self.ready:
            self.c.start(purpose="gaze:" + self.kind)
            if not self.c.is_active:
                return self.reject()
            self.extent = np.array(self.c.screen[2:4]) - 1
            self.ready = True
            self.started = None
            self.note = "Starting camera…"
            self.retry()
            self.update()

    def retry(self):
        self.progress = 0
        self.collect.clear()
        self.dwell.reset()
        self.since = time.monotonic()
        self.pos = None

    def target(self):
        return self.extent * self.targets[self.i]

    def advance(self):
        self.i += 1
        self.retry()
        if self.i < len(self.targets):
            return
        if self.phase == "Calibrate":
            try:
                self.mapping = fit(self.rows, self.context)
            except ValueError as exc:
                return self.finish(str(exc))
            self.phase = "Validate"
            self.targets = CHECK
            self.i = self.valid = self.total = self.count = self.gaps = self.measured = 0
            return
        elapsed = time.monotonic() - self.started
        if self.errors:
            report = metrics(self.errors, self.extent, self.valid, self.total)
            if np.mean(self.errors) > 0.095 * np.linalg.norm(self.extent) or self.valid < self.total * 0.65:
                report += " · Recalibration or Hybrid recommended"
            report += f" · Fixation spread {np.median(self.dispersions):.1f} px · Accepted {self.count / max(self.measured, 1):.0%} · {self.gaps} interruptions"
            if self.kind in ("Calibrate", "Validate"):
                self.page.save("calibration", dict(self.mapping, report=report, error=float(np.mean(self.errors))))
            report += f"\n{self.count} stable samples · {self.gaps} interruptions"
        else:
            report = (
                f"{len(self.times)} hits · {self.misses} missed · {self.incorrect} incorrect · Mean hit {np.mean(self.times):.2f}s"
                if self.times
                else f"No hits · {self.misses} missed · {self.incorrect} incorrect"
            )
        report += f" · Total {elapsed:.1f}s"
        if self.kind in ("Hand", "Hybrid"):
            self.page.comparison[self.kind] = report
            report = "\n".join(k + "   " + v for k, v in self.page.comparison.items())
        self.finish(report)

    def finish(self, report):
        self.finished_test = True
        self.c.stop()
        self.timer.stop()
        self.bar.adjustSize()
        self.bar.move((self.width() - self.bar.width()) // 2, self.height() - 70)
        self.bar.show()
        for b in self.bar.findChildren(QWidget)[:-1]:
            b.setEnabled(bool(self.heat.max()))
        self.page.summary.setText(report)
        self.note = report
        self.update()

    def tick(self):
        if not self.ready or self.finished_test:
            return
        if not self.c.is_active:
            self.reject()
            return
        e = self.c.engine
        if not e or self.c.status != self.c.RUNNING:
            return
        now = time.monotonic()
        g = e.gaze
        sample = g.sample if g else None
        t = sample.t if sample else e.latest[0] if e.latest else 0
        if e.mapper.paused or not t or now - t > 0.32:
            self.collect.clear()
            self.dwell.reset()
            self.pos = None
            if not self.lost and self.started is not None and not e.mapper.paused:
                self.gaps += 1
            self.lost = True
            self.note = "Paused · Ctrl+Alt+G" if e.mapper.paused else "Waiting for tracking"
            self.since = now
            self.update()
            return
        if self.last == t:
            return
        delta = min(0.15, max(0, t - self.last)) if self.last else 0
        self.last = t
        if self.started is None:
            self.started = now
            self.since = now
            self.context = g.key if g else None
            if g and self.kind != "Calibrate":
                self.mapping = g.mapping if not g.mapping.get("reset") else {}
        if g and (g.key != self.context or (self.kind != "Calibrate" and self.mapping.get("key") != g.key)):
            return self.finish("Camera or display changed. Recalibrate on this screen.")
        self.total += 1
        good = sample.data is not None if sample else bool(e.latest[2])
        if good:
            self.valid += 1
        elif not self.lost:
            self.gaps += 1
        self.lost = not good
        self.pos = sample.pos if sample else None
        if self.pos is not None and self.kind in ("Accuracy", "Dwell", "Hybrid"):
            x, y = np.clip(np.array(self.pos) / self.extent * [159, 99], 0, [159, 99]).astype(int)
            self.heat[y, x] += delta
        elapsed = now - self.since
        if self.phase in ("Calibrate", "Validate", "Accuracy"):
            if elapsed >= 0.52:
                self.measured += 1
            self.note = "Settle" if good else sample.reason
            if not good or elapsed < 0.52:
                self.collect.clear()
            else:
                self.collect.append(sample.data)
                self.note = "Hold still"
                if len(self.collect) > 3 and (np.std(self.collect, axis=0)[:4] > [0.026, 0.021, 0.032, 0.032]).any():
                    self.collect.popleft()
                    self.note = "Unsteady · keep head still"
                elif len(self.collect) == 12:
                    data = np.median(self.collect, axis=0)
                    self.count += len(self.collect)
                    if self.phase == "Calibrate":
                        self.rows.append(data)
                    else:
                        pos = predict(self.mapping, data) * self.extent
                        self.dispersions.append(
                            float(
                                np.median(
                                    [math.dist(predict(self.mapping, row) * self.extent, pos) for row in self.collect]
                                )
                            )
                        )
                        self.errors.append(math.dist(self.target(), pos))
                        self.pairs.append((self.target(), pos))
                    return self.advance()
            self.progress = len(self.collect) / 12
            if self.phase == "Validate" and sample.data and self.kind == "Calibrate":
                self.pos = tuple(predict(self.mapping, sample.data) * self.extent) if self.collect else None
        else:
            hit = False
            if self.phase == "Dwell":
                self.note = "Look at the target" if self.pos else sample.reason
                hit = self.dwell.update(t, self.pos, self.page.o)
                self.progress = self.dwell.progress
            else:
                ctl = e.controls
                self.note = ctl.cursor_state + " · Open palm between targets"
                cursor = ctl.monitor[2] if ctl.monitor else None
                self.pos = tuple(np.array(cursor) * self.extent) if cursor else None
                if e.selection and e.selection[0] > self.since:
                    hit = True
                    self.pos = tuple(np.array(e.selection[1]) * self.extent)
            if hit:
                if math.dist(self.pos, self.target()) <= self.radius():
                    self.times.append(elapsed)
                else:
                    self.incorrect += 1
                return self.advance()
            if elapsed > 16:
                self.misses += 1
                return self.advance()
        self.update()

    def radius(self):
        return max(45, min(self.extent) * 0.09)

    def toggle(self):
        if not self.heat.max():
            return
        self.overlay = not self.overlay
        density = cv2.GaussianBlur(self.heat, (0, 0), 3)
        intensity = np.uint8(density / density.max() * 255)
        rgba = cv2.cvtColor(cv2.applyColorMap(intensity, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGBA)
        rgba[:, :, 3] = np.minimum(intensity, 195)
        self.image = QImage(rgba.data, 160, 100, 640, QImage.Format_RGBA8888).copy()
        self.update()

    def clear(self):
        self.heat.fill(0)
        self.overlay = False
        self.image = None
        self.update()

    def export(self):
        if not self.heat.max():
            return
        if not self.overlay:
            self.toggle()
        path, _ = QFileDialog.getSaveFileName(self, "Export local heatmap", "gaze.png", "PNG (*.png)")
        if path:
            if not self.image.scaled(self.width(), self.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation).save(
                path
            ):
                QMessageBox.warning(self, "Export", "Could not save the image. Choose a writable folder.")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.CARD))
        ratio = self.devicePixelRatio()
        if self.overlay:
            p.drawImage(self.rect(), self.image)
            p.setPen(QColor(theme.TEXT))
            p.drawText(
                QRectF(0, 10, self.width(), 30),
                Qt.AlignCenter,
                "Time in region   ·   Blue   brief     /     Yellow   longer     /     Red   longest",
            )
        p.setPen(QColor(theme.TEXT))
        if not self.ready or self.finished_test:
            text = self.note + (
                "\n\nEnter to begin    /    Esc to leave    /    Desktop actions disabled" if not self.ready else ""
            )
            p.drawText(self.rect().adjusted(60, 0, -60, 0), Qt.AlignCenter | Qt.TextWordWrap, text)
            if self.pairs:
                p.drawText(
                    QRectF(0, self.height() - 118, self.width(), 30),
                    Qt.AlignCenter,
                    "Outline   requested position      /      Lime dot   estimate",
                )
            for target, actual in self.pairs:
                a, b = QPointF(*(target / ratio)), QPointF(*(actual / ratio))
                p.setPen(QPen(QColor(theme.TEXT), 2))
                p.drawLine(a, b)
                p.drawEllipse(a, 9, 9)
                p.setBrush(QColor(theme.ACCENT))
                p.drawEllipse(b, 6, 6)
                p.setBrush(Qt.NoBrush)
            return
        p.drawText(
            QRectF(0, 5, self.width(), 40),
            Qt.AlignCenter,
            f"{self.phase}  {self.i + 1}/{len(self.targets)}    ·    {self.note}",
        )
        p.drawText(
            QRectF(0, self.height() - 40, self.width(), 32),
            Qt.AlignCenter,
            "R  Retry target    /    Esc  Exit    /    Practice only",
        )
        at = QPointF(*(self.target() / ratio))
        radius = self.radius() / ratio if self.phase in ("Dwell", "Hand", "Hybrid") else 24
        ring(p, at, self.progress, radius)
        p.setBrush(QColor(theme.TEXT))
        p.setPen(Qt.NoPen)
        p.drawEllipse(at, 5, 5)
        if self.pos is not None:
            p.setBrush(QColor(theme.ACCENT))
            p.setPen(QPen(QColor("#171717"), 2))
            p.drawEllipse(QPointF(*(np.array(self.pos) / ratio)), 10, 10)
