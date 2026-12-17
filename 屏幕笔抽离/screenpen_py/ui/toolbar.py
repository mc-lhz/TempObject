# -*- coding: utf-8 -*-
"""
toolbar.py —— 「工具」按钮唤起的笔型/设置弹出面板

原版侧栏只有六项（上一页/下一页/批注/橡皮/工具/退出），
批注所需的 11 种笔型、颜色、粗细、撤销、清屏、保存都收在「工具」面板里。
面板图标 100% 复用 HiteWPSHelper 的 AnnotationToolBar 资源。
"""
import os

from PyQt5.QtCore import Qt, QSize, QRectF, pyqtSignal
from PyQt5.QtGui import (
    QIcon, QPixmap, QColor, QFont, QPainter, QPainterPath, QPen, QBrush,
)
from PyQt5.QtWidgets import (
    QWidget, QFrame, QToolButton, QButtonGroup, QHBoxLayout,
    QColorDialog, QSlider, QLabel,
)

from core.strokes import (
    PEN_BRUSH, PEN_CHALK, PEN_FLUORESCENT, PEN_LASER, PEN_GEOMETRY, PEN_ERASER,
    PEN_PAI, PEN_SMOOTH, PEN_STAMP, PEN_TEXTURE, PEN_GESTURE,
)

RES = os.path.join(os.path.dirname(__file__), "..", "resources")
TOOLBAR_RES = os.path.join(RES, "toolbar")

# 笔型 → 原版图标（11 种，顺序对齐 useractioninfo.ini）
PEN_ICONS = {
    PEN_BRUSH:       "ID_ITEM_STROKE_BRUSH.png",
    PEN_CHALK:       "ID_ITEM_STROKE_CHALK.png",
    PEN_FLUORESCENT: "ID_ITEM_STROKE_FLUORESCENT.png",
    PEN_LASER:       "ID_ITEM_STROKE_LASER.png",
    PEN_GEOMETRY:    "ID_ITEM_GEOMETRY_FREEHAND.png",
    PEN_PAI:         "ID_ITEM_STROKE_PAI.png",
    PEN_SMOOTH:      "ID_ITEM_STROKE_SMOOTH.png",
    PEN_STAMP:       "ID_ITEM_STROKE_STAMP.png",
    PEN_TEXTURE:     "ID_ITEM_STROKE_TEXTURE.png",
    PEN_GESTURE:     "ID_ITEM_STROKE_GESTURE.png",
    PEN_ERASER:      "ID_ITEM_DELETE_PIXEL.png",
}

PEN_LABELS = {
    PEN_BRUSH: "画笔", PEN_CHALK: "粉笔", PEN_FLUORESCENT: "荧光笔",
    PEN_LASER: "激光笔", PEN_GEOMETRY: "几何", PEN_PAI: "派笔",
    PEN_SMOOTH: "平滑笔", PEN_STAMP: "印章笔", PEN_TEXTURE: "纹理笔",
    PEN_GESTURE: "手势笔", PEN_ERASER: "橡皮",
}

ICON_UNDO = "IDR_ITEM_DELETE.png"
ICON_CLEAR = "ID_ITEM_DELETE_ALL.png"
ICON_CLOSE = "ID_VISUALIZER_CLOSE.png"


class PenToolbar(QFrame):
    """悬浮「工具」面板：笔型 | 颜色 | 粗细 | 撤销清屏 | 关闭。"""

    penSelected = pyqtSignal(str)
    colorSelected = pyqtSignal(object)
    widthChanged = pyqtSignal(float)
    undoRequested = pyqtSignal()
    clearRequested = pyqtSignal()
    saveRequested = pyqtSignal()
    closeRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("toolPalette")
        self.setStyleSheet("""
            QFrame#toolPalette { background: transparent; border: 0; }
            QToolButton { background: transparent; border: 0; border-radius: 6px; }
            QToolButton:hover { background: rgba(255,255,255,190); }
            QToolButton:checked { background: #d7e3f4; border: 1px solid #7b93b8; }
            QLabel { color: #53627C; }
            QSlider::groove:horizontal { height: 4px; background: #cbd1da; border-radius: 2px; }
            QSlider::handle:horizontal { width: 12px; background: #53627C;
                                         border-radius: 6px; margin: -4px 0; }
        """)
        self._drag_pos = None
        self._build()

    def paintEvent(self, event):
        """自绘浅色圆角底板（避免半透明 stylesheet 在 xcb 下变黑）。"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1,
                                   self.height() - 1), 12, 12)
        p.fillPath(path, QBrush(QColor(238, 240, 244, 245)))
        p.setPen(QPen(QColor(200, 205, 213), 1))
        p.drawPath(path)
        p.end()

    def _icon(self, filename, size=34):
        path = os.path.join(TOOLBAR_RES, filename)
        if not os.path.exists(path):
            return QIcon()
        pm = QPixmap(path).scaled(size, size, Qt.KeepAspectRatio,
                                  Qt.SmoothTransformation)
        return QIcon(pm)

    def _tool_button(self, icon_file, tip, callback=None, checkable=False,
                     size=34, box=42):
        btn = QToolButton(self)
        btn.setIcon(self._icon(icon_file, size))
        btn.setIconSize(QSize(size, size))
        btn.setToolTip(tip)
        btn.setCheckable(checkable)
        btn.setFixedSize(box, box)
        if callback is not None:
            btn.clicked.connect(callback)
        return btn

    def _vsep(self):
        sep = QWidget(self)
        sep.setFixedSize(1, 30)
        sep.setStyleSheet("background:#c8cdd5;")
        return sep

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)

        # 11 种笔型（原版图标）
        self.pen_group = QButtonGroup(self)
        self.pen_group.setExclusive(True)
        for i, (pen_type, icon_file) in enumerate(PEN_ICONS.items()):
            btn = self._tool_button(icon_file, PEN_LABELS[pen_type],
                                    checkable=True)
            btn.clicked.connect(
                lambda checked, p=pen_type: self.penSelected.emit(p))
            self.pen_group.addButton(btn, i)
            lay.addWidget(btn)
            if pen_type == PEN_BRUSH:
                btn.setChecked(True)
        lay.addWidget(self._vsep())

        # 颜色
        self._color = QColor("#FF0000")
        color_btn = QToolButton(self)
        color_btn.setToolTip("选择颜色")
        pm = QPixmap(24, 24)
        pm.fill(self._color)
        color_btn.setIcon(QIcon(pm))
        color_btn.setIconSize(QSize(24, 24))
        color_btn.setFixedSize(36, 36)
        color_btn.clicked.connect(self._choose_color)
        self._color_btn = color_btn
        lay.addWidget(color_btn)

        # 粗细
        lay.addWidget(QLabel("粗细"))
        slider = QSlider(Qt.Horizontal, self)
        slider.setRange(2, 24)
        slider.setValue(8)
        slider.setFixedWidth(86)
        slider.setToolTip("笔迹粗细")
        slider.valueChanged.connect(lambda v: self.widthChanged.emit(float(v)))
        lay.addWidget(slider)
        lay.addWidget(self._vsep())

        # 撤销 / 清屏 / 保存
        lay.addWidget(self._tool_button(ICON_UNDO, "撤销",
                                        lambda: self.undoRequested.emit()))
        lay.addWidget(self._tool_button(ICON_CLEAR, "清屏",
                                        lambda: self.clearRequested.emit()))
        save_btn = QToolButton(self)
        save_btn.setText("存")
        save_btn.setToolTip("保存批注")
        save_btn.setFixedSize(36, 36)
        save_btn.clicked.connect(lambda: self.saveRequested.emit())
        lay.addWidget(save_btn)

        lay.addWidget(self._vsep())
        lay.addWidget(self._tool_button(ICON_CLOSE, "关闭工具",
                                        lambda: self.closeRequested.emit()))

    def select_pen(self, pen_type):
        """同步外部（侧栏「批注」「橡皮」）改动的笔型选中态。"""
        for btn in self.pen_group.buttons():
            idx = self.pen_group.id(btn)
            key = list(PEN_ICONS.keys())[idx]
            btn.setChecked(key == pen_type)

    def _choose_color(self):
        color = QColorDialog.getColor(self._color, self, "选择画笔颜色")
        if color.isValid():
            self._color = color
            pm = QPixmap(24, 24)
            pm.fill(color)
            self._color_btn.setIcon(QIcon(pm))
            self.colorSelected.emit(color)

    def place_near(self, global_pos, screen_geom):
        """按点击的侧栏位置，把面板放在侧栏内侧。"""
        self.adjustSize()
        w, h = self.width(), self.height()
        if global_pos.x() < screen_geom.center().x():
            x = screen_geom.x() + 56
        else:
            x = screen_geom.right() - w - 56
        y = max(screen_geom.y() + 10,
                min(global_pos.y() - h // 2,
                    screen_geom.bottom() - h - 10))
        self.move(x, y)
        return self.geometry()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.pos().y() < 12:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)
