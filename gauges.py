from __future__ import annotations
import math
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QFont
from PyQt6.QtWidgets import QWidget


class DialGauge(QWidget):
    """
    Minimal circular gauge with needle (Hyundai/Kia-ish style).
    - value: setValue(v)
    - range: vmin..vmax
    - display: optional scaling in caller (e.g., rpm/100)
    """
    def __init__(self, title: str, unit: str, vmin: float, vmax: float, parent=None):
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.vmin = float(vmin)
        self.vmax = float(vmax)
        self.value = self.vmin
        self._display = self.vmin  # smoothing display value

        self.setMinimumSize(280, 280)

    def setValue(self, v: float):
        self.value = max(self.vmin, min(self.vmax, float(v)))
        self.update()

    def paintEvent(self, _):
        # smoothing (lerp)
        self._display = self._display + 0.12 * (self.value - self._display)

        w, h = self.width(), self.height()
        side = min(w, h)
        cx, cy = w / 2, h / 2
        margin = side * 0.09
        radius = (side / 2) - margin

        # sweep: 240 degrees (start 210 -> end -30)
        start_deg = 210
        sweep_deg = 240

        def val_to_angle(v):
            t = (v - self.vmin) / (self.vmax - self.vmin + 1e-9)
            deg = start_deg - t * sweep_deg
            return math.radians(deg)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # background (transparent; parent handles)
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)

        # Outer ring
        p.setPen(QPen(Qt.GlobalColor.white, 1))
        p.drawEllipse(QRectF(cx - radius, cy - radius, 2 * radius, 2 * radius))

        # ticks
        major = 8
        minor = 4

        # tick color (subtle)
        tick_pen_major = QPen(Qt.GlobalColor.white, 2)
        tick_pen_minor = QPen(Qt.GlobalColor.white, 1)

        for i in range(major + 1):
            v = self.vmin + (self.vmax - self.vmin) * (i / major)
            ang = val_to_angle(v)

            # major tick
            p.setPen(tick_pen_major)
            x1 = cx + math.cos(ang) * (radius * 0.78)
            y1 = cy - math.sin(ang) * (radius * 0.78)
            x2 = cx + math.cos(ang) * (radius * 0.90)
            y2 = cy - math.sin(ang) * (radius * 0.90)
            p.drawLine(int(x1), int(y1), int(x2), int(y2))

            # label
            p.setFont(QFont("Segoe UI", 9))
            txt = f"{int(round(v))}"
            tx = cx + math.cos(ang) * (radius * 0.62)
            ty = cy - math.sin(ang) * (radius * 0.62)
            p.drawText(int(tx - 14), int(ty + 5), 28, 16, Qt.AlignmentFlag.AlignCenter, txt)

            # minor ticks between majors
            if i < major:
                for j in range(1, minor):
                    vv = v + (self.vmax - self.vmin) / major * (j / minor)
                    aang = val_to_angle(vv)
                    p.setPen(tick_pen_minor)
                    mx1 = cx + math.cos(aang) * (radius * 0.82)
                    my1 = cy - math.sin(aang) * (radius * 0.82)
                    mx2 = cx + math.cos(aang) * (radius * 0.90)
                    my2 = cy - math.sin(aang) * (radius * 0.90)
                    p.drawLine(int(mx1), int(my1), int(mx2), int(my2))

        # needle
        ang = val_to_angle(self._display)
        nx = cx + math.cos(ang) * (radius * 0.72)
        ny = cy - math.sin(ang) * (radius * 0.72)
        p.setPen(QPen(Qt.GlobalColor.red, 3))
        p.drawLine(int(cx), int(cy), int(nx), int(ny))

        # center cap
        p.setPen(QPen(Qt.GlobalColor.white, 1))
        p.setBrush(Qt.GlobalColor.black)
        p.drawEllipse(QRectF(cx - 8, cy - 8, 16, 16))

        # title
        p.setPen(Qt.GlobalColor.white)
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(int(cx - radius), int(cy + radius * 0.60), int(2 * radius), 20,
                   Qt.AlignmentFlag.AlignCenter, self.title)

        # value
        p.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        p.drawText(int(cx - radius), int(cy + radius * 0.15), int(2 * radius), 32,
                   Qt.AlignmentFlag.AlignCenter, f"{self._display:.0f}")

        # unit
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(int(cx - radius), int(cy + radius * 0.28), int(2 * radius), 18,
                   Qt.AlignmentFlag.AlignCenter, self.unit)

        p.end()
