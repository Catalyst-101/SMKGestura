"""Compact preferences, capture tools and non-interactive desktop feedback."""

import time
from copy import deepcopy

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..phone import endpoint
from ..steps import Step
from .editors import ActionPicker
from .widgets import Toggle, button, label


def stroke(p, points):
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#b8f34b"), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if points:
        p.drawPolyline(QPolygonF(points))
        p.drawEllipse(points[0], 4, 4)
        p.drawEllipse(points[-1], 7, 7)


class Feedback(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    def sync(self, c):
        if not c:
            return self.hide()
        path, self.message, at = c.air.view
        self.opacity = max(0, min(1, (at + 1.65 - time.monotonic()) * 2)) if at else 1
        target = c.assist.target if c.assist.settings.highlight else None
        g = getattr(getattr(c, "e", None), "gaze", None)
        self.gaze = None
        if g and g.status != "Suspended" and time.monotonic() - g.sample.t < 0.3:
            if g.o["smart"]:
                target = c.assist.target if g.o["highlight"] else None
            pos = (g.aim or g.sample.pos) if g.eye else g.proposal
            if pos and (
                g.o["indicator"] or g.o["scroll"] or g.dwell.progress or g.o["detail"] or (not g.eye and g.o["pinch"])
            ):
                self.gaze = (g, pos)
        if not self.gaze and not target and (not self.message or not self.opacity):
            return self.hide()
        screen = QApplication.primaryScreen()
        self.ring = None
        self.box = None
        if target:
            left, u, r, b, x, y = target
            for candidate in QApplication.screens():
                geom = candidate.geometry()
                ratio = candidate.devicePixelRatio()
                if geom.x() <= x < geom.x() + geom.width() * ratio and geom.y() <= y < geom.y() + geom.height() * ratio:
                    screen = candidate
                    break
            origin = screen.geometry().topLeft()
            scale = screen.devicePixelRatio()
            pos = c.assist.prev
            if c.assist.bubble and pos is not None:
                self.ring = (
                    QPointF((pos[0] - origin.x()) / scale, (pos[1] - origin.y()) / scale),
                    float(c.assist.bubble) / scale,
                )
            self.box = QRectF(
                (left - origin.x()) / scale, (u - origin.y()) / scale, (r - left) / scale, (b - u) / scale
            )
        if self.gaze:
            screen = next((s for s in QApplication.screens() if s.name() == g.screen[4]), screen)
        self.setGeometry(screen.geometry())
        side = min(self.width(), self.height()) * c.e.profile.features.draw_area / 100
        self.area = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        self.points = [QPointF(self.area.left() + side * x, self.area.top() + side * y) for x, y in c.air.display(path)]
        self.drawing = c.air.active
        self.show()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        if self.gaze:
            from .gaze_page import ring

            g, pos = self.gaze
            ratio = g.screen[5]
            if g.status == "Target uncertain":
                box = QRectF((self.width() - 260) / 2, 32, 260, 34)
                p.fillRect(box, QColor("#171717"))
                p.setPen(QColor("#F5F5F5"))
                p.drawText(box, Qt.AlignCenter, "Target uncertain · hold steady")
            p.setRenderHint(QPainter.Antialiasing)
            ring(p, QPointF(pos[0] / ratio, pos[1] / ratio), g.dwell.progress, 14 if g.eye else 26)
            if g.o["detail"] and g.sample.raw:
                p.setPen(QPen(QColor("#53bfff"), 2))
                p.drawEllipse(QPointF(*(x / ratio for x in g.sample.raw)), 8, 8)
            if g.eye and g.o["scroll"]:
                for y in (0, self.height() * (1 - g.o["zone"] / 100)):
                    p.setPen(QPen(QColor("#b8f34b" if g.zone else "#808080"), 2))
                    p.drawRect(QRectF(self.width() / 3, y, self.width() / 3, self.height() * g.o["zone"] / 100))
        if self.box:
            p.setPen(QPen(QColor("#b8f34b"), 3))
            p.drawRect(self.box)
            if self.ring:
                center, radius = self.ring
                p.setPen(QPen(QColor("#b8f34b"), 1, Qt.DashLine))
                p.drawEllipse(center, radius, radius)
        if self.message:
            p.setOpacity(self.opacity)
            if self.drawing:
                p.fillRect(self.area, QColor(20, 20, 20, 64))
                p.setPen(QPen(QColor("#b8f34b"), 1, Qt.DashLine))
                p.drawRect(self.area)
            stroke(p, self.points)
            width = min(self.width() - 20, max(380, p.fontMetrics().horizontalAdvance(self.message) + 42))
            box = QRectF((self.width() - width) / 2, 28, width, 40)
            p.fillRect(box, QColor("#171717"))
            p.setPen(QColor("#b8f34b"))
            p.drawText(box, Qt.AlignCenter, self.message)
        p.end()


def row(*widgets):
    layout = QHBoxLayout()
    for w in widgets:
        layout.addWidget(w)
    return layout


def choose(values, current, change):
    box = QComboBox()
    box.addItems(values)
    box.setCurrentText(current)
    box.currentTextChanged.connect(change)
    return box


class Panel(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(620, min(700, self.screen().availableGeometry().height() - 90))
        self.layout_ = QVBoxLayout(self)
        self.layout_.addWidget(label(title, "section"))
        area = QScrollArea()
        area.setWidgetResizable(True)
        content = QWidget()
        self.form = QFormLayout(content)
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.form.setSpacing(12)
        area.setWidget(content)
        self.layout_.addWidget(area)
        self.timer = QTimer(self)
        self.finished.connect(self.timer.stop)

    def hint(self, text):
        self.form.addRow(label(text, "muted", wrap=True))

    def field(self, f, key, title, choices=None):
        v = getattr(f, key)

        def change(x):
            setattr(f, key, x)

        if isinstance(v, bool):
            box = Toggle(v, title)
            box.toggled.connect(change)
        elif isinstance(v, int):
            box = QSpinBox()
            box.setRange(*choices)
            box.setValue(v)
            box.valueChanged.connect(change)
        elif choices:
            box = choose(choices, v, change)
        else:
            box = QLineEdit(v)
            box.textChanged.connect(change)
        self.form.addRow(title, box)
        return box


def configure(parent, state, c, title):
    if c.status != c.STOPPED:
        return QMessageBox.information(parent, title, "Stop tracking before changing interaction modes.")
    f = deepcopy(state.profile.features)
    d = Panel(parent, title)
    if title == "Smart Cursor":
        d.field(f, "smart", "Enable Smart Cursor")
        d.hint("Assists the pointer near Windows controls. Pinch to click. Dragging stays manual.")
        for k, name in [
            ("magnet", "Magnetic assistance"),
            ("slowdown", "Precision slowdown"),
            ("prediction", "Target prediction"),
            ("highlight", "Highlight target"),
            ("bubble", "Bubble · snap to nearest"),
        ]:
            d.field(f, k, name)
        d.field(f, "strength", "Pull strength %", (1, 85))
        d.field(f, "radius", "Activation distance · px", (12, 150))
        d.field(f, "precision", "Precision sensitivity %", (10, 95))
        d.field(f, "exclude", "Exclude apps").setPlaceholderText("game.exe, editor.exe")

    def save(reset=False):
        source = type(f)() if reset else f
        for key in (
            "smart",
            "magnet",
            "slowdown",
            "prediction",
            "highlight",
            "bubble",
            "strength",
            "radius",
            "precision",
            "exclude",
        ):
            setattr(state.profile.features, key, getattr(source, key))
        state.save()
        d.accept()

    d.layout_.addLayout(
        row(
            button("Reset to defaults", lambda: save(True)), button("Cancel", d.reject), button("Save", save, "primary")
        )
    )
    d.exec()


def command(parent, c, f, i):
    cmd = deepcopy(f.commands[i]) if i is not None else dict(name="", samples=[], steps=[], enabled=True)
    d = Panel(parent, "Air Command")
    name = QLineEdit(cmd["name"])
    d.form.addRow("Name", name)
    enabled = Toggle(cmd["enabled"], "Listen for this path")
    d.form.addRow("Enabled", enabled)
    preview = QLabel()
    d.form.addRow(preview)
    samples = cmd["samples"]

    def refresh():
        pix = QPixmap(300, 142)
        pix.fill(QColor("#222222"))
        p = QPainter(pix)
        if samples:
            path = samples[-1]
            x, y = zip(*path)
            points = [
                QPointF(150 + (u - (max(x) + min(x)) / 2) * 108, 70 + (v - (max(y) + min(y)) / 2) * 108)
                for u, v in path
            ]
            stroke(p, points)
            p.setPen(QColor("white"))
            p.drawText(points[0], "Start")
        p.end()
        preview.setPixmap(pix)
        preview.setToolTip(f"{len(samples)} samples")

    refresh()
    d.hint(
        "Test safely with the camera. Hold your palm in the upper "
        + f.corner.lower()
        + " corner. Point to draw, then show "
        + f.confirm.replace("_", " ").lower()
        + ". Add a trace only if it looks correct."
    )
    result = label(f"{len(samples)} samples", "muted", wrap=True)
    d.form.addRow(result)
    last = None

    def test():
        if c.status != c.STOPPED:
            if c.purpose == "air":
                c.stop()
            return
        c.start(purpose="air")

    def add():
        nonlocal last
        if last is not None and len(samples) < 12:
            samples.append(last)
            if c.purpose == "air" and c.engine:
                c.engine.controls.air.configured = False
            last = None
            result.setText(f"{len(samples)} samples saved in editor")
            refresh()

    def undo():
        if len(samples) > int(cmd.get("builtin", False)):
            samples.pop()
        if c.purpose == "air" and c.engine:
            c.engine.controls.air.configured = False
        result.setText(f"{len(samples)} samples")
        refresh()

    run = button("Test / Record", test)
    use = button("Add trace", add)
    use.setEnabled(False)
    d.form.addRow(row(run, use, button("Remove last", undo)))

    def tick():
        nonlocal last
        run.setText("Stop test" if c.is_active else "Test / Record")
        e = c.engine
        if e and c.purpose == "air":
            air = e.controls.air
            if not getattr(air, "configured", False):
                profile = deepcopy(c.state.profile)
                profile.features = deepcopy(f)
                trial = dict(cmd, name=name.text() or "New", enabled=True, samples=deepcopy(samples))
                if i is not None:
                    profile.features.commands.pop(i)
                if samples:
                    profile.features.commands.append(trial)
                e.set_profile(profile)
                air.configured = True
            if air.active or air.since is not None:
                result.setText(air.view[1])
                pix = QPixmap(300, 142)
                pix.fill(QColor("#222222"))
                painter = QPainter(pix)
                stroke(painter, [QPointF(79 + 142 * x, 142 * y) for x, y in air.display(air.view[0])])
                painter.end()
                preview.setPixmap(pix)
            elif air.state == "Rejected":
                result.setText(air.view[1])
            if air.sample is not None:
                last = air.sample
                air.sample = None
                result.setText(air.view[1] + " · Add this trace?")
                samples.append(last)
                refresh()
                samples.pop()
        use.setEnabled(last is not None and len(samples) < 12)

    d.timer.timeout.connect(tick)
    d.timer.start(120)
    picker = ActionPicker([Step(**s) for s in cmd["steps"]])
    d.form.addRow(picker)

    def save():
        title = name.text().strip()
        if not title or any(k != i and g["name"].casefold() == title.casefold() for k, g in enumerate(f.commands)):
            return result.setText("Choose a unique name.")
        if not samples:
            return result.setText("Record and add a trace first.")
        if picker.first_error() or not picker.steps():
            return result.setText(picker.first_error() or "Choose an action.")
        cmd.update(name=title, enabled=enabled.isChecked(), steps=[vars(s) for s in picker.steps()])
        if i is None:
            f.commands.append(cmd)
        else:
            f.commands[i] = cmd
        d.accept()

    def remove():
        if QMessageBox.question(d, "Delete", "Remove this custom command?") == QMessageBox.Yes:
            f.commands.pop(i)
            d.accept()

    buttons = row(button("Cancel", d.reject), button("Done", save, "primary"))
    if i is not None and not cmd.get("builtin"):
        buttons.insertWidget(0, button("Delete", remove))
    d.layout_.addLayout(buttons)
    accepted = d.exec()
    if c.purpose == "air" and c.is_active:
        c.stop()
    return accepted


def sources(parent, state, c, form):
    def change(value):
        c.stop()
        state.profile.features.source = value
        if value != "Phone Camera":
            parent.camera.setValue(1 if value == "External Webcam" else 0)
        state.save()
        sync()

    selector = choose(["Built-in Webcam", "External Webcam", "Phone Camera"], state.profile.features.source, change)
    connect = button("Connect Phone", lambda: pair(parent, state, c))

    def sync():
        phone = selector.currentText() == "Phone Camera"
        parent.camera.setEnabled(not phone)
        connect.setVisible(phone or c.phone.active)

    form.addRow("Camera source", selector)
    form.addRow(connect)
    sync()


def qr(url):
    from io import BytesIO

    import qrcode

    buf = BytesIO()
    code = qrcode.QRCode(box_size=4, border=4)
    code.add_data(url)
    code.make_image().save(buf, format="PNG")
    pix = QPixmap()
    pix.loadFromData(buf.getvalue())
    return pix


def pair(parent, state, c):
    p = c.phone
    f = state.profile.features
    d = Panel(parent, "SMKGestura Connect")
    d.hint(
        "Use the same Wi-Fi. Scan this QR code. Verify the six digits, approve here, then start video on your phone. Keep the browser visible. Close this panel and start tracking in Workspace."
    )
    display = QLabel()
    display.setAlignment(Qt.AlignCenter)
    status = label("", "rowTitle", wrap=True)
    d.form.addRow(display)
    d.form.addRow(status)
    approve = button("Codes match · Approve", p.approve.set, "primary")
    d.form.addRow(approve)
    address = QLineEdit(f.endpoint or endpoint())

    def generate():
        if not state.profile.permissions.get("camera"):
            return QMessageBox.warning(d, "Camera", "Enable Camera in Permissions first.")
        f.endpoint = address.text().strip()
        state.save()
        p.start(f.endpoint)

    def stop_video(disconnect=False):
        if c.is_active and f.source == "Phone Camera":
            c.stop()
        if disconnect:
            p.close()
        else:
            p.stop_camera()

    start = button("Generate new QR code", generate)
    stop = button("Disconnect Phone", lambda: stop_video(True))
    camera_off = button("Stop Phone Camera", stop_video)
    d.form.addRow(row(start, camera_off, stop))
    d.form.addRow("Connect address", address)
    mirror = d.field(f, "mirror", "Mirror input")
    mirror.toggled.connect(lambda _: state.save())
    rotation = choose(
        ["0", "90", "180", "270"], str(f.rotation), lambda v: (setattr(f, "rotation", int(v)), state.save())
    )
    d.form.addRow("Rotate clockwise · next start", rotation)
    old = None

    def tick():
        nonlocal old
        url = p.url
        if old != url:
            old = url
            if url:
                display.setPixmap(qr(url))
            else:
                display.clear()
        status.setText(
            p.status
            + "  "
            + p.code
            + ("  ·  " + str(max(0, int(p.expiry - time.time()))) + " s" if p.expiry and not p.received else "")
            + ("  ·  " + p.stats + ("  ·  Live" if p.live() else "  ·  Stalled") if p.received and not p.paused else "")
        )
        approve.setVisible(bool(p.code))
        start.setText("Generate new QR code" if old else "Generate QR code")
        start.setEnabled(not p.active)
        stop.setEnabled(p.active)
        camera_off.setEnabled(p.active and bool(p.received) and not p.paused)
        mirror.setEnabled(not c.is_active)
        rotation.setEnabled(not c.is_active)
        address.setEnabled(not p.active)

    d.timer.timeout.connect(tick)
    d.timer.start(200)
    tick()
    d.layout_.addWidget(button("Done", d.accept))
    d.exec()
    # Pairing and video are owned by EngineController, independently of this panel.
