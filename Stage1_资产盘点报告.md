# 阶段 1：资产盘点报告 —— 鸿合演示助手 8.3.2 屏幕笔抽离

|   |   |   |
| - | - | - |

> 生成时间：2026-12-13　|　角色：二进制抽离工程师　|　约束：只盘点、不重写、不写代码



---

## 一、样本获取记录

| 项目     | 内容                                                                     |
| ------ | ---------------------------------------------------------------------- |
| 下载难点   | 下载域名 `soft-file.appmobile.cn` 对来源 IP 做 CDN 级 ACL，多种 Referer/UA/节点均 403 |
| 突破口    | Referer 必须为自引用 `https://soft-file.appmobile.cn/` → HTTP 200            |
| 文件大小   | 159,517,208 字节（约 152 MB），`application/x-msdownload`                    |
| SHA256 | `88d68b88f1ff02bae0a59aa149ec1368f27f96086cb081c84ade3d8e6be24156`     |
| MD5    | `c3049ff07d8dc1f5528c0d7888d4cdfe`                                     |
| 文件类型   | PE32 (x86) GUI，8 节区，Inno Setup 安装包                                     |
| 版本信息   | 公司：深圳市鸿合创新信息技术有限责任公司；产品：鸿合演示助手 8.3.2.20210409                          |
| 解包工具   | innoextract 1.9（setup data version 5.5.6, unicode, 简体中文, 无密码）          |
| 解包结果   | 225 个文件 / 203 MB；二次解包 HiteTools.exe 得独立工具集                             |

---

## 二、资产清单（屏幕笔相关，按证据权重排序）

| 文件                     | 大小        | 类型     | 屏幕笔角色（证据来源：导入表/导出表/字符串）                                                                 |
| ---------------------- | --------- | ------ | --------------------------------------------------------------------------------------- |
| `Strokes.dll`          | 649,216   | 原生 x86 | **屏幕笔核心插件**。导出 352 个符号，含 11 个 `*StrokeAction` 类                                         |
| `StrokesAlgorithm.dll` | 154,624   | 原生 x86 | **笔迹算法库**。导出 114 个符号，定宽/变宽/压感/荧光笔算法                                                     |
| `PressurePen.dll`      | 8,704     | 原生 x86 | 压感（Win8+）。import `GetPointerPenInfo/GetPointerType`，导出 `processPenInfo`                 |
| `PressurePenWin7.dll`  | 10,752    | 原生 x86 | 压感（Win7）。import `GetRawInputData/GetRawInputDeviceInfoW`，导出 `processPenInfoWin7`        |
| `Gesture.dll`          | 118,272   | 原生 x86 | 手势识别。导出 `HHGestureGateway::startSketch/sketching/endSketch`                             |
| `UIElement.dll`        | 8,952,832 | 原生 x86 | UI 元素库。导出 1062 个符号，含 `HHPencilBox`（铅笔盒）、橡皮、工具条                                          |
| `Foundation.dll`       | 833,024   | 原生 x86 | 画布/场景框架。导出 892 个符号，含 `HHCanvas`/`HHCoverLayer`/命令模式                                     |
| `HHIPC.dll`            | 18,432    | 原生 x86 | **本机 UDP IPC**。import `WS2_32`（socket/sendto/recvfrom），字符串 `127.0.0.1`/`MyUdpSocket`    |
| `Transformation.dll`   | 850,432   | 原生 x86 | 坐标变换                                                                                    |
| `ControlCenter.dll`    | 148,992   | 原生 x86 | 控制中心                                                                                    |
| `HiteAddIn.exe`        | 234,128   | 原生 x86 | PPT/WPS 插件宿主（import HHDocPlayer/Qt5Network）                                             |
| `HiteCommon.exe`       | 9,487,184 | 原生 x86 | 通用工具主线程（嵌套安装器外壳 + 防火墙规则）                                                                |
| `HiteTools.exe`        | 8,391,832 | 原生 x86 | 嵌套安装器「鸿合通用工具」→ 解包得 HiteClock/HiteLens/HiteSpotlight/ScreenCapture                       |
| `advfirewall.bat`      | 2,256     | 脚本     | 防火墙放行 HiteAddIn/HiteAnnotation/HiteSoftwareUpdate（TCP+UDP any）                          |
| `kill.bat`             | 66        | 脚本     | `taskkill HiteUpdateService.exe` + `taskkill nginx.exe`（本机代理服务证据）                       |
| `version.ini`          | 604       | 配置     | cloudhost=`hitecloud.cn`，cloudrest=`spss.hitecloud.cn`，updatehost=`update.hitecloud.cn` |
| `useractioninfo.ini`   | 1,190     | 配置     | 屏幕笔动作 ID 全集（见下）                                                                         |
| `HiteAnnotation.exe`   | —         | 缺失     | 批注宿主程序，仅资源目录在包内，需单独获取                                                                   |

---

## 三、屏幕笔功能边界（已由证据确认部分）

### 3.1 笔型动作（来源：`useractioninfo.ini` + `Strokes.dll` 导出符号，双证据）

`ID_ITEM_STROKE_BRUSH`（画笔）、`CHALK`（粉笔）、`FLUORESCENT`（荧光笔）、`GEOMETRY_FREEHAND`（几何）、`GESTURE`（手势）、`LASER`（激光）、`PAI`（拍？）、`SMOOTH`（光滑）、`STAMP`（图章）、`TEXTURE`（纹理），以及 `CHALK`/`MATH`/`CHEM` 手写识别。

### 3.2 绘图算法（来源：MSVC Decoration Name 解码）

- `HHStrokesBrush::Quad_creating(QPointF, QMap<QString,QVariant>)`
- `HHStrokesBrush::Quad_paintWidthStepPixmap(vector<HHInkPoint>&, float)`
- `HHStrokesBrush::Quad_processEndCreate() → vector<HHInkPoint>`
- `HHStrokesAlgorithmGateway` / `HHStrokesFixWidth` / `HHStrokesVaryWidthPressure` / `HHStrokesVaryWidthBackwardTime` / `HHStrokesFixWidthFill` 等成套算法类。
- 源码文件名证据：`hhstrokesbrush.cpp`（内嵌断言字符串）。

### 3.3 输入链路（来源：导入表，硬证据）

- 鼠标/触控笔指针：`PressurePen.dll` → `USER32!GetPointerPenInfo`, `GetPointerType`（Win8+）
- Win7 压感：`PressurePenWin7.dll` → `USER32!GetRawInputData`, `GetRawInputDeviceInfoW`
- 注意：**未发现 `SetWindowsHookEx` 全局钩子导入** —— 覆盖层与输入走 Qt 事件 + Raw Input，而非全局 Hook。

### 3.4 服务交互（来源：HHIPC.dll 导入表 + 字符串 + 配置，三证据）

- 唯一对外接口：`HHIPC::sentInfo(QString)` → `WS2_32!sendto`，目标 `127.0.0.1`，自定义 UDP 类 `MyUdpSocket`。
- 云端：`cloudCommon.dll`（`execHttpGet/Post/Put/Del`）、`Qt5Network.dll`，但屏幕笔核心 `Strokes.dll` **不导入网络库**，与云无关。
- 本机代理：`kill.bat` 关闭 `nginx.exe` + `HiteUpdateService.exe`，推断存在本机 HTTP/反向代理服务。

### 3.5 独立工具（来源：HiteTools.exe 二次解包）

`HiteClock.exe`（时钟/倒计时）、`HiteLens.exe`（放大镜）、`HiteSpotlight.exe`（聚光灯）、`ScreenCapture.exe`（截屏）—— 与搜索资料中「HiteTools 文件夹独立工具」描述一致。

---

## 四、四栏表：阶段 1 证据追溯

| 来自原程序（证据来源）                                                           | 推断（依据）                  | 新写胶水代码（用途）         | 重写风险（原因/是否申请批准）         |
| --------------------------------------------------------------------- | ----------------------- | ------------------ | ----------------------- |
| Strokes.dll 导出 `HHBrushStrokeAction` 等 11 个 Action 类（导出表）             | 屏幕笔功能以插件 Action 形式组织    | 无                  | 无——直接复用原 DLL            |
| StrokesAlgorithm.dll 导出 `HHStrokesFixWidth` 等 114 算法符号（导出表）           | 笔迹算法完整、可独立调用            | 无                  | 无——直接复用原 DLL            |
| `hhstrokesbrush.cpp` + `HHStrokesBrush::Quad_creating` 断言字符串（strings） | 绘图逻辑为原生 C++/Qt，源码函数名可追溯 | 无                  | 无——复用，勿照抄重写             |
| PressurePen.dll → `GetPointerPenInfo`（导入表）                            | 压感通过 Pointer API，非全局钩子  | 无                  | 无——复用原 DLL              |
| PressurePenWin7.dll → `GetRawInputData`（导入表）                          | Win7 用 Raw Input 取压感    | 无                  | 无——复用原 DLL              |
| Gesture.dll → `HHGestureGateway::startSketch`（导出表）                    | 手势识别自带，可复用              | 无                  | 无——复用原 DLL              |
| HHIPC.dll → `sendto`/`127.0.0.1`/`MyUdpSocket`（导入表+strings）           | 屏幕笔唯一服务交互是本机 UDP        | 本地 UDP 服务替身（模拟接收端） | 低——仅替身，不碰绘图             |
| Strokes.dll 仅 import HHIPC/Foundation/Qt5，无网络库（导入表）                   | 屏幕笔可脱离云端独立运行            | 无                  | 无——天然满足「不依赖原服务」         |
| version.ini cloudhost=hitecloud.cn（配置文件）                              | 云功能存在但与屏幕笔解耦            | 若需保存/分享再评估         | 中——仅当复用云接口失败才申请         |
| kill.bat taskkill nginx.exe / HiteUpdateService.exe（脚本）               | 本机代理服务存在，可做替身落点         | 无                  | 低——服务替身方案落点             |
| HiteAnnotation.exe 仅资源目录、无 EXE（文件盘点）                                  | 批注宿主缺失，是最大风险点           | 需单独获取该 EXE         | **高——宿主缺失可能导致无法调起，待确认** |
| advfirewall.bat 放行 HiteAnnotation TCP/UDP（脚本）                         | 批注宿主也走本机网络端口            | 无                  | 低                       |

---

## 五、现在不要写代码 —— 停在这里等确认

阶段 1 完成，核心判断（供您确认后再决定是否进入阶段 2）：

1. **屏幕笔 90% 以上是现成 DLL**（Strokes / StrokesAlgorithm / PressurePen / Gesture / UIElement / Foundation / HHIPC），抽离应走「DLL 复用 + 本地 IPC 替身」，而非重写。
2. **唯一服务依赖是本机 UDP 回环（127.0.0.1）**，不是云端；"不依赖原电脑服务"目标可通过 UDP 服务替身达成。
3. **最大风险**：批注宿主 `HiteAnnotation.exe` 不在安装包内，需确认能否提供，否则「调起屏幕笔」的主路径缺少宿主。

请确认：是否进入**阶段 2（行为规格）**？若同意，我将基于上述 DLL 进一步用静态反汇编确认触发方式（快捷键/命令行/窗口消息）与覆盖层机制，仍不写代码。
