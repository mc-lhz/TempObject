import idaapi,idautils,idc,ida_funcs,ida_hexrays
OUT=r"F:\Reverse\reverse\pen\stage2\HHDocPlayer_decompiled.txt"
idaapi.auto_wait()
need=["HHDocPlayer@@QAE@PAVQWidget@@@Z","HHDocPlayer@@UAE@XZ","initUI@HHDocPlayer","updateScreens@HHDocPlayer","updateUIGeometry@HHDocPlayer","setCanvasGmy@HHDocPlayer","switchChangeCanvasGmy@HHDocPlayer","showCanvas@HHDocPlayer","setToolBarParent@HHDocPlayer","showToolBar@HHDocPlayer","hideToolBar@HHDocPlayer","setDoubleBtnVisible@HHDocPlayer","initSecondCanvas@HHDocPlayer","initToolBar@HHDocPlayer","createLaunchToolBar@HHDocPlayer","createPageToolBar@HHDocPlayer","showUI@HHDocPlayer","hideUI@HHDocPlayer","enterTeachMode@HHDocPlayer","exitTeachMode@HHDocPlayer","slotDoubleModelChange@HHDocPlayer","slotBridgeExit@HHDocPlayer","slotBoardExit@HHDocPlayer","eventFilter@HHDocPlayer","askPptAndBridge@HHDocPlayer"]
found={}
for a,n in idautils.Names():
    for k in need:
        if k in n and k not in found:
            found[k]=(a,n)
with open(OUT,"w",encoding="utf-8") as o:
    for k in need:
        o.write("\n"+"="*100+"\n")
        if k not in found:
            o.write("NOT FOUND %s\n"%k); continue
        a,n=found[k]; f=ida_funcs.get_func(a)
        o.write("// %s @ 0x%X\n"%(n,a))
        if not f: o.write("no func\n"); continue
        try:
            c=ida_hexrays.decompile(f.start_ea)
            o.write(str(c) if c else "no pseudocode\n")
        except Exception as e: o.write("decompile error %s\n"%e)
idaapi.qexit(0)
