import idaapi,idautils,idc
idaapi.auto_wait()
with open(r"F:\Reverse\reverse\pen\stage2\meta_strings.txt","w",encoding="utf-8") as o:
    for si in idautils.Strings():
        if 0x414800 <= si.ea < 0x415A28:
            o.write("0x%X len=%d %s\n"%(si.ea,si.length,str(si)))
idaapi.qexit(0)
