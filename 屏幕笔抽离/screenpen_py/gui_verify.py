# -*- coding: utf-8 -*-
"""gui_verify.py —— GUI 真实渲染验证：启动屏幕笔、模拟绘制 10 种笔、截图。"""
import sys
import math
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer, QPoint, Qt
from PyQt5.QtGui import QColor, QMouseEvent
from main import ScreenPenApp
from core.strokes import (
    PEN_BRUSH, PEN_CHALK, PEN_FLUORESCENT, PEN_LASER, PEN_GEOMETRY,
    PEN_PAI, PEN_SMOOTH, PEN_STAMP, PEN_TEXTURE, PEN_GESTURE,
)

app = QApplication.instance() or QApplication(sys.argv)
sp = ScreenPenApp()
sp.show()

COLORS = {
    PEN_BRUSH: "#FF0000", PEN_CHALK: "#00B050", PEN_FLUORESCENT: "#FFFF00",
    PEN_LASER: "#FF00FF", PEN_GEOMETRY: "#00B050", PEN_PAI: "#1E90FF",
    PEN_SMOOTH: "#FF8C00", PEN_STAMP: "#FF0000", PEN_TEXTURE: "#8B4513",
    PEN_GESTURE: "#000000",
}

def _me(t, pos):
    return QMouseEvent(t, pos, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)

def draw_stroke(pen, x0, y0, width=8, wave=False):
    c = sp.canvas
    c.set_pen(pen); c.set_color(QColor(COLORS.get(pen, "#000000"))); c.set_width(width)
    c.mousePressEvent(_me(QMouseEvent.MouseButtonPress, QPoint(x0, y0)))
    for i in range(1, 25):
        dy = int(40 * math.sin(i / 4)) if wave else 0
        c.mouseMoveEvent(_me(QMouseEvent.MouseMove, QPoint(x0 + i * 12, y0 + dy)))
    c.mouseReleaseEvent(_me(QMouseEvent.MouseButtonRelease, QPoint(0, 0)))

def draw_demo():
    pens = [PEN_BRUSH, PEN_CHALK, PEN_FLUORESCENT, PEN_LASER, PEN_GEOMETRY,
            PEN_PAI, PEN_SMOOTH, PEN_STAMP, PEN_TEXTURE, PEN_GESTURE]
    for idx, pen in enumerate(pens):
        col = idx // 5
        row = idx % 5
        draw_stroke(pen, 120 + col * 800, 140 + row * 170, 8, wave=(pen == PEN_BRUSH))
    sp.canvas.update()
    QTimer.singleShot(300, capture)

def capture():
    screen = QApplication.primaryScreen()
    pix = screen.grabWindow(0)
    out = "gui_verify.png"
    pix.save(out)
    print(f"截图已保存: {out} ({pix.width()}x{pix.height()})")
    print("笔迹统计:", sp.canvas.stats())
    app.quit()

QTimer.singleShot(500, draw_demo)
QTimer.singleShot(6000, app.quit)
sys.exit(app.exec_())
