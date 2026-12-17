# IDA 重点分析清单（待子代理 WPS 提取完成后进入动态阶段）

**分析环境**：`F:\IDA\idat.exe`（32 位 IDA，目标样本均为 X86）  
**样本目录**：`C:\Users\admin\AppData\Local\Temp\reverse\pen\HiteWPSHelper_V8.3.3.20221130\`  
**PDB 路径线索**：`E:\workspace\shuangping-merge\Project\HiteWPSHelper_ui_dll\Bin\Release\X86\HiteAddIn.pdb`

---

## 1. HiteAddIn.exe（主程序，Qt + .NET 混合，X86）

### 待定位函数/符号
| 符号/字符串 | 所属类/模块 | 职责推断 | 置信度 |
|---|---|---|---|
| `UIManager::sltWpsPlayWindowHwnd` | UIManager | 接收 WPS 放映窗口 HWND 列表 | 高 |
| `UIManager::sltGetWpsCmd` | UIManager | 接收 WPS 命令字 | 高 |
| `UIManager::sltActivePPT` | UIManager | 激活 PPT 窗口 | 中 |
| `UIManager::parsePPTName` | UIManager | 解析 PPT 进程/窗口名 | 中 |
| `UIManager::setBoard` | UIManager | 设置光板/白板 | 中 |
| `sigPPTPlayWindowHwnd(bool,QList<shared_ptr<HwdStruct>>)` | 信号 | 广播放映窗口句柄 | 高 |
| `write msg to ppt:` | IPC | 向 WPS 写消息 | 中 |
| `monitorEnumproc` | 枚举回调 | 显示器枚举（多屏贴合） | 中 |
| `askPptAndBridge` | HHDocPlayer | 向 PPT 请求并建桥接 | 高 |
| `WpsMonitor` | — | WPS 监视模块/类名 | 中 |
| `HiteBridge` / `Hiteclass` | — | 桥接/窗口类 | 中 |
| `WpsCombineBackWgt` | — | WPS 合并背景窗口小部件 | 中 |
| `The LightBoard doesn't exist!` | — | 光板不存在提示 | 低 |
| `HKEY_LOCAL_MACHINE\SOFTWARE\HiClass\HiteLightBoard` | 注册表 | 配置项 | 中 |

### 需在 IDA 中交叉引用的调用链
1. `sltWpsPlayWindowHwnd` ← 谁调用？（VSTO 端通过 IPC 通知）  
   → 向上追溯到 socket 接收/窗口消息处理入口。
2. `sltWpsPlayWindowHwnd` → 调用谁？（`HHDocPlayer::setToolBarParent`、`updateUIGeometry`、`showCanvas`）  
   → 向下追溯到覆盖窗口创建与贴合。
3. `write msg to ppt:` → 调用谁？（向 WPS 发命令的入口）

### 需验证的窗口类名/标题（子代理提取 WPS 后用 Spy++ 确认）
- WPS 演示主进程：`wpp.exe`（教育版是否仍用此名，待验证）
- 放映窗口类名：未知，待 WPS 安装后用 Spy++ 抓取
- 放映窗口标题：未知，待 WPS 安装后抓取

---

## 2. HiteAddInPaiVsto.dll（WPS 端 VSTO 插件，.NET 4.0，运行于 wpp.exe 进程内）

### 待定位函数
| 符号 | 职责推断 |
|---|---|
| `get_SlideShowHWND` | 取放映窗口 HWND（核心检测点） |
| `get_DocumentWindowHWND` | 取文档窗口 HWND |
| `get_HWND` | 取通用窗口 HWND |
| `GetProcessesByName` | 枚举进程名（可能查找 wpp.exe） |
| `WpsSingleModelActivate` | WPS 单实例激活 |
| `WindowActivate` / `WindowDeactivate` | 窗口激活/失焦事件 |
| `SlideShowEnd` / `SlideShowNextSlide` / `SlideShowNextBuild` | 放映状态事件 |
| `PresentationOpen` / `PresentationClose` | 演示文稿打开/关闭 |

### 待分析问题
- 插件如何获取 `SlideShowHWND`？（WPS 对象模型 vs Win32 枚举）
- 插件与 `HiteAddIn.exe` 的 IPC 方式？（本地 socket / 窗口消息 / 共享内存）
- 教育版升级后哪个环节变化？（HWND 为空、进程名变、IPC 不通、权限受限）

---

## 3. HHDocPlayer.dll（覆盖窗口与贴合）

### 待定位函数
| 符号 | 职责推断 |
|---|---|
| `HHDocPlayer::initUI(QString,QString,__int64)` | UI 初始化 |
| `HHDocPlayer::updateScreens(QRect,QRect,bool)` | 多屏幕几何更新 |
| `HHDocPlayer::updateUIGeometry()` | 覆盖窗口几何贴合（核心） |
| `HHDocPlayer::setCanvasGmy(QRect)` | 画布几何设置 |
| `HHDocPlayer::setToolBarParent(bool,QString)` | 工具栏附加到目标窗口（核心：脱离/附加逻辑） |
| `HHDocPlayer::showCanvas(QString,bool)` | 显示/隐藏画布 |
| `HHDocPlayer::askPptAndBridge()` | 向 PPT 请求桥接 |
| `HHDocPlayer::slotProcessCmd(QString)` | 处理来自 PPT 的命令 |
| `HHDocPlayer::eventFilter(QObject*,QEvent*)` | 事件过滤（输入捕获） |
| `HHDocPlayer::slotPenInfo(QJsonObject)` | 笔迹信息 |
| `HHDocPlayer::slotPenChanged(QString,QString)` | 笔状态变更 |

---

## 4. Strokes.dll / StrokesAlgorithm.dll（笔迹渲染核心）

### 待定位类/函数
| 符号 | 职责推断 |
|---|---|
| `HHStrokesBrush::Quad_paintWidthStepPixmap(...)` | 画笔宽度步进像素绘制 |
| `HHStrokesBrush::Quad_creating(QPointF,QMap<QString,QVariant>)` | 笔迹创建 |
| `HHStrokesBrush::Quad_processEndCreate()` | 笔迹结束 |
| `HHStrokesBrush` / `HHInkPoint` | 画笔与墨点数据结构 |
| `HHRecognitionStroke` | 手势识别笔迹 |
| `HHBrChalkStroke` | 粉笔笔迹 |
| `HHBrushStrokeVelocity` | 笔迹速度（平滑算法） |
| `RenderWidget` | 渲染窗口小部件（透明覆盖窗） |
| `RenderMatrix` | 渲染变换矩阵 |

---

## 5. ControlCenter.dll（工具栏）

- 工具栏条目：`ID_ITEM_STROKE_BRUSH/SMOOTH/FLUORESCENT/STAMP/LASER/GESTURE/TEXTURE/CHALK/PAI`、`ID_TEACH_LASTPAGE/NEXTPAGE/BLACKSCREEN/TIMER/SPOTLIGHT/MAGNIFIERS`、`ID_SET_*`、`ID_PENCOLOR_STYLE`
- 需确认：工具栏是否为独立 Qt 窗口，还是嵌入在覆盖窗口内

---

## 6. 分析优先级与产出

1. **P0**：在 `HiteAddIn.exe` 中定位 `sltWpsPlayWindowHwnd` 及其上下游调用链，给出模块基址+函数偏移；确认 WPS 放映窗口 HWND 如何传入。
2. **P0**：在 `HiteAddInPaiVsto.dll` 中定位 `get_SlideShowHWND`，确认获取 HWND 的方式（对象模型 vs 枚举）。
3. **P1**：确认 IPC 机制（socket 名/窗口消息/命令字 `write msg to ppt:` 的格式）。
4. **P1**：在 `HHDocPlayer` 中定位 `setToolBarParent` / `updateUIGeometry`，确认覆盖窗口如何附加到 WPS 放映窗口。
5. **P2**：定位笔迹渲染核心（`Strokes.dll`），为独立化提取做准备。

---

## 7. 子代理返回后需补充的动态证据

- WPS 安装路径、wpp.exe 完整路径
- 放映窗口类名/标题（Spy++ 抓取）
- `HiteAddIn.exe` 启动后的进程、监听端口/socket、注册表写入
- 放映开启/关闭时的日志（`C:\ProgramData\HiClass\HiteAddInPai\Logs\log.txt`）

---

**注**：以上均为静态推断，置信度标注在表中；进入 IDA 阶段后，待验证项标“待验证”，确认后标“已证实/已排除”。