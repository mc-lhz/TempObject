import idaapi,idc,ida_bytes
idaapi.auto_wait()
with open(r"F:\Reverse\reverse\pen\stage2\metadata_raw.txt","w",encoding="utf-8") as o:
    for base,size in [(0x415A28,64),(0x415D40,1024),(0x415F20,64),(0x415FA0,512)]:
        o.write("\n=== 0x%X size %d ===\n"%(base,size))
        for i in range(0,size,16):
            b=ida_bytes.get_bytes(base+i,16)
            if not b: continue
            hx=" ".join("%02X"%x for x in b)
            asc="".join(chr(x) if 32<=x<127 else "." for x in b)
            o.write("0x%X: %-47s %s\n"%(base+i,hx,asc))
idaapi.qexit(0)
