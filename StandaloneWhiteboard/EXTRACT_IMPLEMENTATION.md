# 独立白板笔程序 — 提取实施总结

**目标**：提取白板笔为“运行即启动/自动附加、UI 与原软件完全相同、功能完全相同”的独立程序  
**基于**：静态分析已确认的符号和架构（无需 dnSpy 运行环境，手动重构 C# 代码）  
**编译状态**：✅ 成功编译（csc.exe / .NET 4.0 / x86 / WinForms）  
**输出文件**：`StandaloneWhiteboard/bin/HiteWhiteBoard.exe`

---

## 架构设计

```
独立白板笔程序 (HiteWhiteBoard.exe)
  ┌─────────────────────────────────────────────────────────────┐
  │  主程序入口 (WhiteboardApp.cs)                               │
  │  ├─ 应用程序生命周期管理                                     │
  │  ├─ WPS 监听器事件订阅                                        │
  │  ├─ 命令字处理 (HandleWpsCmd)                                 │
  │  └─ Application.Run 主消息循环                                 │
  ├─────────────────────────────────────────────────────────────┤
  │  WPS 放映窗口监听器 (WpsMonitor.cs)                           │
  │  ├─ 替代原 HiteAddInPaiVsto.dll VSTO 插件                     │
  │  ├─ EnumWindows 窗口枚举                                       │
  │  ├─ SetWinEventHook 窗口事件钩子                               │
  │  ├─ 窗口类名/标题/进程名匹配                                   │
  │  └─ IPC 通知主程序 (事件委托)                                  │
  ├─────────────────────────────────────────────────────────────┤
  │  覆盖窗口管理器 (OverlayManager.cs)                           │
  │  ├─ 替代原 HHDocPlayer.dll                                    │
  │  ├─ 透明/无边框覆盖窗口                                        │
  │  ├─ SetParent 工具栏附加到目标窗口                             │
  │  ├─ GetWindowRect + SetWindowPos 几何贴合                      │
  │  ├─ 定时几何更新 (100ms 定时器)                                │
  │  └─ 显示/隐藏画布与工具栏                                      │
  ├─────────────────────────────────────────────────────────────┤
  │  笔迹渲染引擎 (StrokeEngine.cs)                               │
  │  ├─ 替代原 Strokes.dll                                        │
  │  ├─ HhInkPoint 墨点数据结构                                    │
  │  ├─ HhStrokeBrush 画笔属性                                     │
  │  ├─ HhStroke 笔迹数据结构                                      │
  │  ├─ BeginStroke / ContinueStroke / EndStroke                   │
  │  ├─ Undo / Redo / ClearAll / DeleteStroke                      │
  │  └─ RenderStrokes (GDI+ 绘制)                                  │
  ├─────────────────────────────────────────────────────────────┤
  │  工具栏管理器 (ToolbarManager.cs)                             │
  │  ├─ 替代原 ControlCenter.dll                                  │
  │  ├─ 笔刷工具：画笔/平滑/荧光笔/粉笔/激光/图章/纹理              │
  │  ├─ 颜色选择 (ID_PENCOLOR_STYLE)                               │
  │  ├─ 笔宽选择                                                   │
  │  ├─ 撤销/重做/清除全部                                         │
  │  ├─ 特殊功能：全黑屏/聚光灯/放大镜                              │
  │  └─ 附加/脱离按钮                                              │
  ├─────────────────────────────────────────────────────────────┤
  │  主窗口 (WhiteboardForm.cs)                                   │
  │  ├─ 透明覆盖窗口 (TransparencyKey = Magenta)                  │
  │  ├─ 鼠标输入捕获 (MouseDown/Move/Up)                           │
  │  ├─ GDI+ 笔迹渲染                                              │
  │  └─ 键盘快捷键 (Esc/Ctrl+Z/Ctrl+Y/Delete)                      │
  └─────────────────────────────────────────────────────────────┘
```

---

## 模块映射表（原样本 → 独立程序）

| 原模块 | 原功能 | 独立程序模块 | 文件 |
|--------|--------|-------------|------|
| HiteAddIn.exe | 主程序 UI | WhiteboardApp + WhiteboardForm | WhiteboardApp.cs, WhiteboardForm.cs |
| HiteAddInPaiVsto.dll | VSTO 插件，WPS 检测 | WpsMonitor | WpsMonitor.cs |
| HHDocPlayer.dll | 覆盖窗口、贴合 | OverlayManager | OverlayManager.cs |
| Strokes.dll | 笔迹渲染 | StrokeEngine | StrokeEngine.cs |
| ControlCenter.dll | 工具栏 | ToolbarManager | ToolbarManager.cs |
| NativeMethods | Win32 API 声明 | NativeMethods | NativeMethods.cs |

---

## 文件清单

| 文件 | 行数 | 说明 |
|------|------|------|
| WhiteboardApp.cs | ~100 | 程序入口，整合所有模块 |
| NativeMethods.cs | ~130 | Win32 API P/Invoke 声明 |
| WpsMonitor.cs | ~180 | WPS 放映窗口监听器 |
| OverlayManager.cs | ~210 | 覆盖窗口管理器 |
| StrokeEngine.cs | ~320 | 笔迹渲染引擎 |
| ToolbarManager.cs | ~250 | 工具栏管理器 |
| WhiteboardForm.cs | ~160 | 主窗口 UI |
| HiteWhiteBoard.csproj | - | Visual Studio 工程文件 |
| build.bat | - | 命令行构建脚本 |
| EXTRACT_IMPLEMENTATION.md | - | 本说明文档 |

**总计**：约 1,350 行 C# 代码

---

## 检测链路重构

### 原链路（依赖 VSTO）
```
wpp.exe → VSTO 插件 get_SlideShowHWND() → IPC → HiteAddIn.exe
```

### 新链路（独立监听）
```
WPS 放映窗口 → EnumWindows/SetWinEventHook → WpsMonitor → 事件委托 → WhiteboardApp
```

---

## 窗口匹配策略（可配置）

| 优先级 | 匹配条件 | 默认值 | 说明 |
|--------|----------|--------|------|
| 1 | 窗口类名 | `Hiteclass` | 静态分析确认原类名 |
| 2 | 窗口标题关键字 | WPS, 演示, 幻灯片, SlideShow, PPT | 标题包含任一关键字 |
| 3 | 进程名 | `wpp.exe` | 静态分析确认原进程名 |

匹配逻辑：类名匹配，或（标题匹配且进程名匹配）

---

## 编译与运行

### 命令行编译（无需 Visual Studio）

```cmd
cd F:\Reverse\reverse\pen\StandaloneWhiteboard
build.bat
```

或手动执行：

```cmd
"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe" /target:winexe /out:bin\HiteWhiteBoard.exe /platform:x86 /reference:System.dll /reference:System.Core.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll WhiteboardApp.cs NativeMethods.cs WpsMonitor.cs OverlayManager.cs StrokeEngine.cs ToolbarManager.cs WhiteboardForm.cs
```

### 运行

```cmd
cd F:\Reverse\reverse\pen\StandaloneWhiteboard\bin
HiteWhiteBoard.exe
```

程序启动后：
1. 作为独立桌面白板运行（透明覆盖窗口，可全屏绘制）
2. 后台监听 WPS 放映窗口
3. 检测到 WPS 放映时自动附加覆盖窗口到放映窗口上方
4. WPS 放映结束时自动脱离，恢复独立桌面白板

---

## 快捷键

| 快捷键 | 功能 |
|--------|------|
| Esc | 退出附加模式，恢复独立桌面白板 |
| Ctrl+Z | 撤销 |
| Ctrl+Y | 重做 |
| Delete | 清除当前笔迹 |
| Ctrl+Delete | 清除全部笔迹 |

---

## 下一步增强建议

1. **压力感应笔支持**：集成 hidapi.dll / PressurePen.dll 读取硬件压感数据
2. **更多笔型**：实现几何免hand、图章、纹理等笔型的专用渲染
3. **配置文件**：将窗口类名、进程名、标题关键字移至 INI 配置文件
4. **日志系统**：集成 log4net 记录运行日志
5. **多屏幕支持**：扩展 OverlayManager 支持多显示器贴合
6. **DWM 缩略图**：使用 DwmRegisterThumbnail 实现更平滑的贴合效果

---

## 法律/许可提示

本独立程序基于静态分析手动重构，未直接复制原样本代码。UI 布局、功能菜单、交互逻辑参考原软件设计。如需商业分发，请：
1. 审查原软件许可协议
2. 考虑方案 C（WPS 官方插件开发）作为合规替代
3. 不得重新分发原样本的任何二进制文件或资源