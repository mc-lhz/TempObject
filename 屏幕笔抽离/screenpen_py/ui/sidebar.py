# -*- coding: utf-8 -*-
"""
sidebar.py —— WPS 放映屏幕笔「双侧竖栏」（100% 按原版实跑样式复刻）

实跑证据（wine_原版屏幕笔侧栏_实跑截图.png / 侧栏左/右侧_放大.png）：
  - 左右各一条，贴屏幕左右边缘、垂直居中，尺寸约 52 x 348 px（1920x1080）
  - 白色圆角底板 + 约 3~4 px 黑色描边，内侧描边贴近屏幕边缘
  - 六个功能项从上到下：上一页、下一页、批注、橡皮、工具、分隔线、退出
  - 图标与文字统一深蓝灰 #53627C，图标在上、中文标签在下
  - 相邻项中心间距约 54 px；分隔线在 y≈281；退出项在 y≈304/324

图标全部直接复用 HiteWPSHelper 原版资源（Environment/images/AnnotationToolBar）：
  ID_TEACH_LASTPAGE.png / ID_TEACH_NEXTPAGE.png /
  ID_ITEM_STROKE_BRUSH.png / ID_ITEM_DELETE_PIXEL.png /
  ID_ITEM_TOOLBOX.png / ID_VISUALIZER_CLOSE.png
"""
import os

from PyQt5.QtCore import Qt, QRectF, QPointF, pyqtSignal
from PyQt5.QtGui import (
    QPainter, QPainterPath, QPixmap, QColor, QPen, QBrush, QFont,
)
from PyQt5.QtWidgets import QWidget

RES_DIR = os.path.join(os.path.dirname(__file__), "..", "resources", "toolbar")

# 原版实测尺寸（4 倍放大图 208x1392 / 224x1392 反推）
BAR_W = 52
BAR_H = 348
ITEM_PITCH = 54
ITEM_TOP_CY = 25            # 上一页图标中心 y
LABEL_DY = 20               # 文字中心相对图标中心的下移量
DIVIDER_Y = 281
EXIT_ICON_CY = 304
ICON_BOX = 26
ARROW_ICON_BOX = 28

FG = QColor(83, 98, 124)    # #53627C，原版放大图取样值
BG = QColor(255, 255, 255)
BORDER = QColor(0, 0, 0)
DIVIDER = QColor(215, 215, 215)
HOVER = QColor(242, 244, 248)
ACTIVE = QColor(230, 236, 246)

ICON_FILES = {
    "prev": "ID_TEACH_LASTPAGE.png",
    "next": "ID_TEACH_NEXTPAGE.png",
    "annotate": "ID_ITEM_STROKE_BRUSH.png",
    "eraser": "ID_ITEM_DELETE_PIXEL.png",
    "tools": "ID_ITEM_TOOLBOX.png",
    "exit": "ID_VISUALIZER_CLOSE.png",
}
LABELS = {
    "prev": "上一页",
    "next": "下一页",
    "annotate": "批注",
    "eraser": "橡皮",
    "tools": "工具",
    "exit": "退出",
}
ITEMS = ["prev", "next", "annotate", "eraser", "tools"]


class SideBar(QWidget):
    """屏幕左/右边缘的原版样式竖栏。side 取 'left' 或 'right'。"""

    prevClicked = pyqtSignal()
    nextClicked = pyqtSignal()
    annotateClicked = pyqtSignal()
    eraserClicked = pyqtSignal()
    toolsClicked = pyqtSignal(object)   # 参数为按钮全局坐标，供工具面板定位
    exitClicked = pyqtSignal()

    def __init__(self, side="left", parent=None):
        super().__init__(parent)
        self.side = "right" if side == "right" else "left"
        self.setFixedSize(BAR_W, BAR_H)
        self.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setCursor(Qt.ArrowCursor)

        self._pixmaps = {}
        for key, name in ICON_FILES.items():
            path = os.path.join(RES_DIR, name)
            self._pixmaps[key] = QPixmap(path) if os.path.exists(path) else QPixmap()

        self._hover = None
        self._pressed = None
        self._active = None       # 初始不高亮，与原版实跑截图一致
        self._font = QFont("Microsoft YaHei", 10)
        self._font.setPixelSize(11)
        self._font.setWeight(QFont.DemiBold)
        self._font.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)

    # ---------- 绘制 ----------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        # 底板：白色圆角 + 黑色粗描边（原版贴边只露出内侧描边）
        plate = QPainterPath()
        plate.addRoundedRect(QRectF(1.5, 1.5, BAR_W - 3, BAR_H - 3), 15, 15)
        p.fillPath(plate, QBrush(BG))
        p.setPen(QPen(BORDER, 2.5))
        p.drawPath(plate)

        # 悬停 / 按下 / 当前工具底色
        for i, key in enumerate(ITEMS):
            cy = ITEM_TOP_CY + i * ITEM_PITCH
            self._paint_item_background(p, key, cy - 15, 30)
        self._paint_item_background(p, "exit", EXIT_ICON_CY - 16, 56)
        self._paint_item_background(p, "exit", EXIT_ICON_CY + LABEL_DY - 10, 20)

        # 图标 + 文字
        for i, key in enumerate(ITEMS):
            cy = ITEM_TOP_CY + i * ITEM_PITCH
            self._paint_item(p, key, cy)
        self._paint_item(p, "exit", EXIT_ICON_CY)

        # 分隔线
        p.setPen(QPen(DIVIDER, 1))
        p.drawLine(QPointF(5, DIVIDER_Y), QPointF(BAR_W - 5, DIVIDER_Y))
        p.end()

    def _paint_item_background(self, p, key, cy, h):
        fill = None
        if self._pressed == key:
            fill = ACTIVE
        elif self._hover == key:
            fill = HOVER
        elif self._active == key:
            fill = ACTIVE
        if fill is None:
            return
        rect = QRectF(5, cy - h / 2.0, BAR_W - 10, h)
        path = QPainterPath()
        path.addRoundedRect(rect, 6, 6)
        p.fillPath(path, QBrush(fill))

    def _paint_item(self, p, key, icon_cy):
        pm = self._pixmaps.get(key)
        if pm is not None and not pm.isNull():
            box = ARROW_ICON_BOX if key in ("prev", "next") else ICON_BOX
            scaled = pm.scaled(box, box, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            x = (BAR_W - scaled.width()) / 2.0
            y = icon_cy - scaled.height() / 2.0
            p.drawPixmap(QPointF(x, y), scaled)
        p.setFont(self._font)
        p.setPen(QPen(FG))
        text = LABELS[key]
        # 以文字实际宽度居中，文字中心 = 图标中心 + LABEL_DY
        fm = p.fontMetrics()
        tw = fm.width(text)
        p.drawText(QPointF((BAR_W - tw) / 2.0,
                           icon_cy + LABEL_DY + fm.ascent() / 2.0 - fm.descent() / 2.0),
                   text)

    # ---------- 命中与交互 ----------
    def _hit(self, y):
        for i, key in enumerate(ITEMS):
            top = i * ITEM_PITCH
            if top <= y < top + ITEM_PITCH:
                return key
        if y >= DIVIDER_Y - 12:
            return "exit"
        return None

    def mouseMoveEvent(self, event):
        key = self._hit(event.pos().y())
        if key != self._hover:
            self._hover = key
            self.update()

    def leaveEvent(self, event):
        self._hover = None
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = self._hit(event.pos().y())
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        key = self._hit(event.pos().y())
        if key is not None and key == self._pressed:
            self._emit_click(key, event.globalPos())
        self._pressed = None
        self.update()

    def _emit_click(self, key, global_pos):
        signal = {
            "prev": self.prevClicked,
            "next": self.nextClicked,
            "annotate": self.annotateClicked,
            "eraser": self.eraserClicked,
            "exit": self.exitClicked,
        }.get(key)
        if signal is not None:
            signal.emit()
        if key == "tools":
            self.toolsClicked.emit(global_pos)

    def set_active(self, key):
        """设置视觉高亮项；None 表示不高亮（与原版初始状态一致）。"""
        self._active = key if key in ICON_FILES else None
        self.update()

    def place(self, screen_geom):
        """贴屏幕左/右边缘、垂直居中。"""
        x = screen_geom.x() if self.side == "left" else screen_geom.right() - BAR_W + 1
        y = screen_geom.y() + (screen_geom.height() - BAR_H) // 2 + 5
        self.move(x, y)
        return self.geometry()
