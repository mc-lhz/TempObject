# 来源追溯表

| 核心行为 | 原文件/符号/字符串/导入/消息 | 证据文件 | 本次复用方式 |
|---|---|---|---|
| 主程序常驻 | `HiteAddIn.exe`：`QtSingleApplication`、`qtsingleapp-`、`-lockfile` | `HiteAddIn_ida_dump.txt`、`HiteAddIn_decompiled_key.txt` | 原 EXE 黑盒运行，隔离 TEMP |
| WPS 窗口检测 | `HiteAddIn.exe`：`WpsMonitor`、`wpp.exe`、`WPS`、` - [` | `HiteAddIn_decompiled_key.txt` | `wpp.exe` 窗口替身 |
| 放映开始命令 | `HiteAddInPaiVsto.dll` IL：`SlideShowBegin::<path>::<count>-<index>::<status>` | `vsto_key_il.txt` | 服务替身按原格式发送 |
| TCP 服务地址 | `HiteAddInPaiVsto.dll` IL：`127.0.0.1:30000` | `vsto_key_il.txt` | 服务替身监听同地址 |
| 帧格式 | `send_Data` IL：`[length={0}]{1}` | `vsto_key_il.txt` | 服务替身按原格式组帧 |
| 接收拆帧 | `HiteAddIn.exe` 反编译正则 `(^\[length=)(\d+)(\])` | `HiteAddIn_decompiled_key.txt` | 原接收端未改 |
| 单双屏状态 | `CheckScreenStatus` IL：单屏 1、双屏 2 | `vsto_checkscreen_il.txt` | 启动器参数选择 |
| 覆盖窗口附着 | `HHDocPlayer.dll`：`setToolBarParent` RVA 0xF3F0 | `stage1/exports.csv`、`HHDocPlayer_decompiled.txt` | 原 DLL 执行 |
| 几何贴合 | `HHDocPlayer.dll`：`updateUIGeometry` RVA 0x16390 | `stage1/exports.csv`、`HHDocPlayer_decompiled.txt` | 原 DLL 执行 |
| 画布显示 | `HHDocPlayer.dll`：`showCanvas` RVA 0xFCF0 | `stage1/exports.csv` | 原 DLL 执行 |
| 工具栏显示 | `HHDocPlayer.dll`：`showToolBar` RVA 0x101E0 | `HHDocPlayer_decompiled.txt` | 原 DLL 执行 |
| 左右工具栏 | `HHDocPlayer.dll`：`initSecondCanvas`、`setDoubleBtnVisible` | `HHDocPlayer_decompiled.txt` | 原窗口 + 右侧渲染代理 |
| 输入捕获 | `HHDocPlayer.dll`：`eventFilter` RVA 0x9080 | `stage1/exports.csv` | 原事件过滤；代理仅转发鼠标消息 |
| 笔迹创建 | `Strokes.dll`：`HHStrokesBrush`、`Quad_creating`、`Quad_processEndCreate` | `stage1/exports.csv`、`stage1/string_evidence.csv` | 原 DLL 执行 |
| 撤销/重做 | `Foundation.dll`：`undoCommand`、`redoCommand` | `stage1/exports.csv` | 原 DLL 执行 |
| 保存 | `Foundation.dll`：`saveToImage`、`saveAllItemsToImage` | `stage1/exports.csv` | 原 DLL 执行 |
| 工具面板 | `ControlCenter.dll`：`ID_ITEM_STROKE_*`、`ID_SPOTLIGHT` 等 | `stage1/string_evidence.csv` | 原 DLL 执行 |
| 右侧工具栏渲染 | 原 HWND：`Qt5QWindowToolSaveBits`，标题 `HiteAddIn` | `printwindow_right.png`、`static_capture.png` | `PrintWindow` 捕获原窗口 |
| 右侧工具栏输入 | 原 HWND 的 `WM_LBUTTONDOWN/UP/MOVE` | `original_toolbars_right_click_test.png` | `SendMessage` 转发到原 HWND |
| 两侧验收 | 原左窗口 + 原右窗口渲染代理 | `acceptance_two_side_toolbars.png` | 直接观察 |
