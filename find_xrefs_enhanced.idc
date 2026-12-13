#include <idc.idc>

// find_xrefs_enhanced.idc - 增强版 IDA IDC 脚本，查找关键字符串交叉引用
// 用法：在 IDA 中 File → Script file → 选择此文件
// 目标模块：HiteAddIn.exe, HiteAddInPaiVsto.dll, HHDocPlayer.dll, Strokes.dll 等

static main(void) {
    auto ea, funcName, xref, count;
    auto strList;

    Message("=== IDA 增强交叉引用查找脚本 ===\n");
    Message("目标：查找关键字符串和函数名的交叉引用\n\n");

    // 要查找的字符串列表（ASCII）
    strList = "get_SlideShowHWND\0"
              "get_DocumentWindowHWND\0"
              "get_HWND\0"
              "GetProcessesByName\0"
              "WindowActivate\0"
              "WindowDeactivate\0"
              "SlideShowEnd\0"
              "SlideShowNextSlide\0"
              "SlideShowNextBuild\0"
              "sltWpsPlayWindowHwnd\0"
              "sltGetWpsCmd\0"
              "sigPPTPlayWindowHwnd\0"
              "write msg to ppt:\0"
              "UIManager::parsePPTName\0"
              "monitorEnumproc\0"
              "wpp.exe\0"
              "Hiteclass\0"
              "HiteBridge\0"
              "setToolBarParent\0"
              "updateUIGeometry\0"
              "askPptAndBridge\0"
              "showCanvas\0"
              "setCanvasGmy\0"
              "eventFilter\0"
              "Quad_paintWidthStepPixmap\0"
              "Quad_creating\0"
              "Quad_processEndCreate\0"
              "HHInkPoint\0"
              "MyUdpSocket\0"
              "receiveMsg\0"
              "sentInfo\0"
              "sigRecvInfo\0"
              "HwdStruct\0"
              "127.0.0.1\0"
              "\0";

    auto idx = 0;
    while (strlen(strList) > 0) {
        auto term = strstr(strList, "\0");
        if (term == -1) break;
        auto substr = substr(strList, 0, term);
        strList = strList + term + 1;

        if (strlen(substr) == 0) continue;

        Message("\n--- 搜索: %s ---\n", substr);

        // 在当前数据段中查找字符串
        auto found = 0;
        auto segStart = MinEA();
        auto segEnd = MaxEA();

        for (ea = segStart; ea < segEnd; ea = ea + 1) {
            auto c = Byte(ea);
            if (c == 0xFF) continue; // 避免无效内存
            auto str = GetString(ea, -1, STRTYPE_C);
            if (str != -1 && strcmp(str, substr) == 0) {
                found = 1;
                Message("  字符串地址: 0x%08X\n", ea);

                // 查找交叉引用
                auto xrefFirst = RdrFirst(ea);
                auto xrefCount = 0;
                while (xrefFirst != BADADDR) {
                    auto func = GetFunctionAttr(xrefFirst, FUNCATTR_START);
                    if (func != BADADDR) {
                        auto funcName = GetFuncName(func);
                        Message("    XREF from 0x%08X (函数: %s)\n", xrefFirst, funcName);
                    } else {
                        Message("    XREF from 0x%08X (无函数)\n", xrefFirst);
                    }
                    xrefFirst = RdrNext(ea, xrefFirst);
                    xrefCount = xrefCount + 1;
                }
                if (xrefCount == 0) {
                    Message("    (无交叉引用)\n");
                }
            }
        }
        if (!found) {
            Message("  (未找到字符串)\n");
        }
    }

    // 查找特定函数名的导入/导出
    Message("\n=== 查找导入函数 ===\n");
    auto impList = "EnumWindows\0GetClassNameA\0GetWindowTextA\0GetWindowThreadProcessId\0"
                   "SetParent\0SetWindowPos\0GetWindowRect\0SetWinEventHook\0"
                   "DwmRegisterThumbnail\0DwmUpdateThumbnailProperties\0"
                   "QLocalServer::listen\0QLocalSocket::connectToServer\0"
                   "\0";
    idx = 0;
    while (strlen(impList) > 0) {
        auto term = strstr(impList, "\0");
        if (term == -1) break;
        auto substr = substr(impList, 0, term);
        impList = impList + term + 1;
        if (strlen(substr) == 0) continue;
        auto funcAddr = LocByName(substr);
        if (funcAddr != BADADDR) {
            Message("  导入函数: %s at 0x%08X\n", substr, funcAddr);
        } else {
            Message("  导入函数: %s (未找到)\n", substr);
        }
    }

    Message("\n=== 脚本执行完毕 ===\n");
}

static GetString(addr, maxLen, strType) {
    // 简化版：读取以 null 结尾的 ASCII 字符串
    auto i, ch, result;
    result = "";
    for (i = 0; i < maxLen; i = i + 1) {
        ch = Byte(addr + i);
        if (ch == 0) break;
        result = result + Form("%c", ch);
    }
    return result;
}

static RdrFirst(ea) {
    return RdrFirst(ea, 0); // IDA 6.x 兼容
}

static RdrNext(ea, xref) {
    return RdrNext(ea, xref, 0);
}
