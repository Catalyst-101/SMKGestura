"""Direct navigation for gesture configuration and action-free live trials."""

import math
import time

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..motion import SECONDARY
from ..steps import Step, describe_step, validate_step
from . import theme
from .editors import ActionPicker
from .features import Panel, choose, command, row
from .illustrations import GestureStill, PoseStill
from .widgets import Page, Toggle, bgr_to_pixmap, button, card, clear_layout, label


class Targets(QWidget):
    spots = ((0.28, 0.4, 32), (0.72, 0.58, 17), (0.48, 0.3, 23))

    def __init__(self):
        super().__init__()
        self.setMinimumSize(270, 210)
        self.reset()

    def reset(self):
        self.cursor = None
        self.index = self.misses = 0
        self.scrolled = False
        self.started = self.finished = None
        self.times = []
        self.update()

    def center(self, pos):
        return QPointF(pos[0] * self.width(), pos[1] * self.height())

    def select(self, pos, precision, delay):
        if self.finished or not pos or self.started is None:
            return
        target = self.spots[self.index]

        delta = self.center(pos) - self.center(target)
        hit = math.hypot(delta.x(), delta.y()) <= target[2]
        self.times.append(delay)
        if hit and (self.index != 1 or precision) and (self.index != 2 or self.scrolled):
            self.index += 1
            if self.index == len(self.spots):
                self.finished = time.monotonic()
        else:
            self.misses += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.SURFACE_2))
        p.setPen(QColor(theme.TEXT))
        if self.finished:
            p.drawText(self.rect(), Qt.AlignCenter, "Complete")
        else:
            spot = self.spots[self.index]
            p.setBrush(QColor(theme.ACCENT))
            p.setPen(QPen(QColor(theme.TEXT), 2))
            p.drawEllipse(self.center(spot), spot[2], spot[2])
        if self.cursor:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#171717"), 5))
            p.drawEllipse(self.center(self.cursor), 8, 8)
            p.setPen(QPen(QColor("#ffffff"), 2))
            p.drawEllipse(self.center(self.cursor), 8, 8)
        p.end()


class Lab(Page):
    def __init__(self, state, c, title, desc, kind):
        super().__init__(title, desc)
        self.state = state
        self.c = c
        self.kind = kind
        self.start = button("Start Testing", self.begin, "primary")
        self.header.addWidget(self.start)
        self.test = QWidget()
        self.test.hide()
        self.layout_test = QVBoxLayout(self.test)
        self.layout_test.setContentsMargins(0, 0, 0, 0)
        self.body.addWidget(self.test)
        self.exit = button("Exit Testing", self.end)
        self.again = button("Restart Test", self.reset)
        self.layout_test.addLayout(
            row(label("Practice only · Desktop actions disabled", "rowTitle"), self.again, self.exit)
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        c.state_changed.connect(self.changed)

    @property
    def f(self):
        return self.state.profile.features

    def save(self, key, value):
        setattr(self.f, key, value)
        self.state.save()

    def begin(self):
        if self.kind == "dual":
            needed = {"Scroll", "Precision"} - set(self.f.secondary.values())
            if needed or not all(self.state.profile.bindings[k].enabled for k in ("pointer_mode", "click")):
                return QMessageBox.information(
                    self,
                    "Practice setup",
                    "Enable Point and Pinch, then assign Precision and Scroll to secondary poses for this exercise.",
                )
        if self.c.status != self.c.STOPPED:
            return QMessageBox.information(
                self, "Camera in use", "Stop the current session in Workspace before testing."
            )
        self.reset()
        self.test.show()
        self.start.hide()
        if self.kind == "dual":
            self.preview.setFixedHeight(146)
            self.config.hide()
            self.notice.hide()
            self.page_subtitle_label.hide()
            self.assignments.hide()
        self.config.setDisabled(True)
        self.findChild(QScrollArea).verticalScrollBar().setValue(0)
        self.c.start(purpose=self.kind)
        self.changed(self.c.status)

    def end(self):
        if self.c.purpose == self.kind:
            self.c.stop()
        self.test.hide()
        self.start.show()
        if self.kind == "dual":
            self.preview.setFixedHeight(246)
            self.config.show()
            self.notice.show()
            self.page_subtitle_label.show()
            self.assignments.show()
        self.config.setEnabled(True)

    def changed(self, status):
        self.start.setEnabled(status == self.c.STOPPED)
        if status == self.c.STOPPED:
            self.end()

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start(65)
        self.changed(self.c.status)

    def hideEvent(self, event):
        self.timer.stop()
        if not self.test.isHidden():
            self.end()
        super().hideEvent(event)


class DualPage(Lab):
    def __init__(self, state, c):
        super().__init__(
            state,
            c,
            "Two-Hand Mode",
            "Point with your primary hand. Use the other for modifiers and shortcuts.",
            "dual",
        )
        self.config = QWidget()
        front = QHBoxLayout(self.config)
        front.setContentsMargins(0, 0, 0, 0)
        self.enable = Toggle(self.f.dual, "Two-Hand Mode")
        self.enable.toggled.connect(lambda v: self.save("dual", v))
        front.addWidget(self.enable)
        front.addWidget(label("Enable"))
        front.addSpacing(16)
        front.addWidget(label("Primary hand"))
        front.addWidget(choose(["Right", "Left"], self.f.dominant, self.role))
        front.addStretch()
        swap = self.swap = Toggle(False, "Swap Left and Right Hands")
        swap.toggled.connect(self.save_swap)
        front.addWidget(label("Swap Left and Right Hands"))
        front.addWidget(swap)
        self.body.insertWidget(1, self.config)
        self.notice = label("", "muted", wrap=True)
        self.body.insertWidget(2, self.notice)
        self.preview = QLabel("Start testing to check your hand positions")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumWidth(260)
        from PySide6.QtWidgets import QSizePolicy

        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.preview.setFixedHeight(246)
        self.preview.setStyleSheet("background:#171717;color:#f5f5f5")
        self.panels = [label("", "rowTitle", wrap=True) for _ in range(2)]
        self.scores = [label("", "muted", wrap=True) for _ in range(2)]
        monitor = QVBoxLayout()
        self.count = label("Camera offline", "section")
        monitor.addWidget(self.count)
        self.details = label("", "muted", wrap=True)
        monitor.addWidget(button("Action diagnostics", lambda: self.details.setVisible(self.details.isHidden())))
        monitor.addWidget(self.details)
        self.details.hide()
        for a, b in zip(self.panels, self.scores):
            monitor.addWidget(a)
            monitor.addWidget(b)
        box = QHBoxLayout()
        box.addWidget(self.preview, 5)
        box.addLayout(monitor, 4)
        self.body.insertLayout(3, box)
        c.frame_ready.connect(self.frame)
        self.area = Targets()
        self.task = label("", "rowTitle", wrap=True)
        self.summary = label("", "muted", wrap=True)
        self.effects = label("", "rowTitle", wrap=True)
        self.volume = QProgressBar()
        self.volume.setFormat("Practice volume  %p%")
        self.scroll = QProgressBar()
        self.scroll.setFormat("Scroll position  %v")
        self.layout_test.addWidget(self.task)
        side = QVBoxLayout()
        for w in (
            label("Simulated volume", "muted"),
            self.volume,
            label("Scroll position", "muted"),
            self.scroll,
            self.effects,
            self.summary,
        ):
            side.addWidget(w)
        trial = QHBoxLayout()
        trial.addWidget(self.area, 5)
        trial.addLayout(side, 4)
        self.layout_test.addLayout(trial)
        self.assignments = QWidget()
        columns = QHBoxLayout(self.assignments)
        columns.setContentsMargins(0, 0, 0, 0)
        self.titles = []
        for primary in (True, False):
            panel = card()
            form = QVBoxLayout(panel)
            title = label("", "section")
            self.titles.append(title)
            form.addWidget(title)
            if primary:
                for k, text in (
                    ("pointer_mode", "Point · Move cursor"),
                    ("click", "Pinch · Click or drag"),
                    ("double_click", "Peace · Double click"),
                ):
                    binding = state.profile.bindings[k]
                    on = Toggle(binding.enabled, text)
                    on.toggled.connect(lambda v, key=k: self.binding(key, v))
                    form.addLayout(row(GestureStill(k, 46), label(text), on))
                form.addLayout(
                    row(
                        label("Right click"),
                        choose(["pinky", "rock", "call", "Off"], self.f.right, lambda v: self.save("right", v)),
                    )
                )
                form.addWidget(
                    label(
                        "Open your palm away from the activation corner to exit. These primary bindings are shared with Gesture Lab.",
                        "muted",
                        wrap=True,
                    )
                )
                form.addWidget(label("Combined gestures", "section"))
                zoom = Toggle(self.f.zoom, "Hold both open palms then spread or close")
                zoom.toggled.connect(lambda v: self.save("zoom", v))
                form.addLayout(row(label("Both palms · Zoom"), zoom))
                form.addWidget(button("Alternate pinch action…", self.alternate))
                form.addStretch()
            else:
                for k in SECONDARY:
                    pic = (
                        GestureStill({"FIST": "fist", "PEACE": "peace", "OPEN_PALM": "swipe_right"}[k], 42)
                        if k.isupper()
                        else PoseStill(k, 42)
                    )
                    form.addLayout(
                        row(
                            pic,
                            label(k.replace("_", " ").title()),
                            choose(
                                [*SECONDARY.values(), "Shortcut"],
                                self.f.secondary[k],
                                lambda v, key=k: self.secondary(key, v),
                            ),
                        )
                    )
                chord = QLineEdit(self.f.shortcut)

                def check():
                    problem = validate_step(Step("hotkey", chord.text()))
                    if problem:
                        chord.setText(self.f.shortcut)
                        self.notice.setText(problem)
                    else:
                        self.save("shortcut", chord.text())

                chord.editingFinished.connect(check)
                form.addLayout(row(label("Shortcut"), chord))
            columns.addWidget(panel, 1)
        self.body.addWidget(self.assignments)
        self.body.addStretch()
        self.reset()
        self.roles()

    def save_swap(self, v):
        key = (
            "phone:" + self.c.phone.lens
            if self.f.source == "Phone Camera"
            else f"webcam:{self.state.profile.general.camera_index}"
        )
        self.f.camera_swaps[key] = v
        self.state.save()

    def sync_swap(self):
        self.swap.blockSignals(True)
        self.swap.setChecked(self.f.swap_for(self.state.profile.general.camera_index, self.c.phone.lens))
        self.swap.blockSignals(False)

    def role(self, v):
        self.save("dominant", v)
        self.roles()

    def roles(self):
        self.sync_swap()
        hand = self.f.dominant
        self.names = [hand + " Hand — Primary", ("Left" if hand == "Right" else "Right") + " Hand — Secondary"]
        for i, name in enumerate(self.names):
            self.titles[i].setText(name)
            self.panels[i].setText(name)
            self.scores[i].setText("Not detected")
        self.notice.setText(
            "Use Swap only if the camera reverses your physical hands. Testing works even when live Two-Hand Mode is off."
        )

    def binding(self, key, v):
        self.state.profile.bindings[key].enabled = v
        self.state.save()

    def secondary(self, key, v):
        self.f.secondary[key] = v
        self.state.save()

    def alternate(self):
        d = Panel(self, "Secondary modifier + primary pinch")
        picker = ActionPicker([Step(**v) for v in self.f.alternate])
        d.form.addRow(picker)

        def save():
            if picker.first_error() or not picker.steps():
                return QMessageBox.warning(d, "Action", picker.first_error() or "Select an action")
            self.save("alternate", [vars(s) for s in picker.steps()])
            d.accept()

        d.layout_.addWidget(button("Save", save, "primary"))
        d.exec()

    def changed(self, status):
        super().changed(status)
        self.enable.setEnabled(status == self.c.STOPPED)
        self.assignments.setEnabled(status == self.c.STOPPED)
        if status == self.c.STOPPED:
            self.preview.setText("Start testing to check your hand positions")
            self.count.setText("Camera offline")
            self.roles()

    def frame(self, image):
        if self.isVisible() and self.c.status == self.c.RUNNING:
            self.preview.setPixmap(
                bgr_to_pixmap(image).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def reset(self):
        self.area.reset()
        self.volume.setValue(50)
        self.scroll.setValue(50)
        self.effects.setText("Waiting for a modifier")
        self.last = ["—", "—"]
        self.summary.clear()
        self.task.setText("Point, then pinch the first target.")
        if self.c.engine and self.c.purpose == "dual":
            self.c.engine.controls.events.clear()

    def tick(self):
        self.sync_swap()
        e = self.c.engine
        if not e or not getattr(e, "controls", None) or self.c.status != self.c.RUNNING:
            return
        ctl = e.controls
        if not e.profile.features.dual:
            self.count.setText("Single-hand tracking · Stop to enable both hands")
            for item in self.scores:
                item.setText("Role assignment off")
            return
        data = ctl.monitor
        if not data:
            return
        a, b, pos, uncertain = data
        wait = max(0, ctl.cooldowns.get(ctl.key, 0) - time.monotonic())
        self.details.setText(
            ("Simulation · " if ctl.practice else "Live · ")
            + ctl.reason
            + f" · Cooldown {wait:.1f}s · Last secondary {ctl.last_action or '—'}"
        )
        self.count.setText(
            f"{sum(x[1] is not None for x in (a, b))} hands tracked" + (" · Identity uncertain" if uncertain else "")
        )
        for i, (pose, score, action, progress) in enumerate((a, b)):
            self.scores[i].setText(
                f"{pose} · Identity {score:.0%} · Hold {progress:.0%}\n{action}   /   Last {self.last[i]}"
                if score is not None
                else "Not detected"
            )
        if self.test.isHidden():
            return
        area = self.area
        area.cursor = pos if a[1] is not None else None
        if area.cursor and area.started is None:
            area.started = time.monotonic()
        while ctl.events:
            key, delay, where = ctl.events.popleft()
            if key == "Select":
                before = area.index
                area.select(where, delay[1], delay[0])
                self.last[0] = "Hit" if before != area.index else "Miss"
            else:
                self.last[1] = key
                self.effects.setText(f"{key} · {delay:.2f} s")
                if key.startswith("Volume"):
                    self.volume.setValue(max(0, min(100, self.volume.value() + (5 if key.endswith("up") else -5))))
                if key.startswith("Scroll"):
                    self.scroll.setValue(max(0, min(100, self.scroll.value() + (5 if key.endswith("down") else -5))))
                    if area.index == 2 and area.cursor:
                        area.scrolled = True
        area.update()
        self.task.setText(
            [
                "Point and pinch the first target.",
                "Hold Precision with your other hand, then pinch the small target.",
                "Select the final target." if area.scrolled else "Keep pointing and scroll with your other hand.",
                "Test complete · Restart or exit.",
            ][area.index]
        )
        if area.started:
            duration = (area.finished or time.monotonic()) - area.started
            total = len(area.times)
            score = (
                f"{area.index / total:.0%} · Mean pinch {sum(area.times) / total:.2f} s"
                if total
                else "No selections yet"
            )
            self.summary.setText(f"{area.index} hits · {area.misses} misses · {duration:.1f} s\n{score}")


class Trace(QWidget):
    def __init__(self, path=None):
        super().__init__()
        self.reference = path
        self.points = ()
        self.aspect = 4 / 3
        self.live = path is None
        if self.live:
            self.setMinimumSize(300, 272)
        else:
            self.setFixedSize(108, 78)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#202020" if self.live else theme.SURFACE_2))
        if self.reference:
            xs, ys = zip(*self.reference)
            scale = min(self.width(), self.height()) * 0.68
            pts = [
                QPointF(
                    self.width() / 2 + (x - (min(xs) + max(xs)) / 2) * scale,
                    self.height() / 2 + (y - (min(ys) + max(ys)) / 2) * scale,
                )
                for x, y in self.reference
            ]
            self.draw_path(p, pts, "#969696" if self.live else theme.TEXT, True)
        if self.points:
            self.draw_path(
                p,
                [
                    QPointF(
                        self.width() / 2 + (x - 0.5) * min(self.width(), self.height() * self.aspect),
                        self.height() / 2 + (y - 0.5) * min(self.height(), self.width() / self.aspect),
                    )
                    for x, y in self.points
                ],
                theme.ACCENT,
                False,
            )
        p.end()

    def draw_path(self, p, pts, color, reference):
        p.setPen(
            QPen(QColor(color), 3, Qt.DashLine if reference and self.live else Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        )
        p.drawPolyline(QPolygonF(pts))
        p.setBrush(QColor(theme.ACCENT))
        p.drawEllipse(pts[0], 4, 4)
        if not reference:
            p.drawEllipse(pts[-1], 6, 6)
        if len(pts) < 2:
            return
        i = len(pts) // 4 if reference else len(pts) - 1
        v = pts[i] - pts[max(0, i - 3)]
        angle = math.atan2(v.y(), v.x())
        p.setPen(QPen(QColor(color), 3))
        for offset in (-0.58, 0.58):
            p.drawLine(pts[i], pts[i] - QPointF(math.cos(angle + offset) * 10, math.sin(angle + offset) * 10))


class AirPage(Lab):
    def __init__(self, state, c):
        super().__init__(
            state,
            c,
            "Air Commands",
            "Hold your palm in the chosen upper corner, then point and draw. Fist or Esc cancels.",
            "air_lab",
        )
        self.config = QWidget()
        self.content = QVBoxLayout(self.config)
        self.content.setContentsMargins(0, 0, 0, 0)
        self.body.addWidget(self.config)
        self.guide = QComboBox()
        self.guide.currentIndexChanged.connect(self.reset)
        self.canvas = Trace()
        self.feedback = label("", "rowTitle", wrap=True)
        self.outcome = label("", "rowTitle", wrap=True)
        self.summary = label("", "muted", wrap=True)
        self.layout_test.addLayout(row(label("Practice goal"), self.guide))
        self.layout_test.addWidget(self.canvas)
        self.layout_test.addWidget(self.feedback)
        self.layout_test.addWidget(self.outcome)
        self.layout_test.addWidget(self.summary)
        self.details = label("", "muted", wrap=True)
        self.layout_test.addLayout(
            row(button("Trace diagnostics", lambda: self.details.setVisible(self.details.isHidden())), self.details)
        )
        self.details.hide()
        self.traces = [Trace([(0, 0)]) for _ in range(3)]
        self.layout_test.addLayout(row(*self.traces))
        for trace in self.traces:
            trace.hide()
        self.header.addWidget(button("New command", lambda: self.edit(None)))
        self.refresh()
        self.body.addStretch()
        self.noted = 0

    def changed(self, status):
        super().changed(status)
        self.config.setEnabled(status == self.c.STOPPED)

    def refresh(self):
        clear_layout(self.content)
        f = self.f
        self.guide.clear()
        self.guide.addItem("Free practice")
        enabled = Toggle(f.air, "Enable live Air Commands")
        enabled.toggled.connect(lambda v: self.save("air", v))
        minimum = QSpinBox()
        minimum.setRange(60, 98)
        minimum.setValue(f.threshold)
        minimum.setSuffix("%")
        minimum.valueChanged.connect(lambda v: self.save("threshold", v))

        def corner(v):
            self.save("corner", v)
            self.refresh()

        self.content.addLayout(
            row(
                enabled,
                label("Enable"),
                label("Upper corner"),
                choose(["Left", "Right"], f.corner, corner),
                label("Finish"),
                choose(
                    ["Open palm", "Peace"],
                    f.confirm.replace("_", " ").capitalize(),
                    lambda v: self.save("confirm", v.upper().replace(" ", "_")),
                ),
                label("Min. match"),
                minimum,
            )
        )

        def reset_drawing():
            from ..motion import Features

            defaults = Features()
            for key in ("draw_gain", "draw_smooth", "draw_area", "draw_min", "draw_hold", "draw_hand", "threshold"):
                setattr(f, key, getattr(defaults, key))
            self.state.save()
            self.refresh()

        def spin(key, low, high, suffix):
            box = QSpinBox()
            box.setRange(low, high)
            box.setSuffix(suffix)
            box.setValue(getattr(f, key))
            box.valueChanged.connect(lambda v: self.save(key, v))
            return box

        self.content.addLayout(
            row(
                label("Drawing hand"),
                choose(["Primary", "Left", "Right"], f.draw_hand, lambda v: self.save("draw_hand", v)),
                label("Sensitivity"),
                spin("draw_gain", 60, 240, "%"),
                label("Stabilization"),
                spin("draw_smooth", 0, 95, "%"),
            )
        )
        self.content.addLayout(
            row(
                label("Area"),
                spin("draw_area", 30, 85, "%"),
                label("Min. movement"),
                spin("draw_min", 5, 50, " ‰"),
                label("Hold"),
                spin("draw_hold", 250, 1500, " ms"),
                button("Reset drawing", reset_drawing),
            )
        )
        self.content.addWidget(label("Command library", "section"))
        for i, cmd in enumerate(f.commands):
            if cmd["enabled"]:
                self.guide.addItem(cmd["name"], cmd["samples"][0])
            line = card()
            layout = QHBoxLayout(line)
            layout.setContentsMargins(12, 8, 12, 8)
            layout.addWidget(Trace(cmd["samples"][0]))
            text = QVBoxLayout()
            text.addWidget(label(cmd["name"], "rowTitle", wrap=True))
            description = " → ".join(describe_step(Step(**s)) for s in cmd["steps"])
            text.addWidget(label("Palm · upper " + f.corner.lower() + "   /   " + description, "muted", wrap=True))
            layout.addLayout(text, 1)
            toggle = Toggle(cmd["enabled"], "Enable " + cmd["name"])

            def enable(v, item=cmd):
                item["enabled"] = v
                self.state.save()
                self.refresh()

            toggle.toggled.connect(enable)
            layout.addWidget(toggle)
            layout.addWidget(button("Edit", lambda index=i: self.edit(index)))
            test = button("Test", lambda name=cmd["name"]: self.guided(name))
            test.setEnabled(cmd["enabled"])
            layout.addWidget(test)
            self.content.addWidget(line)

    def guided(self, name):
        self.guide.setCurrentText(name)
        self.begin()

    def edit(self, index):
        if self.c.status != self.c.STOPPED:
            return QMessageBox.information(self, "Air Commands", "Stop tracking or exit testing before editing.")
        if command(self, self.c, self.f, index):
            self.state.save()
            self.refresh()

    def reset(self, *_):
        self.attempts = self.hits = self.duration = 0
        self.canvas.reference = self.guide.currentData()
        self.canvas.points = ()
        self.canvas.update()
        self.feedback.setText(
            "Hold palm · upper "
            + self.f.corner.lower()
            + "   /   Finish with "
            + self.f.confirm.lower().replace("_", " ")
        )
        self.outcome.clear()
        self.summary.setText("0 attempts")
        self.noted = 0
        if self.c.purpose == "air_lab" and self.c.engine:
            air = self.c.engine.controls.air
            if air.result:
                self.noted = air.result[0]
            if air.active:
                air.cancel = True

    def tick(self):
        if self.test.isHidden() or not self.c.engine:
            return
        air = self.c.engine.controls.air
        points, message, at = air.view
        from ..motion import normalize

        raw = [(x * air.aspect, y) for _, x, y in air.raw]
        filtered = [(x * air.aspect, y) for x, y in points]
        length = sum(math.dist(a, b) for a, b in zip(filtered, filtered[1:]))
        for trace, path in zip(self.traces, (raw, filtered, normalize(filtered).tolist() if filtered else [])):
            trace.setVisible(self.details.isVisible())
            trace.reference = path
            trace.update()
        self.details.setText(
            f"Raw {len(raw)} / filtered {len(points)} / normalized 64 · Length {length:.2f} frame heights · Similarity {air.ranks or '—'} · Threshold {self.f.threshold}% · {message}"
        )
        if self.canvas.points is not points:
            self.canvas.aspect = 1.0
            self.canvas.points = tuple(map(tuple, air.display(points)))
            self.canvas.update()
        self.feedback.setText(
            air.state
            + "   /   "
            + (
                message
                if air.active or air.state != "Idle"
                else "Palm upper "
                + self.f.corner.lower()
                + " · Point to draw · "
                + self.f.confirm.lower().replace("_", " ")
                + " to finish"
            )
        )
        result = air.result
        if not result or result[0] == self.noted:
            return
        self.noted, name, score, reason, seconds = result
        correct = bool(name and (self.guide.currentIndex() == 0 or name == self.guide.currentText()))
        self.attempts += 1
        self.hits += int(correct)
        self.duration += seconds
        self.outcome.setText(
            ("Recognized" if correct else "Try again")
            + " · "
            + (name or reason)
            + f" · {score}% similarity"
            + (" · " + message if message and "similarity" not in message else "")
        )
        self.summary.setText(
            f"{self.attempts} attempts   /   {self.hits} correct   /   {self.attempts - self.hits} failed   /   {self.hits / self.attempts:.0%}   /   Mean draw to result {self.duration / self.attempts:.2f} s"
        )
