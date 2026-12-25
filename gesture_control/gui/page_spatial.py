"""Single spatial workspace with a reversible arrangement draft and two local overlays."""

import time

import numpy as np
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..inputs import Direction, Press
from ..interaction import Segment, Wheel, sector
from ..windows import LAYOUTS, Desktop, absolute, discover, monitors, relative, valid
from ..workspaces import Workspaces
from .desks import Library, Restore
from .overview import VIEWS, Overview, Preview
from .screen_tools import Annotate, Ink, Keyboard
from .spatial import Dial
from .widgets import button, label


class SpatialPage(QWidget):
    def __init__(self, state, c):
        super().__init__()
        self.state = state
        self.c = c
        self.desktop = Desktop(self.allowed)
        self.db = Workspaces(state.path.with_name("workspaces.json"))
        self.restore = Restore(self)
        self.layer = None
        self.ink = {}
        self.menu = None
        self.mode = "Spatial"
        self.gain = 1.35
        self.direction = Direction()
        self.press = Press()
        self.last = 0
        self.last_seen = None
        self.fist = None
        self.palm = None
        self.busy = False
        self.resume_arrangement = False
        col = QVBoxLayout(self)
        col.setContentsMargins(14, 10, 14, 8)
        col.setSpacing(8)
        bar = QHBoxLayout()
        col.addLayout(bar)
        self.view_picker = QComboBox()
        self.view_picker.addItems(VIEWS)
        self.view_picker.textActivated.connect(lambda name: self.view.set_view(name))
        bar.addWidget(self.view_picker)
        self.track = button("Start hands", self.hands, "primary", "camera")
        bar.addWidget(self.track)
        self.arrange = button("Arrange", self.switch)
        bar.addWidget(self.arrange)
        bar.addStretch()
        bar.addWidget(button("Profiles", self.profiles))
        tools = button("Tools")
        self.tools = QMenu(tools)
        tools.setMenu(self.tools)
        for name, fn in [
            ("Annotate screen", lambda: self.open_layer("Annotate")),
            ("Keyboard for selected window", lambda: self.open_layer("Keyboard")),
            ("Command wheel   F8", self.wheel),
            ("Reset view", lambda: self.view.set_view(self.view_picker.currentText())),
            ("Hand reach…", self.reach),
            ("Choose display…", self.display_choice),
        ]:
            self.tools.addAction(name, fn)
        bar.addWidget(tools)
        bar.addWidget(button("Refresh", self.refresh))
        self.plan_bar = QWidget()
        line = QHBoxLayout(self.plan_bar)
        line.setContentsMargins(0, 0, 0, 0)
        self.plan = QComboBox()
        self.plan.addItems(list(LAYOUTS))
        self.plan.currentIndexChanged.connect(self.reset_plan)
        line.addWidget(self.plan)
        self.display_picker = QComboBox()
        self.display_picker.currentIndexChanged.connect(self.reset_plan)
        line.addWidget(self.display_picker)
        line.addStretch()
        line.addWidget(button("Undo layout", self.undo))
        line.addWidget(button("Apply layout", self.apply, "primary"))
        self.plan_bar.hide()
        col.addWidget(self.plan_bar)
        body = QHBoxLayout()
        col.addLayout(body, 1)
        self.view = Overview()
        body.addWidget(self.view, 1)
        self.view.chosen.connect(self.select)
        self.view.activate.connect(self.activate)
        side = QWidget()
        side.setFixedWidth(236)
        right = QVBoxLayout(side)
        right.setContentsMargins(4, 0, 0, 0)
        body.addWidget(side)
        self.count = label("Windows", "componentTitle")
        right.addWidget(self.count)
        self.list = QListWidget()
        self.view.source_list = self.list
        right.addWidget(self.list, 1)
        self.list.currentRowChanged.connect(self.choose)
        self.list.itemDoubleClicked.connect(lambda _: self.activate())
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.PlainText)
        self.info.setMaximumHeight(66)
        right.addWidget(self.info)
        self.open_btn = button("Activate", self.activate)
        right.addWidget(self.open_btn)
        self.more = button("Window actions")
        self.actions = QMenu(self.more)
        self.more.setMenu(self.actions)
        right.addWidget(self.more)
        self.actions.addAction("Live preview", self.preview)
        self.actions.addAction("Annotate this window", self.annotate_selected)
        for title, op in [("Minimize", "minimized"), ("Maximize", "maximized"), ("Restore", "normal")]:
            self.actions.addAction(title, lambda checked=False, op=op: self.operation(op))
        self.actions.addAction("Move to display…", self.move_display)
        self.actions.addAction("Close window…", self.close_window)
        self.status = QLabel()
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setTextFormat(Qt.PlainText)
        col.addWidget(self.status)
        self.poll = QTimer(self)
        self.poll.setInterval(30)
        self.poll.timeout.connect(self.tick)
        self.rec = QTimer(self)
        self.rec.setInterval(300000)
        self.rec.timeout.connect(self.observe)
        c.state_changed.connect(self.on_state)
        c.workspace_requested.connect(self.command)
        c.local_key.connect(self.hotkey)
        state.changed.connect(self.check_permissions)
        for key, fn in [("F8", self.wheel), ("Escape", self.cancel), ("Ctrl+R", self.refresh)]:
            sh = QShortcut(key, self)
            sh.setContext(Qt.WidgetWithChildrenShortcut)
            sh.activated.connect(fn)

    def allowed(self, key):
        return self.state.profile.permissions.get(key, False)

    def permission(self, key):
        if self.allowed(key):
            return True
        from ..profile import PERMISSIONS

        p = PERMISSIONS[key]
        if (
            QMessageBox.question(
                self, "Allow " + p.name + "?", p.description + "\n\nEnable this permission until revoked in Settings?"
            )
            != QMessageBox.Yes
        ):
            return False
        self.state.profile.permissions[key] = True
        self.state.save()
        return True

    def check_permissions(self):
        if isinstance(self.layer, Keyboard) and not all(self.allowed(k) for k in ("windows", "typing", "keyboard")):
            self.finish()
        if not self.allowed("windows"):
            self.restore.cancel()

    def showEvent(self, e):
        self.c.enter(self.mode)
        self.refresh()
        self.poll.start()
        self.rec.start()
        self.on_state()
        if self.db.collect:
            self.observe()

    def hideEvent(self, e):
        self.resume_arrangement = False
        self.poll.stop()
        self.rec.stop()
        self.restore.cancel()
        self.finish()

    def observe(self):
        if self.db.collect and self.isVisible():
            try:
                self.db.observe(discover())
            except (OSError, ValueError) as e:
                self.notify(str(e))

    def notify(self, text):
        self.status.setText(text)
        self.status.setToolTip(text)

    def refresh(self):
        self.dismiss()
        self.displays = monitors()
        monitor = self.display_picker.currentData()
        self.display_picker.blockSignals(True)
        self.display_picker.clear()
        for i, k in enumerate(self.displays):
            self.display_picker.addItem(f"Display {i + 1}", k)
        self.display_picker.setCurrentIndex(max(0, self.display_picker.findData(monitor)))
        self.display_picker.blockSignals(False)
        self.view.set_windows(discover())
        self.list.blockSignals(True)
        self.list.clear()
        for w in self.view.windows:
            self.list.addItem(w.title)
            item = self.list.item(self.list.count() - 1)
            item.setIcon(self.view.icons[w.hwnd])
            item.setToolTip(w.title)
        self.list.blockSignals(False)
        self.select()
        self.count.setText(f"Windows   /   {len(self.view.windows)}")
        self.reset_plan()

    def select(self, *_):
        w = self.view.selected
        self.list.blockSignals(True)
        self.list.setCurrentRow(self.view.windows.index(w) if w else -1)
        self.list.blockSignals(False)
        self.info.setText(
            f"{w.exe}   ·   {w.state}\n{w.rect[2]} × {w.rect[3]}   /   {w.monitor.split(chr(92))[-1]}"
            if w
            else "No selection"
        )
        self.open_btn.setEnabled(bool(w))
        self.more.setEnabled(bool(w))

    def choose(self, i):
        if i >= 0:
            self.view.choose(self.view.windows[i])

    def reset_plan(self, *_):
        if self.view.arrange and self.display_picker.currentData():
            self.view.plan(self.displays[self.display_picker.currentData()], self.plan.currentText())
            self.notify(
                "Draft only   /   Drop a window into a region. Swipe left/right to snap or up/down to maximize/minimize."
            )
        else:
            self.notify(
                "Overview only   /   Drag a panel, scroll to zoom or right-drag to orbit. Hold an open palm for commands."
            )

    def switch(self):
        self.restore.cancel()
        self.dismiss()
        if self.layer:
            self.finish()
        if not self.displays:
            self.notify("No Windows display available.")
            return
        self.view.cancel()
        self.view.hit = []
        self.view.arrange = not self.view.arrange
        self.mode = "Arrange" if self.view.arrange else "Spatial"
        self.resume_arrangement = self.c.status == self.c.RUNNING and self.c.mode != "Paused"
        self.c.enter(self.mode)
        self.arrange.setText("Exit arrange" if self.view.arrange else "Arrange")
        self.list.setDragEnabled(self.view.arrange)
        self.plan_bar.setVisible(self.view.arrange)
        self.view_picker.setVisible(not self.view.arrange)
        self.reset_plan()
        self.view.update()

    def apply(self):
        changes = [
            (w, self.view.draft[w.hwnd], self.view.states.get(w.hwnd, "normal"))
            for w in self.view.windows
            if w.hwnd in self.view.draft
        ]
        if not changes:
            self.notify("Select a window, then choose a region first.")
            return
        if monitors() != self.displays:
            self.refresh()
            self.notify("Display changed. Review layout again.")
            return
        if self.permission("windows"):
            errors = self.desktop.apply(changes)
            self.notify(" · ".join(errors) if errors else "Applied. Use Undo layout to restore the previous bounds.")

    def undo(self):
        if not self.desktop.previous:
            return self.notify("No previous layout in this session.")
        errors = self.desktop.undo()
        self.refresh()
        self.notify(" · ".join(errors) or "Previous bounds restored.")

    def operation(self, verb, confirmed=False):
        selected = self.view.selected
        if selected and self.permission("windows") and selected == self.view.selected:
            try:
                self.desktop.act(self.view.selected, verb, confirmed=confirmed)
            except OSError as e:
                self.notify(str(e))
                return False
            if verb != "activate":
                QTimer.singleShot(320, self.refresh)
            return True

    def activate(self):
        if self.operation("activate"):
            self.finish()

    def close_window(self):
        w = self.view.selected
        if (
            w
            and QMessageBox.question(
                self,
                "Request close?",
                "Close " + w.title + "? The application may ask to save work.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            if self.view.selected == w:
                self.operation("close", True)

    def annotate_selected(self):
        w = self.view.selected
        if w and w.monitor in self.displays and self.operation("activate"):
            self.display_picker.setCurrentIndex(self.display_picker.findData(w.monitor))
            self.open_layer("Annotate")

    def preview(self):
        if self.view.selected:
            Preview(self.view.selected, self).exec()

    def reach(self):
        v, ok = QInputDialog.getDouble(self, "Pointer range", "Reach multiplier", self.gain, 0.5, 3, 2)
        if ok:
            self.gain = v

    def display_choice(self):
        if not self.displays:
            return False
        items = [self.display_picker.itemText(i) for i in range(self.display_picker.count())]
        v, ok = QInputDialog.getItem(self, "Display", "Choose display", items, 0, False)
        if ok:
            self.display_picker.setCurrentIndex(items.index(v))
        return ok

    def move_display(self):
        w = self.view.selected
        if not w or not self.permission("windows") or not self.display_choice():
            return
        if w.monitor not in self.displays:
            return self.refresh()
        rect = absolute(relative(w.rect, self.displays[w.monitor]), self.displays[self.display_picker.currentData()])
        self.notify(" · ".join(self.desktop.apply([(w, rect, w.state)])) or "Moved to selected display.")

    def profiles(self):
        if self.db.error:
            return self.notify(self.db.error)
        Library(self).exec()

    def restore_profile(self, p):
        self.c.stop()
        if self.layer:
            self.finish()
        if self.view.arrange:
            self.switch()
        self.restore.run(p)

    def command(self, cmd, session):
        if (
            session is not self.c._stop
            or session.is_set()
            or self.c.practice
            or (self.c.engine and self.c.engine.toggle_pause.is_set())
            or self.c.mode != "Desktop"
            or not self.allowed("windows")
        ):
            return
        self.window().show_window()
        self.window().nav_buttons["Spatial View"].click()
        if cmd == "Spatial" and self.view.arrange:
            self.switch()
        if cmd.startswith("profile:"):
            p = next((a for a in self.db.profiles if a["id"] == cmd[8:]), None)
            if p and QMessageBox.question(self, "Restore workspace", "Apply " + p["name"] + "?") == QMessageBox.Yes:
                self.restore_profile(p)
            elif not p:
                self.notify("Profile no longer exists.")
        elif cmd == "Arrange" and not self.view.arrange:
            self.switch()
        elif cmd == "Annotate":
            self.open_layer(cmd)
        elif cmd == "Keyboard":
            if (
                self.view.selected
                and QMessageBox.question(self, "Virtual keyboard", "Type in " + self.view.selected.title + "?")
                == QMessageBox.Yes
            ):
                self.open_layer(cmd)

    def hands(self):
        self.restore.cancel()
        if self.c.is_active:
            self.c.stop()
        elif self.c.status == self.c.STOPPED:
            self.c.start(purpose=self.mode)

    def on_state(self, *_):
        c = self.c
        if c.status == c.STOPPED and self.resume_arrangement:
            self.resume_arrangement = False
            if self.isVisible() and c.workspace == self.mode and self.mode in ("Spatial", "Arrange"):
                self.hands()
                return
        self.track.setText("Stop hands" if c.is_active else "Start hands")
        self.track.setEnabled(c.status in (c.STOPPED, c.RUNNING))
        if self.layer:
            self.layer.shortcuts(c.status == c.STOPPED)
            self.layer.hand_btn.setEnabled(c.status in (c.STOPPED, c.RUNNING))
            self.layer.hand_btn.setText("Stop hands" if c.is_active else "Hands")
            if isinstance(self.layer, Annotate):
                self.layer.bar.adjustSize()
            if c.status in (c.STOPPED, c.STOPPING) and self.layer.tracked:
                self.finish()
            elif c.status == c.RUNNING:
                self.layer.tracked = True
        if c.status != c.RUNNING:
            self.reset_input()
        if c.status == c.STOPPING:
            self.restore.cancel()

    def open_layer(self, mode):
        self.restore.cancel()
        if self.layer:
            self.finish()
        screen = next(
            (s for s in QApplication.screens() if s.name() == self.display_picker.currentData()), self.window().screen()
        )
        if mode == "Keyboard":
            w = self.view.selected
            if not valid(w):
                self.notify("Refresh and select the destination window first.")
                return
            if not all(self.permission(k) for k in ("windows", "keyboard", "typing")):
                return
            if self.view.selected != w or not self.operation("activate"):
                return
            layer = Keyboard(self, screen, w)
        else:
            layer = Annotate(self, screen, self.ink.setdefault(screen.name(), Ink()))
        was = self.c.is_active
        self.c.enter(mode)
        self.mode = mode
        self.layer = layer
        layer.tracked = False
        layer.show()
        self.on_state()
        if was:
            self.notify("Press Hands on the overlay to restart tracking in this mode.")

    def finish(self):
        self.dismiss()
        layer, self.layer = self.layer, None
        if layer and not layer.closed:
            layer.close()
        owned = self.c.workspace == self.mode
        self.mode = "Arrange" if self.view.arrange else "Spatial"
        if owned:
            self.c.stop()
            self.c.enter(self.mode)
        self.reset_input()

    def cancel(self):
        self.resume_arrangement = False
        self.restore.cancel()
        if self.menu:
            self.dismiss()
        if self.layer:
            self.finish()
        else:
            self.reset_input()
            self.notify("Cancelled")

    def reset_input(self):
        self.direction = Direction()
        self.press = Press()
        self.fist = self.palm = self.last_seen = None
        self.view.cancel()
        if self.layer:
            self.layer.pointer = None
            if isinstance(self.layer, Annotate):
                self.layer.live = None
            if isinstance(self.layer, Keyboard):
                from .screen_tools import Gate

                self.layer.gate = Gate()
                self.layer.aim(QPointF(-1, -1), False, False)
            self.layer.update()

    def hotkey(self, key):
        if self.isVisible() and self.c.workspace == self.mode and not QApplication.activeModalWidget():
            if key == "wheel":
                self.wheel()
            else:
                self.cancel()

    def wheel(self):
        if self.menu or self.c.mode == "Paused" or QApplication.activeModalWidget() or self.restore.p:
            return
        self.reset_input()
        layer = self.layer
        if isinstance(layer, Keyboard):
            actions = {k: lambda k=k: layer.send(k) for k in ("Space", "Back", "Enter", "Shift", "Paste")}
            actions["Done"] = self.finish
        elif isinstance(layer, Annotate):
            actions = {k: lambda k=k: layer.select(k) for k in ("Pen", "Arrow", "Highlighter", "Eraser", "Laser")}
            actions.update(Undo=lambda: layer.edit("undo"), Done=self.finish)
        elif self.view.arrange:
            actions = {
                "Next app": self.next,
                "Next layout": lambda: self.plan.setCurrentIndex((self.plan.currentIndex() + 1) % self.plan.count()),
                "Bigger": lambda: self.view.resize_selected(1.15),
                "Smaller": lambda: self.view.resize_selected(0.85),
                "Apply": self.apply,
                "Undo": self.undo,
                "Exit": self.switch,
            }
        else:
            actions = {
                "Activate": self.activate,
                "Next view": self.next_layout,
                "Arrange": self.switch,
                "Profiles": self.profiles,
                "Annotate": lambda: self.open_layer("Annotate"),
                "Keyboard": lambda: self.open_layer("Keyboard"),
                "Zoom +": lambda: self.zoom(1.2),
                "Zoom −": lambda: self.zoom(0.83),
            }
        self.commands = list(actions.values())
        self.origin = None
        self.menu = Dial()
        self.menu.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        )
        self.menu.setAttribute(Qt.WA_ShowWithoutActivating)
        self.menu.wheel = Wheel(slots=[Segment(k, "check", []) for k in actions])
        self.menu.feedback = "Cancel"
        self.menu.resize(400, 400)
        self.menu.picked.connect(self.pick)
        self.menu.mousePressEvent = self.click_dial
        rect = (layer or self).screen().availableGeometry()
        self.menu.move(rect.center() - self.menu.rect().center())
        self.menu.show()
        current = self.menu
        QTimer.singleShot(9000, lambda: self.dismiss() if current is self.menu else None)

    def click_dial(self, event):
        v = event.position() - QPointF(self.menu.rect().center())
        i = sector(v.x(), v.y(), len(self.commands), 64)
        if i is None:
            self.dismiss()
        else:
            self.pick(i)

    def dismiss(self):
        if self.menu:
            self.menu.close()
            self.menu.deleteLater()
            self.menu = None
            self.reset_input()

    def pick(self, i):
        if self.menu:
            fn = self.commands[i]
            self.dismiss()
            fn()

    def zoom(self, f):
        self.view.camera.zoom = np.clip(self.view.camera.zoom * f, 0.1, 3)
        self.view.update()

    def next_layout(self):
        self.view_picker.setCurrentIndex((self.view_picker.currentIndex() + 1) % self.view_picker.count())
        self.view.set_view(self.view_picker.currentText())

    def next(self):
        if self.list.count():
            self.list.setCurrentRow((self.list.currentRow() + 1) % self.list.count())

    def tick(self):
        if self.busy:
            return
        if self.layer and self.layer.display not in QApplication.screens():
            self.finish()
            return
        if self.window().isMinimized() and not self.layer:
            if self.last_seen:
                self.reset_input()
            return
        c = self.c
        e = c.engine
        if c.status != c.RUNNING or c.purpose != self.mode or not e:
            return
        sample = e.local_sample
        if sample is None and self.last_seen is None and c.mode != "Paused" and not e.toggle_pause.is_set():
            return
        if c.mode == "Paused" or e.toggle_pause.is_set() or not sample or time.monotonic() - sample.timestamp > 0.4:
            self.cancel()
            return
        if sample.timestamp == self.last:
            return
        self.last = sample.timestamp
        if QApplication.activeModalWidget() or QApplication.activePopupWidget():
            self.reset_input()
            return
        if not sample.tracked:
            seen = self.last_seen
            if seen is not None:
                self.reset_input()
                self.last_seen = seen
                if self.last - seen > 0.65:
                    self.dismiss()
                    if self.layer:
                        self.finish()
            return
        self.last_seen = self.last
        self.busy = True
        try:
            self.route(sample)
        finally:
            self.busy = False

    def route(self, sample):
        v = self.view
        r = sample.reading
        t = sample.timestamp
        hands = sample.hands
        key = r.gesture.value
        action = self.direction.feed(
            r.palm_center
            if v.arrange and not self.layer and not self.menu and key == "OPEN_PALM" and len(hands) == 1
            else None,
            t,
        )
        if action and v.selected:
            from ..windows import regions

            if action in ("left", "right"):
                v.assign(v.selected, regions("Two columns", v.area)[int(action == "right")])
            else:
                v.assign(
                    v.selected,
                    absolute(relative(v.selected.rect, self.displays.get(v.selected.monitor, v.area)), v.area),
                )
                v.states[v.selected.hwnd] = action
            self.notify("Draft: " + action + "   /   Apply layout to confirm.")
            return
        if self.direction.used:
            return
        if key == "FIST":
            self.fist = self.fist or t
            if t - self.fist > 0.65:
                self.cancel()
            return
        self.fist = None
        if key == "OPEN_PALM" and not self.menu and len(hands) == 1 and not self.press.down:
            self.palm = self.palm or t
            if t - self.palm > 1.05:
                self.wheel()
                return
        else:
            self.palm = None
        edge = self.press.feed(r.pinch_active)
        if self.menu:
            x, y = r.palm_center
            if self.origin is None:
                self.origin = x, y
            idx = sector(
                (x - self.origin[0]) * hands[0].aspect, y - self.origin[1], len(self.commands), 0.07, self.menu.index
            )
            self.menu.index = idx
            self.menu.feedback = list(s.title for s in self.menu.wheel.slots)[idx] if idx is not None else "Cancel"
            self.menu.update()
            if edge:
                if idx is None:
                    self.dismiss()
                else:
                    self.pick(idx)
            return
        target = self.layer or v
        x, y = np.clip((hands[0].image[8, :2] - 0.5) * self.gain + 0.5, 0, 1)
        pos = QPointF(x * (target.width() - 1), y * (target.height() - 1))
        if self.layer:
            self.layer.aim(pos, self.press.down, edge)
            return
        if len(hands) == 2 and v.selected:
            dist = np.linalg.norm((hands[0].image[0, :2] - hands[1].image[0, :2]) * [hands[0].aspect, 1])
            if dist < 0.12:
                v.cancel()
                return
            h = v.selected.hwnd
            if not v.pair:
                v.drag = None
                v.motion.stop()
                v.pair = (dist, v.draft.get(h) if v.arrange else v.pose[h][4])
            if 0.35 < dist / v.pair[0] < 3 and v.pair[1] is not None:
                v.resize_selected(dist / v.pair[0], v.pair[1])
            else:
                v.cancel()
            return
        if v.pair:
            v.pair = None
            self.direction = Direction()
            self.press = Press()
            return
        v.pointer = pos
        if edge:
            v.press(pos)
        elif self.press.down:
            v.move(pos)
        else:
            v.drag = None
        v.update()
