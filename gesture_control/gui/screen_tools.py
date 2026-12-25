"""Monitor-local transparent ink and a non-activating keyboard."""

import json
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QColorDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..windows import foreground, valid
from . import theme

TOOLS = ("Pen", "Highlighter", "Eraser", "Line", "Arrow", "Rectangle", "Circle", "Ellipse", "Text", "Laser")
PRESETS = {
    "Presentation": ("#e74141", 5, "Laser"),
    "Teaching": ("#2986ed", 5, "Pen"),
    "Reading": ("#ffdf37", 16, "Highlighter"),
    "Demo": ("#bded45", 4, "Arrow"),
}


def path_for(tool, points, text=""):
    p = QPainterPath()
    a, b = points[0], points[-1]
    r = QRectF(a, b).normalized()
    if tool == "Text":
        p.addText(a, QFont("Segoe UI", 22), text)
    elif tool == "Rectangle":
        p.addRect(r)
    elif tool == "Ellipse":
        p.addEllipse(r)
    elif tool == "Circle":
        size = min(r.width(), r.height())
        p.addEllipse(r.center(), size / 2, size / 2)
    else:
        p.moveTo(a)
        if tool in ("Line", "Arrow"):
            p.lineTo(b)
            if tool == "Arrow":
                v = b - a
                u = v * (18 / max(1, (v.x() ** 2 + v.y() ** 2) ** 0.5))
                for sign in (-1, 1):
                    p.moveTo(b)
                    p.lineTo(b - u + QPointF(-u.y(), u.x()) * 0.45 * sign)
        else:
            for i in range(1, len(points) - 1):
                p.quadTo(points[i], (points[i] + points[i + 1]) / 2)
            p.lineTo(b if b != a else b + QPointF(0.01, 0.01))
    return p


class Ink:
    def __init__(self):
        self.lines = []
        self.past = []
        self.future = []

    def replace(self, lines):
        self.past.append(self.lines)
        self.past = self.past[-60:]
        self.future.clear()
        self.lines = lines

    def undo(self):
        if self.past:
            self.future.append(self.lines)
            self.lines = self.past.pop()

    def redo(self):
        if self.future:
            self.past.append(self.lines)
            self.lines = self.future.pop()

    def serialize(self, size):
        return json.dumps(
            {
                "version": 1,
                "lines": [
                    [tool, [[p.x() / size.width(), p.y() / size.height()] for p in points], color, width, alpha, text]
                    for tool, points, color, width, alpha, text in self.lines
                ],
            },
            allow_nan=False,
        )

    def load(self, raw, size):
        data = json.loads(raw)
        if data["version"] != 1 or len(data["lines"]) > 5000:
            raise ValueError
        lines = []
        for tool, points, color, width, alpha, text in data["lines"]:
            if (
                tool not in TOOLS[:-1]
                or not points
                or not isinstance(color, str)
                or not QColor(color).isValid()
                or not 1 <= width <= 60
                or not 0 <= alpha <= 1
                or not isinstance(text, str)
                or len(text) > 32767
            ):
                raise ValueError
            pts = []
            for x, y in points:
                if not (-5 <= x <= 5 and -5 <= y <= 5):
                    raise ValueError
                pts.append(QPointF(x * size.width(), y * size.height()))
            lines.append((tool, pts, color, width, alpha, text))
        self.replace(lines)

    def paint(self, size, live=None):
        image = QImage(size, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        for tool, points, color, width, alpha, text in self.lines + ([live] if live else []):
            c = QColor(color)
            c.setAlphaF(alpha * (0.36 if tool == "Highlighter" else 1))
            p.setCompositionMode(
                QPainter.CompositionMode_Clear if tool == "Eraser" else QPainter.CompositionMode_SourceOver
            )
            p.setPen(
                Qt.NoPen
                if tool == "Text"
                else QPen(
                    c, width * (4 if tool in ("Eraser", "Highlighter") else 1), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin
                )
            )
            p.setBrush(c if tool == "Text" else Qt.NoBrush)
            p.drawPath(path_for(tool, points, text))
        p.end()
        return image


def key_button(row, name, fn):
    b = QPushButton(name)
    b.setFocusPolicy(Qt.NoFocus)
    b.setMinimumHeight(36)
    b.clicked.connect(lambda checked=False: fn())
    row.addWidget(b)
    return b


class Layer(QWidget):
    def __init__(self, page, screen):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.page = page
        self.display = screen
        self.setScreen(screen)
        self.pointer = None
        self.closed = False
        self.listener = None
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMouseTracking(True)

    def shortcuts(self, enable):
        if enable and self.listener is None:
            from pynput.keyboard import GlobalHotKeys

            try:

                def cancel():
                    self.page.c.local_key.emit("cancel")

                self.listener = GlobalHotKeys({"<esc>": cancel, "<ctrl>+<alt>+g": cancel})
                self.listener.start()
            except Exception:
                self.listener = None
                self.hand_btn.setToolTip("Global shortcuts unavailable. Use Done to exit.")
        elif not enable and self.listener is not None:
            self.listener.stop()
            self.listener = None

    def closeEvent(self, event):
        self.shortcuts(False)
        self.closed = True
        if self.page.layer is self:
            self.page.finish()
        super().closeEvent(event)

    def aim(self, pos, pressed, edge):
        self.pointer = pos
        b = self.childAt(pos.toPoint())
        if isinstance(b, QPushButton):
            if edge:
                b.click()
            self.update()
            return True
        return False

    def tracking(self):
        return self.page.c.status == self.page.c.RUNNING

    def cursor_dot(self, p):
        if self.pointer is not None:
            p.setBrush(QColor(theme.ACCENT))
            p.setPen(QColor("#171717"))
            p.drawEllipse(self.pointer, 8, 8)


class Annotate(Layer):
    def __init__(self, page, screen, ink):
        super().__init__(page, screen)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(screen.geometry())
        self.ink = ink
        self.live = None
        self.laser = None
        self.visible_ink = True
        self.color = "#ec4141"
        self.width_px = 5
        self.tool = "Pen"
        self.opacity = 1.0
        self.bar = QWidget(self)
        self.bar.setObjectName("appNav")
        row = QHBoxLayout(self.bar)
        self.hand_btn = key_button(row, "Hands", page.hands)
        self.kind = key_button(row, "Pen ▾", self.choose)
        key_button(row, "Undo", lambda: self.edit("undo"))
        key_button(row, "Redo", lambda: self.edit("redo"))
        self.hide_btn = key_button(row, "Hide", self.visibility)
        key_button(row, "More", self.options)
        key_button(row, "Done", page.finish)
        self.bar.adjustSize()
        self.bar.move(max(0, (self.width() - self.bar.width()) // 2), 12)
        self.fade = QTimer(self)
        self.fade.setSingleShot(True)
        self.fade.timeout.connect(self.fade_out)

    def visibility(self):
        self.visible_ink = not self.visible_ink
        self.hide_btn.setText("Hide" if self.visible_ink else "Show")
        self.update()

    def edit(self, op):
        if op == "clear":
            self.ink.replace([])
        else:
            getattr(self.ink, op)()
        self.update()

    def fade_out(self):
        self.laser = None
        self.update()

    def select(self, k):
        self.tool = k
        self.kind.setText(k + " ▾")
        self.bar.adjustSize()

    def choose(self):
        m = QMenu(self)
        for k in TOOLS:
            m.addAction(k, lambda checked=False, k=k: self.select(k))
        m.exec(self.bar.mapToGlobal(QPoint(0, self.bar.height())))

    def preset(self, k):
        self.color, self.width_px, tool = PRESETS[k]
        self.select(tool)

    def options(self):
        menu = QMenu(self)
        presets = menu.addMenu("Presets")
        for k in PRESETS:
            presets.addAction(k, lambda checked=False, k=k: self.preset(k))
        menu.addAction("Color…", self.tint)
        menu.addAction("Width…", lambda: self.number(True))
        menu.addAction("Opacity…", lambda: self.number(False))
        menu.addAction("Clear ink", lambda: self.edit("clear"))
        session = menu.addMenu("Editable ink")
        session.addAction("Save…", lambda: self.session(True))
        session.addAction("Open…", lambda: self.session(False))
        menu.addAction("Export transparent PNG…", lambda: self.export(False))
        menu.addAction("Export annotated screen…", lambda: self.export(True))
        menu.exec(self.bar.mapToGlobal(QPoint(0, self.bar.height())))

    def session(self, save):
        prompt = QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
        name = prompt(self, "Editable ink", "", "Ink (*.json)")[0]
        if not name:
            return
        path = Path(name)
        try:
            if save:
                path.write_text(self.ink.serialize(self.size()), encoding="utf8")
            elif path.stat().st_size <= 16000000:
                self.ink.load(path.read_text(encoding="utf8"), self.size())
                self.update()
            else:
                raise ValueError
        except (ValueError, OSError, TypeError, KeyError, OverflowError, RecursionError):
            QMessageBox.warning(self, "Editable ink", "Unable to read or write this ink file.")

    def tint(self):
        c = QColorDialog.getColor(QColor(self.color), self)
        if c.isValid():
            self.color = c.name()

    def number(self, width):
        v, ok = QInputDialog.getInt(
            self,
            "Ink",
            "Pixels" if width else "Opacity %",
            self.width_px if width else round(self.opacity * 100),
            1,
            60 if width else 100,
        )
        if ok:
            if width:
                self.width_px = v
            else:
                self.opacity = v / 100

    def export(self, screen):
        if (
            screen
            and QMessageBox.question(
                self,
                "Capture this display?",
                "This image may contain private desktop information. Include the visible screen?",
            )
            != QMessageBox.Yes
        ):
            return
        path = QFileDialog.getSaveFileName(self, "Export annotations", "", "PNG (*.png)")[0]
        if not path:
            return

        def save():
            if self.closed:
                return
            art = self.ink.paint(self.size())
            if screen:
                shot = self.display.grabWindow(0)
                self.show()
                if shot.isNull():
                    QMessageBox.warning(self, "Capture", "Screen unavailable")
                    return
                painter = QPainter(shot)
                painter.drawImage(self.rect(), art)
                painter.end()
                art = shot
            if not art.save(path, "PNG"):
                QMessageBox.warning(self, "Export", "Unable to write PNG.")

        if screen:
            self.hide()
            QTimer.singleShot(200, save)
        else:
            save()

    def begin(self, pos):
        if not self.visible_ink:
            self.visibility()
        if self.tool == "Laser":
            self.point(pos)
            return
        text = ""
        if self.tool == "Text":
            text, ok = QInputDialog.getText(self, "Annotation", "Text")
            if not ok or not text:
                return
        self.live = (self.tool, [pos], self.color, self.width_px, self.opacity, text)
        if self.tool == "Text":
            self.end()
        self.update()

    def point(self, pos):
        if self.tool == "Laser":
            self.laser = pos
            self.fade.start(450)
        elif self.live and (pos - self.live[1][-1]).manhattanLength() > 1:
            self.live[1].append(pos)
        self.update()

    def end(self):
        if self.live:
            self.ink.replace(self.ink.lines + [self.live])
            self.live = None
            self.update()

    def aim(self, pos, pressed, edge):
        if not self.live and super().aim(pos, pressed, edge):
            return
        self.pointer = pos
        if edge:
            self.begin(pos)
        elif not pressed:
            self.end()
        if self.tool == "Laser" or self.live:
            self.point(pos)

    def mousePressEvent(self, e):
        self.begin(e.position())

    def mouseMoveEvent(self, e):
        self.point(e.position())

    def mouseReleaseEvent(self, e):
        self.end()

    def paintEvent(self, e):
        p = QPainter(self)
        # A nearly transparent hit surface receives pen input even on blank pixels.
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        if self.visible_ink:
            p.drawImage(0, 0, self.ink.paint(self.size(), self.live))
        if self.laser:
            p.setBrush(QColor("#fc3535"))
            p.setPen(Qt.white)
            p.drawEllipse(self.laser, 11, 11)
        self.cursor_dot(p)
        p.end()


SHIFTED = dict(zip("1234567890-=[];',./", '!@#$%^&*()_+{}:"<>?', strict=True))
SPECIAL = {
    "Space": " ",
    "Enter": "enter",
    "Back": "backspace",
    "Tab": "tab",
    "Left": "left",
    "Right": "right",
    "Up": "up",
    "Down": "down",
    "Copy": "ctrl+c",
    "Paste": "ctrl+v",
    "Undo": "ctrl+z",
    "All": "ctrl+a",
}


def key_value(key, shift, caps):
    if key in SPECIAL:
        return SPECIAL[key]
    if key.isalpha():
        return key.upper() if bool(shift) != bool(caps) else key
    return SHIFTED.get(key, key) if shift else key


class Gate:
    """Fire once until a release or deliberate dwell over a new key."""

    def __init__(self):
        self.key = None
        self.lock = None
        self.start = 0.0
        self.last = 0.0

    def feed(self, key, t, down, edge, dwell, repeat):
        if key != self.key:
            self.key = key
            self.start = t
            self.lock = None
        if key is None:
            return False
        if edge or dwell and t - self.start >= dwell and self.lock is None:
            self.lock = key
            self.last = t
            return True
        if repeat and key == "Back" and down and self.lock == key and t - self.last > repeat:
            self.last = t
            return True
        return False


class Keyboard(Layer):
    def __init__(self, page, screen, win):
        super().__init__(page, screen)
        from pynput.keyboard import Controller

        self.sender = Controller()
        self.snippets = []
        self.target = win
        self.shift = False
        self.caps = False
        self.compact = False
        self.gate = Gate()
        self.keys = {}
        self.dwell = 0
        self.repeat = 0
        self.top = False
        self.factor = 0.8
        layout = QVBoxLayout(self)
        layout.setSpacing(4)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.title = QLabel()
        self.title.setTextFormat(Qt.PlainText)
        bar.addWidget(self.title, 1)
        self.hand_btn = key_button(bar, "Hands", page.hands)
        key_button(bar, "Options", self.options)
        key_button(bar, "Done", page.finish)
        self.rows = []
        for keys in [
            "1 2 3 4 5 6 7 8 9 0 - =",
            "q w e r t y u i o p Back",
            "a s d f g h j k l ; ' Enter",
            "Shift z x c v b n m , . /",
            "Caps Tab Space Left Up Down Right",
            "[ ] Copy Paste Undo All",
        ]:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setSpacing(4)
            line.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(row)
            self.rows.append(row)
            for key in keys.split():
                btn = key_button(line, key, lambda k=key: self.send(k))
                btn.setProperty("key", key)
                btn.setMinimumWidth(36)
                btn.setStyleSheet("QPushButton {padding: 4px 5px;font-size:15px;}")
                line.setStretchFactor(btn, 4 if key == "Space" else 1)
                self.keys[key] = btn
        self.hover = None
        self.watch = QTimer(self)
        self.watch.timeout.connect(self.sync)
        self.watch.start(170)
        self.sync()
        self.dock()

    def dock(self):
        r = self.display.availableGeometry()
        for i in (0, 5):
            self.rows[i].setVisible(not self.compact)
        w = min(r.width(), max(680, int(r.width() * self.factor)))
        h = max(36, min(60, int(w / 21)))
        for key in self.keys.values():
            key.setFixedHeight(h)
        self.layout().activate()
        self.resize(w, self.sizeHint().height())
        self.move(r.x() + (r.width() - self.width()) // 2, r.y() if self.top else r.bottom() - self.height() + 1)

    def options(self):
        m = QMenu(self)

        def toggle(k):
            setattr(self, k, not getattr(self, k))
            self.dock()

        m.addAction("Full layout" if self.compact else "Compact layout", lambda: toggle("compact"))
        m.addAction("Dock bottom" if self.top else "Dock top", lambda: toggle("top"))
        for title, key, val, lo, hi in [
            ("Width %", "factor", self.factor, 60, 100),
            ("Dwell ms · 0 off", "dwell", self.dwell, 0, 2500),
            ("Backspace repeat ms · 0 off", "repeat", self.repeat, 0, 1500),
            ("Opacity %", "opacity", self.windowOpacity(), 50, 100),
        ]:

            def edit(checked=False, title=title, key=key, val=val, lo=lo, hi=hi):
                div = 100 if lo else 1000
                v, ok = QInputDialog.getInt(self, "Keyboard", title, int(val * div), lo, hi, 50 if not lo else 5)
                if ok:
                    if key == "opacity":
                        self.setWindowOpacity(v / div)
                    else:
                        setattr(self, key, max(v, 350 if key == "dwell" else 150) / div if v else 0)
                    self.dock()

            m.addAction(title, edit)
        snippets = m.addMenu("Snippets · this session")

        def add():
            text, ok = QInputDialog.getText(self, "New snippet", "Reusable phrase (avoid private information)")
            if ok and text:
                self.snippets.append(text[:160])

        snippets.addAction("New…", add)
        snippets.addAction("Clear", self.snippets.clear)
        for phrase in self.snippets:
            snippets.addAction(
                phrase[:40], lambda checked=False, s=phrase: QTimer.singleShot(200, lambda: self.insert(s))
            )
        m.exec(self.mapToGlobal(QPoint(0, 0)))
        self.gate = Gate()
        if valid(self.target):
            try:
                self.page.desktop.act(self.target, "activate")
            except OSError:
                pass

    def insert(self, phrase):
        if self.closed or self.page.layer is not self:
            return
        for char in phrase:
            if not foreground(self.target) or not all(self.page.allowed(p) for p in ("typing", "keyboard", "windows")):
                return
            try:
                self.sender.type(char)
            except (ValueError, OSError):
                return

    def sync(self):
        if self.closed:
            return
        active = foreground(self.target)
        self.title.setText(
            ("Typing in " if active else "Paused · refocus ")
            + self.target.exe
            + ("   /   Dwell on" if self.dwell else "")
        )
        if not active:
            self.gate = Gate()
        for k, b in self.keys.items():
            b.setEnabled(active)
            if len(k) == 1:
                b.setText(key_value(k, self.shift, self.caps).replace("&", "&&"))
            if k in ("Shift", "Caps"):
                b.setText(k + (" ✓" if (self.shift if k == "Shift" else self.caps) else ""))

    def send(self, k):
        if not foreground(self.target) or not all(self.page.allowed(p) for p in ("typing", "keyboard", "windows")):
            return
        if k == "Shift":
            self.shift = not self.shift
        elif k == "Caps":
            self.caps = not self.caps
        else:
            from pynput.keyboard import Key

            value = key_value(k, self.shift, self.caps)
            try:
                if len(value) == 1:
                    self.sender.type(value)
                elif value.startswith("ctrl+"):
                    with self.sender.pressed(Key.ctrl):
                        self.sender.tap(value[-1])
                else:
                    self.sender.tap(getattr(Key, value))
            except (ValueError, OSError):
                self.title.setText("Target refused input")
                return
            self.shift = False
        self.sync()

    def aim(self, pos, pressed, edge):
        b = self.childAt(pos.toPoint())
        if self.hover != b:
            if self.hover:
                self.hover.setStyleSheet(self.base_style)
            self.hover = b
            if isinstance(b, QPushButton):
                self.base_style = b.styleSheet()
                b.setStyleSheet(
                    self.base_style + "QPushButton {background:#B8F34B;color:#171717;border:2px solid #171717;}"
                )
            else:
                self.hover = None
        if not self.hover:
            self.gate.feed(None, 0, False, False, 0, 0)
            return
        key = b.property("key")
        if key:
            if foreground(self.target) and self.gate.feed(
                key, time.monotonic(), pressed, edge, self.dwell, self.repeat
            ):
                self.send(key)
        elif edge:
            b.click()
