import idaapi,idautils,idc,ida_bytes,ida_funcs,ida_hexrays
idaapi.auto_wait()
with open(r"F:\Reverse\reverse\pen\stage2\sclient.txt","w",encoding="utf-8") as o:
    for a,n in idautils.Names():
        if "SClient" in n or "slot_readMsgFromServer" in n:
            o.write("NAME 0x%X %s\n"%(a,n))
    for a,n in idautils.Names():
        if "??_7SClient" in n:
            o.write("VTABLE 0x%X %s\n"%(a,n))
            for i in range(0,20):
                v=ida_bytes.get_dword(a+i*4); f=ida_funcs.get_func(v)
                o.write("  [%02d] 0x%X %s\n"%(i,v,ida_funcs.get_func_name(f.start_ea) if f else ""))
idaapi.qexit(0)
