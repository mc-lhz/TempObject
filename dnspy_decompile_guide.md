# dnSpy / ILSpy 反编译指南 — 鸿合 HiteWPSHelper V8.3.3.20221130

**目标**：从 .NET 托管模块中提取 C# 源码级逻辑，定位关键函数偏移与调用链  
**适用环境**：Windows，dnSpy 或 ILSpy，无需安装 WPS  
**约束**：静态只读，不安装 WPS，不启动目标进程  

---

## 1. 反编译优先级顺序

| 优先级 | 模块 | 文件 | 反编译目标 | 预期产出 |
|--------|------|------|-----------|----------|
| P0 | HiteAddIn.exe | `HiteAddIn.exe` | UIManager 类，sltWpsPlayWindowHwnd / sltGetWpsCmd / parsePPTName | WPS 检测逻辑入口 |
| P0 | HiteAddInPaiVsto.dll | `HiteAddInPaiVsto.dll` | ThisAddIn 类，get_SlideShowHWND / GetProcessesByName | WPS 端 HWND 获取 |
| P1 | HHDocPlayer.dll | `HHDocPlayer.dll` | HHDocPlayer 类，setToolBarParent / updateUIGeometry / askPptAndBridge | 覆盖窗口贴合核心 |
| P1 | Strokes.dll | `Strokes.dll` | HHStrokesBrush 类，Quad_paintWidthStepPixmap / Quad_creating / Quad_processEndCreate | 笔迹渲染核心 |
| P2 | HHIPC.dll | `HHIPC.dll` | HHIPC 类，MyUdpSocket / sentInfo / sigRecvInfo | UDP IPC 协议 |
| P2 | ControlCenter.dll | `ControlCenter.dll` | 工具栏相关类，笔型按钮定义 | 工具栏 UI |

---

## 2. dnSpy 使用步骤

### 2.1 打开程序集

```
1. 启动 dnSpy
2. 文件 → 打开模块 → 选择目标 DLL/EXE
   例如：F:\Reverse\reverse\pen\samples\HiteWPSHelper\HiteWPSHelper_V8.3.3.20221130\HiteAddIn.exe
3. 在左侧树形视图中展开程序集，找到命名空间和类
4. 双击方法查看反编译的 C# 代码
```

### 2.2 查找关键函数

```
1. 编辑 → 查找 (Ctrl+F)
2. 输入关键字，例如：
   - get_SlideShowHWND
   - sltWpsPlayWindowHwnd
   - setToolBarParent
   - updateUIGeometry
   - write msg to ppt
   - monitorEnumproc
3. 双击搜索结果跳转到方法定义
```

### 2.3 导出 C# 源码

```
1. 文件 → 导出模块 → 选择输出目录
2. 或右键程序集 → 导出项目 → 生成可编译的 C# 项目
3. 导出后即可在 Visual Studio 中查看、修改、重新编译
```

---

## 3. ILSpy 使用步骤（备选）

```
1. 启动 ILSpy
2. 文件 → 打开 → 选择目标 DLL/EXE
3. 左侧树形视图浏览命名空间和类
4. 右键类/方法 → 查看源代码 (C#)
5. 文件 → 保存代码 → 导出整个程序集为 C# 项目
```

---

## 4. 关键函数定位模板

### 4.1 HiteAddIn.exe — UIManager 类

| 搜索关键字 | 预期定位内容 | 作用 |
|-----------|------------|------|
| `sltWpsPlayWindowHwnd` | `void UIManager::sltWpsPlayWindowHwnd(bool, QList<shared_ptr<HwdStruct>>)` | 接收 WPS 放映窗口 HWND 列表 |
| `sltGetWpsCmd` | `void UIManager::sltGetWpsCmd(QString)` | 接收 WPS 命令字 |
| `parsePPTName` | `string UIManager::parsePPTName()` | 解析 PPT 进程名，匹配 `wpp.exe` |
| `write msg to ppt:` | `void UIManager::writeMsgToPpt(QString)` | 向 WPS 发送 IPC 消息 |
| `monitorEnumproc` | `BOOL CALLBACK UIManager::monitorEnumproc(...)` | 显示器枚举回调 |
| `Hiteclass` | 字符串常量 | 窗口类名匹配 |
| `HiteBridge` | 字符串常量 | 桥接类名 |

**预期伪代码片段**：
```csharp
// UIManager::sltWpsPlayWindowHwnd
private void sltWpsPlayWindowHwnd(bool flag, List<HwdStruct> hwndList)
{
    foreach (var hwd in hwndList)
    {
        if (hwd.ClassName == "Hiteclass" || hwd.ProcessName == "wpp.exe")
        {
            HHDocPlayer.Instance.askPptAndBridge();
            HHDocPlayer.Instance.setToolBarParent(true, hwd.ClassName);
            HHDocPlayer.Instance.updateUIGeometry();
        }
    }
}
```

### 4.2 HiteAddInPaiVsto.dll — ThisAddIn 类

| 搜索关键字 | 预期定位内容 | 作用 |
|-----------|------------|------|
| `get_SlideShowHWND` | `IntPtr ThisAddIn::get_SlideShowHWND()` | 通过 WPS 对象模型获取放映窗口 HWND |
| `GetProcessesByName` | `Process[] GetProcessesByName(string name)` | 枚举进程，查找 `wpp.exe` |
| `WindowActivate` | `void ThisAddIn::WindowActivate(...)` | 窗口激活事件 |
| `SlideShowBegin` | `void ThisAddIn::SlideShowBegin(...)` | 放映开始事件 |
| `SlideShowEnd` | `void ThisAddIn::SlideShowEnd(...)` | 放映结束事件 |
| `serverSocket` / `listenThread` | VSTO 端 socket 监听 | 与 HiteAddIn.exe 通信 |

**预期伪代码片段**：
```csharp
// ThisAddIn::get_SlideShowHWND
private IntPtr get_SlideShowHWND()
{
    var slideShowWindow = Application.SlideShowWindows[1]?.Window;
    if (slideShowWindow != null)
    {
        return slideShowWindow.HWND; // WPS 对象模型属性
    }
    return IntPtr.Zero;
}
```

### 4.3 HHDocPlayer.dll — HHDocPlayer 类

| 搜索关键字 | 预期定位内容 | 作用 |
|-----------|------------|------|
| `setToolBarParent` | `void HHDocPlayer::setToolBarParent(bool, QString)` | 工具栏附加/脱离 |
| `updateUIGeometry` | `void HHDocPlayer::updateUIGeometry()` | 覆盖窗口几何贴合 |
| `askPptAndBridge` | `void HHDocPlayer::askPptAndBridge()` | 向 PPT 请求桥接 |
| `showCanvas` | `void HHDocPlayer::showCanvas(QString, bool)` | 显示/隐藏画布 |
| `setCanvasGmy` | `void HHDocPlayer::setCanvasGmy(QRect, QRect)` | 画布几何设置 |
| `eventFilter` | `bool HHDocPlayer::eventFilter(QObject*, QEvent*)` | 输入捕获 |

### 4.4 Strokes.dll — HHStrokesBrush 类

| 搜索关键字 | 预期定位内容 | 作用 |
|-----------|------------|------|
| `Quad_paintWidthStepPixmap` | `QRectF HHStrokesBrush::Quad_paintWidthStepPixmap(vector<HHInkPoint>&, float)` | 画笔宽度步进像素绘制 |
| `Quad_creating` | `void HHStrokesBrush::Quad_creating(QPointF, QMap<QString,QVariant>)` | 笔迹创建 |
| `Quad_processEndCreate` | `vector<HHInkPoint> HHStrokesBrush::Quad_processEndCreate()` | 笔迹结束，提交到笔迹列表 |
| `HHInkPoint` | `struct HHInkPoint` | 墨点数据结构（坐标、压力、时间戳） |
| `RenderWidget` | `class RenderWidget : public QWidget` | 透明渲染窗口 |
| `RenderMatrix` | `class RenderMatrix` | 渲染变换矩阵 |

---

## 5. 反编译后的调用链还原

通过 dnSpy/ILSpy 反编译后，应当能够还原以下调用链（函数签名示例，实际以反编译结果为准）：

```
HiteAddInPaiVsto.dll (VSTO 插件，运行于 wpp.exe)
  ThisAddIn_Startup()
    └─ 注册 PowerPoint 事件：SlideShowBegin, WindowActivate, SlideShowEnd
    └─ 启动 socket 监听线程 (listenThread)
    
  WindowActivate / SlideShowBegin 事件处理
    └─ get_SlideShowHWND() → HWND
    └─ 通过 socket 发送 "write msg to ppt: <HWND>" 到 HiteAddIn.exe

HiteAddIn.exe (Qt 主程序)
  QtSingleCoreApplication 单实例守护
  QLocalServer 监听本地 socket
    └─ 收到消息 → UIManager::sltWpsPlayWindowHwnd(bool, QList<HwdStruct>)
    └─ 收到命令 → UIManager::sltGetWpsCmd(QString)
    
  UIManager::sltWpsPlayWindowHwnd
    └─ HHDocPlayer::askPptAndBridge()
    └─ HHDocPlayer::setToolBarParent(true, className)
    └─ HHDocPlayer::updateUIGeometry()  ← 覆盖窗口贴合放映窗口
    └─ HHDocPlayer::showCanvas / showToolBar

HHDocPlayer.dll (覆盖窗口管理)
  setToolBarParent(true, className)
    └─ Win32 SetParent(工具栏句柄, 目标窗口句柄)
  updateUIGeometry()
    └─ GetWindowRect(目标窗口) → SetWindowPos(覆盖窗口)

Strokes.dll (笔迹渲染)
  HHStrokesBrush::Quad_creating(QPointF, 属性)  ← 鼠标按下
  HHStrokesBrush::Quad_paintWidthStepPixmap(墨点列表, 宽度)  ← 鼠标移动绘制
  HHStrokesBrush::Quad_processEndCreate()  ← 鼠标抬起，提交笔迹
```

---

## 6. 反编译结果示例（基于静态符号推断）

以下为基于静态符号推断的 C# 伪代码，实际反编译结果可能有所不同：

```csharp
// HiteAddInPaiVsto.dll — ThisAddIn.cs (推断)
namespace HiteAddInPaiVsto
{
    public class ThisAddIn
    {
        private IntPtr get_SlideShowHWND()
        {
            // 通过 WPS PowerPoint 对象模型获取放映窗口句柄
            var app = Globals.Factory.GetVSTOObject(this.Application);
            var slideShow = app.SlideShowWindows;
            if (slideShow.Count > 0)
            {
                return slideShow[1].HWND;
            }
            return IntPtr.Zero;
        }
        
        private void Application_WindowActivate(Document doc, Window wn)
        {
            var hwnd = get_SlideShowHWND();
            if (hwnd != IntPtr.Zero)
            {
                SendIpcMessage($"write msg to ppt: {hwnd}");
            }
        }
        
        private void SendIpcMessage(string msg)
        {
            // 通过 UDP 或本地 socket 向 HiteAddIn.exe 发送
            var socket = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp);
            socket.SendTo(Encoding.UTF8.GetBytes(msg), new IPEndPoint(IPAddress.Loopback, PORT));
        }
    }
}

// HiteAddIn.exe — UIManager.cs (推断)
namespace HiteAddIn
{
    public class UIManager
    {
        private void sltWpsPlayWindowHwnd(bool flag, List<HwdStruct> hwndList)
        {
            foreach (var hwd in hwndList)
            {
                if (hwd.ClassName == "Hiteclass")
                {
                    HHDocPlayer.Instance.askPptAndBridge();
                    HHDocPlayer.Instance.setToolBarParent(true, hwd.ClassName);
                    HHDocPlayer.Instance.updateUIGeometry();
                }
            }
        }
        
        private void sltGetWpsCmd(string cmd)
        {
            // 解析命令字：开始/结束/暂停
            if (cmd.Contains("开始")) { /* 开始放映 */ }
            else if (cmd.Contains("结束")) { /* 结束放映 */ }
        }
    }
}
```

---

## 7. 反编译产出建议

| 产出 | 说明 |
|------|------|
| `HiteAddIn_decompiled/` | dnSpy 导出的 HiteAddIn.exe C# 项目 |
| `HiteAddInPaiVsto_decompiled/` | dnSpy 导出的 HiteAddInPaiVsto.dll C# 项目 |
| `HHDocPlayer_decompiled/` | dnSpy 导出的 HHDocPlayer.dll C# 项目 |
| `Strokes_decompiled/` | dnSpy 导出的 Strokes.dll C# 项目 |
| `decompile_notes.md` | 反编译过程记录，包含每个模块的命名空间、类、关键方法签名 |

---

## 8. 注意事项

1. **所有模块为 X86 构建**，dnSpy 需使用 32 位调试器（如需动态调试）
2. **Qt 元对象系统**：QObject 派生类的 slots/signals 在反编译后可能显示为特殊方法，需注意 `qt_metacall` / `qt_metacast`
3. **混合 CLR**：部分函数可能是原生 C++ 导出，dnSpy 无法反编译，需配合 IDA
4. **混淆/壳**：如遇壳或混淆，需先脱壳再反编译
5. **法律风险**：反编译结果仅供本地研究，不得重新分发

---

*注：本指南基于静态符号推断，实际反编译结果需以 dnSpy/ILSpy 输出为准。*