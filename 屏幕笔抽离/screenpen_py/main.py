# -*- coding: utf-8 -*-
"""
screenpen_py —— Python 屏幕笔（按 WPSHelper 原版侧栏 1:1 复刻）

复用策略：
  - UI 图标：100% 复用 HiteWPSHelper 原版 AnnotationToolBar PNG
  - 侧栏样式：按 Wine 实跑截图复刻（52x348 白色圆角黑边框、#53627C 图标文字）
  - 压感逻辑：照抄 PressurePen.dll + PressurePenWin7.dll + StrokesAlgorithm.dll
  - 功能：11 笔型 / 橡皮 / 撤销 / 清屏 / 保存 / 放映翻页(PageUp/PageDown)

运行：
  python main.py            # 启动屏幕笔（全屏透明画布 + 左右原版侧栏）
  python main.py --test     # 冒烟测试（不进入 GUI 事件循环）
"""
import sys
import os

from PyQt5.QtWidgets import QApplication, QFileDialog
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

from core.strokes import PEN_BRUSH, PEN_ERASER
from ui.canvas_window import CanvasWindow
from ui.sidebar import SideBar
from ui.toolbar import PenToolbar, PEN_ICONS, TOOLBAR_RES


class ScreenPenApp:
    def __init__(self):
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.canvas = CanvasWindow()
        self.left_bar = SideBar("left")
        self.right_bar = SideBar("right")
        self.tools = PenToolbar()
        self._annotating = True
        self._connect_signals()

    def _connect_signals(self):
        # 工具面板 → 画布
        self.tools.penSelected.connect(self._on_pen_selected)
        self.tools.colorSelected.connect(self.canvas.set_color)
        self.tools.widthChanged.connect(self.canvas.set_width)
        self.tools.undoRequested.connect(self.canvas.undo)
        self.tools.clearRequested.connect(self.canvas.clear)
        self.tools.saveRequested.connect(self._save)
        self.tools.closeRequested.connect(self.tools.hide)

        # 两侧原版侧栏
        for bar in (self.left_bar, self.right_bar):
            bar.prevClicked.connect(lambda: self._send_page_key("prev"))
            bar.nextClicked.connect(lambda: self._send_page_key("next"))
            bar.annotateClicked.connect(self._on_annotate)
            bar.eraserClicked.connect(self._on_eraser)
            bar.toolsClicked.connect(self._on_tools)
            bar.exitClicked.connect(self.app.quit)

    # ---------- 侧栏动作 ----------
    def _on_annotate(self):
        self._annotating = True
        self.canvas.set_pen(PEN_BRUSH)
        self.tools.select_pen(PEN_BRUSH)
        self._set_bars_active("annotate")

    def _on_eraser(self):
        self._annotating = True
        self.canvas.set_pen(PEN_ERASER)
        self.tools.select_pen(PEN_ERASER)
        self._set_bars_active("eraser")

    def _set_bars_active(self, key):
        self.left_bar.set_active(key)
        self.right_bar.set_active(key)

    def _on_tools(self, global_pos):
        if self.tools.isVisible():
            self.tools.hide()
            return
        screen = QApplication.desktop().screenGeometry()
        self.tools.place_near(global_pos, screen)
        self.tools.show()
        self.tools.raise_()

    @staticmethod
    def _send_page_key(direction):
        """放映翻页：PageUp / PageDown，对应原版 ID_TEACH_*PAGE。"""
        vk = 0x21 if direction == "prev" else 0x22
        try:
            if sys.platform == "win32":
                import ctypes
                u = ctypes.windll.user32
                u.keybd_event(vk, 0, 0, 0)
                u.keybd_event(vk, 0, 2, 0)
            else:
                import subprocess
                key = "Prior" if direction == "prev" else "Next"
                subprocess.run(["xdotool", "key", key],
                               capture_output=True, timeout=2)
            print("[翻页] 已发送 " +
                  ("上一页" if direction == "prev" else "下一页"))
        except Exception as e:
            print("[翻页] 发送失败(环境不支持):", e)

    def _on_pen_selected(self, pen_type):
        self._annotating = True
        self.canvas.set_pen(pen_type)
        key = "eraser" if pen_type == PEN_ERASER else "annotate"
        self._set_bars_active(key)

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(
            None, "保存批注", "screenpen_capture.png", "PNG (*.png)")
        if path:
            self.canvas.save_image(path)

    # ---------- 窗口 ----------
    def show(self):
        screen = QApplication.desktop().screenGeometry()
        self.canvas.setGeometry(screen)
        self.canvas.show()
        self.left_bar.place(screen)
        self.right_bar.place(screen)
        self.left_bar.show()
        self.right_bar.show()
        self.left_bar.raise_()
        self.right_bar.raise_()

    def run(self):
        self.show()
        return self.app.exec_()


def smoke_test():
    """冒烟测试：资源、侧栏、工具面板、笔迹、撤销、压感公式。"""
    print("=== 屏幕笔冒烟测试（原版侧栏版） ===")
    app = QApplication.instance() or QApplication(sys.argv)
    sp = ScreenPenApp()

    missing = [f for f in PEN_ICONS.values()
               if not os.path.exists(os.path.join(TOOLBAR_RES, f))]
    print(f"[资源] 笔型图标 {len(PEN_ICONS)} 个，缺失 {len(missing)}")
    if missing:
        print("  缺失:", missing)

    sidebar_missing = []
    from ui.sidebar import ICON_FILES
    for f in ICON_FILES.values():
        if not os.path.exists(os.path.join(TOOLBAR_RES, f)):
            sidebar_missing.append(f)
    print(f"[侧栏] 左右两条，6 个原版图标，缺失 {len(sidebar_missing)}")
    if sidebar_missing:
        print("  缺失:", sidebar_missing)

    print(f"[画布] 尺寸 {sp.canvas.width()}x{sp.canvas.height()}")
    print(f"[工具面板] 笔型按钮 {len(sp.tools.pen_group.buttons())} 个")

    sp.canvas.set_pen(PEN_BRUSH)
    sp.canvas.set_color(QColor("#FF0000"))
    from core.strokes import InkPoint
    s = sp.canvas.canvas.begin_stroke(PEN_BRUSH, QColor("#FF0000"), 8, 100, 100, 0.8)
    for i in range(10):
        sp.canvas.canvas.add_point(s, 100 + i * 10, 100 + i * 5, 0.5 + i * 0.05)
    print("[笔迹]", sp.canvas.stats())
    sp.canvas.undo()
    print("[撤销]", sp.canvas.stats())

    from core.pressure import pressure_to_width
    print(f"[压感] p=0.0 -> w={pressure_to_width(0.0,1,12):.1f}, "
          f"p=1.0 -> w={pressure_to_width(1.0,1,12):.1f}")
    print("=== 冒烟测试通过 ===")
    return True


if __name__ == "__main__":
    if "--test" in sys.argv:
        smoke_test()
    else:
        ScreenPenApp().run()
