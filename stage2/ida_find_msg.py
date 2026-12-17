import idaapi, idautils, idc, ida_funcs, ida_hexrays, ida_nalt
OUT=r"F:\Reverse\reverse\pen\stage2\HiteAddIn_message_paths.txt"
idaapi.auto_wait()
keys=["raise_window_noop","messageReceived","receiveConnection","sendMessage","LightBoardPos","ID_ITEM_BOARD","setBoard","showLightBorad","startLightBorad","sltWpsPlayWindowHwnd","sltGetWpsCmd","sigReceiceMsg","slot_readMsgFromServer"]
def find(s):
    for si in idautils.Strings():
        try: t=str(si)
        except: continue
        if s in t: return si.ea
    return idc.BADADDR
def dec(ea):
    f=ida_funcs.get_func(ea)
    if not f: return "[no func]\n"
    try:
        c=ida_hexrays.decompile(f.start_ea)
        return "// %s @ 0x%X\n%s\n"%(ida_funcs.get_func_name(f.start_ea),f.start_ea,str(c)) if c else "[no c]\n"
    except Exception as e: return "[err %s]\n"%e
with open(OUT,"w",encoding="utf-8") as o:
    for k in keys:
        o.write("\n=== %s ===\n"%k)
        ea=find(k)
        if ea==idc.BADADDR: o.write("not found\n"); continue
        o.write("EA 0x%X\n"%ea)
        for x in idautils.XrefsTo(ea,0):
            o.write("xref 0x%X\n"%(x.frm))
            o.write(dec(x.frm))
idaapi.qexit(0)
