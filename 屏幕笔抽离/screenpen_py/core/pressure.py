# -*- coding: utf-8 -*-
"""
pressure.py —— 压感采集模块（照抄原版 PressurePen.dll 逻辑）

来源证据（见 Stage2b 反汇编取证）：
  - PressurePen.dll 导入 USER32.GetPointerPenInfo / GetPointerType
  - processPenInfo 函数 @RVA 0x1000 (PressurePen.dll):
      * 检查 message ∈ {0x246, 0x245, 0x247}
        (WM_POINTERDOWN / WM_POINTERUPDATE / WM_POINTERUP)
      * GetPointerType(pointerId, &type)，要求 type == 3 (PT_PEN)
      * GetPointerPenInfo(pointerId, &penInfo) 采集压感
      * penFlags & 0x4 判断橡皮擦 (PEN_FLAG_ERASER_BUTTON)
  - StrokesAlgorithm.dll::HHStrokesVaryWidthTime::computePressure @RVA 0x183a0:
      width = minW + (1 - p) * (maxW - minW)   (线性插值, 常量 1.0 @0x1001d2b0)

运行平台：Windows 8+（GetPointerPenInfo 需要 Win8）。
非 Windows 平台自动降级为"无压感"（鼠标输入 pressure 固定 0.5）。
"""
import sys
import ctypes
from ctypes import wintypes

IS_WINDOWS = (sys.platform == "win32")

# ---- POINTER_PEN_INFO 结构（照抄 Windows SDK 定义, x86/x64 通用对齐）----
class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

class POINTER_INFO(ctypes.Structure):
    _fields_ = [
        ("pointerType", wintypes.UINT),       # POINTER_INPUT_TYPE (int)
        ("pointerId", wintypes.UINT),
        ("frameId", wintypes.UINT),
        ("hwnd", wintypes.HWND),
        ("ptLocation", POINT),
        ("rcContact", RECT),
        ("pointerFlags", wintypes.UINT),      # POINTER_FLAGS
        ("pointerToken", wintypes.HANDLE),
        ("hwndTarget", wintypes.HWND),
    ]

class POINTER_PEN_INFO(ctypes.Structure):
    _fields_ = [
        ("pointerInfo", POINTER_INFO),
        ("penFlags", wintypes.UINT),
        ("penMask", wintypes.UINT),
        ("pressure", wintypes.UINT),          # 0..1024
        ("rotation", wintypes.UINT),
        ("tiltX", wintypes.INT),
        ("tiltY", wintypes.INT),
    ]

# Windows 常量（照抄原版判断值）
WM_POINTERDOWN   = 0x0246
WM_POINTERUPDATE = 0x0245
WM_POINTERUP     = 0x0247
PT_PEN           = 3
PEN_FLAG_ERASER_BUTTON = 0x0004   # test [ebp-0x18],0x4 @PressurePen.dll

# GetPointerType / GetPointerPenInfo 函数指针（延迟绑定）
_user32 = None
_GetPointerType = None
_GetPointerPenInfo = None
_init_done = False

def _init_win32():
    """延迟绑定 USER32 API，失败则降级为无压感。"""
    global _user32, _GetPointerType, _GetPointerPenInfo, _init_done
    if _init_done:
        return
    _init_done = True
    if not IS_WINDOWS:
        return
    try:
        _user32 = ctypes.windll.user32
        _GetPointerType = _user32.GetPointerType
        _GetPointerType.argtypes = [wintypes.UINT, ctypes.POINTER(wintypes.UINT)]
        _GetPointerType.restype = wintypes.BOOL
        _GetPointerPenInfo = _user32.GetPointerPenInfo
        _GetPointerPenInfo.argtypes = [wintypes.UINT, ctypes.POINTER(POINTER_PEN_INFO)]
        _GetPointerPenInfo.restype = wintypes.BOOL
    except Exception:
        # 系统不支持 Win8 Pointer API（如 Win7），由 RawInput 后端接管
        _GetPointerType = _GetPointerPenInfo = None

_init_win32()


class PressureSample:
    """一次压感采样结果。"""
    __slots__ = ("pointer_id", "pressure", "x", "y", "is_eraser", "valid")

    def __init__(self, pointer_id=0, pressure=0.5, x=0, y=0, is_eraser=False, valid=False):
        self.pointer_id = pointer_id
        self.pressure = pressure
        self.x = x
        self.y = y
        self.is_eraser = is_eraser
        self.valid = valid

    def __repr__(self):
        return (f"PressureSample(id={self.pointer_id}, p={self.pressure:.3f}, "
                f"xy=({self.x},{self.y}), eraser={self.is_eraser}, valid={self.valid})")


def pointer_id_from_native(msg):
    """
    从 WM_POINTER* 消息的 lParam 提取 pointerId。
    原版: movzx edi, WORD PTR [esi+8] —— 即 lParam 低 16 位。
    """
    lparam = int(getattr(msg, "lParam", 0) or 0)
    return lparam & 0xFFFF


def sample_from_message(msg):
    """
    照抄 processPenInfo 逻辑：从 WM_POINTER* 消息采集压感。

    参数 msg 为 PyQt5 QNativePointerEvent 或提供 type()/lParam 的对象。
    返回 PressureSample。
    """
    try:
        mtype = int(msg.type())
    except Exception:
        return PressureSample(valid=False)

    # 原版判断: msg ∈ {0x246,0x245,0x247}
    if mtype not in (WM_POINTERDOWN, WM_POINTERUPDATE, WM_POINTERUP):
        return PressureSample(valid=False)

    pid = pointer_id_from_native(msg)

    if not _GetPointerType or not _GetPointerPenInfo:
        # 非 Win8+ 或无 Pointer API：降级
        return PressureSample(pointer_id=pid, pressure=0.5, valid=True)

    # 原版: GetPointerType(pid, &type)，要求 type==3 (PT_PEN)
    ptype = wintypes.UINT(0)
    if not _GetPointerType(pid, ctypes.byref(ptype)):
        return PressureSample(valid=False)
    if ptype.value != PT_PEN:
        # 鼠标/触摸：无压感，固定 0.5
        return PressureSample(pointer_id=pid, pressure=0.5, valid=True)

    # 原版: GetPointerPenInfo(pid, &penInfo)
    pen = POINTER_PEN_INFO()
    if not _GetPointerPenInfo(pid, ctypes.byref(pen)):
        return PressureSample(valid=False)

    # 压感归一化: pressure / 1024 (Win32 POINTER_PEN_INFO.pressure 范围 0..1024)
    p = pen.pressure / 1024.0 if pen.pressure else 0.5
    p = max(0.0, min(1.0, p))

    # 橡皮擦: penFlags & 0x4
    is_eraser = bool(pen.penFlags & PEN_FLAG_ERASER_BUTTON)

    return PressureSample(
        pointer_id=pid,
        pressure=p,
        x=pen.pointerInfo.ptLocation.x,
        y=pen.pointerInfo.ptLocation.y,
        is_eraser=is_eraser,
        valid=True,
    )


def pressure_to_width(pressure, min_width=1.0, max_width=12.0):
    """
    压感→笔宽映射，照抄 StrokesAlgorithm.dll::computePressure 公式：
        width = minW + (1 - p) * (maxW - minW)
    即压力越大(p→1)越细，压力越小(p→0)越粗 —— 与原版线性插值一致。

    对鼠标(p=0.5)给出中等偏细宽度。
    """
    p = max(0.0, min(1.0, pressure))
    return min_width + (1.0 - p) * (max_width - min_width)
