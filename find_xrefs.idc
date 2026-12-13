# find_xrefs.idc - IDA IDC 脚本：查找指定字符串的交叉引用
#include <idc.idc>

static main() {
    auto ea, str, xref, func;
    // 要查找的字符串列表（根据实际调整）
    auto strings[] = {
        "sltWpsPlayWindowHwnd",
        "sltGetWpsCmd",
        "get_SlideShowHWND",
        "get_DocumentWindowHWND",
        "write msg to ppt:",
        "wpp.exe",
        "WpsMonitor",
        "HiteBridge",
        "askPptAndBridge",
        "setToolBarParent",
        "updateUIGeometry",
        "ID_EVENT_PPT_PLAYING"
    };

    for(auto i = 0; i < strlen(strings); i++) {
        str = strings[i];
        ea = 0;
        Message("=== 搜索字符串: %s ===\n", str);
        while((ea = FindText(ea, 0, 0, str, 0)) != BADADDR) {
            Message("  字符串地址: 0x%08X\n", ea);
            // 查找引用该字符串的代码
            for(xref = Rdfirst(ea); xref != BADADDR; xref = Rdnext(ea, xref)) {
                func = GetFunc(xref);
                Message("    引用自: 0x%08X (函数: 0x%08X)\n", xref, func);
            }
            ea++;
        }
    }
    Message("完成。\n");
}
