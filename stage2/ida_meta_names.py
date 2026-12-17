import idaapi,idautils,idc
idaapi.auto_wait()
with open(r"F:\Reverse\reverse\pen\stage2\meta_names.txt","w",encoding="utf-8") as o:
    for a,n in idautils.Names():
        if "staticMetaObject@UIManager" in n or "staticMetaObject@WpsMonitor" in n or "qt_static_metacall@UIManager" in n or "qt_static_metacall@WpsMonitor" in n:
            o.write("0x%X %s\n"%(a,n))
idaapi.qexit(0)
