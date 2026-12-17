# -*- coding: utf-8 -*-
"""
sidebar.py —— WPS 放映屏幕笔「双侧竖栏」

样式来源（直接复用，非手写仿制）：
  - 按钮 QSS：从 HHDocPlayer.dll 原样提取（ui/original_style.py）
  - 颜色 #53627C / 字体 Microsoft YaHei：原版 DLL 字面量
  - 选中态图片：原版 AnnotationMore/checked_left.png / checked_right.png
  - 6 个图标：原版 AnnotationToolBar PNG
  - 尺寸/位置/项距：按 Wine 实跑截图测量（52×348、54px 项距）

原版实跑证据：wine_原版屏幕笔侧栏_实跑截图.png / 侧栏左/右侧_放大.png
"""
import os

from PyQt5.QtCore import Qt, QRectF, QPointF, QPoint, QSize, pyqtSignal
from PyQt5.QtGui import (
    QPainter, QPainterPath, QPixmap, QColor, QPen, QBrush, QIcon,
)
from PyQt5.QtWidgets import QWidget, QToolButton

from ui import original_style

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

BG = QColor(255, 255, 255)
BORDER = QColor(0, 0, 0)
DIVIDER = QColor(215, 215, 215)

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

        # 原版 QSS（从 HHDocPlayer.dll 提取），按钮真正套用这份样式
        self._qss = original_style.toolbutton_qss(self.side)
        self._buttons = {}
        self._build_buttons()

    # ---------- 用原版 QSS 构建六个按钮 ----------
    def _make_button(self, key, cy, height):
        btn = QToolButton(self)
        btn.setObjectName(f"sideBtn_{key}")
        btn.setGeometry(3, int(cy - height / 2 + LABEL_DY / 2),
                        BAR_W - 6, height)
        btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        box = ARROW_ICON_BOX if key in ("prev", "next") else ICON_BOX
        pm = self._pixmaps.get(key)
        if pm is not None and not pm.isNull():
            scaled = pm.scaled(box, box, Qt.KeepAspectRatio,
                               Qt.SmoothTransformation)
            btn.setIcon(QIcon(scaled))
            btn.setIconSize(QSize(scaled.width(), scaled.height()))
        btn.setText(LABELS[key])
        btn.setStyleSheet(self._qss)
        btn.setCheckable(key in ("annotate", "eraser"))
        btn.clicked.connect(lambda checked=False, k=key: self._on_button(k))
        self._buttons[key] = btn
        return btn

    def _build_buttons(self):
        for i, key in enumerate(ITEMS):
            self._make_button(key, ITEM_TOP_CY + i * ITEM_PITCH, 50)
        self._make_button("exit", EXIT_ICON_CY, 52)

    def _on_button(self, key):
        if key == "tools":
            self.toolsClicked.emit(self._buttons[key].mapToGlobal(QPoint(0, 0)))
            return
        signal = {
            "prev": self.prevClicked,
            "next": self.nextClicked,
            "annotate": self.annotateClicked,
            "eraser": self.eraserClicked,
            "exit": self.exitClicked,
        }.get(key)
        if signal is not None:
            signal.emit()

    def set_active(self, key):
        """同步高亮（使用原版 QSS 的 :checked 选中态图片）。"""
        for name, btn in self._buttons.items():
            if btn.isCheckable():
                btn.setChecked(name == key)
            else:
                btn.setChecked(False)
        self.update()

    # ---------- 底板 ----------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        plate = QPainterPath()
        plate.addRoundedRect(QRectF(1.5, 1.5, BAR_W - 3, BAR_H - 3), 15, 15)
        p.fillPath(plate, QBrush(BG))
        p.setPen(QPen(BORDER, 2.5))
        p.drawPath(plate)
        p.setPen(QPen(DIVIDER, 1))
        p.drawLine(QPointF(5, DIVIDER_Y), QPointF(BAR_W - 5, DIVIDER_Y))
        p.end()

    def place(self, screen_geom):
        """贴屏幕左/右边缘、垂直居中。"""
        x = screen_geom.x() if self.side == "left" else screen_geom.right() - BAR_W + 1
        y = screen_geom.y() + (screen_geom.height() - BAR_H) // 2 + 5
        self.move(x, y)
        return self.geometry()
