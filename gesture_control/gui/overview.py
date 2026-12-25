"""Projected, draggable window panels and a separate draft of actual placements."""

import math

import numpy as np
from PySide6.QtCore import QFileInfo, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QDialog, QFileIconProvider, QWidget

from ..geometry import Camera, world
from ..windows import Thumbnail, clamp, regions, relative
from . import theme

VIEWS = ["Grid", "Curve", "Carousel", "Focus", "By monitor"]


def positions(windows, layout, focus):
    n = len(windows)
    cols = max(1, math.ceil(math.sqrt(n)))
    result = {}
    monitors = sorted({w.monitor for w in windows})
    for i, w in enumerate(windows):
        j = i - (n - 1) / 2
        if layout == "Grid":
            x = (i % cols - (cols - 1) / 2) * 3.25
            y = (math.ceil(n / cols) / 2 - 0.5 - i // cols) * 2.15
            r = [x, y, 0, 0, 1]
        elif layout == "By monitor":
            group = [v for v in windows if v.monitor == w.monitor]
            r = [
                (monitors.index(w.monitor) - (len(monitors) - 1) / 2) * 3.4,
                ((len(group) - 1) / 2 - group.index(w)) * 2,
                0,
                0,
                1,
            ]
        elif layout == "Focus":
            r = [0, 0.48, 1, 0, 1.26] if w.hwnd == focus else [j * 1.72, -1.55, -1, 0, 0.55]
        elif layout == "Carousel":
            a = (i - next((k for k, v in enumerate(windows) if v.hwnd == focus), 0)) * 2 * math.pi / n
            radius = max(3, n * 0.7)
            r = [math.sin(a) * radius, 0, (math.cos(a) - 1) * radius + 1, -math.sin(a) * 54, 1]
        else:
            a = j * min(0.54, 2 / max(n - 1, 1))
            r = [math.sin(a) * max(6, n * 1.6), 0, 2 * (1 - math.cos(a)), -math.degrees(a) * 0.72, 1]
        result[w.hwnd] = np.array(r, dtype=float)
    return result


def project(pose, camera, w, h):
    x, y, z, yaw, size = pose
    points = world(
        dict(
            vertices=[[-1.5, 0.9, 0], [1.5, 0.9, 0], [1.5, -0.9, 0], [-1.5, -0.9, 0]],
            position=[x, y, z],
            rotation=[0, yaw, 0],
            scale=[size] * 3,
        )
    )
    screen, depth = camera.project(points, w, h)
    return QPolygonF([QPointF(*v) for v in screen]), float(depth.mean())


class Preview(QDialog):
    def __init__(self, win, parent):
        super().__init__(parent)
        self.setWindowTitle("Live preview  ·  " + win.title)
        self.setFixedSize(640, 380)
        self.win = win
        self.thumb = Thumbnail()
        self.setWindowIcon(QFileIconProvider().icon(QFileInfo(win.path)))

    def showEvent(self, e):
        d = self.devicePixelRatioF()
        self.ok = self.thumb.show(int(self.winId()), self.win, int(self.width() * d), int(self.height() * d))

    def hideEvent(self, e):
        self.thumb.close()

    def paintEvent(self, e):
        if not getattr(self, "ok", False):
            p = QPainter(self)
            self.windowIcon().paint(p, 300, 112, 40, 40)
            p.drawText(
                self.rect().adjusted(16, 0, -16, 0),
                Qt.AlignCenter,
                "Preview unavailable   /   " + p.fontMetrics().elidedText(self.win.title, Qt.ElideRight, 400),
            )
            p.end()


class Overview(QWidget):
    chosen = Signal(object)
    activate = Signal()

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(250, 200)
        self.camera = Camera()
        self.camera.pitch = self.camera.yaw = 0
        self.layout_name = "Grid"
        self.windows = []
        self.pose = {}
        self.selected = None
        self.hit = []
        self.setAcceptDrops(True)
        self.states = {}
        self.arrange = False
        self.slots = []
        self.draft = {}
        self.drag = None
        self.pair = None
        self.pointer = None
        self.icons = {}
        self.motion = QTimer(self)
        self.motion.timeout.connect(self.animate)
        self.setToolTip(
            "Drag panels to move • Right drag orbits • Wheel zooms • Ctrl + wheel turns • Shift + wheel scales • R resets • Enter activates"
        )

    def set_windows(self, items):
        self.cancel()
        self.hit = []
        self.windows = items
        self.selected = next(
            (w for w in items if self.selected and w.hwnd == self.selected.hwnd and w.pid == self.selected.pid),
            items[0] if items else None,
        )
        provider = QFileIconProvider()
        self.icons = {w.hwnd: provider.icon(QFileInfo(w.path)) for w in items}
        self.set_view(self.layout_name, False)

    def set_view(self, name, animate=True):
        self.motion.stop()
        self.layout_name = name
        self.camera.pitch = self.camera.yaw = 0
        self.camera.pan[:] = 0
        self.goal = positions(self.windows, name, self.selected.hwnd if self.selected else None)
        bound = (
            max([1.5] + [max(abs(v[0]) * 0.76, abs(v[1]) * 1.4) + 1.5 for v in self.goal.values()])
            if name != "Carousel"
            else 3.8
        )
        self.camera.zoom = min(1.45, 2.85 / bound)
        if animate and self.goal and self.goal.keys() == self.pose.keys():
            self.motion.start(16)
        else:
            self.pose = self.goal
        self.update()

    def animate(self):
        self.pose = {k: v + (self.goal[k] - v) * 0.23 for k, v in self.pose.items()}
        if all(np.max(abs(self.pose[k] - v)) < 0.01 for k, v in self.goal.items()):
            self.motion.stop()
        self.update()

    def choose(self, w):
        if w:
            if self.selected != w:
                self.cancel()
            self.selected = w
            self.chosen.emit(w.hwnd)
            if not self.arrange and self.layout_name in ("Focus", "Carousel"):
                self.set_view(self.layout_name)
            self.update()

    def plan(self, area, layout):
        self.cancel()
        self.hit = []
        self.arrange = True
        self.area = area
        self.slots = regions(layout, area)
        self.states = {}
        self.draft = {}
        self.update()

    def board(self):
        w, h = self.area[2:]
        f = min((self.width() - 36) / w, (self.height() - 36) / h)
        return QRectF((self.width() - w * f) / 2, (self.height() - h * f) / 2, w * f, h * f)

    def screen_rect(self, box):
        r = self.board()
        x, y, w, h = relative(box, self.area)
        return QRectF(r.left() + x * r.width(), r.top() + y * r.height(), r.width() * w, r.height() * h)

    def assign(self, w, box):
        if not w:
            return
        if not self.drag:
            self.draft = {k: v for k, v in self.draft.items() if v != box}
        self.draft[w.hwnd] = box
        self.states.pop(w.hwnd, None)
        self.update()

    def dragEnterEvent(self, e):
        if self.arrange and e.source() is getattr(self, "source_list", None) and e.source():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if self.arrange and e.source() is self.source_list:
            for slot in self.slots:
                if self.screen_rect(slot).contains(e.position()):
                    self.assign(self.selected, slot)
                    e.acceptProposedAction()
                    break

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(theme.SURFACE_2))
        self.hit = []
        if self.arrange:
            for n, slot in enumerate(self.slots):
                r = self.screen_rect(slot).adjusted(3, 3, -3, -3)
                p.setPen(QPen(QColor(theme.TEXT_SECONDARY), 1, Qt.DashLine))
                p.drawRoundedRect(r, 4, 4)
                p.drawText(r, Qt.AlignCenter, f"{n + 1}    Place here")
            for win in self.windows:
                if win.hwnd not in self.draft:
                    continue
                r = self.screen_rect(self.draft[win.hwnd]).adjusted(4, 4, -4, -4)
                self.hit.append((win, QPolygonF(r)))
                p.setBrush(QColor(theme.CARD))
                p.setPen(QPen(QColor(theme.ACCENT if win == self.selected else theme.BORDER), 3))
                p.drawRect(r)
                p.setPen(QColor(theme.TEXT))
                p.drawText(
                    r,
                    Qt.AlignCenter,
                    p.fontMetrics().elidedText(
                        self.states.get(win.hwnd, "").title() + " " + win.title, Qt.ElideRight, int(r.width() - 12)
                    ),
                )
        else:
            panels = [(w, *project(self.pose[w.hwnd], self.camera, self.width(), self.height())) for w in self.windows]
            for win, poly, z in sorted(panels, key=lambda row: -row[2]):
                if z <= 1:
                    continue
                tx = QTransform()
                if not QTransform.quadToQuad(
                    QPolygonF([QPointF(0, 0), QPointF(360, 0), QPointF(360, 216), QPointF(0, 216)]), poly, tx
                ):
                    continue
                self.hit.append((win, poly))
                p.save()
                p.setTransform(tx)
                selected = win == self.selected
                p.setBrush(QColor(theme.CARD))
                p.setPen(QPen(QColor(theme.TEXT if selected else theme.BORDER), 2))
                p.drawRoundedRect(QRectF(0, 0, 360, 216), 8, 8)
                if selected:
                    p.fillRect(12, 0, 336, 6, QColor(theme.ACCENT))
                self.icons[win.hwnd].paint(p, 24, 26, 44, 44)
                p.setPen(QColor(theme.TEXT_SECONDARY))
                p.setFont(QFont("Segoe UI", 10))
                p.drawText(84, 43, win.exe[:28])
                p.drawText(84, 64, win.state.title())
                p.setPen(QColor(theme.TEXT))
                p.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
                p.drawText(
                    QRectF(24, 90, 315, 76), Qt.TextWordWrap, p.fontMetrics().elidedText(win.title, Qt.ElideRight, 570)
                )
                p.setFont(QFont("Segoe UI", 10))
                p.drawText(
                    24,
                    194,
                    ("Selected    /    " if selected else "")
                    + win.monitor.split("\\")[-1]
                    + f"    {win.rect[2]} × {win.rect[3]}",
                )
                p.restore()
        if not self.windows:
            p.setPen(QColor(theme.TEXT))
            p.drawText(self.rect(), Qt.AlignCenter, "Open an application, then choose Refresh.")
        if self.pointer is not None:
            p.setBrush(QColor(theme.ACCENT))
            p.setPen(QColor("#171717"))
            p.drawEllipse(self.pointer, 8, 8)
        p.end()

    def pick(self, q):
        return next((w for w, poly in reversed(self.hit) if poly.containsPoint(q, Qt.OddEvenFill)), None)

    def press(self, q, right=False):
        self.motion.stop()
        w = self.pick(q)
        if self.arrange and self.selected:
            if not w or w.hwnd not in self.draft:
                slot = next((s for s in self.slots if self.screen_rect(s).contains(q)), None)
                if slot:
                    self.assign(self.selected, slot)
                return
            self.choose(w)
            self.drag = ("box", q, self.draft[w.hwnd])
            return
        if right or not w:
            self.drag = ("orbit", q, (self.camera.yaw, self.camera.pitch))
            return
        self.choose(w)
        self.drag = ("panel", q, self.pose[w.hwnd].copy())

    def move(self, q):
        if not self.drag:
            return
        kind, start, base = self.drag
        v = q - start
        if self.motion.isActive() and v.manhattanLength() < 6:
            return
        self.motion.stop()
        if kind == "orbit":
            self.camera.yaw = np.clip(base[0] + v.x() * 0.12, -48, 48)
            self.camera.pitch = np.clip(base[1] + v.y() * 0.12, -38, 38)
        elif kind == "box":
            f = self.area[2] / self.board().width()
            self.assign(self.selected, clamp((base[0] + v.x() * f, base[1] + v.y() * f, *base[2:]), self.area))
        else:
            a = base.copy()
            a[:2] += np.array([v.x(), -v.y()]) * 9 / (min(self.width(), self.height()) * 1.45 * self.camera.zoom)
            self.pose[self.selected.hwnd] = a
        self.update()

    def cancel(self):
        if self.drag:
            self.move(self.drag[1])
        if self.pair:
            self.resize_selected(1, self.pair[1])
        self.drag = self.pair = self.pointer = None
        self.update()

    def resize_selected(self, ratio, base=None):
        if not self.selected:
            return
        h = self.selected.hwnd
        if self.arrange:
            a = base if base is not None else self.draft.get(h)
            if a:
                self.assign(self.selected, clamp((*a[:2], a[2] * ratio, a[3] * ratio), self.area))
        else:
            a = self.pose[h]
            a[4] = np.clip((base if base is not None else a[4]) * ratio, 0.35, 2.2)
        self.update()

    def mousePressEvent(self, e):
        self.press(e.position(), e.button() == Qt.RightButton)

    def mouseReleaseEvent(self, e):
        self.drag = None

    def mouseMoveEvent(self, e):
        self.move(e.position())

    def mouseDoubleClickEvent(self, e):
        if not self.arrange and self.pick(e.position()):
            self.activate.emit()

    def wheelEvent(self, e):
        f = 1.12 ** (e.angleDelta().y() / 120)
        if not self.arrange and self.selected and e.modifiers() & Qt.ControlModifier:
            self.motion.stop()
            pose = self.pose[self.selected.hwnd]
            pose[3] = np.clip(pose[3] + e.angleDelta().y() / 20, -75, 75)
        elif self.arrange or e.modifiers() & Qt.ShiftModifier:
            self.resize_selected(f)
        else:
            self.camera.zoom = np.clip(self.camera.zoom * f, 0.1, 3)
            self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.cancel()
        elif self.arrange and Qt.Key_1 <= e.key() <= Qt.Key_4:
            i = e.key() - Qt.Key_1
            if i < len(self.slots):
                self.assign(self.selected, self.slots[i])
        elif e.key() == Qt.Key_R:
            self.set_view(self.layout_name)
        elif e.key() == Qt.Key_Return and not self.arrange:
            self.activate.emit()
        elif self.selected and e.key() in (Qt.Key_Left, Qt.Key_Right):
            self.choose(
                self.windows[
                    (self.windows.index(self.selected) + (1 if e.key() == Qt.Key_Right else -1)) % len(self.windows)
                ]
            )
        else:
            super().keyPressEvent(e)
