# -*- coding: utf-8 -*-
"""
original_style.py —— 直接复用 HiteWPSHelper 原版样式表

来源（不是手写仿制，是从原 DLL 原样提取）：
  HHDocPlayer.dll
    @file offset 0x336b8, len 0x150 -> toolbutton_qss_vertical.txt
    @file offset 0x33b30, len 0x138 -> toolbutton_qss_horizontal.txt
    @file offset 0x30d68, len 0x27  -> toolbar_plate_qss.txt
    @file offset 0x3460c, len 7     -> 原版颜色字面量 "#53627C"
    strings: "Microsoft YaHei"      -> 原版字体族
  Environment/images/AnnotationMore/checked_left.png / checked_right.png
    -> 原版 QSS 中 `QToolButton:checked { border-image:url(%7) }` 的填充图

提取出的 QSS 保留原版 `%1..%7` 占位符，格式化后用 Qt setStyleSheet 应用。
"""
import json
import os

STYLE_DIR = os.path.join(os.path.dirname(__file__), "..", "resources", "style")
CONST_FILE = os.path.join(STYLE_DIR, "style_constants.json")

_DEFAULTS = {
    "color": "#53627C",        # HHDocPlayer.dll @0x3460c
    "font_family": "Microsoft YaHei",
    "font_px": 11,
    "border_radius": 4,
    "padding_bottom": 0,
    "padding_top": 0,
}


def _load_constants():
    if os.path.exists(CONST_FILE):
        try:
            with open(CONST_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {**_DEFAULTS, **data}
        except Exception:
            pass
    return dict(_DEFAULTS)


CONSTANTS = _load_constants()


def load_template(name):
    """原样读取从 DLL 提取的 QSS 模板（保留 %1..%7 占位符）。"""
    with open(os.path.join(STYLE_DIR, name), "r", encoding="utf-8") as f:
        return f.read()


def _fill(template, values):
    """按 Qt QString::arg 顺序替换 %1..%7。"""
    out = template
    for i, value in enumerate(values, 1):
        out = out.replace(f"%{i}", str(value))
    # 清理未使用的占位符（如横向模板没有 %7）
    return out


def toolbutton_qss(side="left", font_px=None, border_radius=None):
    """
    生成侧栏按钮的样式表：模板、颜色、字体族、选中态图片均来自原版。
    占位符顺序对应原版 QSS：
      %1 border-radius / %2 font px / %3 padding-bottom / %4 color
      %5 font-family / %6 padding-top / %7 checked border-image
    """
    tpl = load_template("toolbutton_qss_vertical.txt")
    c = CONSTANTS
    checked = ("checked_left.png" if side == "left" else "checked_right.png")
    url = os.path.join(STYLE_DIR, checked).replace("\\", "/")
    return _fill(tpl, [
        border_radius if border_radius is not None else c["border_radius"],
        font_px if font_px is not None else c["font_px"],
        c["padding_bottom"],
        c["color"],
        c["font_family"],
        c["padding_top"],
        f"url({url})",
    ])


def plate_qss(image_path, radius=15):
    """原版底板模板 `border-image:url(%1);border-radius:%2px`。"""
    tpl = load_template("toolbar_plate_qss.txt")
    return _fill(tpl, [f"url({image_path})", radius])
