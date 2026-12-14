import idaapi,idautils,idc,ida_funcs,ida_hexrays,ida_bytes
idaapi.auto_wait()
act=idc.BADADDR
for a,n in idautils.Names():
    if "QMetaObject@@SAXPAV1@PBU1@HPAAPAX@Z" in n or "activate@QMetaObject" in n:
        act=a;break
with open(r"F:\Reverse\reverse\pen\stage2\activate_calls.txt","w",encoding="utf-8") as o:
    o.write("activate import 0x%X\n"%act)
    for x in idautils.XrefsTo(act,0):
        f=ida_funcs.get_func(x.frm)
        o.write("\nCALL 0x%X FUNC %s 0x%X\n"%(x.frm,ida_funcs.get_func_name(f.start_ea) if f else "?",f.start_ea if f else 0))
        if f:
            try:o.write(str(ida_hexrays.decompile(f.start_ea)))
            except Exception as e:o.write(str(e))
idaapi.qexit(0)
