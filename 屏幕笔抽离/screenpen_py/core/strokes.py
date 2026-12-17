# -*- coding: utf-8 -*-
"""
strokes.py —— 屏幕笔迹引擎（聚焦屏幕笔核心绘制）

笔型/算法映射来自原程序证据（Stage2b）：
  - 原版 Strokes.dll 导出 11 种 HH*StrokeAction；此处聚焦 6 种核心：
    BRUSH(画笔) / CHALK(粉笔) / FLUORESCENT(荧光) / LASER(激光) /
    GEOMETRY(几何) / ERASER(橡皮)
  - 压感变宽公式照抄 HHStrokesVaryWidthPressure::computeConnectPathsAccordPressure
    （见 pressure.pressure_to_width）
  - 荧光笔混色模式对应原版 QPainter::CompositionMode_Multiply
  - 激光笔"暂时显示后消失"对应原版 HHLaserStrokeAction
"""
from dataclasses import dataclass, field
from typing import List, Tuple
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QColor, QPen, QPainter, QPainterPath, QBrush

from .pressure import pressure_to_width

# 笔型常量（与图标 ID_ITEM_STROKE_* 对应，共 11 种，对齐原版 Strokes.dll）
PEN_BRUSH        = "BRUSH"
PEN_CHALK        = "CHALK"
PEN_FLUORESCENT  = "FLUORESCENT"
PEN_LASER        = "LASER"
PEN_GEOMETRY     = "GEOMETRY"
PEN_ERASER       = "ERASER"
PEN_PAI          = "PAI"          # 派笔（原版 HHPaiStrokeAction）
PEN_SMOOTH       = "SMOOTH"       # 平滑笔（原版 HHSmoothStrokeAction）
PEN_STAMP        = "STAMP"        # 印章笔（原版 HHStampStrokeAction）
PEN_TEXTURE      = "TEXTURE"      # 纹理笔（原版 HHTextureStrokeAction）
PEN_GESTURE      = "GESTURE"      # 手势笔（原版 HHGestureStrokeAction）

# 原版默认调色板（Annotation 常见教学色）
DEFAULT_COLORS = [
    QColor("#000000"),  # 黑
    QColor("#FF0000"),  # 红
    QColor("#1E90FF"),  # 蓝
    QColor("#00B050"),  # 绿
    QColor("#FF8C00"),  # 橙
    QColor("#FFFF00"),  # 黄
]


@dataclass
class InkPoint:
    """一个笔迹采样点（对应原版 HHInkPoint）。"""
    x: float
    y: float
    pressure: float = 0.5
    is_eraser: bool = False


@dataclass
class Stroke:
    """一笔完整笔迹（对应原版一条 stroke path）。"""
    pen_type: str
    color: QColor
    base_width: float
    points: List[InkPoint] = field(default_factory=list)
    is_geometric: bool = False

    def bounding_rect(self):
        if not self.points:
            return None
        xs = [p.x for p in self.points]
        ys = [p.y for p in self.points]
        return min(xs), min(ys), max(xs), max(ys)


class StrokeRenderer:
    """
    笔迹渲染器：把 Stroke 画到 QPainter 上。
    每种笔型对应原版一种 HH*StrokeAction 的绘制特征。
    """

    @staticmethod
    def render(painter: QPainter, stroke: Stroke):
        if not stroke.points:
            return
        fn = {
            PEN_BRUSH:       StrokeRenderer._render_brush,
            PEN_CHALK:       StrokeRenderer._render_chalk,
            PEN_FLUORESCENT: StrokeRenderer._render_fluorescent,
            PEN_LASER:       StrokeRenderer._render_laser,
            PEN_GEOMETRY:    StrokeRenderer._render_geometry,
            PEN_ERASER:      StrokeRenderer._render_eraser,
            PEN_PAI:         StrokeRenderer._render_pai,
            PEN_SMOOTH:      StrokeRenderer._render_smooth,
            PEN_STAMP:       StrokeRenderer._render_stamp,
            PEN_TEXTURE:     StrokeRenderer._render_texture,
            PEN_GESTURE:     StrokeRenderer._render_gesture,
        }.get(stroke.pen_type, StrokeRenderer._render_brush)
        fn(painter, stroke)

    @staticmethod
    def _path_from_points(points: List[InkPoint]) -> QPainterPath:
        path = QPainterPath()
        if points:
            path.moveTo(points[0].x, points[0].y)
            for p in points[1:]:
                path.lineTo(p.x, p.y)
        return path

    @staticmethod
    def _radius(pressure, base_width, pressure_factor=0.5):
        """压感→半径：先按原版公式算有效宽度，再乘以轮廓系数 0.5。"""
        eff_width = pressure_to_width(pressure, 1.0, base_width)
        return max(0.5, eff_width * pressure_factor)

    @staticmethod
    def _outline_path(points: List[InkPoint], base_width, pressure_factor=0.5):
        """
        变宽笔迹轮廓路径 —— 照抄原版 HHStrokesVaryWidthPressure::
        computeConnectPathsAccordPressure 的核心：
            radius = pressure × baseWidth × 0.5     [常量 0.5 @StrokesAlg 0x1001d2f0]
        沿点序列两侧生成偏移边界，闭合成多边形；压感越大轮廓越宽。

        返回 QPainterPath（封闭轮廓）。
        """
        import math
        path = QPainterPath()
        n = len(points)
        if n == 0:
            return path
        if n == 1:
            p = points[0]
            r = StrokeRenderer._radius(p.pressure, base_width, pressure_factor)
            path.addEllipse(QPointF(p.x, p.y), r, r)
            return path

        left = []
        right = []
        for i, p in enumerate(points):
            # 计算切线方向（前一点→后一点）
            prev = points[i - 1] if i > 0 else points[i]
            nxt = points[i + 1] if i < n - 1 else points[i]
            dx, dy = nxt.x - prev.x, nxt.y - prev.y
            length = math.hypot(dx, dy)
            if length < 1e-6:
                nx, ny = 0.0, 0.0
            else:
                # 法线 = 切线旋转 90°
                nx, ny = -dy / length, dx / length
            radius = StrokeRenderer._radius(p.pressure, base_width, pressure_factor)
            left.append((p.x + nx * radius, p.y + ny * radius))
            right.append((p.x - nx * radius, p.y - ny * radius))

        # 构造封闭轮廓：左侧正向 + 右侧反向
        path.moveTo(left[0][0], left[0][1])
        for x, y in left[1:]:
            path.lineTo(x, y)
        for x, y in reversed(right):
            path.lineTo(x, y)
        path.closeSubpath()
        return path

    @staticmethod
    def _render_brush(painter, stroke):
        """
        画笔：变宽轮廓填充（照抄 HHStrokesVaryWidthPressure 轮廓算法）。
        用 pressure×width×0.5 生成两侧轮廓，闭合填充，笔迹连续平滑。
        """
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(stroke.color)))
        outline = StrokeRenderer._outline_path(stroke.points, stroke.base_width)
        painter.drawPath(outline)
        # 端点补圆，避免尖角（对应原版圆头连接）
        for p in (stroke.points[0], stroke.points[-1]):
            r = StrokeRenderer._radius(p.pressure, stroke.base_width)
            painter.drawEllipse(QPointF(p.x, p.y), r, r)
        painter.restore()

    @staticmethod
    def _render_chalk(painter, stroke):
        """粉笔：画笔基础上叠加颗粒纹理（半透明随机点）。"""
        StrokeRenderer._render_brush(painter, stroke)
        painter.save()
        color = QColor(stroke.color)
        color.setAlpha(90)
        painter.setPen(QPen(color, 1))
        import random
        pts = stroke.points
        for p in pts:
            for _ in range(3):
                ox = random.uniform(-stroke.base_width / 2, stroke.base_width / 2)
                oy = random.uniform(-stroke.base_width / 2, stroke.base_width / 2)
                painter.drawPoint(QPointF(p.x + ox, p.y + oy))
        painter.restore()

    @staticmethod
    def _render_fluorescent(painter, stroke):
        """荧光笔：半透明正片叠底 correlates 原版 Multiply 混色。"""
        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode_Multiply)
        pen = QPen(stroke.color, stroke.base_width * 2.2, Qt.SolidLine,
                   Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.drawPath(StrokeRenderer._path_from_points(stroke.points))
        painter.restore()

    @staticmethod
    def _render_laser(painter, stroke):
        """激光笔：红色半透明发光（原版暂时显示后消失，由 UI 层定时清除）。"""
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        glow = QColor(255, 0, 0, 180)
        pen = QPen(glow, max(2.0, stroke.base_width * 0.6), Qt.SolidLine,
                   Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(StrokeRenderer._path_from_points(stroke.points))
        painter.restore()

    @staticmethod
    def _render_geometry(painter, stroke):
        """几何笔：起止点直线（原版 GEOMETRY_FREEHAND 直线模式）。"""
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(stroke.color, stroke.base_width, Qt.SolidLine,
                   Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        pts = stroke.points
        if len(pts) >= 2:
            painter.drawLine(QPointF(pts[0].x, pts[0].y),
                             QPointF(pts[-1].x, pts[-1].y))
        painter.restore()

    @staticmethod
    def _render_eraser(painter, stroke):
        """橡皮擦：目标擦除区域收集（实际擦除由 InkCanvas 合成层处理）。"""
        pass  # 由 InkCanvas 用 CompositionMode_Clear 单独处理

    @staticmethod
    def _render_pai(painter, stroke):
        """派笔：粗头圆润笔（原版 HHPaiStrokeAction），定宽+圆头。"""
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(stroke.color, stroke.base_width * 1.6, Qt.SolidLine,
                   Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(StrokeRenderer._path_from_points(stroke.points))
        painter.restore()

    @staticmethod
    def _render_smooth(painter, stroke):
        """平滑笔：二次贝塞尔平滑（对应原版 HHSmoothStrokeAction / VaryWidthTime）。"""
        import math
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        pts = stroke.points
        if len(pts) < 2:
            painter.restore()
            return
        # Catmull-Rom 风格的平滑路径
        path = QPainterPath()
        path.moveTo(pts[0].x, pts[0].y)
        for i in range(1, len(pts) - 1):
            xc = (pts[i].x + pts[i + 1].x) / 2.0
            yc = (pts[i].y + pts[i + 1].y) / 2.0
            path.quadTo(pts[i].x, pts[i].y, xc, yc)
        path.lineTo(pts[-1].x, pts[-1].y)
        pen = QPen(stroke.color, stroke.base_width, Qt.SolidLine,
                   Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.restore()

    @staticmethod
    def _render_stamp(painter, stroke):
        """印章笔：沿轨迹间隔盖章（原版 HHStampStrokeAction + Stamp01.png 资源）。"""
        import os
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        pts = stroke.points
        stamp_path = os.path.join(os.path.dirname(__file__), "..", "resources",
                                  "penbox", "ID_HH_EDIT_STROKE_STAMP01.png")
        spacing = max(20, int(stroke.base_width * 4))
        count = 0
        for p in pts:
            if count % spacing == 0:
                if os.path.exists(stamp_path):
                    from PyQt5.QtGui import QPixmap
                    pm = QPixmap(stamp_path).scaled(32, 32)
                    painter.drawPixmap(QPointF(p.x - 16, p.y - 16), pm)
                else:
                    painter.setBrush(QBrush(stroke.color))
                    painter.drawEllipse(QPointF(p.x, p.y), 8, 8)
            count += 1
        painter.restore()

    @staticmethod
    def _render_texture(painter, stroke):
        """纹理笔：用原版 Texture01.jpg 图案填充笔迹（原版 HHTextureStrokeAction）。"""
        import os
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        texture_path = os.path.join(os.path.dirname(__file__), "..", "resources",
                                    "penbox", "ID_HH_EDIT_STROKE_TEXTURE01.jpg")
        outline = StrokeRenderer._outline_path(stroke.points, stroke.base_width)
        if os.path.exists(texture_path):
            from PyQt5.QtGui import QPixmap
            pattern = QPixmap(texture_path)
            if not pattern.isNull():
                painter.setBrush(QBrush(pattern))
                painter.setPen(Qt.NoPen)
                painter.drawPath(outline)
        else:
            painter.setBrush(QBrush(stroke.color))
            painter.setPen(Qt.NoPen)
            painter.drawPath(outline)
        painter.restore()

    @staticmethod
    def _render_gesture(painter, stroke):
        """手势笔：识别手势方向的箭头标注（原版 HHGestureStrokeAction + Gesture.dll）。"""
        import math
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        pts = stroke.points
        if len(pts) >= 2:
            a, b = pts[0], pts[-1]
            pen = QPen(stroke.color, max(2.0, stroke.base_width * 0.5),
                       Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawLine(QPointF(a.x, a.y), QPointF(b.x, b.y))
            # 箭头头部
            ang = math.atan2(b.y - a.y, b.x - a.x)
            head = 14
            for da in (2.6, -2.6):
                ex = b.x + head * math.cos(ang + da)
                ey = b.y + head * math.sin(ang + da)
                painter.drawLine(QPointF(b.x, b.y), QPointF(ex, ey))
        painter.restore()


class InkCanvas:
    """
    笔迹文档模型：管理所有笔迹、撤销栈、清屏、保存。
    纯数据层，不依赖 Qt Widget。
    """

    def __init__(self):
        self.strokes: List[Stroke] = []
        self._undo_stack: List[List[Stroke]] = []

    def begin_stroke(self, pen_type, color, base_width, x, y, pressure=0.5):
        stroke = Stroke(
            pen_type=pen_type,
            color=QColor(color),
            base_width=base_width,
            points=[InkPoint(x, y, pressure)],
            is_geometric=(pen_type == PEN_GEOMETRY),
        )
        # 快照用于撤销
        self._undo_stack.append([self._clone_stroke(s) for s in self.strokes])
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self.strokes.append(stroke)
        return stroke

    def add_point(self, stroke, x, y, pressure=0.5):
        stroke.points.append(InkPoint(x, y, pressure))

    def erase_at(self, x, y, radius):
        """橡皮：剔除半径内的笔迹点，并把剩余点按连续段拆成新笔画。"""
        r2 = float(radius) ** 2
        changed = False
        new_strokes = []
        for s in self.strokes:
            if s.pen_type == PEN_ERASER:
                new_strokes.append(s)
                continue
            segments = []
            cur = []
            for p in s.points:
                if (p.x - x) ** 2 + (p.y - y) ** 2 <= r2:
                    if len(cur) >= 2:
                        segments.append(cur)
                    cur = []
                else:
                    cur.append(p)
            if len(cur) >= 2:
                segments.append(cur)
            if len(segments) == 1 and len(segments[0]) == len(s.points):
                new_strokes.append(s)   # 未触及该笔
                continue
            changed = True
            for seg in segments:
                new_strokes.append(Stroke(
                    pen_type=s.pen_type,
                    color=QColor(s.color),
                    base_width=s.base_width,
                    points=seg,
                    is_geometric=s.is_geometric,
                ))
        if changed:
            self.strokes = new_strokes
        return changed

    def undo(self):
        if self._undo_stack:
            self.strokes = self._undo_stack.pop()
            return True
        return False

    def clear(self):
        if self.strokes:
            self._undo_stack.append([self._clone_stroke(s) for s in self.strokes])
            self.strokes = []

    @staticmethod
    def _clone_stroke(s):
        return Stroke(
            pen_type=s.pen_type,
            color=QColor(s.color),
            base_width=s.base_width,
            points=[InkPoint(p.x, p.y, p.pressure, p.is_eraser) for p in s.points],
            is_geometric=s.is_geometric,
        )

    def stats(self):
        """统计信息（便于测试/调试）。"""
        counts = {}
        for s in self.strokes:
            counts[s.pen_type] = counts.get(s.pen_type, 0) + 1
        total_points = sum(len(s.points) for s in self.strokes)
        return {"strokes": len(self.strokes), "points": total_points, "by_pen": counts}
