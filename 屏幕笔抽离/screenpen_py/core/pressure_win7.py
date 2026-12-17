# -*- coding: utf-8 -*-
"""
pressure_win7.py —— Win7 RawInput 压感后端（照抄 PressurePenWin7.dll）

反汇编证据（PressurePenWin7.dll::processPenInfoWin7 @RVA 0x1000）：
  1. 仅处理 WM_INPUT (msg==0xFF)
  2. GetRawInputData(hDevice, RID_INPUT=0x10000003, &buf, &size, 0x10)
     —— 先取大小分配，再取完整 RAWINPUT
  3. GetRawInputDeviceInfo(buf.handle, RIDI_DEVICEINFO=0x2000000b, &info, &size)
  4. 校验 HID 设备: info.type==2(HID), VendorID==0x2621, ProductID==0x8411
     —— 这是鸿合压感笔的 USB VID/PID
  5. 从 RAWINPUT HID 数据偏移提取:
       word[0x1a] = X 原始值, word[0x1c] = Y 原始值, word[0x1e] = 压力原始值
  6. 坐标: raw * (1/32768) * 屏幕尺寸   [常量 3.0517578125e-05 @0x100030c0]
     压力: (x * 0xaaaaaaab >> 32) >> 1  == x / 3   [魔法数除法]
  7. byte[0x19] & 0xc 判断笔尖按钮，生成 WM_POINTERDOWN(0x245)/UP(0x247)

仅在 Windows 7（无 GetPointerPenInfo）时启用；Win8+ 走 pressure.py。
"""
import sys
import ctypes
from ctypes import wintypes

IS_WINDOWS = (sys.platform == "win32")

# 原版常量（照抄）
WM_INPUT = 0x00FF
RID_INPUT = 0x10000003
RIDI_DEVICEINFO = 0x2000000B
HID_DEVICE_TYPE = 2
HITE_VID = 0x2621   # 鸿合压感笔 VendorID
HITE_PID = 0x8411   # 鸿合压感笔 ProductID
COORD_SCALE = 3.0517578125e-05   # 1/32768

_user32 = None
_GetRawInputData = None
_GetRawInputDeviceInfoW = None
_init_done = False

def _init_win32():
    global _user32, _GetRawInputData, _GetRawInputDeviceInfoW, _init_done
    if _init_done:
        return
    _init_done = True
    if not IS_WINDOWS:
        return
    try:
        _user32 = ctypes.windll.user32
        _GetRawInputData = _user32.GetRawInputData
        _GetRawInputData.argtypes = [
            wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p,
            ctypes.POINTER(wintypes.UINT), wintypes.UINT]
        _GetRawInputData.restype = wintypes.UINT
        _GetRawInputDeviceInfoW = _user32.GetRawInputDeviceInfoW
        _GetRawInputDeviceInfoW.argtypes = [
            wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p,
            ctypes.POINTER(wintypes.UINT)]
        _GetRawInputDeviceInfoW.restype = wintypes.UINT
    except Exception:
        _GetRawInputData = _GetRawInputDeviceInfoW = None

_init_win32()


class HidDeviceInfo(ctypes.Structure):
    """HID_DEVICE_INFO —— 只需前几个字段做 VID/PID 校验。"""
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("type", wintypes.DWORD),
        ("vendor_id", wintypes.USHORT),
        ("product_id", wintypes.USHORT),
        ("serial_number", wintypes.USHORT),
    ]


class Win7PressureSample:
    __slots__ = ("x_raw", "y_raw", "pressure_raw", "pressure", "is_eraser", "valid")

    def __init__(self, x_raw=0, y_raw=0, pressure_raw=0,
                 pressure=0.5, is_eraser=False, valid=False):
        self.x_raw = x_raw
        self.y_raw = y_raw
        self.pressure_raw = pressure_raw
        self.pressure = pressure
        self.is_eraser = is_eraser
        self.valid = valid

    def __repr__(self):
        return (f"Win7PressureSample(raw=({self.x_raw},{self.y_raw},{self.pressure_raw}), "
                f"p={self.pressure:.3f}, eraser={self.is_eraser}, valid={self.valid})")


def pressure_raw_to_normalized(raw):
    """
    压力换算，照抄 mul 0xaaaaaaab; shr 32; shr 1 == raw / 3。
    HID 原始压力范围约 0..1023 → 归一化除以 3 后最大约 341。
    再除以 341 归一化到 0..1。
    """
    if not raw:
        return 0.0
    divided = ((raw * 0xAAAAAAAB) >> 32) >> 1   # == raw // 3
    return min(1.0, divided / 341.0)


def sample_from_wm_input(lparam, screen_width=1920, screen_height=1080):
    """
    照抄 processPenInfoWin7：从 WM_INPUT 的 lParam (hDevice) 采集压感。
    返回 Win7PressureSample。
    """
    if not _GetRawInputData or not _GetRawInputDeviceInfoW:
        return Win7PressureSample(valid=False)

    hdevice = ctypes.c_void_p(int(lparam) & 0xFFFFFFFF)

    # 第一次取 RAWINPUT 大小
    size = wintypes.UINT(0)
    header_size = ctypes.sizeof(wintypes.HANDLE)  # 0x10 对齐用
    ret = _GetRawInputData(hdevice, RID_INPUT, None,
                           ctypes.byref(size), 0x10)
    if ret == 0xFFFFFFFF or size.value == 0:
        return Win7PressureSample(valid=False)

    buf = (ctypes.c_ubyte * size.value)()
    ret = _GetRawInputData(hdevice, RID_INPUT, buf,
                           ctypes.byref(size), 0x10)
    if ret == 0xFFFFFFFF:
        return Win7PressureSample(valid=False)

    # buf.handle 位于 RAWINPUT 头部偏移 8（RAWINPUTHEADER.dwSize=4, hDevice=4/8）
    handle_offset = 8
    handle = ctypes.c_void_p()
    ctypes.memmove(ctypes.byref(handle), ctypes.byref(buf, handle_offset),
                   ctypes.sizeof(handle))

    # 设备信息校验：VID/PID 必须是鸿合笔
    info = HidDeviceInfo()
    info.cbSize = ctypes.sizeof(HidDeviceInfo)
    info_size = wintypes.UINT(info.cbSize)
    ret = _GetRawInputDeviceInfoW(handle, RIDI_DEVICEINFO,
                                  ctypes.byref(info), ctypes.byref(info_size))
    if ret == 0xFFFFFFFF:
        return Win7PressureSample(valid=False)
    if info.type != HID_DEVICE_TYPE:
        return Win7PressureSample(valid=False)
    if info.vendor_id != HITE_VID or info.product_id != HITE_PID:
        return Win7PressureSample(valid=False)

    # 从 HID 数据偏移 0x1a/0x1c/0x1e 提取（照抄原版）
    def read_word(off):
        return ctypes.c_ushort.from_buffer(buf, off).value

    x_raw = read_word(0x1A)
    y_raw = read_word(0x1C)
    p_raw = read_word(0x1E)

    # 坐标缩放（照抄）：raw * (1/32768) * 屏幕尺寸
    x = int(x_raw * COORD_SCALE * screen_width)
    y = int(y_raw * COORD_SCALE * screen_height)

    # 笔尖按钮判断（照抄 byte[0x19] & 0xc）
    is_eraser = bool(buf[0x19] & 0x0C)

    pressure = pressure_raw_to_normalized(p_raw)

    return Win7PressureSample(
        x_raw=x_raw, y_raw=y_raw, pressure_raw=p_raw,
        pressure=pressure, is_eraser=is_eraser, valid=True,
    )
