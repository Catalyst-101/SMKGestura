"""Visual editors for gesture triggers and shared action sequences."""

import copy
import re
import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..custom_gestures import READY_POSES
from ..interaction import ACTIVATORS, ICONS, LABELS, Macro, Segment, Wheel, valid_macro, valid_steps
from ..steps import Step, describe_outcome
from .editors import StepEditor
from .illustrations import GestureStill, OutlineStill, PoseStill, custom_picture
from .spatial import Dial
from .widgets import Page, button, clear_layout, confirm, label


def line(layout, *items):
    row = QHBoxLayout()
    for item in items:
        if isinstance(item, str):
            item = label(item)
        row.addWidget(item)
    layout.addLayout(row)
    return row


def combo(values, value):
    box = QComboBox()
    for key, title in values.items():
        box.addItem(title, key)
    box.setCurrentIndex(box.findData(value))
    return box


def number(value, low, high, step=0.1):
    field = QDoubleSpinBox()
    field.setRange(low, high)
    field.setDecimals(3 if step < 0.01 else 2)
    field.setSingleStep(step)
    field.setValue(value)
    return field


def picture(profile, key):
    if key in ("open_app", "open_website"):
        return PoseStill("thumbs_up" if key == "open_app" else "thumbs_down")
    if key == "OPEN_PALM":
        return OutlineStill([])
    if key in LABELS:
        return GestureStill(
            {
                "OPEN_PALM": "swipe_right",
                "POINTER": "pointer_mode",
                "PINCH": "volume_mode",
                "PEACE": "peace",
                "FIST": "fist",
            }[key]
        )
    g = profile.find_custom(key)
    return custom_picture(g) if g else label("Missing")


class Workflow(QDialog):
    def __init__(self, parent, obj, macro=True):
        super().__init__(parent)
        self.profile = parent.state.profile
        # Edit a copy, so that Cancel leaves the original untouched.
        self.obj = copy.deepcopy(obj)
        self.macro = macro
        self.setWindowTitle("Edit macro" if macro else "Wheel command")
        self.resize(820, 690 if macro else 420)
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        col = QVBoxLayout(body)
        form = QFormLayout()
        col.addLayout(form)
        self.name = QLineEdit(obj.name if macro else obj.title)
        self.name.setMaxLength(48 if macro else 18)
        form.addRow("Name", self.name)
        if macro:
            self.desc = QLineEdit(obj.description)
            form.addRow("Description", self.desc)
            self.scope = QLineEdit(obj.scope)
            self.scope.setPlaceholderText("All apps, or process name such as chrome.exe")
            form.addRow("Application", self.scope)
            self.enabled = QCheckBox("Enable sequence and wheel use")
            self.enabled.setChecked(obj.enabled)
            form.addRow(self.enabled)
            choices = LABELS | {g.id: g.name for g in self.profile.custom if g.enabled}
            self.choice = combo(choices, "OPEN_PALM")
            line(col, "Trigger", self.choice, button("Append pose", self.append), button("Remove last", self.pop))
            self.chain = QHBoxLayout()
            col.addLayout(self.chain)
            self.draw()
            col.addWidget(
                label(
                    "A matching first pose reserves control until completion or timeout. Release between repeated poses.",
                    "muted",
                    wrap=True,
                )
            )
            self.gap = number(obj.gap, 0.3, 10)
            self.total = number(obj.total, 0.3, 60)
            self.cool = number(obj.cooldown, 0.2, 120)
            line(col, "Gap (s)", self.gap, "Total (s)", self.total, "Cooldown (s)", self.cool)
        else:
            self.icon = combo(dict(zip(ICONS, ICONS)), obj.icon)
            self.ref = combo(
                {"": "Ordered actions"} | {m.id: m.name for m in self.profile.macros if m.enabled}, obj.macro
            )
            form.addRow("Icon", self.icon)
            form.addRow("Source", self.ref)
        col.addWidget(label("Ordered actions", "section"))
        self.editor = StepEditor(obj.steps or [Step("system", "play_pause")])
        col.addWidget(self.editor)
        if not macro:
            self.ref.currentIndexChanged.connect(self.source)
            self.source()
        col.addStretch()
        self.error = label("", "error", wrap=True)
        layout.addWidget(self.error)
        line(layout, button("Cancel", self.reject), button("Save", self.save, "primary"))

    def source(self):
        self.editor.setEnabled(self.ref.currentData() == "")

    def append(self):
        if len(self.obj.trigger) < 12:
            self.obj.trigger.append(self.choice.currentData())
            self.draw()

    def pop(self):
        if self.obj.trigger:
            self.obj.trigger.pop()
        self.draw()

    def draw(self):
        clear_layout(self.chain)
        for i, key in enumerate(self.obj.trigger):
            if i:
                self.chain.addWidget(label("→"))
            w = QWidget()
            box = QVBoxLayout(w)
            box.addWidget(picture(self.profile, key))
            box.addWidget(label(LABELS.get(key, self.profile.gesture_name(key)), wrap=True))
            self.chain.addWidget(w)
        self.chain.addStretch()

    def save(self):
        m = self.obj
        name = self.name.text().strip()
        if not name:
            return self.error.setText("Enter a name.")
        m.steps = self.editor.steps()
        if self.macro or not self.ref.currentData():
            if not valid_steps(m.steps):
                return self.error.setText(
                    self.editor.first_error() or "Choose 1-32 actions. For apps use the full path to a local .exe file."
                )
        if self.macro:
            m.name = name
            m.description = self.desc.text()
            m.scope = self.scope.text().strip().lower()
            m.enabled = self.enabled.isChecked()
            m.gap, m.total, m.cooldown = self.gap.value(), self.total.value(), self.cool.value()
            if not valid_macro(m):
                return self.error.setText("Add a trigger and set total time at least as long as the gap.")
            # Poses missing from the list were deleted or disabled after the macro was made.
            if any(self.choice.findData(k) < 0 for k in m.trigger):
                return self.error.setText("Replace missing or disabled poses.")
            for other in self.profile.macros:
                if m.id != other.id and (
                    name.casefold() == other.name.casefold() or (m.trigger, m.scope) == (other.trigger, other.scope)
                ):
                    return self.error.setText("Use a unique name and trigger for this scope.")
        else:
            if self.ref.currentIndex() < 0:
                return self.error.setText("Choose a replacement for the missing macro.")
            m.title, m.icon, m.macro = name, self.icon.currentData(), self.ref.currentData()
            # A linked macro supplies the steps, so the slot does not keep its own.
            if m.macro:
                m.steps = []
        self.accept()


class Studio(Page):
    def __init__(self, state, controller):
        super().__init__(
            "Macro Studio", "Hold each pose for four frames. Return to a neutral hand between repetitions."
        )
        self.state, self.ctrl = state, controller
        self.header.addWidget(button("Create macro", lambda: self.edit("new"), "primary", "plus"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by name, description or application")
        self.body.addWidget(self.search)
        self.items = QListWidget()
        self.items.setAccessibleName("Saved gesture macros")
        self.items.setMinimumHeight(150)
        self.body.addWidget(self.items, 1)
        self.empty = label("Build your first sequence", "section")
        self.body.addWidget(self.empty)
        self.help = label(
            "1   Choose a distinct opening pose.\n2   Add actions and set the time between poses.\n3   Try a dry run before using desktop control.",
            "subtitle",
            wrap=True,
        )
        self.body.addWidget(self.help)
        self.details = label("", "muted", wrap=True)
        self.details.setTextFormat(Qt.PlainText)
        self.body.addWidget(self.details)
        self.items.currentRowChanged.connect(self.detail)
        self.items.itemDoubleClicked.connect(lambda *_: self.edit("edit"))
        line(
            self.body,
            button("Edit", lambda: self.edit("edit")),
            button("Duplicate", lambda: self.edit("copy")),
            button("Delete", self.remove),
            button("Dry run", self.test),
            button("Run macro", self.run),
            button("Cancel run", self.cancel),
        )
        self.expected = line(self.body)
        self.current_target = None
        self.status = label(
            "Dry run starts a safe camera session. Run macro requires active desktop tracking.", "subtitle", wrap=True
        )
        self.status.setTextFormat(Qt.PlainText)
        self.body.addWidget(self.status)
        self.body.addStretch()
        self.search.textChanged.connect(self.refresh)
        state.changed.connect(self.refresh)
        self.refresh()

    def show_target(self, key):
        if self.current_target == key:
            return
        self.current_target = key
        clear_layout(self.expected)
        if key:
            self.expected.addWidget(picture(self.state.profile, key))
            self.expected.addWidget(
                label("NEXT   /   " + LABELS.get(key, self.state.profile.gesture_name(key)), "section"), 1
            )

    def selected(self):
        item = self.items.currentItem()
        return item.data(Qt.UserRole) if item else None

    def detail(self, *_):
        m = self.selected()
        self.details.setText(
            (m.description + "\n" + describe_outcome(m.steps))
            if m
            else "Create a macro to connect poses with an ordered workflow."
        )

    def refresh(self, *_):
        prev = self.selected()
        self.items.clear()
        for m in self.state.profile.macros:
            if self.search.text().casefold() not in (m.name + " " + m.scope + " " + m.description).casefold():
                continue
            chain = " → ".join(LABELS.get(k, self.state.profile.gesture_name(k)) for k in m.trigger)
            item = QListWidgetItem(
                f"  {m.name}     ·     {'Enabled' if m.enabled else 'Disabled'}     ·     {m.scope or 'All apps'}\n  {chain}"
            )
            item.setData(Qt.UserRole, m)
            self.items.addItem(item)
            if prev and prev.id == m.id:
                self.items.setCurrentItem(item)
        if not self.items.currentItem():
            self.items.setCurrentRow(0)
        self.detail()
        self.items.setVisible(bool(self.items.count()))
        self.empty.setVisible(not self.state.profile.macros)
        self.help.setVisible(not self.state.profile.macros)
        if not self.items.count() and self.search.text():
            self.details.setText("No matching macros.")

    def edit(self, mode):
        m = self.selected()
        if mode == "new":
            m = Macro(uuid.uuid4().hex, "", [], [])
        if not m:
            return
        dialog = Workflow(self, m)
        if mode == "copy":
            dialog.obj.id = uuid.uuid4().hex
            dialog.name.setText(m.name + " copy")
        if dialog.exec():
            macros = self.state.profile.macros
            if mode == "edit":
                macros[macros.index(m)] = dialog.obj
            else:
                macros.append(dialog.obj)
            self.state.save()

    def remove(self):
        m = self.selected()
        if m and confirm(self, "Delete macro", "Remove this workflow? Linked wheel slots will need reassignment."):
            self.state.profile.macros.remove(m)
            self.state.save()

    def test(self):
        m = self.selected()
        if self.ctrl.purpose.startswith("test:") and self.ctrl.is_active:
            self.ctrl.stop()
            return
        if self.ctrl.status != "stopped":
            return self.status.setText("Stop tracking before starting a dry run.")
        if not m or not m.enabled:
            return self.status.setText("Select an enabled macro.")
        if any(
            k not in LABELS and not (self.state.profile.find_custom(k) and self.state.profile.find_custom(k).enabled)
            for k in m.trigger
        ):
            return self.status.setText("Replace missing or disabled trigger poses first.")
        self.status.setText("Simulation • " + m.name + " • Start with " + LABELS.get(m.trigger[0], m.trigger[0]))
        self.ctrl.start(purpose="test:" + m.id)

    def run(self):
        m = self.selected()
        e = self.ctrl.engine
        if (
            not e
            or self.ctrl.status != "running"
            or e.inhibit
            or self.ctrl.practice
            or e.mapper.paused
            or e.mapper.mode.value != "IDLE"
            or e.tools.active
            or e.tools.sequence.path
            or e.router.runner.busy
        ):
            return self.status.setText("Start desktop tracking and return to idle before running.")
        if (
            m
            and m.enabled
            and confirm(self, "Run desktop actions?", describe_outcome(m.steps) + "\nExecuted steps cannot be undone.")
        ):
            # The engine picks this up on its own thread and runs it from there.
            e.tools.request = m.id

    def cancel(self):
        if self.ctrl.engine:
            self.ctrl.engine.tools.cancel.set()
            self.ctrl.engine.router.cancel()
        if self.ctrl.purpose.startswith("test:"):
            self.ctrl.stop()
        self.status.setText("Cancelled")


class WheelPage(Page):
    def __init__(self, state, controller):
        super().__init__(
            "Command Wheel",
            "Select a sector to edit it. Changes take effect after saving. Restart tracking for shortcut changes.",
        )
        self.state, self.ctrl = state, controller
        self.header.addWidget(button("Save wheel", self.save, "primary"))
        self.dial = Dial()
        self.dial.picked.connect(self.pick)
        row = QHBoxLayout()
        self.body.addLayout(row)
        row.addWidget(self.dial, 1)
        col = QVBoxLayout()
        row.addLayout(col, 1)
        self.list = QComboBox()
        self.list.activated.connect(self.pick)
        col.addWidget(self.list)
        line(
            col,
            button("Edit", self.edit),
            button("Earlier", lambda: self.move(-1)),
            button("Later", lambda: self.move(1)),
        )
        line(col, button("Add", self.add), button("Remove", self.remove), button("Reset", lambda: self.load(Wheel())))
        form = QFormLayout()
        col.addLayout(form)
        self.on = QCheckBox("Enable global wheel")
        form.addRow(self.on)
        self.pose = combo({k: READY_POSES[k].name for k in ACTIVATORS}, "three")
        self.pose_picture = line(col)
        self.pose.currentIndexChanged.connect(self.pose_hint)
        self.pose_hint()
        self.key = QLineEdit()
        self.ok = combo({"PINCH": "Volume pinch", "PEACE": "Peace"}, "PINCH")
        self.exit = combo({"FIST": "Fist", "OPEN_PALM": "Open palm"}, "FIST")
        self.radius = number(0.075, 0.03, 0.25, 0.005)
        self.timeout = number(8, 2, 30)
        for text, widget in zip(
            ["Hold to open", "Shortcut", "Confirm", "Cancel", "Dead zone", "Timeout (s)"],
            [self.pose, self.key, self.ok, self.exit, self.radius, self.timeout],
        ):
            form.addRow(text, widget)
        self.note = label("", "muted", wrap=True)
        self.body.addWidget(self.note)
        self.body.addWidget(button("Practice wheel", self.practice))
        self.load(state.profile.wheel)
        state.changed.connect(self.check)

    def pose_hint(self, *_):
        clear_layout(self.pose_picture)
        key = self.pose.currentData()
        self.pose_picture.addWidget(PoseStill(key))
        self.pose_picture.addWidget(label(READY_POSES[key].how, wrap=True), 1)

    def check(self):
        if any(
            s.macro and not any(m.enabled and m.id == s.macro for m in self.state.profile.macros)
            for s in self.draft.slots
        ):
            self.note.setText("A linked macro is missing or disabled. Edit its sector to reconnect.")

    def load(self, w):
        # Changes stay in this draft until Save wheel is pressed.
        self.draft = copy.deepcopy(w)
        self.dial.wheel = self.draft
        self.on.setChecked(w.enabled)
        for field, val in [(self.pose, w.pose), (self.ok, w.confirm), (self.exit, w.cancel)]:
            field.setCurrentIndex(field.findData(val))
        self.key.setText(w.shortcut)
        self.radius.setValue(w.radius)
        self.timeout.setValue(w.timeout)
        self.pick(0)
        self.note.setText(
            "Move your palm away from its starting point, then confirm. Esc cancels. Return to neutral afterwards."
        )
        self.check()

    def pick(self, i):
        self.dial.index = i
        self.list.clear()
        self.list.addItems([f"{j + 1}   {s.title}" for j, s in enumerate(self.draft.slots)])
        self.list.setCurrentIndex(i)
        self.dial.update()

    def move(self, d):
        slots = self.draft.slots
        i = self.dial.index
        j = (i + d) % len(slots)
        slots[i], slots[j] = slots[j], slots[i]
        self.pick(j)

    def edit(self):
        i = self.dial.index
        dialog = Workflow(self, self.draft.slots[i], False)
        if dialog.exec():
            self.draft.slots[i] = dialog.obj
            self.pick(i)

    def add(self):
        if len(self.draft.slots) >= 8:
            return self.note.setText("Maximum eight commands.")
        dialog = Workflow(self, Segment("Copy", "apps", [Step("system", "copy")]), False)
        if dialog.exec():
            self.draft.slots.append(dialog.obj)
            self.pick(len(self.draft.slots) - 1)

    def remove(self):
        # Profiles only load a wheel with four to eight slots.
        if len(self.draft.slots) <= 4:
            return self.note.setText("Keep at least four commands.")
        self.draft.slots.pop(self.dial.index)
        self.pick(0)

    def save(self):
        w = self.draft
        w.enabled = self.on.isChecked()
        w.pose = self.pose.currentData()
        w.shortcut = self.key.text().strip().lower()
        if not re.fullmatch(r"<ctrl>\+<(alt|shift)>\+[a-z]", w.shortcut) or w.shortcut == "<ctrl>+<alt>+g":
            return self.note.setText("Use <ctrl>+<alt>+w or <ctrl>+<shift>+letter. Ctrl+Alt+G is reserved.")
        cfg = self.state.profile.annotation
        if w.enabled and (w.pose == cfg.pose or w.shortcut == cfg.shortcut):
            return self.note.setText("This pose or shortcut belongs to Annotation. Choose another.")
        if w.enabled and self.state.profile.gesture_using_pose(w.pose):
            return self.note.setText("This pose belongs to a gesture. Choose another.")
        w.confirm, w.cancel = self.ok.currentData(), self.exit.currentData()
        w.radius, w.timeout = self.radius.value(), self.timeout.value()
        self.state.profile.wheel = copy.deepcopy(w)
        self.state.save()
        self.note.setText("Saved. Restart tracking for global shortcut changes.")
        self.check()

    def practice(self):
        if self.ctrl.is_active and self.ctrl.purpose == "wheel":
            self.ctrl.stop()
            return
        if self.ctrl.status != "stopped" or not self.state.profile.wheel.enabled:
            return self.note.setText("Enable and save the wheel, then stop tracking first.")
        self.ctrl.start(purpose="wheel")
        self.note.setText("Simulation • Hold the saved activation pose. Press Practice wheel again to stop.")
