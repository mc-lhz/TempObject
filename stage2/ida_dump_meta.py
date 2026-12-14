import idaapi,idautils,idc,ida_bytes
idaapi.auto_wait()
with open(r"F:\Reverse\reverse\pen\stage2\meta_dump.txt","w",encoding="utf-8") as o:
    for base in [0x4200AC,0x4200C4,0x420004,0x42001C,0x42004C,0x420064,0x42007C,0x420094]:
        o.write("\n=== 0x%X ===\n"%base)
        for i in range(0,20):
            p=base+i*4; v=ida_bytes.get_dword(p)
            s=""
            if 0x400000<=v<0x430000:
                try:s=str(idc.get_strlit_contents(v,-1,0))
                except:s=""
            o.write("  +0x%02X 0x%X = 0x%08X %s\n"%(i*4,p,v,s))
idaapi.qexit(0)
