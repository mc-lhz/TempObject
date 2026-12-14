import idaapi,idautils,idc,ida_bytes,ida_funcs,ida_hexrays
OUT=r"F:\Reverse\reverse\pen\stage2\UIManager_meta.txt"
idaapi.auto_wait()
def find(s):
    for si in idautils.Strings():
        try:t=str(si)
        except:continue
        if s in t:return si.ea
    return idc.BADADDR
with open(OUT,"w",encoding="utf-8") as o:
    for k in ["UIManager","sltWpsPlayWindowHwnd","sltGetWpsCmd","sigPPTPlayWindowHwnd","staticMetaObject"]:
        o.write("\n=== %s ===\n"%k)
        ea=find(k)
        o.write("EA 0x%X\n"%ea)
        if ea==idc.BADADDR:continue
        for x in idautils.XrefsTo(ea,0):
            o.write("xref 0x%X\n"%x.frm)
            f=ida_funcs.get_func(x.frm)
            if f:
                try:
                    c=ida_hexrays.decompile(f.start_ea)
                    o.write("// %s 0x%X\n%s\n"%(ida_funcs.get_func_name(f.start_ea),f.start_ea,str(c)))
                except Exception as e:o.write(str(e))
idaapi.qexit(0)
