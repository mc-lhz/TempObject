# 四个核心功能实现初析

分析基线：`BeyondDimension/SteamTools` `develop` @ `3cd87a579`（2026-12-13）。以下均为**静态源码阅读（designed）**，未经编译运行验证。

项目为 C#/.NET 11 + Avalonia 的插件化架构，核心功能各自是独立插件（`src/BD.WTTS.Client.Plugins.*`）。

## 一、网络加速（Accelerator + ReverseProxy）

全项目最复杂部分，本质是**本地 HTTP/SOCKS 代理 + TLS 中间人 + 脚本注入**，基于 Kestrel 从零搭中间件链：

- **代理层**：`HttpProxyMiddleware` 在 Kestrel 解析请求前用 `HttpParser` 手工读请求行/头，区分 `CONNECT` 隧道、绝对 URL 正向代理与普通请求，再挂 `IHttpProxyFeature` 交给后续中间件（注释标注借鉴 FastGithub）。
- **TLS 中间人**：`ListenOptionsExtensions.UseTls()` 顺序为 `TlsInvade → UseHttps → TlsRestore`；按客户端 SNI 调 `CertService.GetOrCreateServerCert(domain)` 现场签发叶子证书，再把原始 TLS 字节还给上游。
- **脚本注入**：`FindScriptInjectInsertPosition` 倒序字节扫描找 `</body>`/`</head>`（GitHub 场景另找最后一个带 `src` 的 `<script>`）；响应体经 `ScriptResponseBuffer` 缓冲改写。`ProxyService.Scripts.cs` 用 ReactiveUI + `SemaphoreSlim` 管理脚本增删改查与版本检查。
- **进程隔离**：代理服务（`ReverseProxyServiceImpl` / `YarpReverseProxyServiceImpl`）跑在独立子进程，UI 通过 `dotnetCampus.Ipc` 的 `[IpcMethod]` 取流量统计与日志增量，序列化用 MemoryPack。
- **其他**：DNS 拦截（含 DoH）、流量分析（`FlowAnalyzeDuplexPipe`）、YARP 反代访问游戏站点。

详见 `02-accelerator-deep-dive.md`。

## 二、本地令牌（Authenticator）

- **算法核心不在本仓库**：TOTP/HOTP/Steam Guard 码由第三方 `WinAuth.SteamAuthenticator` 提供，`AuthenticatorItemModel` 只做封装——选中且可见时启 Timer 刷新 `CurrentCode`，复制走剪贴板。算法细节需看 WinAuth 源码才能确认。
- **存储**：`AuthenticatorPayloadSerializer` 用 MessagePack（LZ4 + `MessagePackSecurity.UntrustedData` + 显式 resolver）做保险库读写，保持历史 union ID/键兼容；云令牌另用 MemoryPack。支持导入（SteamGuard/SDA 文件）、二维码导出、恢复码。
- **会话复用**：`AuthenticatorSavedSteamAccounts` 用 `Dictionary<ushort, WeakReference>` + `ConditionalWeakTable` 持有"活体"令牌，让批量交易确认复用已登录的 `SteamClient.SteamSession`。

## 三、账号切换（GameAccount）

- **思路**：把每个平台账号的登录态分类备份到应用缓存，切换时恢复。登录态分三类（`BasicPlatformSwitcher`）：普通文件/文件夹、`REG:` 开头的注册表键（`IRegistryService.SetRegistryKey`）、`JSON::path::selector` 形式的 JSON 节点（`ReplaceVarInJsonFile`）。
- **Steam 特化**（`SteamPlatformSwitcher`）：流程为 `杀 Steam 进程 → SetSteamCurrentUser(账号名) → 改写各账号 MostRecent/AutoLogin 标志 → 重启 Steam`。托盘菜单用 `ConditionalWeakTable<SteamUser, SteamAccount>` 映射账号，整个切换用 `Interlocked` 加锁防重入。
- UUID 既可能写文件也可能写注册表（`UniqueIdType.REGKEY`），兼顾 Epic/Uplay 等多平台。

## 四、库存游戏（GameList）

- **来源**：`SteamAppInventoryReader` 读 Steam 本地安装清单/appinfo 构建 `SteamApp` 列表，采用分批回调避免一次性占用内存。
- **性能细节**：`ConditionalWeakTable<SteamApp, PendingObservers>` + `[ThreadStatic] initializing` 标志，延迟 ReactiveUI 的 `PropertyChanged` 跟踪初始化——只有真正显示且被修改的行才分配通知状态（源码注释说明为减少从未展示游戏的开销）。
- **周边**：成就解锁、云存档管理、存档备份还原（`Saves/`）、编辑 appinfo、模拟运行挂时长/掉卡。

## 备注

- `src/README.md` 的"项目结构"一节仍是 `TODO`，实际结构以目录为准。
- 代理中间件大量引用 Kestrel `Internal` API，升级 .NET 版本时易受影响。
