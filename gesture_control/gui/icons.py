"""Crisp geometric vector line icons drawn via QPainter (no emoji icons)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from gesture_control.gui import theme


def _draw_icon_shape(p: QPainter, name: str, color: QColor) -> None:
    pen = QPen(color, 1.75, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if name == "strings":
        for x in (3, 9, 15):
            p.drawLine(QPointF(x, 19), QPointF(x + 6, 5))
            p.drawEllipse(QPointF(x, 19), 1, 1)
            p.drawEllipse(QPointF(x + 6, 5), 1, 1)
        return
    if name == "eye":
        for y in (2, 22):
            p.drawPolyline(
                [
                    QPointF(x, v)
                    for x, v in [
                        (2, 12),
                        (6, (y + 12) / 2),
                        (12, (y + 12) / 2 + (y - 12) / 6),
                        (18, (y + 12) / 2),
                        (22, 12),
                    ]
                ]
            )
        p.drawEllipse(QPointF(12, 12), 3, 3)
    elif name == "dual":
        for x in (2, 13):
            p.drawRoundedRect(QRectF(x, 10, 9, 11), 3, 3)
            for i in range(3):
                p.drawLine(x + 1 + 3 * i, 5 - (i == 1) * 2, x + 1 + 3 * i, 12)
    elif name == "air":
        p.drawPolyline([QPointF(x, y) for x, y in [(3, 18), (8, 5), (14, 18), (21, 4)]])
        p.drawLine(21, 4, 15, 6)
        p.drawLine(21, 4, 22, 10)
    elif name == "wheel":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawEllipse(QPointF(12, 12), 3, 3)
        for _ in range(6):
            p.drawLine(12, 3, 12, 9)
            p.translate(12, 12)
            p.rotate(60)
            p.translate(-12, -12)
    elif name == "studio":
        for x, y in [(5, 6), (19, 6), (19, 18)]:
            p.drawEllipse(QPointF(x, y), 2.5, 2.5)
        p.drawLine(8, 6, 16, 6)
        p.drawLine(19, 9, 19, 15)
        p.drawLine(5, 18, 16, 18)
    elif name == "workspace":
        p.drawRect(QRectF(3, 4, 18, 15))
        p.drawLine(QPointF(3, 9), QPointF(21, 9))
        p.drawLine(QPointF(15, 9), QPointF(15, 19))
        p.drawLine(QPointF(6, 22), QPointF(18, 22))
    elif name == "gestures":
        # Geometric hand silhouette
        p.drawLine(QPointF(8, 12), QPointF(8, 5))
        p.drawLine(QPointF(11.5, 12), QPointF(11.5, 3.5))
        p.drawLine(QPointF(15, 12), QPointF(15, 5))
        p.drawLine(QPointF(18.5, 13.5), QPointF(18.5, 7.5))
        p.drawLine(QPointF(8, 14), QPointF(5, 11))
        p.drawRoundedRect(QRectF(7.5, 12, 11.5, 8.5), 3.0, 3.0)
    elif name == "apps":
        p.drawRoundedRect(QRectF(3, 4, 18, 16), 2.5, 2.5)
        p.drawLine(QPointF(3, 9), QPointF(21, 9))
        p.drawPoint(QPointF(6, 6.5))
        p.drawPoint(QPointF(9, 6.5))
    elif name == "practice":
        p.drawEllipse(QRectF(4, 4, 16, 16))
        p.drawEllipse(QRectF(8.5, 8.5, 7, 7))
        p.setBrush(color)
        p.drawEllipse(QRectF(11, 11, 2, 2))
    elif name == "calibration":
        p.drawLine(QPointF(12, 3), QPointF(12, 7))
        p.drawLine(QPointF(12, 17), QPointF(12, 21))
        p.drawLine(QPointF(3, 12), QPointF(7, 12))
        p.drawLine(QPointF(17, 12), QPointF(21, 12))
        p.drawEllipse(QRectF(6, 6, 12, 12))
    elif name == "permissions":
        p.drawPolygon(
            [QPointF(12, 3), QPointF(19, 6), QPointF(19, 12.5), QPointF(12, 20.5), QPointF(5, 12.5), QPointF(5, 6)]
        )
        p.drawPolyline([QPointF(9, 12), QPointF(11.2, 14.2), QPointF(15.5, 9.5)])
    elif name == "settings":
        p.drawLine(QPointF(4, 7), QPointF(20, 7))
        p.drawLine(QPointF(4, 12), QPointF(20, 12))
        p.drawLine(QPointF(4, 17), QPointF(20, 17))
        p.setBrush(QColor(theme.CARD))
        p.drawEllipse(QRectF(7, 5, 4, 4))
        p.drawEllipse(QRectF(13, 10, 4, 4))
        p.drawEllipse(QRectF(8, 15, 4, 4))
    elif name == "guide":
        p.drawRoundedRect(QRectF(4, 3.5, 16, 17), 2, 2)
        p.drawLine(QPointF(8.5, 3.5), QPointF(8.5, 20.5))
        p.drawLine(QPointF(11.5, 8.5), QPointF(16.5, 8.5))
        p.drawLine(QPointF(11.5, 12.5), QPointF(16.5, 12.5))
    elif name == "info":
        p.drawEllipse(QRectF(3.5, 3.5, 17, 17))
        p.drawLine(QPointF(12, 11), QPointF(12, 16.5))
        p.setBrush(color)
        p.drawEllipse(QRectF(11.2, 7.2, 1.6, 1.6))
    elif name == "sun":
        p.drawEllipse(QRectF(8, 8, 8, 8))
        for dx, dy in ((0, -7), (0, 7), (-7, 0), (7, 0), (-5, -5), (5, -5), (-5, 5), (5, 5)):
            p.drawLine(QPointF(12 + dx * 0.72, 12 + dy * 0.72), QPointF(12 + dx, 12 + dy))
    elif name == "moon":
        p.drawArc(QRectF(5, 4, 15, 15), 45 * 16, 230 * 16)
        p.drawArc(QRectF(9.5, 4.5, 11, 11), 90 * 16, 180 * 16)
    elif name == "camera":
        p.drawRoundedRect(QRectF(3, 6.5, 13, 11), 2, 2)
        p.drawPolygon([QPointF(16, 10), QPointF(21, 7.5), QPointF(21, 16.5), QPointF(16, 14)])
    elif name == "camera_off":
        p.drawRoundedRect(QRectF(3, 6.5, 13, 11), 2, 2)
        p.drawPolygon([QPointF(16, 10), QPointF(21, 7.5), QPointF(21, 16.5), QPointF(16, 14)])
        p.drawLine(QPointF(3.5, 20), QPointF(20.5, 4))
    elif name == "play":
        p.setBrush(color)
        p.drawPolygon([QPointF(7, 5), QPointF(19, 12), QPointF(7, 19)])
    elif name == "stop":
        p.setBrush(color)
        p.drawRoundedRect(QRectF(6, 6, 12, 12), 1.5, 1.5)
    elif name == "pause":
        p.setBrush(color)
        p.drawRoundedRect(QRectF(6.5, 5.5, 3.5, 13), 1, 1)
        p.drawRoundedRect(QRectF(14, 5.5, 3.5, 13), 1, 1)
    elif name == "chevron_left":
        p.drawPolyline([QPointF(15, 5.5), QPointF(8.5, 12), QPointF(15, 18.5)])
    elif name == "chevron_right":
        p.drawPolyline([QPointF(9, 5.5), QPointF(15.5, 12), QPointF(9, 18.5)])
    elif name == "search":
        p.drawEllipse(QRectF(4.5, 4.5, 11.5, 11.5))
        p.drawLine(QPointF(14.5, 14.5), QPointF(20, 20))
    elif name == "expand":
        p.drawPolyline([QPointF(4, 9), QPointF(4, 4), QPointF(9, 4)])
        p.drawPolyline([QPointF(15, 4), QPointF(20, 4), QPointF(20, 9)])
        p.drawPolyline([QPointF(20, 15), QPointF(20, 20), QPointF(15, 20)])
        p.drawPolyline([QPointF(9, 20), QPointF(4, 20), QPointF(4, 15)])
    elif name == "check":
        p.drawPolyline([QPointF(5, 12.5), QPointF(9.5, 17), QPointF(19, 7)])
    elif name == "warning":
        p.drawPolygon([QPointF(12, 3.5), QPointF(21, 19.5), QPointF(3, 19.5)])
        p.drawLine(QPointF(12, 9.5), QPointF(12, 14))
        p.drawPoint(QPointF(12, 17))
    elif name == "plus":
        p.drawLine(QPointF(12, 5), QPointF(12, 19))
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif name == "undo":
        p.drawPolyline([QPointF(8, 5.5), QPointF(4, 9.5), QPointF(8, 13.5)])
        p.drawArc(QRectF(4.5, 9.5, 15, 9), 90 * 16, -180 * 16)
    elif name == "trash":
        p.drawLine(QPointF(4.5, 6.5), QPointF(19.5, 6.5))
        p.drawLine(QPointF(9.5, 4), QPointF(14.5, 4))
        p.drawRoundedRect(QRectF(6.5, 6.5, 11, 13.5), 1.5, 1.5)
        p.drawLine(QPointF(10, 10), QPointF(10, 16.5))
        p.drawLine(QPointF(14, 10), QPointF(14, 16.5))


def icon_pixmap(name: str, size: int = 18, color: str | None = None) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    scale = size / 24.0
    p.scale(scale, scale)
    _draw_icon_shape(p, name, QColor(color or theme.TEXT_SECONDARY))
    p.end()
    return pm


def line_icon(name: str, size: int = 18, color: str | None = None) -> QIcon:
    return QIcon(icon_pixmap(name, size=size, color=color))
