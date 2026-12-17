# -*- coding: utf-8 -*-
"""
canvas_window.py —— 全屏透明覆盖层画布（屏幕笔主窗口）

设计对应原版证据：
  - 覆盖层透明置顶：对应 Foundation.dll::HHCoverLayer + Qt::WA_TranslucentBackground
  - 多屏：通过 QApplication.desktop() 覆盖所有屏幕
  - 鼠标/压感输入：鼠标事件 + Win8 Pointer 压感（core/pressure.py）
"""
import sys
import os
from PyQt5.QtCore import Qt, QPoint, QTimer, pyqtSignal, QRect
from PyQt5.QtGui import QPainter, QColor, QCursor, QImage, QPixmap
from PyQt5.QtWidgets import QWidget, QApplication

from core.strokes import (
    InkCanvas, StrokeRenderer, PEN_BRUSH, PEN_CHALK, PEN_FLUORESCENT,
    PEN_LASER, PEN_GEOMETRY, PEN_ERASER,
)
from core.pressure import sample_from_message
from core.pressure_win7 import (
    sample_from_wm_input, pressure_raw_to_normalized, WM_INPUT,
)


class CanvasWindow(QWidget):
    """全屏透明置顶画布，承载屏幕笔绘制。"""

    strokeChanged = pyqtSignal()
    # 放映翻页：点击屏幕左右边缘热区时发出（对应原版 ID_TEACH_*PAGE）
    prevPageRequested = pyqtSignal()
    nextPageRequested = pyqtSignal()

    # 左右翻页热区宽度（屏幕边缘多少 px 内响应点击）
    NAV_ZONE_W = 90
    NAV_ICON_H = 60

    def __init__(self):
        super().__init__()
        self.canvas = InkCanvas()
        self.current_stroke = None
        self.current_is_eraser = False
        self.drawing = False

        # 当前笔属性
        self.pen_type = PEN_BRUSH
        self.color = QColor("#FF0000")
        self.base_width = 6.0

        # 压感后端：Win8 Pointer 可用标志（失败自动降级 Win7 RawInput）
        self._last_pressure = 0.5
        self._last_eraser = False

        self._laser_timer = None

        # 翻页已交给左右原版侧栏（ui/sidebar.py），画布只负责批注
        self._init_window()
        self._init_laser_timer()

    def _init_window(self):
        # 覆盖整个虚拟桌面（多屏）
        desktop = QApplication.desktop()
        geom = desktop.geometry()
        self.setGeometry(geom)

        # 透明置顶无边框 —— 对应原版屏幕笔覆盖层
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setCursor(Qt.CrossCursor)

    def _init_laser_timer(self):
        # 激光笔轨迹 1.5 秒后自动清除（对应原版"暂时显示"）
        self._laser_timer = QTimer(self)
        self._laser_timer.setInterval(1500)
        self._laser_timer.timeout.connect(self._clear_laser)

    # ---------- 压感统一采样（Win8 Pointer → Win7 RawInput → 鼠标 降级）----------
    def _sample_pressure(self, event=None):
        """
        按优先级获取压感：
          1) Win8+ GetPointerPenInfo（鼠标事件携带的 Pointer 信息）
          2) Win7 RawInput（nativeEvent 收到的 WM_INPUT，缓存到 _last_pressure）
          3) 鼠标默认 0.5
        """
        # 1) Win8 Pointer
        if event is not None:
            try:
                s = sample_from_message(event)
                if s.valid:
                    return s.pressure, s.is_eraser
            except Exception:
                pass
        # 2) Win7 RawInput 缓存值
        return self._last_pressure, self._last_eraser

    def nativeEvent(self, eventType, message):
        """
        处理 Win7 原生 WM_INPUT（RawInput 压感笔），照抄 PressurePenWin7.dll。
        把采到的压感/橡皮状态缓存，供 mouseMoveEvent 使用。
        """
        if sys.platform == "win32" and eventType == "windows_generic_MSG":
            try:
                import ctypes
                from ctypes import wintypes
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == WM_INPUT:
                    s = sample_from_wm_input(
                        msg.lParam, self.width(), self.height())
                    if s.valid:
                        self._last_pressure = s.pressure
                        self._last_eraser = s.is_eraser
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    # ---------- 笔属性 ----------
    def set_pen(self, pen_type):
        self.pen_type = pen_type
        # 激光笔启动定时清除
        if pen_type == PEN_LASER:
            self._laser_timer.start()
        else:
            self._laser_timer.stop()

    def set_color(self, color):
        self.color = QColor(color)

    def set_width(self, w):
        self.base_width = float(w)

    # ---------- 绘制 ----------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        for stroke in self.canvas.strokes:
            StrokeRenderer.render(painter, stroke)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.pos()

        # 统一压感采样（Win8 Pointer / Win7 RawInput / 鼠标）
        pressure, pen_eraser = self._sample_pressure(event)
        is_eraser = (self.pen_type == PEN_ERASER) or pen_eraser

        pen_type = PEN_ERASER if is_eraser else self.pen_type
        self.current_is_eraser = (pen_type == PEN_ERASER)
        self.current_stroke = self.canvas.begin_stroke(
            pen_type, self.color, self.base_width,
            pos.x(), pos.y(), pressure
        )
        self.drawing = True
        if self.current_is_eraser:
            self.canvas.erase_at(pos.x(), pos.y(), max(6.0, self.base_width))

    def mouseMoveEvent(self, event):
        if not self.drawing or self.current_stroke is None:
            return
        pos = event.pos()
        pressure, _ = self._sample_pressure(event)
        if self.current_is_eraser:
            # 真正擦除：把橡皮半径内的笔迹点剔除（对应原版橡皮擦）
            self.canvas.erase_at(pos.x(), pos.y(), max(6.0, self.base_width))
        else:
            self.canvas.add_point(self.current_stroke, pos.x(), pos.y(), pressure)
        self.update()
        self.strokeChanged.emit()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.drawing = False
        self.current_stroke = None
        self.update()

    # ---------- 编辑操作 ----------
    def undo(self):
        result = self.canvas.undo()
        self.update()
        return result

    def clear(self):
        self.canvas.clear()
        self.update()

    def _clear_laser(self):
        """清除激光笔笔迹（原版暂时显示效果）。"""
        from core.strokes import PEN_LASER
        before = len(self.canvas.strokes)
        self.canvas.strokes = [s for s in self.canvas.strokes
                                if s.pen_type != PEN_LASER]
        if len(self.canvas.strokes) != before:
            self.update()

    def save_image(self, path):
        """导出当前批注为 PNG（复用原版保存思路：Qt 渲染到 QImage）。"""
        img = QImage(self.size(), QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing, True)
        for stroke in self.canvas.strokes:
            StrokeRenderer.render(painter, stroke)
        painter.end()
        return img.save(path)

    def stats(self):
        return self.canvas.stats()
