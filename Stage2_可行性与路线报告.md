# 阶段 2：可行性判断与抽离路线报告 —— 屏幕笔

> 任务约束：禁止默认重写；优先复用原程序能力；每处实现须有来源证据。

---

## 一、直接回答：能复刻到什么程度

| 层次               | 结论              | 来源证据                                                                                                                        |
| ---------------- | --------------- | --------------------------------------------------------------------------------------------------------------------------- |
| 绘图与笔型功能          | **能，100% 复用原版** | `Strokes.dll` 导出 352 符号，含 11 个 `HH*StrokeAction`；`StrokesAlgorithm.dll` 导出 114 个笔迹算法符号                                      |
| 压感 / 手势          | **能，原版 DLL**    | `PressurePen.dll`→`GetPointerPenInfo`；`PressurePenWin7.dll`→`GetRawInputData`；`Gesture.dll`→`HHGestureGateway::startSketch` |
| UI 组件            | **能，组件库在手**     | `UIElement.dll` 导出 1062 个组件类（HHPencilBox/HHToolBar/橡皮/对话框）；`HHBaseClass.dll`                                                |
| 覆盖层 / 画布         | **能，原版框架**      | `Foundation.dll`→`HHCanvas`/`HHCoverLayer`；绘图走 Qt QPainter/QPainterPath                                                     |
| 服务依赖             | **可脱离**         | `Strokes.dll` 唯一外部交互是 `HHIPC.dll`→本机 UDP `127.0.0.1`；不导入任何网络库                                                               |
| **完整 UI 编排（宿主）** | **v8.3.2 宿主缺失** | `HiteAnnotation.exe` 不在包内（仅防火墙脚本引用）；π6 的 `HitePai6.exe` 存在但耦合 CEF/opencv 等 20+ DLL                                          |
| **跨语言/新程序直接调用**  | **有 ABI 门槛**    | 见下节                                                                                                                         |

---

## 二、决定性的技术事实（ABI 门槛）

| 事实                 | 数值                                                                                                    | 证据来源                           |
| ------------------ | ----------------------------------------------------------------------------------------------------- | ------------------------------ |
| 编译器                | MSVC 2015（v140）                                                                                       | Strokes.dll LinkerVersion 14.0 |
| Qt 版本              | **Qt 5.9.0 (i386-little_endian-ilp32, MSVC 2015)**                                                    | Qt5Core.dll 内嵌版本串              |
| 位宽                 | x86 (32-bit)                                                                                          | PE Machine=0x14c               |
| Strokes.dll 纯 C 导出 | **仅 2 个**：`qt_plugin_instance`、`qt_plugin_query_metadata`                                             | 导出表统计                          |
| 其余 350 个导出         | MSVC C++ mangled 符号，参数含 `QString`/`QVariant`/`QGraphicsItem`                                          | 导出表符号名                         |
| 插件接口体系             | `com.hht.qtWhiteBoard.IHHPlugin/1.0`、`IHHPluginStrokes/1.0`、`IHHModule/1.0`、`IHHAction/1.0` 等 7 个 IID | Strokes.dll 字符串                |

**含义**：这些 DLL 是 **Qt 插件 + C++ 虚接口（IHH\*）** 体系，不是 C 风格 API。`LoadLibrary/GetProcAddress` 只能拿到插件元数据入口，无法直接调绘图函数。要调用必须满足二者之一：

1. 用 **MSVC2015 + Qt 5.9.0 x86** 重建接口头文件（IHHPlugin/IHHModule/IHHAction/类布局/vtable），通过 `QPluginLoader` 按 IID 加载 —— 这是「复刻调用层」，不是重写功能；
2. 让**原宿主**加载插件，通过黑盒方式（命令行/窗口消息/UDP IPC）调起 —— 但 v8.3.2 宿主缺失。

---

## 三、三条候选路线（证据、可行性、风险）

### 路线 A：Qt 插件宿主复刻（推荐）

- **做法**：用 MSVC2015 + Qt5.9.0 x86 写一个最小宿主，实现 `IHHPlugin/IHHModule/IHHAction` 接口（从 IID + mangled 符号反推 vtable），用 QPluginLoader 加载原版 Strokes.dll/Foundation.dll，由原 DLL 完成全部绘制。
- **来自原程序**：7 个 IID、350 个 mangled 符号、`qt_plugin_instance` 入口、Foundation.dll 的 `HHCanvas`/`HHCoverLayer`（导出表+字符串）。
- **新写胶水**：接口头文件 + 宿主程序 + 覆盖层窗口壳 + UDP 服务替身。
- **可行性**：中高。接口是 C++ 虚类，IID 和符号齐全，可反推 vtable；绘图算法零重写。
- **风险**：vtable 顺序/类布局需精确反推，错了会崩溃；需同版本工具链（MSVC2015+Qt5.9.0），环境搭建有成本。属于「复刻调用层」，非功能重写。

### 路线 B：原宿主黑盒调起

- **做法**：找到/复原 `HiteAnnotation.exe`，用它加载原插件，通过命令行/窗口消息/UDP 调起屏幕笔。
- **来自原程序**：advfirewall.bat 引用 HiteAnnotation.exe；HHIPC.dll 的 UDP `127.0.0.1`。
- **新写胶水**：UDP 服务替身 / 消息发送器。
- **可行性**：低——**宿主 EXE 缺失**（公开渠道、官方 CDN、winget、π6 包均无），无法验证调起协议。
- **风险**：高。宿主拿不到则此路不通。

### 路线 C：以鸿合π6 宿主做减法

- **做法**：用 `HitePai6.exe`（3.16MB）+ 全套同源 DLL 剔除无关模块，保留屏幕笔。
- **来自原程序**：π6 内含 Strokes.dll(8.3MB)/HHStrokesCore.dll/StrokePath.dll/HiteStrokeAccelerate.exe 等。
- **新写胶水**：裁剪/依赖清理。
- **可行性**：低——π6 宿主导入 20+ 内部 DLL，且含 libcef(148MB)/opencv/FFmpeg，耦合极重，`HitePai6Loader.exe` 内 `ID_APP_HITEANNOTATION` 表明屏幕笔只是其子应用，裁剪等同重构整个宿主。
- **风险**：高，工作量大，接近重写宿主。

**推荐顺序：A ≫ C > B**。A 是唯一能真正"复用原绘图能力、只写调用胶水"的路线。

---

## 四、最小依赖闭包（路线 A 需要随附的原版文件）

| 类别       | 文件（全部为原程序文件，非新写）                                                                                                           |
| -------- | -------------------------------------------------------------------------------------------------------------------------- |
| 绘图核心     | Strokes.dll、StrokesAlgorithm.dll、Gesture.dll、PressurePen.dll、PressurePenWin7.dll                                           |
| 框架/UI    | Foundation.dll、UIElement.dll、ControlCenter.dll、HHBaseClass.dll、Transformation.dll、Utility.dll、FrameBasementController.dll  |
| IPC      | HHIPC.dll                                                                                                                  |
| 资源       | Environment/images/Annotation* 全套、log4net.xml、useractioninfo.ini                                                           |
| Qt 运行库   | Qt5Core.dll、Qt5Gui.dll、Qt5Widgets.dll、Qt5Network.dll、Qt5Xml.dll、Qt5WinExtras.dll + platforms/qwindows.dll + imageformats/* |
| MSVC 运行库 | msvcp140.dll、vcruntime140.dll、api-ms-win-crt-*.dll、gdiplus.dll                                                             |
| 合计       | 约 20 个原版 DLL + 资源目录，不含 CEF/opencv/云组件                                                                                      |

---

## 五、四栏表：阶段 2 证据追溯

| 来自原程序（证据来源）                                         | 推断（依据）                  | 新写胶水代码（用途）       | 重写风险（原因/是否申请批准）  |
| --------------------------------------------------- | ----------------------- | ---------------- | ---------------- |
| 7 个 IID + `qt_plugin_instance`（Strokes.dll 字符串+导出表） | 插件体系可被 QPluginLoader 加载 | 最小宿主 + IHH 接口头文件 | 低——只复刻调用层，绘图零重写  |
| 350 个 MSVC mangled 符号（导出表）                          | 需同版本工具链反推 vtable        | vtable 声明        | 中——需反推准确，属调用层非功能 |
| Qt5.9.0 i386 MSVC2015（Qt5Core 版本串）                  | 固定工具链版本                 | 无                | 无——环境约束，非重写      |
| Strokes.dll 仅 import HHIPC/Qt5/Foundation（导入表）      | 可脱离云端独立运行               | UDP 服务替身（可选）     | 低                |
| UIElement.dll 1062 组件导出（导出表）                        | UI 组件可复用                | 覆盖层窗口壳           | 低——组件原版，壳是胶水     |
| HiteAnnotation.exe 缺失（全渠道取证）                        | 黑盒宿主路线不可用               | 无                | 高——此路放弃          |
| π6 宿主耦合 CEF/opencv（导入表）                             | 减法路线成本高                 | 无                | 高——此路不推荐         |

---

## 六、结论与下一步

**能复刻"完整 UI 和功能"，但必须走路线 A（Qt 插件宿主复刻）**：用同版本工具链写一个最小宿主加载原版 DLL，绘图/压感/手势/UI 组件全部复用原程序代码，只新写"调用胶水层 + 覆盖层窗口 + UDP 替身"。这不是功能重写，符合反重写条款。

**下一步**（需您确认后执行）：

1. 反推 `IHHPlugin/IHHModule/IHHAction` 虚表结构（从 mangled 符号 + IID，静态逆向，不写功能代码）；
2. 搭建 MSVC2015 + Qt5.9.0 x86 工具链说明；
3. 产出《来源追溯表》与《重写声明》草稿。

因当前沙箱是 Linux，无法运行/编译 Windows 程序，实际编译验证需在有 MSVC2015+Qt5.9 的 Windows 环境进行。请确认是否按路线 A 继续。
