import idaapi, idautils, idc, ida_bytes, ida_funcs, ida_hexrays, ida_name
OUT=r"F:\Reverse\reverse\pen\stage2\WpsMonitor_vtable.txt"
idaapi.auto_wait()
with open(OUT,"w",encoding="utf-8") as o:
    for ea in idautils.Functions():
        pass
    for name in ["??_7WpsMonitor@@6B@","WpsMonitor::`vftable'","??_7UIManager@@6B@","UIManager::`vftable'"]:
        o.write("\n=== %s ===\n"%name)
        loc=idc.BADADDR
        for a,n in idautils.Names():
            if name in n: loc=a; break
        o.write("loc=0x%X\n"%loc)
        if loc==idc.BADADDR: continue
        for i in range(0,40):
            p=loc+i*4
            v=ida_bytes.get_dword(p)
            fn=ida_funcs.get_func_name(ida_funcs.get_func(v).start_ea) if ida_funcs.get_func(v) else ""
            o.write("  [%02d] 0x%X -> 0x%X %s\n"%(i,p,v,fn))
idaapi.qexit(0)
