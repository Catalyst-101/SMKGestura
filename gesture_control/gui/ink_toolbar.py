"""Non-activating, independently hit-tested floating tool palette."""

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QColorDialog, QHBoxLayout, QLabel, QLayout, QSlider, QToolButton, QVBoxLayout, QWidget

from ..annotation import BRUSHES, COLORS, ERASERS, SHAPES
from . import theme

FLAGS = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
# Line work on a 24 unit grid
LINES = {
    "Create strings": "4 19 10 5|10 19 16 5|16 19 20 10|3 5 7 5|5 3 5 7",
    "Play strings": "6 4 20 12 6 20 6 4",
    "Sound": "3 9 7 9 12 5 12 19 7 15 3 15 3 9|16 9 17 12 16 15|19 6 21 9 21 15 19 18",
    "Muted": "3 9 7 9 12 5 12 19 7 15 3 15 3 9|16 10 21 15|16 15 21 10",
    "Pointer": "4 3 20 12 13 14 10 21 4 3",
    "Select": "3 8 3 3 8 3|16 3 21 3 21 8|3 16 3 21 8 21|12 11 22 15 17 17 15 22 12 11",
    "Pan": "2 12 22 12|12 2 12 22|8 6 12 2 16 6|8 18 12 22 16 18|6 8 2 12 6 16|18 8 22 12 18 16",
    "Pen": "3 21 6 10 15 6 18 9 14 18 3 21|3 21 11 13|14 5 17 2 22 7 19 10",
    "Pencil": "3 21 5 15 17 3 21 7 9 19 3 21|14 6 18 10",
    "Marker": "4 16 15 3 21 9 9 21 4 16|7 13 12 18",
    "Highlighter": "3 21 13 21|4 17 9 12 12 15 8 18 4 17|9 12 16 3 21 8 12 15",
    "Line": "4 20 20 4",
    "Arrow": "4 20 20 4 10 4|20 4 20 14",
    "Triangle": "2 20 12 3 22 20 2 20",
    "Hexagon": "2 12 7 3 17 3 22 12 17 21 7 21 2 12",
    "Text": "4 8 4 4 20 4 20 8|12 4 12 20|8 20 16 20",
    "Eraser": "3 14 14 3 21 10 11 20 8 20 3 14|8 9 15 16|10 20 21 20",
    "Object eraser": "5 8 12 4 19 8 19 16 12 20 5 16 5 8|3 21 21 3",
    "Area eraser": "4 4 20 4 20 20 4 20 4 4|8 8 16 16|8 16 16 8",
    "Undo": "4 10 15 10 19 12 20 16 18 20|9 5 4 10 9 15",
    "Redo": "20 10 9 10 5 12 4 16 6 20|15 5 20 10 15 15",
    "Laser": "3 21 13 11|10 7 6 7|17 4 17 1|20 4 22 2|20 7 23 7|17 10 17 14",
    "Files": "4 10 4 20 20 20 20 10|12 15 12 3|7 8 12 3 17 8",
    "Clear": "4 6 20 6|9 6 9 3 15 3 15 6|6 6 7 21 17 21 18 6|10 10 10 17|14 10 14 17",
    "Hide ink": "2 12 7 7 12 6 17 7 22 12 17 17 12 18 7 17 2 12|4 20 20 4",
    "Exit": "5 5 19 19|5 19 19 5",
    "Collapse": "5 12 19 12",
    "Expand": "5 12 19 12|12 5 12 19",
    "Copy": "4 15 4 4 15 4 15 8|9 9 21 9 21 21 9 21 9 9",
    "Adjust": "4 6 20 6|9 3 9 9|4 17 20 17|15 14 15 20",
    "No fill": "5 19 19 5",
    "Custom": "4 17 16 5 19 8 7 20 4 20 4 17|14 4 20 10",
}


class Tile(QToolButton):
    def __init__(self, bar, name, fn, tip=None, active=False, tint=None):
        super().__init__(bar)
        self.bar = bar
        self.name = name
        self.tint = tint
        self.aim = False
        self.active = active
        self.setFocusPolicy(Qt.NoFocus)
        self.setMouseTracking(True)
        self.setToolTip(tip or name)
        self.setAccessibleName(tip or name)
        self.setFixedSize(
            bar.unit
            if name in LINES or tint or name in ("Circle", "Ellipse", "Rectangle", "Rounded rectangle", "Grip", "More")
            else max(bar.unit, self.fontMetrics().horizontalAdvance(name) + 20),
            bar.unit,
        )
        self.clicked.connect(lambda: fn())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        selected = self.active
        fg = theme.BRAND_CHARCOAL if selected else theme.TEXT
        p.setBrush(
            QColor(theme.ACCENT if selected else theme.SURFACE_2 if self.underMouse() or self.aim else theme.CARD)
        )
        p.setPen(QPen(QColor(theme.TEXT), 1.5) if self.aim else Qt.NoPen)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
        p.setPen(QColor(fg if self.isEnabled() else theme.TEXT_SECONDARY))
        n = self.name
        if (
            n not in LINES
            and not self.tint
            and n not in ("Circle", "Ellipse", "Rectangle", "Rounded rectangle", "Grip", "More")
        ):
            p.drawText(self.rect(), Qt.AlignCenter, n)
            p.end()
            return
        p.translate(self.width() / 2, self.height() / 2)
        f = min(1.12, self.height() / 39)
        p.scale(f, f)
        p.translate(-12, -12)
        p.setPen(
            QPen(
                QColor(fg if self.isEnabled() else theme.TEXT_SECONDARY), 1.75, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin
            )
        )
        p.setBrush(Qt.NoBrush)
        if self.tint:
            p.setPen(QPen(QColor(fg if selected else theme.BORDER), 1.7))
            p.setBrush(QColor(self.tint))
            p.drawEllipse(QPointF(12, 12), 9, 9)
            if selected:
                p.setPen(QPen(QColor("#171717" if QColor(self.tint).lightness() > 145 else "white"), 2))
                p.drawPolyline(QPolygonF([QPointF(8, 12), QPointF(11, 15), QPointF(16, 9)]))
        elif n in ("Grip", "More"):
            p.setPen(QPen(QColor(fg), 3, Qt.SolidLine, Qt.RoundCap))
            for i in (6, 12, 18):
                if n == "Grip":
                    p.drawPoint(9, i)
                    p.drawPoint(15, i)
                else:
                    p.drawPoint(i, 12)
        elif n in ("Circle", "Ellipse"):
            p.drawEllipse(QPointF(12, 12), 9, 9 if n == "Circle" else 6)
        elif n in ("Rectangle", "Rounded rectangle"):
            r = 4 if n != "Rectangle" else 0
            p.drawRoundedRect(QRectF(3, 5, 18, 14), r, r)
        else:
            for path in LINES[n].split("|"):
                values = list(map(int, path.split()))
                p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in zip(values[::2], values[1::2])]))
        if n == "Laser":
            p.drawEllipse(QPointF(16, 7), 2, 2)
        if n == "Hide ink":
            p.drawEllipse(QPointF(12, 12), 3, 3)
        p.end()

    def mousePressEvent(self, e):
        if self.name == "Grip":
            self.delta = e.globalPosition().toPoint() - self.bar.pos()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.name == "Grip" and e.buttons():
            self.bar.place(e.globalPosition().toPoint() - self.delta)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.name != "Grip":
            super().mouseReleaseEvent(e)


class Preview(QWidget):
    def __init__(self, bar):
        super().__init__(bar)
        self.bar = bar
        self.setFixedSize(60, 34)

    def paintEvent(self, e):
        p = QPainter(self)
        s = self.bar.canvas.current()
        c = QColor(s["color"])
        c.setAlphaF(s["opacity"] / 100)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(c, min(28, s["width"]), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(16, 17, 44, 17)
        p.end()


class FloatingBar(QWidget):
    """Shared painting and two-finger selection for non-activating desktop toolbars."""

    def __init__(self, canvas):
        super().__init__(None, FLAGS)
        self.canvas = canvas
        self.setScreen(canvas.screen())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.area = canvas.screen().availableGeometry()
        self.hover = None
        self.drag = None
        self.reset_fingers()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(theme.BORDER), 1.5))
        p.setBrush(QColor(theme.CARD))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        p.end()

    def place(self, pos):
        a = self.area
        self.anchor = QPoint(
            max(a.x(), min(pos.x(), a.right() - self.width() + 1)),
            max(a.y(), min(pos.y(), a.bottom() - self.height() + 1)),
        )
        self.move(self.anchor)

    def sep(self, row):
        line = QWidget()
        line.setFixedSize(1, 22)
        line.setStyleSheet("background:" + theme.BORDER)
        row.addSpacing(3)
        row.addWidget(line)
        row.addSpacing(3)

    def reset_fingers(self):
        self.hand = None
        self.last_sample = None
        self.target = None
        self.joined_at = None
        self.spread_at = None
        self.clicked = False
        self.drag = None
        self.aim(QPoint(-100000, -100000), False, False)

    def point_tools(self, t, points):
        """Aim with a V, join once to click, then spread to rearm. One hand owns a press."""
        if self.last_sample is not None and t - self.last_sample > 0.25:
            self.reset_fingers()
        self.last_sample = t
        if self.hand is None:
            self.hand = next((i for i, pt in enumerate(points) if pt and self.geometry().contains(pt[0])), None)
        if self.hand is None:
            return None
        sample = points[self.hand]
        if sample is None:
            self.reset_fingers()
            return None
        pos, gap = sample
        if gap is None or (gap >= 0.40 and self.drag is None and not self.geometry().contains(pos)):
            self.reset_fingers()
            return None

        # Keep the last pointed button as the index finger moves towards the middle finger.
        if gap >= 0.40:
            if self.spread_at is None:
                self.spread_at = t
            self.joined_at = None
            if t - self.spread_at >= 0.045:
                self.clicked = False
                self.target = pos
        else:
            self.spread_at = None
            if gap <= 0.29 and self.target is not None:
                if self.joined_at is None:
                    self.joined_at = t
            else:
                self.joined_at = None

        edge = not self.clicked and self.joined_at is not None and t - self.joined_at >= 0.075
        if edge:
            self.clicked = True
        if not self.clicked and self.joined_at is None and not self.geometry().contains(pos):
            self.reset_fingers()
            return None
        at = QPoint(self.target if self.target is not None else pos)
        if self.drag is not None:
            at = pos
        elif self.clicked and not edge:
            slider = self.childAt(self.mapFromGlobal(at))
            if isinstance(slider, QSlider):
                left = slider.mapToGlobal(QPoint()).x()
                at.setX(max(left, min(pos.x(), left + slider.width() - 1)))
                edge = True
        self.aim(at, self.clicked, edge)
        return at

    def aim(self, pos, down, edge):
        if self.drag is not None:
            if down:
                self.place(pos - self.drag)
            else:
                self.drag = None
            return True
        local = self.mapFromGlobal(pos)
        inside = self.isVisible() and self.rect().contains(local)
        tile = self.childAt(local) if inside else None
        if not isinstance(tile, Tile):
            tile = None
        if self.hover != tile:
            if self.hover:
                self.hover.aim = False
                self.hover.update()
            self.hover = tile
            if tile:
                tile.aim = True
                tile.update()
        if edge and tile:
            if tile.name == "Grip":
                self.drag = local
            else:
                tile.click()
        elif inside and edge:
            slider = self.childAt(local)
            if isinstance(slider, QSlider):
                slider.setValue(
                    round(
                        slider.minimum()
                        + (slider.maximum() - slider.minimum())
                        * slider.mapFromGlobal(pos).x()
                        / max(1, slider.width() - 1)
                    )
                )
        return inside


class Toolbar(FloatingBar):
    def __init__(self, canvas):
        super().__init__(canvas)
        self.unit = min(canvas.cfg.size, max(30, (self.area.width() - 80) // 16))
        self.folded = False
        self.panel = ""
        self.anchor = None
        self.fill = False
        self.recent = []
        self.rows = QVBoxLayout(self)
        self.rows.setContentsMargins(6, 6, 6, 6)
        self.rows.setSpacing(5)
        self.rows.setSizeConstraint(QLayout.SetNoConstraint)
        self.redraw()

    def dock(self, dock):
        self.canvas.cfg.dock = dock
        self.anchor = None
        self.panel = ""
        self.redraw()

    def fold(self):
        self.folded = not self.folded
        self.panel = ""
        self.redraw()

    def popup(self, name):
        self.panel = "" if self.panel == name else name
        self.redraw()

    def row(self):
        w = QWidget(self)
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignCenter)
        self.rows.addWidget(w)
        return layout

    def add(self, row, name, fn, **kw):
        b = Tile(self, name, fn, **kw)
        row.addWidget(b)
        return b

    def tool(self, row, name):
        self.add(row, name, lambda: self.canvas.select(name), active=self.canvas.tool == name)

    def redraw(self):
        self.hover = None
        while self.rows.count():
            old = self.rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        c = self.canvas
        r = self.row()
        add = self.add
        add(r, "Grip", lambda: None, tip="Drag toolbar")
        if self.folded:
            add(r, "Expand", self.fold)
        else:
            self.tool(r, "Pointer")
            self.tool(r, "Select")
            self.sep(r)
            for name, group, tip in [
                ("Ink", BRUSHES, "Pens"),
                ("Shapes", SHAPES, "Shapes"),
                ("Erase", ERASERS, "Erasers"),
            ]:
                shown = c.tool if c.tool in group else group[0]
                add(
                    r,
                    shown,
                    lambda g=name: self.popup(g),
                    active=c.tool in group or self.panel == name,
                    tip=tip + " · " + shown,
                )
            if self.area.width() < 575:
                r = self.row()
            self.tool(r, "Text")
            self.tool(r, "Laser")
            self.sep(r)
            add(r, "Palette", lambda: self.popup("Palette"), tint=c.current()["color"], tip="Stroke and fill colors")
            add(r, "Adjust", lambda: self.popup("Adjust"), tip="Size and opacity", active=self.panel == "Adjust")
            self.sep(r)
            self.undo_btn = add(r, "Undo", c.undo)
            self.undo_btn.setEnabled(bool(c.doc.past))
            self.redo_btn = add(r, "Redo", c.redo)
            self.redo_btn.setEnabled(bool(c.doc.future))
            add(r, "Files", lambda: self.popup("Files"), tip="Save, open or export")
            add(r, "More", lambda: self.popup("More"), active=self.panel == "More", tip="Pan, visibility and docking")
            add(r, "Collapse", self.fold)
        add(r, "Exit", c.owner.exit_ink, tip="Exit annotation")
        if self.panel:
            r = self.row()
            if self.panel in ("Ink", "Shapes", "Erase"):
                for n in {"Ink": BRUSHES, "Shapes": SHAPES, "Erase": ERASERS}[self.panel]:
                    self.tool(r, n)
            elif self.panel == "Palette":
                self.fill = self.fill and c.supports_fill()
                if c.supports_fill():
                    add(r, "Fill" if self.fill else "Stroke", self.change_target, tip="Switch stroke / fill")
                key = "fill" if self.fill else "color"
                for col in (*COLORS, *self.recent[:2]):
                    if col == COLORS[5] and self.area.width() < 550:
                        r = self.row()
                    add(r, col, lambda x=col: self.set_color(x), tint=col, active=c.current()[key].lower() == col)
                add(r, "Custom", self.custom)
                if self.fill:
                    add(r, "No fill", lambda: self.set_color(""))
            elif self.panel == "Adjust":
                for label, w in [("S", 3), ("M", 8), ("L", 20)]:
                    add(r, label, lambda v=w: self.width_slider.setValue(v))
                self.width_slider = self.slider(r, "width", "Size")
                if self.area.width() < 540:
                    r = self.row()
                self.slider(r, "opacity", "Alpha")
                if c.supports_fill():
                    r = self.row()
                    self.slider(r, "fill_alpha", "Fill")
                if c.target_tool() == "Text":
                    add(r, "Bold", lambda: c.style("bold", not c.current()["bold"]), active=c.current()["bold"])
                self.preview = Preview(self)
                r.addWidget(self.preview)
            elif self.panel == "Files":
                for text, cmd in [
                    ("Open", "open"),
                    ("Save", "save"),
                    ("Save as", "new"),
                    ("PNG", "png"),
                    ("Screenshot", "shot"),
                    ("Copy screen", "copy"),
                ]:
                    if cmd == "png" and self.area.width() < 550:
                        r = self.row()
                    add(r, text, lambda k=cmd: c.file(k))
            elif self.panel == "More":
                self.tool(r, "Pan")
                add(r, "Hide ink", c.visibility, active=c.hidden, tip="Hide or show ink")
                add(r, "Clear", c.clear, tip="Clear ink · Undo restores")
                for dock in ("Top", "Bottom"):
                    add(r, dock, lambda d=dock: self.dock(d))
                add(r, "Hide 5s", self.temporary)
                add(r, "Settings", lambda: QTimer.singleShot(0, c.owner.settings))
            elif self.panel == "Selection":
                add(r, "Copy", c.duplicate, tip="Duplicate")
                add(r, "Delete", c.delete)
                if c.target_tool() == "Text":
                    add(r, "Edit text", c.edit_text)
                add(r, "Rotate 15°", lambda: c.rotate(15))
        for index in range(self.rows.count()):
            widget = self.rows.itemAt(index).widget()
            widget.show()
            for child in widget.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
                child.show()
            widget.layout().activate()
        self.rows.invalidate()
        self.rows.activate()
        self.resize(self.sizeHint())
        self.rows.activate()
        a = self.area
        if self.anchor is None:
            self.move(
                a.center().x() - self.width() // 2,
                a.y() + 12 if c.cfg.dock == "Top" else a.bottom() - self.height() - 12,
            )
        else:
            self.place(self.anchor)
        self.update()

    def slider(self, row, key, label):
        txt = QLabel()
        txt.setMinimumWidth(58)
        row.addWidget(txt)
        slider = QSlider(Qt.Horizontal)
        slider.setFixedSize(max(68, min(104, self.area.width() // 10)), 32)
        slider.setRange(1, 100)
        slider.setValue(self.canvas.current()[key])
        row.addWidget(slider)

        def change(value):
            txt.setText(f"{label} {value}")
            self.canvas.style(key, value, False)
            self.preview.update()

        txt.setText(f"{label} {slider.value()}")
        slider.valueChanged.connect(change)
        slider.sliderPressed.connect(self.canvas.start_edit)
        slider.sliderReleased.connect(self.canvas.finish_edit)
        return slider

    def temporary(self):
        self.panel = ""
        self.redraw()
        self.hide()
        QTimer.singleShot(5000, lambda: self.show() if self.canvas.owner.canvas is self.canvas else None)

    def change_target(self):
        self.fill = not self.fill
        self.redraw()

    def set_color(self, col):
        if col and col not in COLORS:
            self.recent = ([col] + [x for x in self.recent if x != col])[:2]
        self.canvas.style("fill" if self.fill else "color", col)

    def custom(self):
        col = QColorDialog.getColor(QColor(self.canvas.current()["color"]), self)
        if col.isValid():
            self.set_color(col.name())
