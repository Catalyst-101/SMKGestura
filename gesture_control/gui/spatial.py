"""Interactive projection of the latest world-space hand and cursor wheel."""

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QMenu, QVBoxLayout, QWidget

from ..interaction import sector
from ..recognizer import HAND_CONNECTIONS
from . import icons, theme
from .widgets import button


def rotation(angles):
    # Combined rotation matrix, applied in the order X, Y, then Z.
    x, y, z = np.radians(angles)
    a, b, c = np.cos([x, y, z])
    u, v, w = np.sin([x, y, z])
    return (
        np.array([[c, -w, 0], [w, c, 0], [0, 0, 1]])
        @ np.array([[b, 0, v], [0, 1, 0], [-v, 0, b]])
        @ np.array([[1, 0, 0], [0, a, -u], [0, u, a]])
    )


def project(points, angles, size, zoom=1, perspective=True):
    if points is None:
        return None
    try:
        points = np.asarray(points, float)
    except (ValueError, TypeError):
        return None
    # MediaPipe always gives 21 landmarks; anything else cannot be drawn as a hand.
    if points.shape != (21, 3) or not np.isfinite(points).all():
        return None
    q = (points - points.mean(0)) @ rotation(angles).T
    # Scale to a unit sphere so every hand fills the view equally.
    q /= max(0.001, np.linalg.norm(q, axis=1).max())
    if perspective:
        q[:, :2] *= 4 / (4 + q[:, 2:3])
    q[:, :2] = q[:, :2] * min(size) * 0.39 * zoom + np.array(size) / 2
    return q


def project_scene(hands, angles, size, zoom, perspective):
    """Estimate placement in one camera plane. World z remains relative to each palm."""
    out = {}
    matrix = rotation(angles).T
    for role, hand in hands.items():
        world = np.asarray(hand.world)
        image = np.asarray(hand.image)
        if world.shape != (21, 3) or not np.isfinite(world).all() or not np.isfinite(image).all():
            continue
        aspect = hand.aspect
        center = image[:, :2].mean(0)
        local = world - world.mean(0)
        radius = np.linalg.norm((image[:, :2] - center) * [aspect, 1], axis=1).max()
        local = local * radius / max(0.001, np.linalg.norm(local, axis=1).max())
        local[:, :2] += (center - 0.5) * [aspect, 1]
        q = local @ matrix
        if perspective:
            q[:, :2] *= 4 / np.maximum(2, 4 + q[:, 2:])
        q[:, :2] = q[:, :2] * min(size[0] / aspect, size[1]) * 0.94 * zoom + np.asarray(size) / 2
        out[role] = q
    return out


class Hand(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(180, 210)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("3D hand. Drag or use arrows to orbit, wheel or plus and minus to zoom, R to reset.")
        self.points = None
        self.tracks = {}
        self.opacity = {}
        self.fps = None
        self.paints = []
        self.options = {}
        self.roles = 0
        self.mode = 0
        self.view()

    def update_scene(self, scene, legacy, now):
        self.points = legacy if not scene else None
        if scene:
            for role, hand in enumerate(scene[1:]):
                if hand is not None:
                    self.tracks[role] = (scene[0], hand)
        before = bool(self.tracks)
        self.tracks = {r: h for r, h in self.tracks.items() if now - h[0] < 0.35}
        self.opacity = {r: min(1, (0.35 - (now - h[0])) / 0.19) for r, h in self.tracks.items()}
        if self.isVisible() and (before or self.points is not None):
            self.update()

    def view(self, angles=(0, 0, 0)):
        self.angles = list(angles)
        self.zoom = 1
        self.update()

    def mousePressEvent(self, e):
        self.last = e.position()

    def mouseMoveEvent(self, e):
        if not e.buttons() or not hasattr(self, "last"):
            return
        d = e.position() - self.last
        self.last = e.position()
        self.angles[1] += d.x() * 0.6
        self.angles[0] -= d.y() * 0.6
        self.update()

    def scale(self, n):
        self.zoom = max(0.35, min(3, self.zoom * n))
        self.update()

    def wheelEvent(self, e):
        self.scale(1.12 ** (e.angleDelta().y() / 120))

    def keyPressEvent(self, e):
        k = e.key()
        moves = {
            Qt.Key_Left: (1, -10),
            Qt.Key_Right: (1, 10),
            Qt.Key_Up: (0, -10),
            Qt.Key_Down: (0, 10),
            Qt.Key_Q: (2, -10),
            Qt.Key_E: (2, 10),
        }
        if k in moves:
            i, d = moves[k]
            self.angles[i] += d
        elif k == Qt.Key_R:
            self.view()
        elif k in (Qt.Key_Plus, Qt.Key_Equal, Qt.Key_Minus):
            self.scale(0.9 if k == Qt.Key_Minus else 1.1)
        else:
            return super().keyPressEvent(e)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.CARD))
        opt = self.options
        w, h = self.width(), self.height()
        if opt.get("Grid"):
            p.setPen(QColor(theme.BORDER))
            for x in range(w // 2 % 32, w, 32):
                p.drawLine(x, 0, x, h)
            for y in range(h // 2 % 32, h, 32):
                p.drawLine(0, y, w, y)
        if opt.get("Axes"):
            o = QPointF(52, h - 50)
            for a, v in zip("XYZ", rotation(self.angles).T):
                end = o + QPointF(*v[:2]) * 30
                p.setPen(QColor(theme.TEXT_SECONDARY))
                p.drawLine(o, end)
                p.drawText(end, a)
        import time

        self.paints = (self.paints + [time.monotonic()])[-30:]
        if len(self.paints) > 1:
            self.fps = (len(self.paints) - 1) / max(0.001, self.paints[-1] - self.paints[0])
        scene = project_scene(
            {k: v[1] for k, v in self.tracks.items()}, self.angles, (w, h), self.zoom, opt.get("Perspective")
        )
        if not scene:
            q = project(self.points, self.angles, (w, h), self.zoom, opt.get("Perspective"))
            if q is not None:
                scene[0] = q
        if self.roles:
            scene = {i: q for i, q in scene.items() if i == self.roles - 1}
        if not scene:
            p.setPen(QColor(theme.TEXT_SECONDARY))
            p.drawText(self.rect(), Qt.AlignCenter, "Waiting for hand landmarks")
        items = []
        for role, q in scene.items():
            items.extend(((q[i, 2] + q[j, 2]) / 2, role, i, j) for i, j in HAND_CONNECTIONS if self.mode != 1)
            items.extend((v[2], role, i, i) for i, v in enumerate(q))
        for z, role, i, j in sorted(items, reverse=True):
            p.setOpacity(self.opacity.get(role, 1))
            color = QColor("#3B82F6" if role else "#B8F34B")
            pts = scene[role]
            a, b = QPointF(*pts[i, :2]), QPointF(*pts[j, :2])
            if i != j:
                for width, tint in ((6, color.darker(210)), (3, color)):
                    p.setPen(QPen(tint, max(1, width - z)))
                    p.drawLine(a, b)
            elif self.mode != 2:
                tip = i in (4, 8, 12, 16, 20) and opt.get("Tips")
                radius = max(2, (7 if tip or i == 0 else 4) - z)
                p.setPen(QPen(color.darker(180), 1.6))
                p.setBrush(color if tip or i == 0 else QColor(theme.CARD))
                p.drawEllipse(a, radius, radius)
                if opt.get("Numbers"):
                    p.setPen(QColor(theme.TEXT))
                    p.drawText(a + QPointF(7, -5), str(i))
        p.setOpacity(1)
        if opt.get("Hand labels"):
            for role, q in scene.items():
                p.setOpacity(self.opacity.get(role, 1))
                p.setPen(QColor(theme.TEXT))
                p.drawText(
                    QPointF(max(4, min(w - 82, q[0, 0] - 28)), max(44, min(h - 6, q[0, 1] + 26))),
                    "Secondary" if role else "Primary",
                )
        p.setOpacity(1)
        for x, word, tint in [(12, "Primary", "#B8F34B"), (92, "Secondary", "#3B82F6")]:
            p.setPen(QColor(tint).darker(180))
            p.setBrush(QColor(tint))
            p.drawEllipse(QPointF(x, 15), 4, 4)
            p.setPen(QColor(theme.TEXT))
            p.drawText(x + 9, 20, word)
        if self.fps and w > 256 and scene:
            p.drawText(w - 64, 20, f"{self.fps:.0f} FPS")
        if self.hasFocus():
            p.setPen(QColor(theme.ACCENT_TEXT))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()


class Inspector(QWidget):
    def __init__(self):
        super().__init__()
        self.hand = Hand()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        col.addLayout(row)
        views = QComboBox()
        views.addItems(["Front", "Side", "Top"])
        views.activated.connect(lambda n: self.hand.view([(0, 0, 0), (0, 90, 0), (90, 0, 0)][n]))
        row.addWidget(views)
        menu = QMenu(self)
        for name in ("Grid", "Axes", "Tips", "Numbers", "Perspective", "Hand labels"):
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name != "Numbers")
            self.hand.options[name] = action.isChecked()
            action.toggled.connect(lambda yes, key=name: self.option(key, yes))
        b = button("View")
        b.setMenu(menu)
        row.addWidget(b)
        row.addWidget(button("Reset", lambda: (views.setCurrentIndex(0), self.hand.view())))
        modes = QComboBox()
        modes.addItems(["Bones + joints", "Joints only", "Bones only"])
        modes.currentIndexChanged.connect(self.mode)
        filters = QHBoxLayout()
        roles = QComboBox()
        roles.addItems(["Both hands", "Primary only", "Secondary only"])
        roles.setAccessibleName("Visible hands")
        roles.currentIndexChanged.connect(self.show_roles)
        filters.addWidget(roles)
        filters.addWidget(modes)
        col.addLayout(filters)
        col.addWidget(self.hand, 1)
        self.setToolTip("Drag to orbit • Scroll to zoom • Arrow keys rotate • Q/E roll • R resets")

    def show_roles(self, n):
        self.hand.roles = n
        self.hand.update()

    def mode(self, n):
        self.hand.mode = n
        self.hand.update()

    def option(self, k, v):
        self.hand.options[k] = v
        self.hand.update()


class Dial(QWidget):
    picked = Signal(int)

    def __init__(self, overlay=False):
        super().__init__()
        self.wheel = None
        self.index = None
        self.overlay = overlay
        self.feedback = ""
        if overlay:
            self.setWindowFlags(
                Qt.Tool
                | Qt.FramelessWindowHint
                | Qt.WindowStaysOnTopHint
                | Qt.WindowDoesNotAcceptFocus
                | Qt.WindowTransparentForInput
            )
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
        else:
            self.setMinimumSize(270, 300)

    def popup(self):
        pos = QCursor.pos()
        area = (QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()).availableGeometry()
        # Centre on the cursor, but keep the whole dial on the screen.
        side = min(480, area.width(), area.height())
        self.resize(side, side)
        self.move(
            max(area.left(), min(area.right() + 1 - side, pos.x() - side // 2)),
            max(area.top(), min(area.bottom() + 1 - side, pos.y() - side // 2)),
        )
        self.show()

    def mousePressEvent(self, e):
        d = e.position() - QPointF(self.width() / 2, self.height() / 2)
        i = sector(d.x(), d.y(), len(self.wheel.slots), min(self.width(), self.height()) * 0.16)
        if i is not None:
            self.picked.emit(i)

    def paintEvent(self, e):
        if not self.wheel:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 4
        box = QRectF(-r, -r, 2 * r, 2 * r)
        width = 360 / len(self.wheel.slots)
        font = p.font()
        font.setPixelSize(max(10, int(r * 0.065)))
        p.setFont(font)
        for i, s in enumerate(self.wheel.slots):
            selected = self.index == i
            p.setBrush(QColor(theme.ACCENT if selected else theme.CARD))
            p.setPen(QPen(QColor(theme.BORDER), 2))
            # Qt measures angles in 1/16 degree, anticlockwise from 3 o'clock; slot 0 sits at the top.
            p.drawPie(box, int((90 - width * (i + 0.5)) * 16), int(width * 16))
            a = math.radians(i * width)
            x, y = r * 0.675 * math.sin(a), -r * 0.675 * math.cos(a)
            ink = theme.BUTTON_TEXT if selected else theme.TEXT
            p.setPen(QColor(ink))
            p.drawPixmap(int(x) - 9, int(y) - 19, icons.icon_pixmap(s.icon, 18, ink))
            limit = int(r * 0.55)
            p.drawText(
                QRectF(x - limit / 2, y, limit, 24),
                Qt.AlignCenter,
                p.fontMetrics().elidedText(s.title, Qt.ElideRight, limit),
            )
        p.setBrush(QColor(theme.SURFACE_2))
        p.setPen(QPen(QColor(theme.BORDER), 2))
        c = r * 0.36
        p.drawEllipse(QPointF(), c, c)
        p.setPen(QColor(theme.TEXT))
        title = self.wheel.slots[self.index].title if self.index is not None else "Move palm"
        p.drawText(
            QRectF(-c * 0.9, -c * 0.8, c * 1.8, c * 1.6),
            Qt.AlignCenter | Qt.TextWordWrap,
            self.feedback or title + ("\nEsc cancels" if self.overlay else "\nPreview"),
        )
        p.end()
