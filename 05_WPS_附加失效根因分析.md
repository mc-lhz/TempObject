# 鸿合 HiteWPSHelper WPS 自动附加失效 — 根因分析与修复方案

**版本**：HiteWPSHelper V8.3.3.20221130  
**分析方式**：静态只读（未安装 WPS，未动态复现）  
**约束**：不修改 WPS；不安装 WPS；不进行动态复现  

---

## 1. 正常工作流程（静态推断）

```
wpp.exe (WPS 演示进程)
  ├─ VSTO 插件 HiteAddInPaiVsto.dll 自动加载 (loadBehavior="3")
  │   ├─ 监听 PowerPoint 事件：SlideShowBegin, WindowActivate, SlideShowEnd
  │   ├─ get_SlideShowHWND() 调用 WPS 对象模型获取放映窗口 HWND
  │   ├─ 通过 socket/UDP 向 HiteAddIn.exe 发送 IPC 消息
  │   └─ 消息格式：write msg to ppt: + HWND 列表 + 命令字
  │
HiteAddIn.exe (Qt 主程序，常驻)
  ├─ QtSingleCoreApplication 本地 socket 单实例守护
  ├─ QLocalServer 监听本地 socket
  ├─ 接收 VSTO 端 IPC：UIManager::sltWpsPlayWindowHwnd(bool, QList<HwdStruct>)
  ├─ 调用 HHDocPlayer::askPptAndBridge()
  │    └─ setToolBarParent(true, className)  →  SetParent(工具栏, WPS 窗口)
  │    └─ updateUIGeometry()  →  GetWindowRect + SetWindowPos 贴合放映窗口
  │    └─ showCanvas / showToolBar  →  显示白板笔覆盖窗口
  └─ UIManager::sltGetWpsCmd(QString)  →  处理命令字
```

---

## 2. 失效根因候选（按可能性排序）

### 根因 R1：放映窗口类名/标题变更（置信度：中-高）

**现象**：WPS 教育版升级后，放映窗口的窗口类名不再是 `Hiteclass`，或窗口标题变更。

**影响环节**：
- `HiteAddIn.exe` 中 `UIManager::parsePPTName` 或窗口匹配逻辑依赖类名 `Hiteclass`
- `HHDocPlayer::setToolBarParent(true, className)` 传入的类名不匹配，`SetParent` 失败

**验证方法**：
1. 安装 WPS 教育版，启动放映模式
2. 使用 Spy++ 抓取放映窗口类名和标题
3. 与 `Hiteclass` 对比

**修复方案 A**：
- 修改 `HiteAddIn.exe` 中的窗口类名匹配逻辑，支持新类名
- 或改用 `EnumWindows` + 标题匹配 + 进程名匹配的组合策略

---

### 根因 R2：放映进程不再是 `wpp.exe`（置信度：中）

**现象**：WPS 教育版的放映进程名不再是 `wpp.exe`，可能是 `wps.exe`、`et.exe`、`wpp_edu.exe` 或子进程。

**影响环节**：
- `HiteAddInPaiVsto.dll` 中 `GetProcessesByName("wpp.exe")` 找不到目标进程
- `HiteAddIn.exe` 中 `UIManager::parsePPTName` 匹配失败
- VSTO 插件可能根本不加载（如果进程名不匹配预期）

**验证方法**：
1. 安装 WPS 教育版，启动演示
2. 任务管理器或 `tasklist` 确认放映进程名
3. `enumerate_windows.ps1` 枚举窗口

**修复方案 A**：
- 更新进程名匹配列表，支持 `wpp.exe`、`wps.exe` 等多个候选名
- 或改用窗口类名 + 标题双重匹配，不依赖进程名

---

### 根因 R3：WPS 完整性级别提升 → UIPI 阻断（置信度：中）

**现象**：WPS 教育版以高完整性级别运行，低权限的 HiteAddIn.exe IPC 被 UIPI（用户界面权限隔离）阻断。

**影响环节**：
- Qt 本地 socket 连接失败
- UDP 消息被防火墙或 UIPI 阻断
- `SendMessage`/`PostMessage` 到 WPS 窗口失败

**验证方法**：
1. 检查 WPS 进程完整性级别（Process Explorer）
2. Procmon 监控 HiteAddIn.exe 的 socket/UDP 操作
3. 检查 `advfirewall.bat` 放行规则是否仍有效

**修复方案 C**：
- 以管理员权限运行 HiteAddIn.exe（或请求 UAC 提升）
- 改用命名管道、共享内存或注册表等不受 UIPI 影响的 IPC 方式
- 添加防火墙规则放行 UDP 端口

---

### 根因 R4：IPC 协议/命令字变更（置信度：中）

**现象**：WPS 教育版升级后，VSTO 插件与 HiteAddIn.exe 之间的 IPC 协议格式或命令字发生变更。

**影响环节**：
- `sltGetWpsCmd(QString)` 接收到的命令字不匹配预期
- `write msg to ppt:` 前缀或消息格式变更
- HiteAddIn.exe 无法正确解析来自 VSTO 端的消息

**验证方法**：
1. 安装 WPS 教育版，监控 HiteAddIn.exe 接收到的 socket/UDP 消息
2. 对比旧版与新版日志（`C:\ProgramData\HiClass\HiteAddInPai\Logs\log.txt`）

**修复方案 C**：
- 更新 IPC 消息解析逻辑，支持新版命令字
- 增加协议版本协商机制

---

### 根因 R5：`get_SlideShowHWND` 返回空（置信度：低-中）

**现象**：WPS 教育版的 PowerPoint 对象模型 API 变更，`get_SlideShowHWND()` 无法获取有效的 HWND。

**影响环节**：
- VSTO 插件无法获取放映窗口句柄
- 不向 HiteAddIn.exe 发送 IPC 通知
- 白板笔永远不会被附加

**验证方法**：
1. dnSpy/ILSpy 反编译 HiteAddInPaiVsto.dll，检查 `get_SlideShowHWND` 实现
2. 动态调试 wpp.exe，检查返回值

**修复方案 B**：
- Hook WPS 对象模型，拦截并修正 `get_SlideShowHWND` 返回值
- 或改用 Win32 `EnumWindows` + 窗口类名/标题匹配直接获取 HWND（方案 D）

---

### 根因 R6：放映改为无 HWND 窗口less 渲染（置信度：低）

**现象**：WPS 教育版放映改为 DirectX/硬件加速渲染，不再创建传统 Win32 窗口。

**影响环节**：
- `get_SlideShowHWND()` 无法获取句柄（根本没有 HWND）
- `SetParent`/`SetWindowPos` 无法贴合到无窗口渲染内容

**验证方法**：
1. Spy++ 无法抓到放映窗口
2. 使用窗口枚举工具确认

**修复方案**：
- 需要完全重构覆盖窗口方案（方案 B），使用全屏透明覆盖而非贴合到特定窗口

---

### 根因 R7：VSTO 插件加载机制变更（置信度：中）

**现象**：WPS 教育版对 VSTO 加载项的支持发生变更，`HiteAddInPaiVsto.dll` 无法正常加载或初始化。

**影响环节**：
- `ThisAddIn_Startup` 不被调用
- 事件处理函数未注册
- `get_SlideShowHWND` 永远不会被调用

**验证方法**：
1. 检查 WPS 教育版的 VSTO 加载项注册表项
2. 检查 VSTO 启动日志

**修复方案 D**：
- 放弃 VSTO 插件，改用独立 WPS 监听模块（`EnumWindows` + `SetWinEventHook`）
- 完全脱离 VSTO 加载项架构

---

## 3. 修复方案详细对比

| 方案 | 原理 | 工作量 | 技术风险 | 法律/许可风险 | 适用场景 |
|------|------|--------|----------|--------------|----------|
| **A. 补丁 HiteAddIn.exe** | 修改窗口类名/进程名匹配逻辑 | 小 (1-3 天) | 中 | 高 | 仅类名/进程名变更（R1, R2） |
| **B. Hook WPS 对象模型** | 拦截 `get_SlideShowHWND` 返回值 | 中 (1-2 周) | 高 | 高 | HWND 获取失效（R5） |
| **C. 替代 IPC 监听** | 独立监听 WPS 放映事件（UDP/本地 socket） | 大 (2-3 周) | 中 | 中 | IPC 协议变更（R3, R4） |
| **D. 全新 WPS 监听模块** | `EnumWindows`+`SetWinEventHook` 替代 VSTO 端 | 大 (2-3 周) | 中 | 中 | VSTO 端不可用（R6, R7） |

---

## 4. 修复方案 A：补丁 HiteAddIn.exe（最小改动）

### 4.1 实现思路

```cpp
// 伪代码：替换窗口匹配逻辑
BOOL EnumWindowsProc(HWND hWnd, LPARAM lParam) {
    char className[256];
    char windowText[512];
    GetClassNameA(hWnd, className, 256);
    GetWindowTextA(hWnd, windowText, 512);
    
    // 尝试多个可能的类名
    if (strcmp(className, "Hiteclass") == 0 || 
        strcmp(className, "新类名") == 0 ||
        strstr(windowText, "WPS") != NULL) {
        // 记录 HWND 到 HwdStruct 列表
        AddHwdStruct(hWnd, className, windowText);
    }
    return TRUE;
}
```

### 4.2 修改点

1. `HiteAddIn.exe` 中 `UIManager::parsePPTName`：扩展进程名匹配列表
2. `HiteAddIn.exe` 中窗口类名匹配：支持 `Hiteclass` 及新类名
3. `HHDocPlayer::setToolBarParent`：确保 `className` 参数与实际窗口类名一致

### 4.3 风险

- 需修改 HiteAddIn.exe 二进制文件（法律/许可风险高）
- WPS 再次升级后可能再次失效（维护成本中）

---

## 5. 修复方案 D：全新 WPS 监听模块（推荐技术路线）

### 5.1 架构设计

```
独立 WPS 监听模块 (WpsMonitor.exe)
  ├─ EnumWindows 遍历所有顶级窗口
  ├─ GetClassName + GetWindowText 匹配 WPS 放映窗口
  ├─ GetWindowThreadProcessId 确认进程归属
  ├─ SetWinEventHook 监听 EVENT_OBJECT_CREATE/DESTROY/SHOW/HIDE
  ├─ 通过 Qt 本地 socket 或 UDP 向 HiteAddIn.exe 发送 HWND
  │
HiteAddIn.exe (修改后)
  ├─ 接收独立监听模块的 IPC 消息
  ├─ UIManager::sltWpsPlayWindowHwnd 处理 HWND 列表
  └─ 后续流程不变（askPptAndBridge → setToolBarParent → updateUIGeometry）
```

### 5.2 关键 Win32 API

| API | 用途 |
|-----|------|
| `EnumWindows` | 枚举所有顶级窗口 |
| `GetClassName` | 获取窗口类名 |
| `GetWindowText` | 获取窗口标题 |
| `GetWindowThreadProcessId` | 获取窗口所属进程 ID |
| `SetWinEventHook` | 监听窗口事件（创建/销毁/显示/隐藏） |
| `IsWindowVisible` | 检查窗口可见性 |
| `GetWindowRect` | 获取窗口矩形（用于 updateUIGeometry） |
| `SetParent` | 将工具栏设置为目标窗口子窗口 |
| `SetWindowPos` | 调整覆盖窗口位置和大小 |
| `DwmUpdateThumbnailProperties` | DWM 缩略图贴合（可选） |

### 5.3 优势

- 完全脱离 VSTO 插件，不受 WPS VSTO 加载机制影响
- 可独立于 WPS 进程运行
- 窗口匹配规则可配置，适应 WPS 小版本变更

---

## 6. 下一步动作（需安装 WPS 后执行）

1. **安装 WPS 教育版**，启动放映模式
2. **Spy++ 抓取**放映窗口类名/标题/HWND，与 `Hiteclass` 对比
3. **任务管理器确认**放映进程名（是否仍为 `wpp.exe`）
4. **dnSpy/ILSpy 反编译** HiteAddInPaiVsto.dll，检查 `get_SlideShowHWND` 实现
5. **Procmon 监控** HiteAddIn.exe 启动与 socket/UDP 通信
6. **检查日志** `C:\ProgramData\HiClass\HiteAddInPai\Logs\log.txt` 放映开启/关闭时的差异
7. **根据根因选择修复方案**（A-D）

---

*注：本报告所有结论均基于静态侦察，未经动态验证的项均标“待验证”。*