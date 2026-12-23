from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def build_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 32, 48, 64, 128):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        pad = size * 0.08
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(pad, pad, size - pad * 2, size - pad * 2), size * 0.22, size * 0.22)
        p.fillPath(bg, QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E0DFDC"), max(1.0, size * 0.045)))
        p.drawPath(bg)

        rx, ry, rw, rh = size * 0.24, size * 0.08, size * 0.22, size * 0.34
        ribbon = QPainterPath()
        ribbon.moveTo(rx, ry)
        ribbon.lineTo(rx + rw, ry)
        ribbon.lineTo(rx + rw, ry + rh)
        ribbon.lineTo(rx + rw * 0.5, ry + rh * 0.72)
        ribbon.lineTo(rx, ry + rh)
        ribbon.closeSubpath()
        p.fillPath(ribbon, QColor("#007FE3"))

        pen = QPen(QColor("#37352F"), max(1.0, size * 0.06), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(size * 0.24, size * 0.56), QPointF(size * 0.76, size * 0.56))
        pen.setColor(QColor("#9B9A97"))
        p.setPen(pen)
        p.drawLine(QPointF(size * 0.24, size * 0.72), QPointF(size * 0.62, size * 0.72))
        p.end()
        icon.addPixmap(pixmap)
    return icon
