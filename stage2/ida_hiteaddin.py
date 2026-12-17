import idaapi
import idautils
import idc
import ida_funcs
import ida_name
import ida_bytes
import ida_ua
import ida_xref
import ida_nalt
import os

TARGET = r"F:\Reverse\reverse\pen\stage2\ida_work\HiteAddIn.exe"
OUT = r"F:\Reverse\reverse\pen\stage2\HiteAddIn_ida_dump.txt"

idaapi.auto_wait()

keys = [
    "/HiteLightBoard.exe",
    "The LightBoard doesn't exist!",
    "showScreen|0",
    "showScreen|1",
    "HKEY_LOCAL_MACHINE\\SOFTWARE\\HiClass\\HiteLightBoard",
    "HKEY_LOCAL_MACHINE\\SOFTWARE\\WOW6432Node\\HiClass\\HiteLightBoard",
    "write msg to ppt:",
    "wpp.exe",
    "POWERPNT.EXE",
    "Hiteclass",
    "HiteBridge",
    "sltWpsPlayWindowHwnd",
    "sltGetWpsCmd",
    "startLightBorad",
    "showLightBorad",
    "LightBoardPos",
    "WpsMonitor",
    "127.0.0.1",
    "QtSingleCoreApplication: listen on local socket failed, %s",
]

def find_string_ea(s):
    sc = idc.get_strlist_contents if False else None
    for sitem in idautils.Strings():
        try:
            txt = str(sitem)
        except Exception:
            txt = ""
        if s in txt:
            return sitem.ea
    return idc.BADADDR

def func_name(ea):
    f = ida_funcs.get_func(ea)
    if not f:
        return ""
    return ida_funcs.get_func_name(f.start_ea)

def dump_func(ea, max_insns=160):
    f = ida_funcs.get_func(ea)
    if not f:
        return "  [no function]\n"
    out = []
    out.append("FUNC %s @ 0x%X - 0x%X\n" % (ida_funcs.get_func_name(f.start_ea), f.start_ea, f.end_ea))
    cur = f.start_ea
    n = 0
    while cur < f.end_ea and n < max_insns:
        dis = idc.generate_disasm_line(cur, 0)
        out.append("  0x%08X: %s\n" % (cur, dis))
        nxt = idc.next_head(cur, f.end_ea)
        if nxt == idc.BADADDR or nxt <= cur:
            break
        cur = nxt
        n += 1
    return "".join(out)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("IDA static dump for HiteAddIn.exe\n")
    f.write("Image base: 0x%X\n" % ida_nalt.get_imagebase())
    f.write("Input: %s\n\n" % TARGET)

    f.write("=== Entry / main candidates ===\n")
    ep = ida_nalt.get_imagebase() + 0x1006C
    f.write("Entry EA: 0x%X\n" % ep)
    f.write(dump_func(ep, 200))

    for k in keys:
        f.write("\n=== STRING: %s ===\n" % k)
        ea = find_string_ea(k)
        if ea == idc.BADADDR:
            f.write("  not found\n")
            continue
        f.write("  string EA: 0x%X\n" % ea)
        xrefs = list(idautils.XrefsTo(ea, 0))
        if not xrefs:
            f.write("  no xrefs\n")
        for xr in xrefs:
            f.write("  xref from 0x%X (%s), type=%d\n" % (xr.frm, func_name(xr.frm), xr.type))
            f.write(dump_func(xr.frm, 220))

    f.write("\n=== Named functions of interest ===\n")
    for ea in idautils.Functions():
        name = ida_funcs.get_func_name(ea)
        low = name.lower()
        if any(t in low for t in ["uimanager", "wpsmonitor", "startlight", "showlight", "sltwps", "sltgetwps", "monitorenumproc", "parsapptname"]):
            f.write("\n")
            f.write(dump_func(ea, 260))

    f.write("\n=== Imported functions of interest ===\n")
    for mod, name, ea in []:
        pass

idaapi.qexit(0)
