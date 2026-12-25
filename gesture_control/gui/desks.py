"""Small modal workspace library and asynchronous restoration."""

import os
import time
from uuid import uuid4

import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from ..interaction import valid_steps
from ..os_control import SystemController
from ..steps import Step, StepRunner
from ..windows import LAYOUTS, discover, monitors
from ..workspaces import TEMPLATES, launchable, match, record
from . import theme
from .overview import VIEWS
from .widgets import button


class Plan(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(100)
        self.boxes = []

    def paintEvent(self, event):
        p = QPainter(self)
        for i, (x, y, w, h) in enumerate(self.boxes):
            r = QRectF(x * self.width(), y * 100, w * self.width(), h * 100).adjusted(2, 2, -2, -2)
            p.fillRect(r, QColor(theme.SELECTED))
            p.setPen(QColor(theme.TEXT))
            p.drawRect(r)
            p.drawText(r, Qt.AlignCenter, str(i + 1))
        p.end()


class Library(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.db = page.db
        self.setWindowTitle("Workspaces")
        self.resize(520, 450)
        col = QVBoxLayout(self)
        self.list = QListWidget()
        col.addWidget(self.list)
        self.plan = Plan()
        col.addWidget(self.plan)
        self.note = QLabel()
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        col.addWidget(self.note)
        bar = QHBoxLayout()
        col.addLayout(bar)
        for text, fn in [
            ("Capture", lambda: self.edit(None)),
            ("Edit", lambda: self.edit(self.selected())),
            ("Copy", self.duplicate),
            ("Delete", self.remove),
            ("Restore", self.restore),
        ]:
            bar.addWidget(button(text, fn, "primary" if text == "Restore" else None))
        col.addWidget(button("Assign activation gesture…", self.bind))
        self.opt = QCheckBox("Count app pairs locally while Spatial View is open (5 min intervals)")
        self.opt.setChecked(self.db.collect)
        col.addWidget(self.opt)
        self.opt.toggled.connect(self.opt_in)
        col.addWidget(button("Usage counts and suggestions", self.history))
        self.list.currentRowChanged.connect(self.preview)
        self.refresh()

    def bind(self):
        from PySide6.QtWidgets import QInputDialog

        from ..profile import BUILTINS
        from ..steps import describe_outcome

        p = self.selected()
        if not p:
            return
        choices = {v.name: k for k, v in BUILTINS.items() if v.kind == "action"}
        name, ok = QInputDialog.getItem(
            self, "Activate " + p["name"], "Desktop gesture (global)", list(choices), 0, False
        )
        if not ok:
            return
        binding = self.page.state.profile.bindings[choices[name]]
        question = f"Replace {name} ({describe_outcome(binding.steps)}) with a request to restore {p['name']}? Edit later in Gesture Lab."
        if QMessageBox.question(
            self, "Replace global action?", question, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        ) == QMessageBox.Yes and self.page.permission("windows"):
            binding.enabled = True
            binding.steps = [Step("workspace", "profile:" + p["id"])]
            self.page.state.save()

    def selected(self):
        i = self.list.currentRow()
        return self.db.profiles[i] if i >= 0 else None

    def preview(self, *_):
        a = self.selected()
        self.plan.boxes = LAYOUTS.get(a["layout"], [w["rect"] for w in a["apps"]]) if a else []
        self.plan.update()
        self.note.setText(
            (
                (a["description"] + "   /   " if a["description"] else "")
                + a["layout"]
                + "   ·   "
                + str(len(a["apps"]))
                + (" window" if len(a["apps"]) == 1 else " windows")
            )
            if a
            else "Capture app paths and positions. Document contents are not saved."
        )

    def refresh(self):
        self.list.clear()
        for a in self.db.profiles:
            self.list.addItem(a["name"] + ("  ·  Last applied" if self.db.active == a["id"] else ""))
        self.list.setCurrentRow(len(self.db.profiles) - 1)
        self.preview()

    def save(self):
        try:
            self.db.save()
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Workspaces", str(e))

    def opt_in(self, on):
        self.db.collect = on
        self.save()
        if on:
            self.page.observe()

    def history(self):
        d = QDialog(self)
        d.setWindowTitle("Local observations")
        col = QVBoxLayout(d)
        col.addWidget(QLabel("Choose a pair seen at least three times to create a profile."))
        listing = QListWidget()
        col.addWidget(listing)
        for key, count in sorted(self.db.counts.items(), key=lambda kv: -kv[1]):
            item = QListWidgetItem(f"{key}     × {count}")
            item.setData(Qt.UserRole, key)
            listing.addItem(item)

        def create():
            item = listing.currentItem()
            if item and self.db.counts[item.data(Qt.UserRole)] >= 3:
                d.accept()
                self.edit(None, item.data(Qt.UserRole).split(" | "))

        def clear():
            if QMessageBox.question(d, "Clear counts", "Delete all observed app pairs?") == QMessageBox.Yes:
                self.db.counts.clear()
                self.save()
                d.accept()

        col.addWidget(button("Review suggested pair", create))
        col.addWidget(button("Clear counts", clear))
        d.exec()

    def remove(self):
        p = self.selected()
        if (
            p
            and QMessageBox.question(
                self, "Delete profile", "Remove " + p["name"] + "? Running applications will stay open."
            )
            == QMessageBox.Yes
        ):
            self.db.profiles.remove(p)
            if self.db.active == p["id"]:
                self.db.active = ""
            self.save()
            self.refresh()

    def duplicate(self):
        p = self.selected()
        if p:
            try:
                self.db.duplicate(p)
                self.refresh()
            except (OSError, ValueError) as e:
                QMessageBox.warning(self, "Workspaces", str(e))

    def restore(self):
        p = self.selected()
        if p:
            self.accept()
            self.page.restore_profile(p)

    def edit(self, old, pair=None):
        d = QDialog(self)
        d.setWindowTitle("Edit workspace" if old else "Capture workspace")
        col = QVBoxLayout(d)
        name = QLineEdit(old["name"] if old else "My workspace")
        name.setMaxLength(60)
        col.addWidget(name)
        template = QComboBox()
        template.addItems(list(TEMPLATES))
        col.addWidget(template)
        template.setVisible(not old)
        desc = QLineEdit(old["description"] if old else TEMPLATES["Capture current"][1])
        col.addWidget(desc)
        layout = QComboBox()
        layout.addItems(["Saved", *LAYOUTS])
        col.addWidget(layout)
        layout.setCurrentText(old["layout"] if old else "Saved")
        listing = QListWidget()
        listing.setDragDropMode(QListWidget.InternalMove)
        col.addWidget(listing)

        def add(a, text, checked):
            item = QListWidgetItem(text)
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            item.setData(Qt.UserRole, a)
            listing.addItem(item)

        displays = monitors()
        if not displays:
            return
        first = self.page.display_picker.currentData() or next(iter(displays))
        if old:
            for a in old["apps"]:
                add(a, a["path"] + "   ·   saved", True)
        for w in discover():
            if w.monitor in displays:
                add(
                    record(w, displays, self.page.view.pose.get(w.hwnd)),
                    w.exe + "   ·   " + w.title,
                    not old and (not pair or w.exe in pair),
                )

        def choose():
            path = QFileDialog.getOpenFileName(d, "Choose an application", "", "Programs (*.exe)")[0]
            if path:
                add(dict(path=path, rect=[0, 0, 1, 1], monitor=first, state="normal", pose=None), path, True)

        col.addWidget(button("Add executable…", choose))

        def preset(key):
            name.setText(key)
            layout.setCurrentText(TEMPLATES[key][0])
            desc.setText(TEMPLATES[key][1])
            for i in range(listing.count()):
                listing.item(i).setCheckState(Qt.Unchecked)

        template.textActivated.connect(preset)
        macro = QComboBox()
        macro.addItem("No follow-up macro", "")
        for m in self.page.state.profile.macros:
            if m.enabled and not m.scope and all(s.type != "workspace" for s in m.steps):
                macro.addItem("After restore · " + m.name, m.id)
        if old:
            macro.setCurrentIndex(max(0, macro.findData(old["macro"])))
        col.addWidget(macro)
        hint = QLabel(
            "Drag to order. Saved uses original monitors. Other layouts use one display. App mappings follow Applications."
        )
        hint.setWordWrap(True)
        col.addWidget(hint)

        def submit():
            apps = [
                listing.item(i).data(Qt.UserRole)
                for i in range(listing.count())
                if listing.item(i).checkState() == Qt.Checked
            ]
            k = layout.currentText()
            if not name.text().strip() or not apps or k in LAYOUTS and len(apps) > len(LAYOUTS[k]):
                hint.setText("Name the profile and check one application per available region.")
                return
            if k in LAYOUTS:
                for a in apps:
                    a["monitor"] = first
            p = dict(
                id=old["id"] if old else uuid4().hex,
                name=name.text().strip(),
                description=desc.text(),
                apps=apps,
                layout=k,
                macro=macro.currentData(),
                view=old["view"] if old else self.page.view.layout_name,
            )
            try:
                self.db.put(p)
            except (ValueError, OSError) as e:
                hint.setText(str(e))
                return
            self.refresh()
            d.accept()

        col.addWidget(button("Save profile", submit, "primary"))
        d.resize(550, 490)
        d.exec()


class Restore:
    def __init__(self, page):
        self.page = page
        self.p = None
        self.runner = None
        self.guard = None
        self.watch = QTimer(page)
        self.watch.setInterval(120)
        self.watch.timeout.connect(self.progress)
        self.timer = QTimer(page)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.check)

    def progress(self):
        if not self.runner:
            return
        self.page.notify(self.runner.status + "   /   Ctrl+Alt+G cancels" if self.runner.busy else self.runner.status)
        if not self.runner.busy:
            self.cancel()

    def cancel(self):
        self.timer.stop()
        self.p = None
        if self.runner:
            self.runner.cancel()
        self.watch.stop()
        if self.guard:
            self.guard.stop()
            self.guard = None

    def run(self, p):
        self.cancel()
        page = self.page
        if not page.permission("windows") or not monitors():
            return
        areas = monitors()
        if not areas:
            return
        windows = discover()
        _, missing, _, _ = match(p, windows, areas)
        self.failures = []
        paths = list(dict.fromkeys(missing))
        running = {w.path.casefold() for w in windows}
        ready = [path for path in paths if path.casefold() not in running and launchable(path)]
        launched = False
        if (
            ready
            and page.allowed("open_apps")
            and QMessageBox.question(
                page, "Launch missing programs?", "Open these local executables?\n" + "\n".join(ready)
            )
            == QMessageBox.Yes
        ):
            for path in ready:
                try:
                    if page.allowed("open_apps"):
                        os.startfile(path)
                        launched = True
                except OSError:
                    self.failures.append(path + " failed to launch")
        self.p = p
        self.until = time.monotonic() + (8 if launched else 0)
        page.notify("Restoring " + p["name"] + "…   Esc cancels")
        self.timer.start()
        self.check()

    def check(self):
        page = self.page
        p = self.p
        areas = monitors()
        if not p or not page.isVisible() or not areas or not page.allowed("windows"):
            self.cancel()
            return
        windows = discover()
        changes, missing, poses, fallback = match(p, windows, areas)
        if missing and time.monotonic() < self.until:
            return
        self.timer.stop()
        self.p = None
        self.failures.extend(page.desktop.apply(changes))
        if missing:
            self.failures.append("Unavailable: " + ", ".join(missing))
        if fallback:
            self.failures.append("Missing display replaced by first available display")
        page.refresh()
        if p["view"] in VIEWS:
            page.view_picker.setCurrentText(p["view"])
            page.view.set_view(p["view"], False)
        page.view.motion.stop()
        for key, v in poses.items():
            if key in page.view.pose:
                page.view.pose[key] = np.array(v, float)
        page.view.update()
        if changes and not self.failures:
            page.db.active = p["id"]
            try:
                page.db.save()
            except (ValueError, OSError) as e:
                self.failures.append(str(e))
        page.notify(
            f"{p['name']}   /   {len(changes)} matched"
            + ("   ·   " + "   ".join(self.failures) if self.failures else "   ·   Restored")
        )
        if self.failures:
            QMessageBox.information(page, "Restore details", "\n".join(self.failures))
            return
        m = next((m for m in page.state.profile.macros if m.id == p["macro"] and m.enabled and not m.scope), None)
        if m and valid_steps(m.steps) and all(s.type != "workspace" for s in m.steps):
            from ..steps import describe_outcome

            if (
                QMessageBox.question(
                    page,
                    "Run " + m.name + "?",
                    "Input goes to the foreground window. Review the steps before continuing.\n"
                    + describe_outcome(m.steps),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                == QMessageBox.Yes
            ):
                self.runner = StepRunner(SystemController(), page.allowed)
                from pynput.keyboard import GlobalHotKeys

                try:
                    self.guard = GlobalHotKeys({"<ctrl>+<alt>+g": self.runner.cancel, "<esc>": self.runner.cancel})
                    self.guard.start()
                except Exception:
                    self.guard = None
                    page.notify("Macro blocked because emergency shortcuts are unavailable.")
                    return
                error = self.runner.run(m.steps, background=True)
                if error:
                    self.cancel()
                    page.notify(error)
                else:
                    self.watch.start()
