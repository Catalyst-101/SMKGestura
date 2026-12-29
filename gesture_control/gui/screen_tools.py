"""Transparent monitor overlay. Only explicit screenshot commands read desktop pixels."""

import math
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QWidget,
)

from ..annotation import BRUSHES, ERASERS, SHAPES
from . import theme
from .ink import Item, pairs, path_for
from .ink_toolbar import FLAGS, Toolbar


class Canvas(QWidget):
    def __init__(self, owner, screen, doc):
        super().__init__(None, FLAGS)
        self.owner = owner
        self.cfg = owner.cfg
        self.doc = doc
        self.display = screen
        self.setScreen(screen)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setGeometry(screen.geometry())
        self.setMouseTracking(True)
        self.tool = self.cfg.tool
        self.hidden = False
        self.selected = set()
        self.preview = None
        self.slider_base = None
        self.mouse_drawing = False
        self.cursor_pos = None
        self.laser = None
        self.points = []
        self.drag = None
        self.cache = None
        self.cache_key = None
        self.fade = QTimer(self)
        self.fade.setSingleShot(True)
        self.fade.timeout.connect(self.fade_out)
        self.bar = Toolbar(self)
        self.select(self.tool)
        screen.geometryChanged.connect(self.fit)
        screen.availableGeometryChanged.connect(self.fit)

    def fit(self, *args):
        self.cancel()
        self.setGeometry(self.display.geometry())
        self.bar.area = self.display.availableGeometry()
        self.bar.redraw()
        self.cache = None

    def show_tools(self):
        self.show()
        self.bar.show()
        self.bar.raise_()

    def closeEvent(self, e):
        self.cancel()
        self.fade.stop()
        self.bar.close()
        self.bar.deleteLater()
        self.deleteLater()

    def fade_out(self):
        self.laser = None
        self.update()

    def cancel(self):
        self.drag = None
        self.preview = None
        self.points = []
        self.cursor_pos = None
        self.mouse_drawing = False
        self.bar.drag = None
        self.update()

    def select(self, name):
        self.cancel()
        self.finish_edit()
        self.selected.clear()
        self.tool = name
        self.laser = None
        if name != "Pointer":
            self.hidden = False
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowTransparentForInput, name == "Pointer")
        self.setCursor(
            Qt.ArrowCursor if name in ("Pointer", "Select") else Qt.OpenHandCursor if name == "Pan" else Qt.CrossCursor
        )
        if visible:
            self.show_tools()
        self.bar.panel = ""
        self.bar.redraw()
        self.update()

    def target_tool(self):
        return self.doc.items[min(self.selected)].tool if self.selected else self.tool

    def supports_fill(self):
        return self.target_tool() in (*SHAPES[2:], "Text")

    def current(self):
        return self.doc.items[min(self.selected)].style if self.selected else self.cfg.brush(self.tool)

    def start_edit(self):
        if self.selected:
            self.slider_base = self.doc.items

    def finish_edit(self):
        if self.slider_base is not None:
            final = self.doc.items
            self.doc.items = self.slider_base
            self.slider_base = None
            self.doc.commit(final)
            self.bar.redraw()

    def style(self, k, value, refresh=True):
        if self.selected:
            updated = tuple(
                replace(x, style=x.style | {k: value}) if i in self.selected else x
                for i, x in enumerate(self.doc.items)
            )
            if self.slider_base is not None:
                self.doc.items = updated
            else:
                self.doc.commit(updated)
        else:
            self.cfg.styles[self.tool] = self.current() | {k: value}
        if refresh:
            self.bar.redraw()
        elif not self.bar.folded:
            self.bar.undo_btn.setEnabled(bool(self.doc.past))
            self.bar.redo_btn.setEnabled(bool(self.doc.future))
        self.update()

    def commit(self, items):
        try:
            self.doc.commit(items)
        except ValueError as e:
            QMessageBox.warning(self.bar, "Annotation", str(e))
            self.selected.clear()
        self.bar.redraw()
        self.update()

    def reset(self):
        self.cancel()
        self.selected.clear()
        self.bar.panel = ""
        self.bar.redraw()
        self.update()

    def undo(self):
        self.doc.undo()
        self.reset()

    def redo(self):
        self.doc.redo()
        self.reset()

    def clear(self):
        self.commit(())
        self.reset()

    def visibility(self):
        self.hidden = not self.hidden
        self.reset()

    def delete(self):
        items = tuple(x for i, x in enumerate(self.doc.items) if i not in self.selected)
        self.selected.clear()
        self.bar.panel = ""
        self.commit(items)

    def duplicate(self):
        extras = tuple(
            replace(x, dx=x.dx + 20, dy=x.dy + 20) for i, x in enumerate(self.doc.items) if i in self.selected
        )
        start = len(self.doc.items)
        self.commit(self.doc.items + extras)
        self.selected = set(range(start, len(self.doc.items)))

    def bounds(self):
        r = QRectF()
        for i in self.selected:
            r = r.united((self.preview or self.doc.items)[i].bounds)
        return r.adjusted(-7, -7, 7, 7)

    def rotate(self, angle):
        center = self.bounds().center()
        self.commit([x.around(center, angle=angle) if i in self.selected else x for i, x in enumerate(self.doc.items)])

    def edit_text(self, pos=None):
        idx = min(self.selected) if self.selected else None
        old = self.doc.items[idx] if idx is not None else None
        at = old.bounds.topLeft() if old else pos
        d = QDialog(self.bar, Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        row = QHBoxLayout(d)
        entry = QLineEdit(old.text if old else "")
        entry.setPlaceholderText("Type a label")
        entry.setMaxLength(4096)
        entry.setMinimumWidth(210)
        row.addWidget(entry)
        ok = QPushButton("Done")
        ok.clicked.connect(d.accept)
        row.addWidget(ok)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(d.reject)
        row.addWidget(cancel)
        d.adjustSize()
        a = self.display.availableGeometry()
        q = self.mapToGlobal(at.toPoint())
        d.move(max(a.x(), min(a.right() - d.width(), q.x())), max(a.y(), min(a.bottom() - d.height(), q.y())))
        entry.selectAll()
        entry.setFocus()

        def focus():
            if d.isVisible():
                d.raise_()
                d.activateWindow()
                entry.setFocus()

        QTimer.singleShot(0, focus)
        accepted = d.exec()
        text = entry.text().strip()
        d.deleteLater()
        if accepted and text and self.owner.input.active and not self.owner.paused:
            if old:
                items = list(self.doc.items)
                items[idx] = replace(old, text=text)
                self.commit(items)
            else:
                self.commit((*self.doc.items, Item("Text", pairs([pos]), self.current(), text)))

    def begin(self, pos, multi=False):
        if self.tool == "Pointer" or self.owner.paused or not self.owner.input.active:
            return
        if self.bar.panel:
            self.bar.panel = ""
            self.bar.redraw()
        self.hidden = False
        if self.tool == "Text":
            self.edit_text(pos)
            return
        if self.tool == "Laser":
            self.move_tip(pos)
            return
        self.points = [pos]
        self.drag = "draw"
        if self.tool == "Select":
            r = self.bounds()
            if self.selected and (pos - r.bottomRight()).manhattanLength() < 22:
                self.drag = "scale"
            elif self.selected and (pos - (r.topLeft() + QPointF(r.width() / 2, -24))).manhattanLength() < 22:
                self.drag = "rotate"
            else:
                idx = self.doc.hit(pos)
                if multi and idx is not None:
                    self.selected.symmetric_difference_update({idx})
                elif idx not in self.selected:
                    self.selected = {idx} if idx is not None else set()
                self.drag = "move" if self.selected else None
                if self.selected:
                    self.bar.panel = "Selection"
                    self.bar.redraw()
            self.center = self.bounds().center()
        elif self.tool == "Pan":
            self.drag = "pan"
        self.update()

    def move_tip(self, pos):
        if self.tool == "Laser":
            self.laser = pos
            self.fade.start(self.cfg.laser)
            self.update()
        if not self.drag or not self.points:
            return
        if (pos - self.points[-1]).manhattanLength() < 1:
            return
        if self.drag == "draw" and self.tool in (*BRUSHES, "Object eraser", "Eraser"):
            if len(self.points) >= 19000:
                self.end()
                return
            self.points.append(pos)
        else:
            self.points = [self.points[0], pos]
        if self.drag != "draw":
            delta = pos - self.points[0]

            def change(i, x):
                if self.drag != "pan" and i not in self.selected:
                    return x
                if self.drag in ("move", "pan"):
                    return replace(x, dx=x.dx + delta.x(), dy=x.dy + delta.y())
                u, v = self.points[0] - self.center, pos - self.center
                if self.drag == "scale":
                    ratio = math.hypot(v.x(), v.y()) / max(1, math.hypot(u.x(), u.y()))
                    return x.around(self.center, max(0.05 / x.scale, min(20 / x.scale, ratio)))
                return x.around(self.center, angle=math.degrees(math.atan2(v.y(), v.x()) - math.atan2(u.y(), u.x())))

            self.preview = tuple(change(i, item) for i, item in enumerate(self.doc.items))
        self.update()

    def end(self):
        if not self.owner.input.active or self.owner.paused:
            self.cancel()
            return
        if self.drag == "draw":
            a, b = self.points[0], self.points[-1]
            if self.tool in ("Line", "Arrow") and (b - a).manhattanLength() < 6:
                self.cancel()
                return
            if self.tool in (*SHAPES[2:], "Area eraser") and min(abs(b.x() - a.x()), abs(b.y() - a.y())) < 4:
                self.cancel()
                return
            if self.tool in ERASERS:
                self.commit(self.doc.erased(self.tool, self.points, self.current()["width"]))
            else:
                self.commit((*self.doc.items, Item(self.tool, pairs(self.points), self.current())))
        elif self.preview:
            self.commit(self.preview)
        self.cancel()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.begin(e.position(), bool(e.modifiers() & Qt.ShiftModifier))
            self.mouse_drawing = bool(self.drag)

    def mouseMoveEvent(self, e):
        if self.mouse_drawing or self.tool == "Laser":
            self.move_tip(e.position())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.mouse_drawing and self.drag:
            self.move_tip(e.position())
            self.end()

    def aim(self, pos, pressed, edge, t, gap):
        if self.mouse_drawing:
            return
        self.cursor_pos = pos
        if self.drag:
            if pressed:
                self.move_tip(pos)
            else:
                self.end()
        else:
            point = self.mapToGlobal(pos.toPoint())
            target = self.bar.point_tools(t, [(point, gap)])
            if target is not None:
                self.cursor_pos = QPointF(self.mapFromGlobal(target))
            elif not self.bar.geometry().contains(point):
                if edge:
                    self.begin(pos)
                elif self.tool == "Laser":
                    self.move_tip(pos)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            if self.tool != "Pointer":
                p.fillRect(self.rect(), QColor(0, 0, 0, 1))
            if not self.hidden:
                if self.preview:
                    for item in self.preview:
                        item.draw(p)
                else:
                    if self.cache is None or self.cache_key is not self.doc.items:
                        self.cache = self.doc.render(self.size(), self.devicePixelRatioF())
                        self.cache_key = self.doc.items
                    p.drawImage(0, 0, self.cache)
                if self.drag == "draw":
                    if self.tool in ERASERS:
                        p.setPen(
                            QPen(
                                QColor(80, 80, 80, 130),
                                2 if self.tool == "Area eraser" else self.current()["width"],
                                Qt.DashLine if self.tool == "Area eraser" else Qt.SolidLine,
                                Qt.RoundCap,
                            )
                        )
                        p.drawPath(path_for(self.tool, self.points))
                    else:
                        Item(self.tool, pairs(self.points), self.current()).draw(p)
                if self.selected:
                    r = self.bounds()
                    p.setPen(QPen(QColor("#171717"), 3))
                    p.drawRect(r)
                    p.setPen(QPen(QColor(theme.ACCENT), 1.5))
                    p.drawRect(r)
                    top = r.topLeft() + QPointF(r.width() / 2, 0)
                    handle = top - QPointF(0, 24)
                    p.drawLine(top, handle)
                    p.setBrush(QColor(theme.ACCENT))
                    p.setPen(Qt.black)
                    p.drawEllipse(handle, 7, 7)
                    p.drawRect(QRectF(r.bottomRight() - QPointF(7, 7), r.bottomRight() + QPointF(7, 7)))
            if self.laser is not None:
                s = self.current()
                p.setPen(Qt.white)
                p.setBrush(QColor(s["color"]))
                p.setOpacity(s["opacity"] / 100)
                p.drawEllipse(self.laser, s["width"] / 2, s["width"] / 2)
                p.setOpacity(1)
            if self.cursor_pos is not None:
                p.setPen(QPen(Qt.black, 2))
                p.setBrush(QColor(theme.ACCENT))
                p.drawEllipse(self.cursor_pos, 7, 7)
        finally:
            p.end()

    def file(self, cmd):
        session = cmd in ("save", "open", "new")
        capture = cmd in ("shot", "copy")
        if (
            capture
            and QMessageBox.question(
                self.bar,
                "Include desktop contents?",
                "This will include everything visible on this monitor, including private information. Continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        if (
            cmd == "open"
            and self.doc.dirty
            and QMessageBox.question(
                self.bar,
                "Unsaved ink",
                "Replace these unsaved annotations?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        path = self.doc.file if cmd == "save" else None
        if cmd != "copy" and not path:
            ask = QFileDialog.getOpenFileName if cmd == "open" else QFileDialog.getSaveFileName
            name = ask(
                self.bar,
                "Annotation session" if session else "Export image",
                "",
                "Ink (*.json)" if session else "PNG (*.png)",
            )[0]
            if not name:
                return
            path = Path(name)
        if capture:
            self.owner.toast.hide()
            self.owner.capturing = True
            self.bar.hide()
            self.hide()
            QTimer.singleShot(180, lambda: self.capture(path))
            return
        try:
            if cmd == "open":
                self.doc.load(path, self.size())
                self.reset()
            elif session:
                self.doc.save(path, self.size())
            elif not self.doc.render(self.size(), self.devicePixelRatioF()).save(str(path), "PNG"):
                raise OSError
        except (OSError, TypeError, KeyError, ValueError, IndexError, OverflowError, RecursionError):
            QMessageBox.warning(
                self.bar, "Annotations", "Could not read or write this file. Check its format and folder permissions."
            )

    def capture(self, path):
        self.owner.capturing = False
        if self.owner.canvas is not self or not self.owner.input.active:
            return
        pix = self.display.grabWindow(0)
        self.show_tools()
        if pix.isNull():
            QMessageBox.warning(self.bar, "Capture", "Screen unavailable.")
            return
        p = QPainter(pix)
        p.drawImage(self.rect(), self.doc.render(self.size(), self.devicePixelRatioF()))
        p.end()
        if path is None:
            QApplication.clipboard().setPixmap(pix)
        elif not pix.save(str(path), "PNG"):
            QMessageBox.warning(self.bar, "Capture", "Could not write image.")
