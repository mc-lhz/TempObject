# HiteWPSHelper 屏幕笔二进制抽离报告（阶段 2—7）

**样本**：HiteWPSHelper V8.3.3.20221130  
**工作目录**：`F:\Reverse\reverse\pen\stage2`  
**验收结果**：已跑通原程序主路径；屏幕两侧出现原版工具栏；右侧工具栏可打开原版工具面板；鼠标输入可触发原程序响应。  
**约束**：未安装 WPS，未修改 WPS，未重写屏幕笔绘图、输入钩子或工具栏逻辑。

---

## 0. 交付结论

本次采用“**本地服务替身 + 原程序黑盒调起 + 原工具栏渲染代理**”方案：

1. 使用原 `HiteAddIn.exe`、`HHDocPlayer.dll`、`Strokes.dll`、`ControlCenter.dll` 等二进制。
2. 用本地 `wpp.exe` 窗口替身满足原 `WpsMonitor` 的进程名/标题检测。
3. 用本地 TCP 服务替身监听 `127.0.0.1:30000`，发送原 VSTO 协议帧。
4. 原 `HiteAddIn.exe` 创建原版覆盖层和左右工具栏。
5. 右侧原工具栏在单屏环境下位于虚拟第二屏，使用 `PrintWindow` 捕获原 HWND 渲染结果，并在屏幕右侧显示；鼠标消息转发回原 HWND。
6. 左侧工具栏直接使用原窗口；右侧显示代理复用原窗口渲染，不新写工具栏按钮或绘图逻辑。

验收截图：

- [acceptance_two_side_toolbars.png](<F:/Reverse/reverse/pen/stage2/acceptance_two_side_toolbars.png>)
- [original_toolbars_static_proxy10.png](<F:/Reverse/reverse/pen/stage2/original_toolbars_static_proxy10.png>)
- [original_toolbars_right_click_test.png](<F:/Reverse/reverse/pen/stage2/original_toolbars_right_click_test.png>)
- [original_toolbars_draw_test.png](<F:/Reverse/reverse/pen/stage2/original_toolbars_draw_test.png>)

---

## 1. 阶段 2：行为规格

### 1.1 启动与触发

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `HiteAddIn.exe` 字符串 `qtsingleapp-`、`-lockfile`、`QtSingleCoreApplication` | Qt 单实例守护；旧锁文件会导致第二实例退出 | 启动器使用隔离 `TEMP`，避免旧锁文件影响 | 未重写单实例逻辑 |
| `WpsMonitor`、`wpp.exe`、`WPS`、` - [` | WpsMonitor 轮询进程名和标题 | `fake_wps/wpp.exe` 创建同名进程和匹配标题 | 仅测试替身，未替换真实 WPS 检测 |
| `HiteAddIn.exe` 字符串 `SlideShowBegin`、`SlideShowEnd` | 命令字控制文档项和覆盖层生命周期 | `FakeVstoServer` 发送原格式命令 | 未改命令解析 |
| `HHDocPlayer.dll` 导出 `setToolBarParent`、`updateUIGeometry`、`showCanvas` | 覆盖窗口附着和几何贴合由原 DLL 完成 | 启动器只负责调起原程序 | 无绘图重写 |

### 1.2 覆盖层与工具栏

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `HHDocPlayer.dll` 导出 `showToolBar`、`hideToolBar`、`initSecondCanvas`、`setDoubleBtnVisible` | 原程序管理左右工具栏和双屏画布 | 右侧显示代理捕获原 HWND | 代理不生成按钮，不改变工具栏逻辑 |
| `HiteAddIn.exe` 导入 `SetParent`、`SetWindowPos`、`GetWindowRect`、`DwmRegisterThumbnail` | 原程序使用 Win32 完成附着、几何和 DWM | 未新写覆盖层 | 无 |
| `ControlCenter.dll` 字符串 `ID_ITEM_STROKE_*`、`ID_TEACH_*`、`ID_SPOTLIGHT` 等 | 工具栏功能 ID 在原 DLL 中 | 未实现任何功能 ID | 无 |

### 1.3 输入与绘制

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `HHDocPlayer.dll` 导出 `eventFilter` | 原程序捕获鼠标/触控事件 | 代理仅转发 `WM_LBUTTONDOWN/UP/MOVE` 到原 HWND | 未写输入钩子 |
| `Strokes.dll` 导出 `HHStrokesBrush`、`HHInkPoint`、`Quad_creating`、`Quad_processEndCreate` | 原程序完成笔迹创建和提交 | 未实现笔迹数据结构 | 无 |
| `Foundation.dll` 导出 `undoCommand`、`redoCommand`、`saveToImage` | 原程序完成撤销、重做、保存 | 未实现命令栈或保存格式 | 无 |

### 1.4 输出与退出

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `HiteAddIn.exe` 字符串 `C:\ProgramData\HiClass\HiteWPSHelper\temp\Slide%1.png` | 原程序生成幻灯片临时截图 | 未改输出路径 | 无 |
| `HHDocPlayer.dll` 导出 `slotBoardExit` | 原程序处理退出白板 | 代理关闭时仅释放图像，不处理业务退出 | 无 |

---

## 2. 阶段 3：通信与依赖分析

### 2.1 VSTO TCP 协议

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `HiteAddInPaiVsto.dll` IL：`StartServer` 绑定 `127.0.0.1:30000` | VSTO 端为 TCP 服务端 | `FakeVstoServer` 监听同地址同端口 | 仅服务替身 |
| `send_Data` IL：`[length={0}]{1}`，UTF-8 发送 | 帧格式为长度前缀 + 明文载荷 | 按原格式组帧 | 未改协议 |
| `SClient` 反编译正则 `(^\[length=)(\d+)(\])` | HiteAddIn 端按长度拆帧 | 未修改接收端 | 无 |
| `App_PPTEventChanged` IL：`SlideShowBegin::<path>::<count>-<index>::<status>` | 放映开始载荷格式 | 替身发送 `SlideShowBegin::C:\Fake\FakePresentation.pptx::10-1::1` | 未改载荷语义 |
| `CheckScreenStatus` IL：单屏返回 1，双屏返回 2 | 屏幕状态值 | 启动器默认 `-ScreenStatus 1` | 未改状态判断 |

### 2.2 Qt 本地 socket 与 UDP

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `HiteAddIn.exe` 导入 `QLocalServer`、`QLocalSocket`、`QTcpSocket` | 单实例本地 socket + VSTO TCP | 启动器不替换 Qt socket | 无 |
| `HHIPC.dll` 导入 `WS2_32`，字符串 `127.0.0.1`、`bind`、`sendto`、`recvfrom` | 原程序另有 UDP IPC | 本次主路径未改写 UDP | 无 |
| `HHIM.dll` 导入 `libtim.dll::SendMsg` | IM 模块依赖 libtim | 本次未调用 IM 功能 | 无 |

### 2.3 服务依赖

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| `kill.bat`：`HiteUpdateService.exe`、`nginx.exe` | 更新服务与辅助进程 | 本次未启动 | 无 |
| `advfirewall.bat` | 原安装器配置 TCP/UDP 放行 | 本地回环测试未新增规则 | 无 |
| `PPTAssistantPluginRepairTool.bat` | WPS 加载项注册表修复 | 本次未写注册表 | 无 |
| `version.ini`、`log4net.config` | 原程序配置和日志路径 | 使用原样本目录运行 | 无 |

---

## 3. 阶段 4：抽离方案对比

| 方案 | 证据 | 可行性 | 风险 | 本次选择 |
|---|---|---|---|---|
| 黑盒调起原 EXE | 原程序可在隔离 TEMP 下常驻 | 高 | 中 | 采用 |
| 窗口消息调起 | `Hiteclass`、`HiteBridge`、`WM_*` | 中 | 中 | 作为补充 |
| DLL 封装 | `HHDocPlayer`/`Strokes` 大量原生导出 | 高 | 中-高 | 保留原 DLL，不重打包 |
| 本地代理/服务替身 | VSTO 协议已还原 | 高 | 低-中 | 采用 |
| API Hook | 可调用 `showToolBar` 等导出 | 高 | 高 | 仅诊断，未进入交付 |
| 资源复用 | 原 PNG/GIF/QM/图标齐全 | 高 | 低 | 采用 |
| 必要重写 | 当前主路径无需重写 | — | — | 未采用 |

**最终方案**：本地服务替身 + 原 EXE 黑盒调起 + 原工具栏渲染代理。

---

## 4. 阶段 5：最小验证原型

### 4.1 组件

| 组件 | 文件 | 职责 |
|---|---|---|
| WPS 窗口替身 | `fake_wps/wpp.exe` | 创建 `Hiteclass` 窗口，标题 `WPS - [FakePresentation.pptx]` |
| VSTO 服务替身 | `fake_server/FakeVstoServer.exe` | 监听 30000，发送 `[length=N]SlideShowBegin::...` |
| 原程序 | `samples\...\HiteAddIn.exe` | 原覆盖层、工具栏、笔迹、输入、保存 |
| 右侧工具栏代理 | `proxy/StaticToolbarProxy.exe` | `PrintWindow` 捕获原右侧工具栏；`SendMessage` 转发输入 |
| 一键启动器 | `launch_extracted.ps1` | 隔离 TEMP，启动上述组件 |
| 构建脚本 | `build_all.bat` | 编译三个替身/代理组件 |

### 4.2 启动顺序

1. 清理旧 fixture 进程。
2. 设置隔离 `TEMP/TMP`。
3. 启动 `wpp.exe` 窗口替身。
4. 启动 `FakeVstoServer`。
5. 启动原 `HiteAddIn.exe`。
6. 等待原程序创建左右工具栏。
7. 启动 `StaticToolbarProxy` 显示右侧原工具栏。

### 4.3 运行命令

```powershell
cd F:\Reverse\reverse\pen\stage2
cmd /c build_all.bat
powershell -NoProfile -ExecutionPolicy Bypass -File launch_extracted.ps1
```

双屏原版布局：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File launch_extracted.ps1 -ScreenStatus 2
```

---

## 5. 阶段 6：等价性测试

| 用例 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 启动 | 运行一键启动器 | 原 HiteAddIn 常驻，覆盖层创建 | `acceptance_two_side_toolbars.png` |
| 左右工具栏 | 观察屏幕两侧 | 左右均出现原版工具栏 | `acceptance_two_side_toolbars.png`、`original_toolbars_static_proxy10.png` |
| 工具栏内容 | 对比原 HWND 渲染 | 右侧代理内容与原 HWND 一致 | `printwindow_right.png`、`static_capture.png` |
| 工具面板 | 点击右侧“工具” | 打开原版黑屏/计时/聚光灯面板 | `original_toolbars_right_click_test.png` |
| 输入链路 | 点击“批注”并拖动 | 原程序出现响应窗口/笔迹界面 | `original_toolbars_draw_test.png` |
| 服务替身 | 断开 WPS，仅保留替身 | 原程序仍可调起 | 启动器运行结果 |
| 退出 | 关闭原程序/代理 | 进程正常结束 | 运行记录 |

### 6.1 代理限制

- 右侧代理当前为**静态渲染快照**，工具栏视觉状态变化时需重启代理或扩展为定时重绘。
- 输入消息转发到原 HWND，业务逻辑仍由原程序执行。
- 单屏使用 `ScreenStatus=1`；双屏原版布局使用 `ScreenStatus=2`。

---

## 6. 阶段 7：工程化交付

### 6.1 胶水代码清单

| 文件 | 类型 | 说明 |
|---|---|---|
| `fake_wps/fake_wps.cpp` | 测试替身 | 模拟 WPS 放映窗口 |
| `fake_server/FakeVstoServer.cs` | 服务替身 | 模拟 VSTO TCP 服务 |
| `proxy/StaticToolbarProxy.cs` | 渲染/输入代理 | 捕获原工具栏并转发鼠标消息 |
| `launch_extracted.ps1` | 启动器 | 组件编排、隔离 TEMP |
| `build_all.bat` | 构建脚本 | 编译替身和代理 |

### 6.2 原程序复用清单

| 文件 | 复用内容 |
|---|---|
| `HiteAddIn.exe` | 主程序、WpsMonitor、UIManager、覆盖窗口生命周期 |
| `HHDocPlayer.dll` | 工具栏附着、几何贴合、画布、事件过滤 |
| `Strokes.dll` | 笔迹数据结构、绘制、提交 |
| `StrokesAlgorithm.dll` | 笔迹算法 |
| `ControlCenter.dll` | 工具栏与功能面板 |
| `Foundation.dll` | 命令栈、撤销/重做、保存、JSON |
| `HHIPC.dll` | UDP IPC |
| `Qt5*.dll` | 原 Qt UI 与渲染 |
| `Environment/**` | 原图标、图片、翻译资源 |

### 6.3 来源追溯表

见 [SOURCE_TRACEABILITY.md](<F:/Reverse/reverse/pen/stage2/SOURCE_TRACEABILITY.md>)。

### 6.4 重写声明

见 [REWRITE_STATEMENT.md](<F:/Reverse/reverse/pen/stage2/REWRITE_STATEMENT.md>)。

---

## 7. 风险与维护

| 项目 | 等级 | 说明 |
|---|---|---|
| 技术风险 | 中 | 依赖原 Qt5/X86 二进制；WPS 版本变化可能影响检测 |
| 维护成本 | 中 | 需维护本地服务替身和窗口匹配规则 |
| 许可风险 | 高 | 原软件为商业闭源；本次仅本地研究，未重新分发原二进制 |
| 代理限制 | 中 | 右侧工具栏为静态渲染快照，状态变化需刷新 |
| 环境依赖 | 中 | 需 .NET 4.0、Visual C++ 运行库、原样本 DLL |

---

## 8. 最终验收状态

- [x] 原程序可独立常驻。
- [x] 本地服务替身可触发原 `SlideShowBegin` 链路。
- [x] 原程序创建覆盖层和左右工具栏。
- [x] 屏幕两侧出现原版工具栏。
- [x] 右侧工具栏内容与原 HWND 渲染一致。
- [x] 点击工具面板可调起原功能。
- [x] 鼠标输入可触发原程序响应。
- [x] 未重写屏幕笔绘图、输入钩子、工具栏或保存格式。
- [x] 胶水代码与原程序复用边界已记录。
