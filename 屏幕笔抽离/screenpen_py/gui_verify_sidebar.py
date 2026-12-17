# -*- coding: utf-8 -*-
"""GUI 实跑验证：1920x1080 下复刻侧栏 + 绘制测试 + 工具面板截图。"""
import math
import sys
from PyQt5.QtWidgets import QApplication, QWidget
from PyQt5.QtCore import QTimer, QPoint, Qt
from PyQt5.QtGui import QColor

from main import ScreenPenApp
from core.strokes import PEN_BRUSH, PEN_FLUORESCENT, PEN_CHALK

OUT_DIR = "/workspace/屏幕笔抽离"


def demo_strokes(sp):
    """直接写笔迹模型，演示压感变宽与笔型效果。"""
    model = sp.canvas.canvas
    # 红色压感曲线（压力按正弦变化，验证变宽轮廓）
    s = model.begin_stroke(PEN_BRUSH, QColor("#E4002B"), 14, 320, 300, 0.9)
    for i in range(1, 90):
        x = 320 + i * 9
        y = 300 + int(70 * math.sin(i / 8.0))
        model.add_point(s, x, y, 0.15 + 0.8 * (0.5 + 0.5 * math.sin(i / 6.0)))
    # 蓝色荧光直线
    s = model.begin_stroke(PEN_FLUORESCENT, QColor("#1E90FF"), 18, 320, 500, 0.5)
    for i in range(1, 60):
        model.add_point(s, 320 + i * 12, 500, 0.5)
    # 绿色粉笔波浪
    s = model.begin_stroke(PEN_CHALK, QColor("#00B050"), 12, 320, 640, 0.6)
    for i in range(1, 70):
        model.add_point(s, 320 + i * 11, 640 + int(35 * math.sin(i / 5.0)), 0.6)
    sp.canvas.update()


def capture(path):
    pix = QApplication.primaryScreen().grabWindow(0)
    pix.save(path)
    print("截图:", path, pix.width(), "x", pix.height())


app = QApplication.instance() or QApplication(sys.argv)
# 模拟 WPS 放映白底宿主，便于与原版实跑截图逐像素对比
backdrop = QWidget()
backdrop.setWindowFlags(Qt.FramelessWindowHint)
backdrop.setGeometry(QApplication.desktop().screenGeometry())
backdrop.setStyleSheet("background:#ffffff;")
backdrop.show()

sp = ScreenPenApp()
# Xvfb 无合成器时 ARGB 透明窗口会被抓成黑底；验证时临时用白底模拟放映宿主
sp.canvas.setAttribute(Qt.WA_NoSystemBackground, False)
sp.canvas.setStyleSheet("background:#ffffff;")
sp.show()
demo_strokes(sp)


def step1():
    capture(OUT_DIR + "/Python复刻_原版侧栏_实跑.png")
    screen = QApplication.desktop().screenGeometry()
    sp.tools.place_near(QPoint(20, screen.height() // 2), screen)
    sp.tools.show()
    sp.tools.raise_()


def step2():
    capture(OUT_DIR + "/Python复刻_工具面板_实跑.png")
    print("笔迹统计:", sp.canvas.stats())
    app.quit()


QTimer.singleShot(500, step1)
QTimer.singleShot(1000, step2)
QTimer.singleShot(4000, app.quit)
sys.exit(app.exec_())
