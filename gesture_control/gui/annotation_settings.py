"""One compact preferences dialog, shared by Settings and the gesture library."""

from copy import deepcopy

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..annotation import BRUSHES, POSES, available, shortcut
from ..custom_gestures import READY_POSES
from .widgets import button


def instructions(profile):
    cfg = profile.annotation
    key = cfg.shortcut.replace("<", "").replace(">", "").title()
    if not cfg.pose:
        return "Use Annotate or " + key + " to open or close."
    if not available(profile, cfg.pose):
        return "Gesture unavailable. Choose a free pose in Annotation settings. Shortcut " + key
    return f"{READY_POSES[cfg.pose].how}. Hold {cfg.hold / 1000:g} s to open or close. Release between holds. {key}"


def preferences(parent, state):
    cfg = deepcopy(state.profile.annotation)
    d = QDialog(parent)
    d.setWindowTitle("Desktop annotation")
    col = QVBoxLayout(d)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    col.addWidget(scroll)
    body = QWidget()
    scroll.setWidget(body)
    form = QFormLayout(body)

    def combo(title, values, value):
        field = QComboBox()
        for key, label in values:
            field.addItem(label, key)
        field.setCurrentIndex(max(0, field.findData(value)))
        form.addRow(title, field)
        return field

    def number(title, val, lo, hi, step=1):
        f = QSpinBox()
        f.setRange(lo, hi)
        f.setSingleStep(step)
        f.setValue(val)
        form.addRow(title, f)
        return f

    pose = combo("Open and close", [(k, READY_POSES[k].name) for k in POSES] + [("", "Shortcut only")], cfg.pose)
    hint = QLabel()
    hint.setWordWrap(True)
    form.addRow(hint)

    def info():
        k = pose.currentData()
        hint.setText((READY_POSES[k].how + ". Release before repeating.") if k else "Use Annotate or your shortcut.")

    info()
    pose.currentIndexChanged.connect(info)
    hold = number("Hold (ms)", cfg.hold, 500, 3500, 100)
    key = QLineEdit(cfg.shortcut.replace("<", "").replace(">", "").title())
    form.addRow("Shortcut", key)
    tool = combo("Default tool", [(x, x) for x in (*BRUSHES, "Arrow", "Laser", "Pointer")], cfg.tool)
    swatch = QPushButton()
    form.addRow("Color", swatch)
    width = number("Size (px)", 4, 1, 100)
    alpha = number("Opacity (%)", 100, 1, 100)

    def load():
        style = cfg.brush(tool.currentData())
        swatch.setText(style["color"])
        width.setValue(style["width"])
        alpha.setValue(style["opacity"])

    def pick():
        color = QColorDialog.getColor(QColor(swatch.text()), d)
        if color.isValid():
            swatch.setText(color.name())

    swatch.clicked.connect(pick)
    load()
    tool.currentIndexChanged.connect(load)
    dock = combo("Toolbar", [(x, x) for x in ("Top", "Bottom")], cfg.dock)
    size = number("Button size (px)", cfg.size, 32, 52, 4)
    monitor = combo(
        "Display", [("", "Screen under cursor")] + [(x.name(), x.name()) for x in QApplication.screens()], cfg.monitor
    )
    close = combo(
        "When closing",
        [("Keep", "Keep ink until app quits"), ("Clear", "Clear ink"), ("Ask", "Ask before discarding")],
        cfg.close,
    )
    laser = number("Laser fade (ms)", cfg.laser, 100, 2000, 50)
    reach = number("Hand reach (%)", cfg.reach, 70, 200, 5)
    smooth = number("Stroke smoothing", cfg.smoothing, 0, 90, 5)
    error = QLabel()
    error.setWordWrap(True)
    col.addWidget(error)

    def save():
        value = (
            key.text()
            .lower()
            .replace(" ", "")
            .replace("ctrl+", "<ctrl>+")
            .replace("alt+", "<alt>+")
            .replace("shift+", "<shift>+")
        )
        if not shortcut(value) or value == state.profile.wheel.shortcut:
            error.setText("Choose Ctrl+Alt or Ctrl+Shift plus a letter. Avoid pause and wheel shortcuts.")
            return
        if pose.currentData() and not available(state.profile, pose.currentData()):
            error.setText("A custom gesture or the wheel already uses that pose.")
            return
        cfg.pose = pose.currentData()
        cfg.hold = hold.value()
        cfg.shortcut = value
        cfg.tool = tool.currentData()
        cfg.styles[cfg.tool] = cfg.brush(cfg.tool) | dict(
            width=width.value(), opacity=alpha.value(), color=swatch.text()
        )
        cfg.size = size.value()
        cfg.dock = dock.currentData()
        cfg.monitor = monitor.currentData()
        cfg.close = close.currentData()
        cfg.laser = laser.value()
        cfg.reach = reach.value()
        cfg.smoothing = smooth.value()
        state.profile.annotation = cfg
        state.save()
        d.accept()

    row = QHBoxLayout()
    col.addLayout(row)
    row.addStretch()
    row.addWidget(button("Cancel", d.reject))
    row.addWidget(button("Save", save, "primary"))
    d.resize(450, min(760, parent.screen().availableGeometry().height() - 72))
    return d.exec()
