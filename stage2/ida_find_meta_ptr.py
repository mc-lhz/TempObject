import idaapi,idautils,idc,ida_bytes,ida_funcs,ida_hexrays
idaapi.auto_wait()
target=0x414964
with open(r"F:\Reverse\reverse\pen\stage2\meta_ptrs.txt","w",encoding="utf-8") as o:
    for ea in idautils.Heads():
        pass
    # scan all segments for dword target
    for seg in idautils.Segments():
        cur=idc.get_segm_start(seg); end=idc.get_segm_end(seg)
        while cur<end:
            if ida_bytes.get_dword(cur)==target:
                o.write("ptr at 0x%X\n"%cur)
                for i in range(-16,40):
                    p=cur+i*4
                    o.write("  %+03d 0x%X = 0x%08X\n"%(i,p,ida_bytes.get_dword(p)))
            cur+=4
idaapi.qexit(0)
