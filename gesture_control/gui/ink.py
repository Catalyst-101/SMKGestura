"""Editable logical-pixel vector objects. History shares all unchanged items."""

import json
import math
from dataclasses import asdict, dataclass, replace
from functools import cached_property

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPainterPathStroker, QPolygonF, QTransform

from ..annotation import BRUSHES, SHAPES, options


def path_for(tool, points, text="", width=24, bold=False):
    p = QPainterPath()
    a, b = points[0], points[-1]
    r = QRectF(a, b).normalized()
    if tool == "Area eraser" and len(points) == 4:
        p.addPolygon(QPolygonF(points))
        p.closeSubpath()
    elif tool == "Text":
        f = QFont("Segoe UI")
        f.setPixelSize(int(width))
        f.setBold(bold)
        p.addText(a, f, text)
    elif tool in ("Rectangle", "Area eraser"):
        p.addRect(r)
    elif tool == "Rounded rectangle":
        p.addRoundedRect(r, 14, 14)
    elif tool == "Ellipse":
        p.addEllipse(r)
    elif tool == "Circle":
        radius = min(r.width(), r.height()) / 2
        p.addEllipse(r.center(), radius, radius)
    elif tool in ("Triangle", "Hexagon"):
        n = 3 if tool == "Triangle" else 6
        poly = (
            [QPointF(r.center().x(), r.top()), r.bottomRight(), r.bottomLeft()]
            if n == 3
            else [
                r.center()
                + QPointF(math.cos(i * math.pi / 3) * r.width() / 2, math.sin(i * math.pi / 3) * r.height() / 2)
                for i in range(n)
            ]
        )
        p.addPolygon(QPolygonF(poly))
        p.closeSubpath()
    else:
        p.moveTo(a)
        if tool in ("Line", "Arrow"):
            p.lineTo(b)
            if tool == "Arrow":
                v = b - a
                u = v * min(0.48, max(16, width * 3) / max(1, math.hypot(v.x(), v.y())))
                for sign in (-1, 1):
                    p.moveTo(b)
                    p.lineTo(b - u + QPointF(-u.y(), u.x()) * 0.45 * sign)
        else:
            for i in range(1, len(points) - 1):
                p.quadTo(points[i], (points[i] + points[i + 1]) / 2)
            p.lineTo(b if b != a else b + QPointF(0.05, 0.05))
    return p


def outline(path, width, square=False):
    stroker = QPainterPathStroker()
    stroker.setWidth(width)
    stroker.setCapStyle(Qt.SquareCap if square else Qt.RoundCap)
    stroker.setJoinStyle(Qt.RoundJoin)
    return stroker.createStroke(path)


def color(value, opacity):
    c = QColor(value)
    c.setAlphaF(opacity / 100)
    return c


def pairs(points):
    return tuple((p.x(), p.y()) for p in points)


@dataclass(frozen=True)
class Item:
    tool: str
    points: tuple
    style: dict
    text: str = ""
    dx: float = 0
    dy: float = 0
    scale: float = 1
    angle: float = 0
    cuts: tuple = ()

    @cached_property
    def transform(self):
        tx = QTransform()
        tx.translate(self.dx, self.dy)
        tx.rotate(self.angle)
        tx.scale(self.scale, self.scale)
        return tx

    @cached_property
    def path(self):
        return path_for(
            self.tool, [QPointF(*p) for p in self.points], self.text, self.style["width"], self.style["bold"]
        )

    @cached_property
    def regions(self):
        fill = QPainterPath()
        s = self.style
        if self.tool == "Text":
            stroke = self.path
            if s["fill"]:
                fill.addRoundedRect(self.path.boundingRect().adjusted(-6, -4, 6, 4), 4, 4)
        else:
            width = s["width"] * (0.65 if self.tool == "Pencil" else 1)
            stroke = outline(self.path, width, self.tool in ("Marker", "Highlighter"))
            if self.tool in SHAPES[2:] and s["fill"]:
                fill = self.path
        for tool, pts, width in self.cuts:
            mask = path_for(tool, [QPointF(*p) for p in pts])
            if tool != "Area eraser":
                mask = outline(mask, width)
            stroke = stroke.subtracted(mask)
            if not fill.isEmpty():
                fill = fill.subtracted(mask)
        return self.transform.map(stroke), self.transform.map(fill)

    @cached_property
    def bounds(self):
        a, b = self.regions
        return a.boundingRect().united(b.boundingRect())

    def touches(self, area):
        return self.bounds.intersects(area.boundingRect()) and any(r.intersects(area) for r in self.regions)

    def draw(self, p):
        stroke, fill = self.regions
        s = self.style
        if s["fill"]:
            p.fillPath(fill, color(s["fill"], s["fill_alpha"]))
        p.fillPath(stroke, color(s["color"], s["opacity"]))

    def erase(self, tool, pts, width):
        inv = self.transform.inverted()[0]
        # An axis-aligned screen rectangle becomes a polygon in local coordinates.
        if tool == "Area eraser":
            r = QRectF(pts[0], pts[-1]).normalized()
            pts = [r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()]
        local = pairs([inv.map(q) for q in pts])
        return replace(self, cuts=self.cuts + ((tool, local, width / self.scale),))

    def around(self, center, factor=1, angle=0):
        tx = QTransform()
        tx.rotate(angle)
        tx.scale(factor, factor)
        loc = center + tx.map(QPointF(self.dx, self.dy) - center)
        return replace(self, dx=loc.x(), dy=loc.y(), scale=self.scale * factor, angle=(self.angle + angle) % 360)


class Drawing:
    def __init__(self):
        self.items = ()
        self.past = []
        self.future = []
        self.saved = ()
        self.file = None

    @property
    def dirty(self):
        return self.items != self.saved

    def commit(self, items):
        items = tuple(items)
        if items == self.items:
            return
        if len(items) > 2500 or sum(len(i.points) + sum(len(c[1]) for c in i.cuts) for i in items) > 250000:
            raise ValueError("Session full. Save and clear before continuing.")
        self.past = (self.past + [self.items])[-50:]
        self.items = items
        self.future.clear()

    def undo(self):
        if self.past:
            self.future.append(self.items)
            self.items = self.past.pop()

    def redo(self):
        if self.future:
            self.past.append(self.items)
            self.items = self.future.pop()

    def erased(self, tool, pts, width):
        path = path_for(tool, pts)
        area = path if tool == "Area eraser" else outline(path, width)
        result = []
        for item in self.items:
            if not item.touches(area):
                result.append(item)
            elif tool != "Object eraser":
                cut = item.erase(tool, pts, width)
                if not cut.bounds.isEmpty():
                    result.append(cut)
        return result

    def hit(self, pos):
        area = QPainterPath()
        area.addEllipse(pos, 7, 7)
        return next((i for i in reversed(range(len(self.items))) if self.items[i].touches(area)), None)

    def render(self, size, dpr=1):
        image = QImage(size * dpr, QImage.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(dpr)
        image.fill(Qt.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            for item in self.items:
                item.draw(p)
        finally:
            p.end()
        return image

    def save(self, path, size):
        raw = json.dumps(
            dict(version=2, width=size.width(), height=size.height(), items=[asdict(x) for x in self.items]),
            allow_nan=False,
        )
        if len(raw) > 32000000:
            raise ValueError("File too large")
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(raw, encoding="utf8")
        tmp.replace(path)
        self.file = path
        self.saved = self.items

    def load(self, path, size):
        if path.stat().st_size > 32000000:
            raise ValueError
        data = json.loads(path.read_text(encoding="utf8"))
        draft = Drawing()
        if data["version"] == 1:
            if len(data["lines"]) > 2500:
                raise ValueError
            for tool, coords, c, w, alpha, text in data["lines"]:
                if (
                    not coords
                    or len(coords) > 20000
                    or not 1 <= w <= 60
                    or not 0 <= alpha <= 1
                    or not QColor(c).isValid()
                    or not isinstance(text, str)
                ):
                    raise ValueError
                pts = [QPointF(x * size.width(), y * size.height()) for x, y in coords if -5 <= x <= 5 and -5 <= y <= 5]
                if not pts:
                    raise ValueError
                if tool == "Eraser":
                    draft.commit(draft.erased(tool, pts, w * 4))
                elif tool in (*BRUSHES, *SHAPES, "Text"):
                    style = options({}).brush(tool) | dict(
                        color=c,
                        width=28 if tool == "Text" else min(100, w * 4 if tool == "Highlighter" else w),
                        opacity=max(1, round(alpha * (36 if tool == "Highlighter" else 100))),
                    )
                    draft.commit((*draft.items, Item(tool, pairs(pts), style, text)))
                else:
                    raise ValueError
        elif data["version"] == 2:

            def number(x, limit=1e6):
                if type(x) not in (float, int) or not math.isfinite(x) or abs(x) > limit:
                    raise ValueError
                return x

            def points(seq):
                if not 1 <= len(seq) <= 20000:
                    raise ValueError
                return tuple((number(x), number(y)) for x, y in seq)

            ratio = min(size.width() / max(1, number(data["width"])), size.height() / max(1, number(data["height"])))
            items = []
            for raw in data["items"]:
                tool = raw["tool"]
                if (
                    tool not in (*BRUSHES, *SHAPES, "Text")
                    or not isinstance(raw["text"], str)
                    or len(raw["text"]) > 4096
                ):
                    raise ValueError
                style = options({"styles": {tool: raw["style"]}}).brush(tool)
                if style != raw["style"]:
                    raise ValueError
                cuts = []
                for kind, seq, w in raw["cuts"]:
                    if kind not in ("Area eraser", "Eraser") or not 0 < number(w) <= 5000:
                        raise ValueError
                    cuts.append((kind, points(seq), w))
                if not 0.01 <= number(raw["scale"]) * ratio <= 100:
                    raise ValueError
                items.append(
                    Item(
                        tool,
                        points(raw["points"]),
                        style,
                        raw["text"],
                        number(raw["dx"]) * ratio,
                        number(raw["dy"]) * ratio,
                        raw["scale"] * ratio,
                        number(raw["angle"]),
                        tuple(cuts),
                    )
                )
            draft.commit(items)
        else:
            raise ValueError
        self.__init__()
        self.items = self.saved = draft.items
        self.file = path
