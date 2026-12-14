import idaapi
import idautils
import idc
import ida_funcs
import ida_hexrays
import ida_nalt
import ida_bytes
import ida_xref

TARGET = r"F:\Reverse\reverse\pen\stage2\ida_work\HiteAddIn.exe"
OUT = r"F:\Reverse\reverse\pen\stage2\HiteAddIn_decompiled_key.txt"

idaapi.auto_wait()

addrs = [
    0x410900, # _WinMain@16
    0x404C90, # main(argc, argv)
    0x40D2B0, # startLightBorad
    0x40B880, # showLightBorad
    0x40DEC0, # WPS window enumeration
    0x40DBA0, # PowerPoint window enumeration
    0x40A6D0, # start WpsMonitor thread
    0x409570, # UI manager init IPC
    0x40CCB0, # switch left/right light board
    0x40F370, # WpsMonitor ctor
    0x407630,
    0x407517,
    0x409CD0,
    0x40F040,
    0x40F0D0,
    0x40F060,
    0x40F170,
    0x406440,
    0x40ECC0,
    0x40EEC0,
    0x406A10,
    0x402D60,
    0x402E20,
    0x4067F0,
    0x406860,
    0x406970,
    0x4068D0,
    0x40CF40,
    0x40CC10,
    0x40C120,
    0x40BDD0,
    0x40BCC0,
    0x40D7C0, # WpsMonitor object ctor
    0x40D860, # WpsMonitor::run
    0x40E230, # WpsMonitor qt_metacall
    0x406DE0,
    0x40F420,
    0x40D5F0,
    0x40D6E0,
    0x40D890,
    0x40DB00,
    0x406330,
    0x4061E0,
    0x406310,
    0x406320,
    0x404F40,
    0x4058D0,
    0x405EE0,
    0x406E90,
    0x403C80,
    0x403E70,
    0x409610,
    0x4074A0,
    0x40D890,
    0x40D6E0,
    0x40DB00,
    0x406610,
    0x4057D0,
    0x408D90,
    0x40A7B0,
    0x40ABB0,
    0x40B190,
    0x40B5B0,
]

def dump_c(ea):
    f = ida_funcs.get_func(ea)
    if not f:
        return "[no function at 0x%X]\n" % ea
    name = ida_funcs.get_func_name(f.start_ea)
    try:
        cfunc = ida_hexrays.decompile(f.start_ea)
        if cfunc:
            return "// %s @ 0x%X\n%s\n" % (name, f.start_ea, str(cfunc))
    except Exception as e:
        return "// decompile failed %s @ 0x%X: %s\n" % (name, f.start_ea, e)
    return "// no pseudocode %s @ 0x%X\n" % (name, f.start_ea)

with open(OUT, "w", encoding="utf-8") as out:
    out.write("Key decompilation for HiteAddIn.exe\n\n")
    for ea in addrs:
        out.write("\n" + "="*100 + "\n")
        out.write(dump_c(ea))

    out.write("\n" + "="*100 + "\n")
    out.write("Xrefs to _WinMain@16 / main candidates\n")
    for ea in idautils.Functions():
        name = ida_funcs.get_func_name(ea).lower()
        if "winmain" in name or name in ["main", "_main"]:
            out.write("FUNC %s @ 0x%X\n" % (name, ea))
            for xr in idautils.XrefsTo(ea, 0):
                out.write("  xref from 0x%X %s\n" % (xr.frm, ida_funcs.get_func_name(ida_funcs.get_func(xr.frm).start_ea) if ida_funcs.get_func(xr.frm) else "?"))
            out.write(dump_c(ea))

idaapi.qexit(0)
